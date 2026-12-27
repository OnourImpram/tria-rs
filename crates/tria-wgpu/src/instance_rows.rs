//! Records of large instance sets, which stay on the GPU while nothing about them changes.
//!
//! The record table begins with the draws that are packed for every frame. Large sets follow at
//! places that do not move with every new draw, and are packed and sent only when their stamp
//! differs from what is already there.
use bytemuck::Zeroable;
use tria_math::Mat4;
use tria_render::InstanceBatch;

use crate::gpu_types_v5::DrawRecordV5;

/// Sets of this many copies have a place of their own. Smaller ones are packed with the draws.
pub(crate) const LARGE: usize = 256;
/// Places start at multiples of this, which on WebGL2 are also whole rows of the data texture.
const STEP: u32 = 1024;

/// One large set and its place in the record table.
pub(crate) struct InstanceRows {
    batch: InstanceBatch,
    material: u32,
    pub start: u32,
}

/// All that the records of a set are made of.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Stamp {
    revision: u64,
    model: Mat4,
    /// Material row, vertices of the mesh and the mask bit.
    numbers: [u32; 3],
    start: u32,
    len: u32,
}

impl InstanceRows {
    pub fn new(batch: &InstanceBatch, material: u32) -> Self {
        Self {
            batch: batch.clone(),
            material,
            start: 0,
        }
    }

    pub fn len(&self) -> u32 {
        // Record counts are checked to fit when the rows are placed.
        self.batch.instances.len() as u32
    }

    /// Gives every set its place behind `used` records. Returns the size of the whole table.
    pub fn place(all: &mut [Self], used: usize) -> Option<u32> {
        let mut end = u32::try_from(used).ok()?;
        for rows in all {
            u32::try_from(rows.batch.instances.len()).ok()?;
            rows.start = end.checked_next_multiple_of(STEP)?;
            end = rows.start.checked_add(rows.len())?;
        }
        Some(end)
    }

    fn stamp(&self) -> Stamp {
        let base = instance_base(&self.batch, self.material);
        Stamp {
            revision: self.batch.instances.revision(),
            model: self.batch.draw.model,
            numbers: [self.material, base.morph_meta[1], base.morph_meta[2]],
            start: self.start,
            len: self.len(),
        }
    }

    pub fn records(&self) -> Vec<DrawRecordV5> {
        let mut out = Vec::with_capacity(self.batch.instances.len());
        pack_instances(&self.batch, self.material, &mut out);
        out
    }

    /// The same as texels of the WebGL2 table.
    pub fn texels(&self) -> Vec<[f32; 4]> {
        let base = instance_base(&self.batch, self.material);
        let [meta, morph] = [base.meta, base.morph_meta].map(|m| m.map(|v| v as f32));
        let mut out = Vec::with_capacity(10 * self.batch.instances.len());
        for (model, normal) in placements(&self.batch) {
            out.extend_from_slice(&model);
            out.extend_from_slice(&normal);
            out.extend_from_slice(&[meta, morph]);
        }
        out
    }
}

/// What the end of the record table on the GPU holds.
#[derive(Default)]
pub(crate) struct ResidentRows {
    stamps: Vec<Stamp>,
    /// Sets that were sent, for tests.
    #[cfg(test)]
    pub sent: u32,
}

impl ResidentRows {
    /// Forgets everything, for a new table.
    pub fn clear(&mut self) {
        self.stamps.clear();
    }

    /// The packed draws of a frame overwrote the first `used` records.
    pub fn overwritten(&mut self, used: usize) {
        self.stamps.retain(|s| s.start as usize >= used);
    }

    /// Calls `write` for each set that is not there yet.
    pub fn update(&mut self, all: &[InstanceRows], mut write: impl FnMut(&InstanceRows)) {
        for rows in all {
            let stamp = rows.stamp();
            if self.stamps.contains(&stamp) {
                continue;
            }
            let end = stamp.start + stamp.len;
            self.stamps
                .retain(|s| s.start >= end || s.start + s.len <= stamp.start);
            write(rows);
            self.stamps.push(stamp);
            #[cfg(test)]
            {
                self.sent += 1;
            }
        }
    }
}

pub(crate) fn mat4_cols(m: Mat4) -> [[f32; 4]; 4] {
    let e = m.elements;
    [
        [e[0], e[1], e[2], e[3]],
        [e[4], e[5], e[6], e[7]],
        [e[8], e[9], e[10], e[11]],
        [e[12], e[13], e[14], e[15]],
    ]
}

/// What the records of all copies have in common.
fn instance_base(batch: &InstanceBatch, material: u32) -> DrawRecordV5 {
    let draw = &batch.draw;
    let mask = draw.material.alpha_cutoff.is_some() && draw.mesh.has_constant_vertex_alpha();
    DrawRecordV5 {
        meta: [material, 0, 0, 0],
        morph_meta: [0, draw.mesh.vertices().len() as u32, u32::from(mask), 0],
        ..DrawRecordV5::zeroed()
    }
}

type Columns = [[f32; 4]; 4];

/// Model and normal matrix of every copy.
fn placements<'a>(
    batch: &'a InstanceBatch,
) -> impl ExactSizeIterator<Item = (Columns, Columns)> + 'a {
    let (model, colors) = (batch.draw.model, batch.instances.colors());
    let still = model == Mat4::IDENTITY;
    let [a, b, c, _] = mat4_cols(batch.draw.normal);
    let poses = batch.instances.poses().iter().enumerate();
    poses.map(move |(i, pose)| {
        let placed = mat4_cols(if still {
            pose.model
        } else {
            model.mul_mat4(pose.model)
        });
        let [x, y, z] = pose.normal.map(|[x, y, z]| {
            if still {
                [x, y, z, 0.0]
            } else {
                std::array::from_fn(|k| a[k] * x + b[k] * y + c[k] * z)
            }
        });
        // The shader reads no other row of the last column.
        let last = colors.map_or([0.0, 0.0, 0.0, 1.0], |colors| {
            let [r, g, b] = colors[i];
            [r, g, b, 2.0]
        });
        (placed, [x, y, z, last])
    })
}

/// Records of every copy of a batch, all with the same `material` row.
pub(crate) fn pack_instances(
    batch: &InstanceBatch,
    material: u32,
    records: &mut Vec<DrawRecordV5>,
) {
    let base = instance_base(batch, material);
    records.extend(placements(batch).map(|(model, normal)| DrawRecordV5 {
        model,
        normal,
        ..base
    }));
}
