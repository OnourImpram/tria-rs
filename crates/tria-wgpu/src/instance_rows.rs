//! Rows of large instance sets, which stay on the GPU while nothing about them changes.
//!
//! The record table begins with the draws that are packed for every frame, ten vectors each. Behind
//! them come the copies of large sets, whose numbers begin at a multiple of 1024. The table has
//! first one vector for each 1024 of these numbers, which says where the rest of them is, then for
//! each set [three](InstanceBatch::places) vectors for every copy and, if it has colors,
//! [one](InstanceBatch::tints) more. Each of these parts is sent only when it differs from what is
//! already there.
use bytemuck::Zeroable;
use tria_math::Mat4;
use tria_render::InstanceBatch;

use crate::gpu_types_v5::DrawRecordV5;

/// Sets of this many copies have a place of their own. Smaller ones are packed with the draws.
pub(crate) const LARGE: usize = 256;
/// Numbers of copies start at multiples of this.
const STEP: u32 = 1024;
/// Parts start at multiples of this, which on WebGL2 are whole rows of the data texture.
const ROW: usize = 2048;
/// Vectors of a draw record, and of a copy without its color.
pub(crate) const DRAW: usize = 10;
pub(crate) const COPY: usize = 3;
/// Number of the first copy where there is none, the largest that a shader reads back from `f32`.
const NONE: u32 = 0xFFFF_FF00;

/// One large set and its place in the record table.
pub(crate) struct InstanceRows {
    batch: InstanceBatch,
    material: u32,
    pub start: u32,
    /// Vectors of the table with which the placements begin, and the colors if there are any.
    pub at: usize,
    pub tints: Option<usize>,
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

/// What a part of the table is made of.
#[derive(Clone, Debug, PartialEq)]
enum Content {
    Heads(Vec<[f32; 4]>),
    Places { revision: u64, node: Mat4 },
    Tints { revision: u64 },
}

/// One part of the table on the GPU.
#[derive(Clone, Debug, PartialEq)]
struct Part {
    at: usize,
    len: usize,
    content: Content,
}

impl InstanceRows {
    pub fn new(batch: &InstanceBatch, material: u32) -> Self {
        Self {
            batch: batch.clone(),
            material,
            start: 0,
            at: 0,
            tints: None,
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
        let mut count = copies;
        for rows in &mut *all {
            let len = u32::try_from(rows.batch.instances.len()).ok()?;
            rows.start = count.checked_next_multiple_of(STEP)?;
            count = rows.start.checked_add(len)?;
        }
        if count >= NONE {
            return None;
        }
        let heads = (count - copies).div_ceil(STEP) as usize;
        let mut vectors = DRAW * copies as usize + heads;
        for rows in all {
            let len = rows.batch.instances.len();
            rows.at = vectors.next_multiple_of(ROW);
            vectors = rows.at + COPY * len;
            rows.tints = rows.batch.instances.colors().map(|_| {
                let at = vectors.next_multiple_of(ROW);
                vectors = at + len;
                at
            });
        }
        Some(Places {
            copies,
            count,
            vectors,
        })
    }

    /// Material row and mask bit of a whole set.
    fn packed(&self) -> u32 {
        // A table of as many materials as an `f32` counts here would not fit into any buffer.
        debug_assert!(self.material < 1 << 23);
        self.material << 1 | u32::from(masked(&self.batch))
    }

    /// Where the shader finds each 1024 copies: the vectors with which their placements and their
    /// colors begin, over 1024, and what is packed for all of them. No colors are at zero.
    fn heads(all: &[Self], places: Places) -> Vec<[f32; 4]> {
        let mut heads = Vec::with_capacity((places.count - places.copies).div_ceil(STEP) as usize);
        for rows in all {
            // Every set begins behind the last block of the one before.
            for block in 0..rows.len().div_ceil(STEP) as usize {
                let place = rows.at / STEP as usize + COPY * block;
                let tint = rows.tints.map_or(0, |at| at / STEP as usize + block);
                heads.push([place as f32, tint as f32, rows.packed() as f32, 0.0]);
            }
        }
        heads
    }
}

/// What the end of the record table on the GPU holds.
#[derive(Default)]
pub(crate) struct ResidentRows {
    parts: Vec<Part>,
    /// Sets whose placements were sent, for tests.
    #[cfg(test)]
    pub sent: u32,
}

impl ResidentRows {
    /// Forgets everything, for a new table.
    pub fn clear(&mut self) {
        self.parts.clear();
    }

    /// The packed draws of a frame overwrote the first `used` records.
    pub fn overwritten(&mut self, used: usize) {
        self.parts.retain(|p| p.at >= DRAW * used);
    }

    /// Calls `write` with a vector of the table and all that comes there, for each part that is
    /// not there yet.
    pub fn update(
        &mut self,
        all: &[InstanceRows],
        places: Places,
        mut write: impl FnMut(usize, &[[f32; 4]]),
    ) {
        if all.is_empty() {
            return;
        }
        let heads = InstanceRows::heads(all, places);
        let part = Part {
            at: DRAW * places.copies as usize,
            len: heads.len(),
            content: Content::Heads(heads),
        };
        if self.takes(&part)
            && let Content::Heads(heads) = &part.content
        {
            write(part.at, heads);
        }
        for rows in all {
            let set = &rows.batch.instances;
            let [placed, tinted] = set.revisions();
            let part = Part {
                at: rows.at,
                len: COPY * set.len(),
                content: Content::Places {
                    revision: placed,
                    node: rows.batch.draw.model,
                },
            };
            if self.takes(&part) {
                write(part.at, &rows.batch.places());
                #[cfg(test)]
                {
                    self.sent += 1;
                }
            }
            let Some(at) = rows.tints else { continue };
            let part = Part {
                at,
                len: set.len(),
                content: Content::Tints { revision: tinted },
            };
            if self.takes(&part)
                && let Some(tints) = rows.batch.tints()
            {
                write(at, &tints);
            }
        }
    }

    /// Whether a part has to be sent. Then it counts as sent, and all that it covers as gone.
    fn takes(&mut self, part: &Part) -> bool {
        if self.parts.contains(part) {
            return false;
        }
        let end = part.at + part.len;
        self.parts
            .retain(|p| p.at >= end || p.at + p.len <= part.at);
        self.parts.push(part.clone());
        true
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
    fn a_copy_takes_48_bytes_and_no_part_overlaps_another() {
        let mut all = [rows(1000), rows(1025), rows(300)];
        let colors = vec![[0.5; 3]; 1025];
        let set = Arc::make_mut(&mut all[1].batch.instances);
        set.set_colors(Some(&colors)).unwrap();
        assert_eq!(size_of_val(&*all[0].batch.places()), 48 * 1000);
        let places = InstanceRows::place(&mut all, 3).unwrap();
        assert_eq!((places.copies, places.count), (1024, 4096 + 300));
        assert_eq!(all.each_ref().map(|r| r.start), [1024, 2048, 4096]);
        // Behind 1024 draws of ten vectors are the heads. On WebGL2 every part begins a row of
        // 2048 texels.
        let at = all.each_ref().map(|r| r.at / ROW);
        assert_eq!(at, [6, 8, 11]);
        assert_eq!(
            all.each_ref().map(|r| r.tints),
            [None, Some(10 * ROW), None]
        );
        assert_eq!(places.vectors, 11 * ROW + 3 * 300);
        assert_eq!(
            InstanceRows::heads(&all, places),
            [
                [12.0, 0.0, 10.0, 0.0],
                [16.0, 20.0, 10.0, 0.0],
                [19.0, 21.0, 10.0, 0.0],
                [22.0, 0.0, 10.0, 0.0],
            ]
        );

        let none = InstanceRows::place(&mut [], 3).unwrap();
        assert_eq!((none.count, none.vectors), (3, 30));
        // What the shader compares draw numbers with comes back from an `f32` as it was.
        assert_eq!((none.copies as f32) as u32, none.copies);
        assert!(InstanceRows::place(&mut all, 0xFFFF_F400).is_none());
    }

    #[test]
    fn only_the_parts_that_changed_are_sent() {
        let mut all = [rows(1000), rows(1025)];
        let mut there = ResidentRows::default();
        let mut sent = |all: &mut [InstanceRows], used: usize| {
            let places = InstanceRows::place(all, used).unwrap();
            there.overwritten(used);
            let mut sent = Vec::new();
            there.update(all, places, |at, what| sent.push((at / ROW, what.len())));
            sent
        };
        assert_eq!(sent(&mut all, 3), [(5, 3), (6, 3000), (8, 3075)]);
        assert_eq!(sent(&mut all, 900), []);
        // Colors come behind the placements and move nothing before them.
        let colors = vec![[0.5; 3]; 1025];
        let set = Arc::make_mut(&mut all[1].batch.instances);
        set.set_colors(Some(&colors)).unwrap();
        assert_eq!(sent(&mut all, 3), [(5, 3), (10, 1025)]);
        // Neither do copies that move send the colors again.
        let place = [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];
        let set = Arc::make_mut(&mut all[1].batch.instances);
        set.set_transforms(&place.repeat(1025)).unwrap();
        assert_eq!(sent(&mut all, 3), [(8, 3075)]);
        all[0].material = 6;
        assert_eq!(sent(&mut all, 3), [(5, 3)]);
        all[1].batch.draw.model = Mat4::from_translation(tria_math::Vec3::new(1.0, 0.0, 0.0));
        assert_eq!(sent(&mut all, 3), [(8, 3075)]);
        // More draws move everything, and cover what was there.
        assert_eq!(sent(&mut all, 1025).len(), 4);
        // The placements that nothing covered in the meantime are still good.
        assert_eq!(sent(&mut all, 3), [(5, 3), (10, 1025)]);
    }
}
