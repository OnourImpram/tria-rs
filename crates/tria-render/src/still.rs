//! Many nodes that share a mesh and a material and have stood still for a while, drawn as copies.
//!
//! A scene of thousands of objects costs a frame its time on the CPU: every object is looked
//! at, culled, sorted and packed again although nothing about it changed. Once such nodes have
//! stood still for a few frames, [`Stage::extract_instanced`](crate::Stage::extract_instanced)
//! gives them to the GPU renderer as [`InstanceBatch`]es, whose rows stay on the card. The
//! camera and other nodes may move meanwhile. The picture is the same, and an edit of one of the
//! nodes ends it at once.
use std::collections::HashMap;
use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_scene::NodeId;

use crate::Material;
use crate::culling::WorldBounds;
use crate::frame::{Draw, NodeBinding, NodeShadows, Placed};
use crate::instances::{InstanceBatch, InstancePose, InstanceSet};

/// Frames without an edit before the work of making groups is worth it.
pub(crate) const AFTER: u32 = 8;
/// Fewer nodes with the same parts stay draws of their own.
pub(crate) const LEAST: usize = 256;
/// A mesh with more triangles is better culled one by one.
const TRIANGLES: usize = 512;
/// A renderer gives each group so many rows of its table, or a multiple.
const STEP: usize = 1024;
/// So many rows fit in the table of any device, with a row for each node and those that groups
/// leave empty.
const ROOM: usize = 400_000;

/// Neighbors of one mesh and one material. Holds no resource, like [`Placed`].
pub(crate) struct StillGroup {
    pub binding: NodeBinding,
    pub shadows: NodeShadows,
    /// Lowest and highest corner of the world boxes of all copies.
    pub corners: [Vec3; 2],
    nodes: Arc<[NodeId]>,
    set: Arc<InstanceSet>,
    beside: u32,
}

/// Which nodes the copies of a batch are.
#[derive(Clone, Debug)]
pub(crate) struct StillNodes {
    pub nodes: Arc<[NodeId]>,
    /// The camera sees none of them in this frame. The batch only keeps the place of its rows.
    pub hidden: bool,
    /// Bindings of nodes that are in no group.
    pub beside: u32,
}

/// The groups of a list and the places in it that are in none.
#[derive(Default)]
pub(crate) struct Still {
    pub groups: Vec<StillGroup>,
    pub rest: Vec<u32>,
}

impl Still {
    /// `parts` looks up what a binding names and `shadows` the setting of a node. Those that
    /// are `moving` stay out.
    pub fn new<'a>(
        list: &[Placed],
        moving: impl Fn(NodeId) -> bool,
        parts: impl Fn(&NodeBinding) -> Option<(&'a Arc<MeshData>, &'a Arc<Material>)>,
        shadows: impl Fn(NodeId) -> NodeShadows,
    ) -> Self {
        let mut found = HashMap::<_, Vec<u32>>::new();
        let mut order = Vec::new();
        let mut still = Self::default();
        for (i, placed) in list.iter().enumerate() {
            if moving(placed.node) {
                still.rest.push(i as u32);
                continue;
            }
            let shadows = shadows(placed.node);
            let key = (placed.binding, shadows);
            let members = found.entry(key).or_insert_with(|| {
                order.push(key);
                Vec::new()
            });
            members.push(i as u32);
        }
        // A stage with more nodes than that has rows for all of them as it is.
        let mut room = ROOM.saturating_sub(list.len()).max(list.len() / 16);
        for key in order {
            let mut members = found.remove(&key).unwrap_or_default();
            let (binding, shadows) = key;
            let triangles = parts(&binding)
                .filter(|(mesh, material)| suits(mesh, material))
                .map(|(mesh, _)| mesh.triangle_count());
            let Some(triangles) = triangles.filter(|n| *n <= TRIANGLES) else {
                still.rest.append(&mut members);
                continue;
            };
            members.retain(|&i| {
                let fits = fits(&list[i as usize]);
                if !fits {
                    still.rest.push(i);
                }
                fits
            });
            if members.len() < LEAST {
                still.rest.append(&mut members);
                continue;
            }
            // Neighbors leave the view together. Small meshes need no such care.
            let most = (65_536 / triangles.max(1)).max(STEP);
            let each = members.len().div_ceil(members.len().div_ceil(most));
            let rows = members.chunks(each).map(|m| m.len().next_multiple_of(STEP));
            let empty = rows.sum::<usize>() - members.len();
            if empty > room {
                still.rest.append(&mut members);
                continue;
            }
            room -= empty;
            if members.len() > most {
                along_curve(&mut members, list);
            }
            for members in members.chunks(each) {
                let placed = || members.iter().map(|&i| &list[i as usize]);
                still.groups.push(StillGroup {
                    binding,
                    shadows,
                    corners: around(placed().filter_map(|p| p.bounds)),
                    nodes: placed().map(|p| p.node).collect(),
                    set: Arc::new(InstanceSet::from_poses(placed().filter_map(pose).collect())),
                    beside: 0,
                });
            }
        }
        still.rest.sort_unstable();
        for group in &mut still.groups {
            group.beside = u32::try_from(still.rest.len()).unwrap_or(u32::MAX);
        }
        still
    }
}

impl StillGroup {
    /// One of the nodes, for an error.
    pub fn node(&self) -> NodeId {
        self.nodes[0]
    }

    pub fn bounds(&self) -> WorldBounds {
        WorldBounds::from_corners(self.corners)
    }

    pub fn batch(&self, mesh: &Arc<MeshData>, material: &Arc<Material>) -> InstanceBatch {
        let draw = Draw {
            node: self.nodes[0],
            mesh: mesh.clone(),
            material: material.clone(),
            model: Mat4::IDENTITY,
            prev_model: Mat4::IDENTITY,
            normal: Mat4::IDENTITY,
            skin_index: None,
            morph_weights: Vec::new(),
            layer_mask: self.binding.layer_mask,
            selected: false,
            shadows: self.shadows,
            instance: None,
        };
        InstanceBatch {
            draw,
            instances: self.set.clone(),
            still: Some(StillNodes {
                nodes: self.nodes.clone(),
                hidden: false,
                beside: self.beside,
            }),
        }
    }
}

/// Whether the parts mean the same for a copy. The GPU renderer has rules for single draws with
/// a cutoff or a normal map that it does not have for batches.
fn suits(mesh: &MeshData, material: &Material) -> bool {
    InstanceBatch::kind_fits(mesh, material)
        && !mesh.indices().is_empty()
        && mesh.morph_targets().is_empty()
        && material.alpha_cutoff.is_none()
        && material.normal_texture.is_none()
}

fn fits(placed: &Placed) -> bool {
    placed.binding.skin_index.is_none()
        && placed.morph_weights.is_empty()
        && placed.prev_model == placed.world
        && placed.bounds.is_some_and(|b| b.center().is_finite())
        && pose(placed).is_some_and(|pose| !pose.mirrored())
}

fn pose(placed: &Placed) -> Option<InstancePose> {
    let n = placed.normal?.elements;
    Some(InstancePose {
        model: placed.world,
        normal: [[n[0], n[1], n[2]], [n[4], n[5], n[6]], [n[8], n[9], n[10]]],
    })
}

fn around(all: impl Iterator<Item = WorldBounds>) -> [Vec3; 2] {
    let empty = [Vec3::ONE * f32::INFINITY, Vec3::ONE * f32::NEG_INFINITY];
    all.fold(empty, |[low, high], b| {
        let [a, z] = b.corners();
        [low.min(a), high.max(z)]
    })
}

/// Sorts places along a curve that keeps neighbors together.
fn along_curve(members: &mut [u32], list: &[Placed]) {
    let center = |i: u32| list[i as usize].bounds.map_or(Vec3::ZERO, |b| b.center());
    let empty = [Vec3::ONE * f32::INFINITY, Vec3::ONE * f32::NEG_INFINITY];
    let [low, high] = members.iter().fold(empty, |[low, high], &i| {
        [low.min(center(i)), high.max(center(i))]
    });
    let size = high - low;
    let scale = 1023.0 / size.x.max(size.y).max(size.z).max(f32::MIN_POSITIVE);
    // Ten bits, each followed by two zeros.
    let spread = |v: f32| {
        let mut v = v as u32 & 1023;
        v = (v | v << 16) & 0x0300_00FF;
        v = (v | v << 8) & 0x0300_F00F;
        v = (v | v << 4) & 0x030C_30C3;
        (v | v << 2) & 0x0924_9249
    };
    members.sort_by_cached_key(|&i| {
        let at = (center(i) - low) * scale;
        spread(at.x) | spread(at.y) << 1 | spread(at.z) << 2
    });
}
