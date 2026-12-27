//! Rows of large instance sets, which stay on the GPU while nothing about them changes.
//!
//! The record table begins with the draws that are packed for every frame, ten vectors each. Large
//! sets follow at places that do not move with every new draw, with [four](InstanceBatch::small_rows)
//! vectors for a copy, and are packed and sent only when their stamp differs from what is already
//! there.
use bytemuck::Zeroable;
use tria_math::Mat4;
use tria_render::InstanceBatch;

use crate::gpu_types_v5::DrawRecordV5;

/// Sets of this many copies have a place of their own. Smaller ones are packed with the draws.
pub(crate) const LARGE: usize = 256;
/// Places start at multiples of this, which on WebGL2 are also whole rows of the data texture.
const STEP: u32 = 1024;
/// Vectors of a draw record, and of a copy in a large set.
pub(crate) const DRAW: usize = 10;
pub(crate) const COPY: usize = 4;
/// Number of the first copy where there is none, the largest that a shader reads back from `f32`.
const NONE: u32 = 0xFFFF_FF00;

/// One large set and its place in the record table.
pub(crate) struct InstanceRows {
    batch: InstanceBatch,
    material: u32,
    pub start: u32,
    /// Vector of the table with which the rows begin.
    pub at: usize,
}

/// How draws and copies share the table.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Places {
    /// Number of the first copy. All before it are draws.
    pub copies: u32,
    /// Draws, copies and gaps.
    pub count: u32,
    /// Vectors of the whole table.
    pub vectors: usize,
}

/// All that the records of a set are made of.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Stamp {
    revision: u64,
    model: Mat4,
    /// Material row and mask bit.
    packed: u32,
    /// Vectors of the table.
    at: usize,
    len: usize,
}

impl InstanceRows {
    pub fn new(batch: &InstanceBatch, material: u32) -> Self {
        Self {
            batch: batch.clone(),
            material,
            start: 0,
            at: 0,
        }
    }

    pub fn len(&self) -> u32 {
        // Record counts are checked to fit when the rows are placed.
        self.batch.instances.len() as u32
    }

    /// Gives every set its place behind `used` draws.
    pub fn place(all: &mut [Self], used: usize) -> Option<Places> {
        let used = u32::try_from(used).ok()?;
        if all.is_empty() {
            return Some(Places {
                copies: NONE,
                count: used,
                vectors: DRAW * used as usize,
            });
        }
        let copies = used.checked_next_multiple_of(STEP)?;
        let vectors = |to: u32| DRAW * copies as usize + COPY * (to - copies) as usize;
        let mut end = copies;
        for rows in all {
            u32::try_from(rows.batch.instances.len()).ok()?;
            rows.start = end.checked_next_multiple_of(STEP)?;
            rows.at = vectors(rows.start);
            end = rows.start.checked_add(rows.len())?;
        }
        (end < NONE).then(|| Places {
            copies,
            count: end,
            vectors: vectors(end),
        })
    }

    /// Material row and mask bit of a whole set. Below them is room for the bit of a color.
    fn packed(&self) -> u32 {
        // A table of as many materials as an `f32` counts here would not fit into any buffer.
        debug_assert!(self.material < 1 << 22);
        self.material << 2 | u32::from(masked(&self.batch))
    }

    fn stamp(&self) -> Stamp {
        Stamp {
            revision: self.batch.instances.revision(),
            model: self.batch.draw.model,
            packed: self.packed(),
            at: self.at,
            len: COPY * self.batch.instances.len(),
        }
    }

    pub fn vectors(&self) -> Vec<[f32; 4]> {
        let colored = u32::from(self.batch.instances.colors().is_some());
        self.batch.small_rows((self.packed() | colored << 1) as f32)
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
        self.stamps.retain(|s| s.at >= DRAW * used);
    }

    /// Calls `write` for each set that is not there yet.
    pub fn update(&mut self, all: &[InstanceRows], mut write: impl FnMut(&InstanceRows)) {
        for rows in all {
            let stamp = rows.stamp();
            if self.stamps.contains(&stamp) {
                continue;
            }
            let end = stamp.at + stamp.len;
            self.stamps
                .retain(|s| s.at >= end || s.at + s.len <= stamp.at);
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

/// Whether one alpha of the vertices decides about a cutoff.
fn masked(batch: &InstanceBatch) -> bool {
    let draw = &batch.draw;
    draw.material.alpha_cutoff.is_some() && draw.mesh.has_constant_vertex_alpha()
}

/// Records of every copy of a batch, all with the same `material` row.
pub(crate) fn pack_instances(
    batch: &InstanceBatch,
    material: u32,
    records: &mut Vec<DrawRecordV5>,
) {
    let vertices = batch.draw.mesh.vertices().len() as u32;
    let base = DrawRecordV5 {
        meta: [material, 0, 0, 0],
        morph_meta: [0, vertices, u32::from(masked(batch)), 0],
        ..DrawRecordV5::zeroed()
    };
    // The last two vectors of a record are whole numbers, which only their bits show here.
    let tail = [base.meta, base.morph_meta].map(|m| m.map(f32::from_bits));
    records.extend_from_slice(bytemuck::cast_slice(&batch.rows(tail)));
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use tria_geometry::MeshData;
    use tria_render::{Draw, InstanceSet, Material};
    use tria_scene::{Node, Scene};

    use super::*;

    fn rows(count: usize) -> InstanceRows {
        let place = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];
        let set = InstanceSet::from_transforms(&place.repeat(count)).unwrap();
        let mesh = Arc::new(MeshData::uv_sphere(1.0, 6, 4).unwrap());
        let material = Arc::new(Material::default());
        let node = Scene::new().add_root(Node::new("shape")).unwrap();
        let draw = Draw::new(node, mesh, material, Mat4::IDENTITY).unwrap();
        InstanceRows::new(&InstanceBatch::new(draw, Arc::new(set)), 5)
    }

    #[test]
    fn a_copy_takes_64_bytes_and_no_place_overlaps_another() {
        let mut all = [rows(1000), rows(1025), rows(300)];
        assert_eq!(all[0].vectors().len() * size_of::<[f32; 4]>(), 64 * 1000);
        let places = InstanceRows::place(&mut all, 3).unwrap();
        assert_eq!((places.copies, places.count), (1024, 4096 + 300));
        assert_eq!(all.each_ref().map(|r| r.start), [1024, 2048, 4096]);
        // On WebGL2 every set begins a row of 2048 texels.
        assert_eq!(all.each_ref().map(|r| r.at), [10_240, 14_336, 22_528]);
        assert_eq!(places.vectors, 22_528 + 4 * 300);

        let none = InstanceRows::place(&mut [], 3).unwrap();
        assert_eq!((none.count, none.vectors), (3, 30));
        // What the shader compares draw numbers with comes back from an `f32` as it was.
        assert_eq!((none.copies as f32) as u32, none.copies);
        assert!(InstanceRows::place(&mut all, 0xFFFF_F400).is_none());
    }
}
