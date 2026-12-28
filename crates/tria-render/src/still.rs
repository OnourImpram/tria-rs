//! Many nodes that share a mesh and a material and have stood still for a while, drawn as copies.
//!
//! A scene of thousands of objects costs a frame its time on the CPU: every object is looked
//! at, culled, sorted and packed again although nothing about it changed. Once such nodes have
//! stood still for a few frames, [`Stage::extract_instanced`](crate::Stage::extract_instanced)
//! gives them to the GPU renderer as [`InstanceBatch`]es, whose rows stay on the card. The
//! camera and other nodes may move meanwhile. The picture is the same. A node that moves leaves its
//! group at once and comes back when it has rested for longer.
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
const LEAST: usize = 32;
/// A group of fewer nodes may be spread over the whole scene. While the camera sees less than half
/// of them, they are drawn one by one.
const SMALL: usize = 256;
/// So many of them are looked at to tell.
const SAMPLE: usize = 16;
/// Making all groups again waits for this many frames after the last time, and four times longer
/// each time up to the second number, for the sake of nodes that walk and rest in turns.
pub(crate) const WAIT: std::ops::RangeInclusive<u32> = 256..=4096;
/// A node that moved comes back into its group after so many frames without an edit.
pub(crate) const REST: u32 = 64;
/// So many nodes that rest and are in no group are worth making all groups again.
pub(crate) const MANY: usize = 256;
/// A mesh with more triangles is better culled one by one.
const TRIANGLES: usize = 512;
/// Groups are not made smaller than this for the sake of culling.
const PART: usize = 1024;
/// A renderer gives each group so many rows of its table, or a multiple.
const STEP: usize = 64;
/// So many rows fit in the table of any device, with a row for each node and those that groups
/// leave empty.
const ROOM: usize = 400_000;

/// Neighbors of one mesh and one material. Holds no resource, like [`Placed`].
#[derive(Clone)]
pub(crate) struct StillGroup {
    pub binding: NodeBinding,
    pub shadows: NodeShadows,
    /// Lowest and highest corner of the world boxes of all copies.
    pub corners: [Vec3; 2],
    /// The same when the group was made.
    home: [Vec3; 2],
    /// Places in the list of those that were in the group then, in the order of the copies.
    members: Vec<u32>,
    /// How many of them are there now.
    there: usize,
    nodes: Arc<[NodeId]>,
    set: Arc<InstanceSet>,
}

/// Which nodes the copies of a batch are.
#[derive(Clone, Debug)]
pub(crate) struct StillNodes {
    pub nodes: Arc<[NodeId]>,
    /// The camera sees none of them in this frame. The batch only keeps the place of its rows.
    pub hidden: bool,
    /// Most draws of still nodes that there can be beside all groups.
    pub beside: u32,
}

/// The groups of a list and the places in it that are in none.
#[derive(Clone, Default)]
pub(crate) struct Still {
    pub groups: Vec<StillGroup>,
    pub rest: Vec<u32>,
    /// Group and number in it for each place in the list, also of those that left.
    copies: Vec<Option<(u32, u32)>>,
    /// Those that left.
    away: Vec<bool>,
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
        let mut still = Self {
            copies: vec![None; list.len()],
            away: vec![false; list.len()],
            ..Self::default()
        };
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
            let most = (65_536 / triangles.max(1)).max(PART);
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
                let corners = around(placed().filter_map(|p| p.bounds));
                let group = still.groups.len() as u32;
                for (copy, &i) in members.iter().enumerate() {
                    still.copies[i as usize] = Some((group, copy as u32));
                }
                still.groups.push(StillGroup {
                    binding,
                    shadows,
                    corners,
                    home: corners,
                    members: members.to_vec(),
                    there: members.len(),
                    nodes: placed().map(|p| p.node).collect(),
                    set: Arc::new(InstanceSet::from_models(placed().map(|p| &p.world))),
                });
            }
        }
        still.rest.sort_unstable();
        still
    }

    /// Most draws there can be beside the groups: the nodes in none, and all of the small groups.
    pub fn beside(&self) -> u32 {
        // A large one is drawn one by one only when most of it is in `rest` already.
        let small = self.groups.iter().filter(|g| g.members.len() < SMALL);
        let all = self.rest.len() + small.map(|g| g.members.len()).sum::<usize>();
        u32::try_from(all).unwrap_or(u32::MAX)
    }

    /// The places of a group that are drawn one by one instead, those that did not leave. None
    /// if the camera seems to see at least half of its copies.
    pub fn singly<'a>(
        &'a self,
        group: &'a StillGroup,
        sees: impl Fn(u32) -> bool,
    ) -> Option<impl Iterator<Item = u32> + 'a> {
        let all = group.members.len();
        if all >= SMALL && 2 * group.there >= all {
            return None;
        }
        let there = |place: &u32| !self.away[*place as usize];
        // They are in no order, so a few tell about all.
        let step = all.div_ceil(SAMPLE);
        let some = group.members.iter().copied().step_by(step);
        let seen = some.filter(|place| there(place) && sees(*place)).count();
        (2 * seen < all.div_ceil(step)).then(|| group.members.iter().copied().filter(there))
    }

    /// Takes places of the list out of their groups, for nodes that move. The others keep theirs.
    pub fn leave(&mut self, places: impl Iterator<Item = usize>, list: &[Placed]) {
        let mut left = Vec::new();
        for place in places {
            if let Some((group, copy)) = self.copies[place]
                && !std::mem::replace(&mut self.away[place], true)
            {
                Arc::make_mut(&mut self.groups[group as usize].set).hide(copy as usize);
                self.rest.push(place as u32);
                left.push(group);
            }
        }
        self.rest.sort_unstable();
        left.sort_unstable();
        left.dedup();
        for group in left {
            // Shadows are fitted to what is there.
            let group = &mut self.groups[group as usize];
            let there = group.members.iter().filter(|&&i| !self.away[i as usize]);
            group.there = there.clone().count();
            group.corners = around(there.filter_map(|&i| list[i as usize].bounds));
        }
    }

    /// Whether [`Self::come_back`] works for a place.
    pub fn may_come_back(&self, place: u32, placed: &Placed) -> bool {
        let Some((group, _)) = self.copies[place as usize] else {
            return false;
        };
        let [low, high] = self.groups[group as usize].home;
        let room = (high - low) * 0.25;
        let bounds = placed.bounds.filter(|_| fits(placed));
        bounds.is_some_and(|bounds| {
            let [from, to] = bounds.corners();
            let (from, to) = (from - (low - room), (high + room) - to);
            [from, to].iter().all(|v| v.x.min(v.y).min(v.z) >= 0.0)
        })
    }

    /// Puts places that left back into their groups, where the nodes are now.
    pub fn come_back(&mut self, places: impl Iterator<Item = usize>, list: &[Placed]) {
        for place in places {
            let (Some((group, copy)), true) = (self.copies[place], self.away[place]) else {
                continue;
            };
            self.away[place] = false;
            let (group, placed) = (&mut self.groups[group as usize], &list[place]);
            let ([low, high], corners) = (group.corners, placed.bounds.map(|b| b.corners()));
            let [from, to] = corners.unwrap_or([low, high]);
            group.corners = [low.min(from), high.max(to)];
            group.there += 1;
            Arc::make_mut(&mut group.set).put(copy as usize, &placed.world);
        }
        let (away, copies) = (&self.away, &self.copies);
        self.rest
            .retain(|&i| away[i as usize] || copies[i as usize].is_none());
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

    /// Whether all its nodes left.
    pub fn is_empty(&self) -> bool {
        self.there == 0
    }

    /// `beside` is [that](Still::beside) of all groups.
    pub fn batch(
        &self,
        mesh: &Arc<MeshData>,
        material: &Arc<Material>,
        beside: u32,
    ) -> InstanceBatch {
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
                beside,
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
        && placed.normal.is_some()
        && !InstancePose {
            model: placed.world,
        }
        .stands_alone()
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
