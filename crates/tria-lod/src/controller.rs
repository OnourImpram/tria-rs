//! Combined Octree culling index and multi-object hysteresis LOD controller.

use std::collections::BTreeMap;

use tria_geometry::{Aabb, Frustum};
use tria_math::Vec3;

use crate::{LodGroup, Octree};

/// Spatial index pairing an [`Octree`] with stable caller item IDs for O(log N) frustum and AABB culling.
#[derive(Clone, Debug)]
pub struct OctreeCullingIndex {
    bounds: Aabb,
    capacity: usize,
    max_depth: usize,
    items: Vec<(u64, Aabb)>,
    tree: Octree<usize>,
}

impl OctreeCullingIndex {
    /// Creates an empty culling index covering `world_bounds`.
    #[must_use]
    pub fn new(world_bounds: Aabb, capacity: usize, max_depth: usize) -> Self {
        Self {
            bounds: world_bounds,
            capacity: capacity.max(1),
            max_depth,
            items: Vec::new(),
            tree: Octree::new(world_bounds, capacity, max_depth),
        }
    }

    /// Clears all items and resets the octree.
    pub fn clear(&mut self) {
        self.items.clear();
        self.tree = Octree::new(self.bounds, self.capacity, self.max_depth);
    }

    /// Inserts an item identified by `id` with world-space bounds `aabb`.
    pub fn insert(&mut self, id: u64, aabb: Aabb) -> bool {
        let slot = self.items.len();
        if self.tree.insert(aabb, slot) {
            self.items.push((id, aabb));
            true
        } else {
            false
        }
    }

    /// Rebuilds the octree from a slice of `(id, world_aabb)` pairs.
    pub fn rebuild(&mut self, items: impl IntoIterator<Item = (u64, Aabb)>) {
        self.clear();
        for (id, aabb) in items {
            let _ = self.insert(id, aabb);
        }
    }

    /// Number of indexed items.
    #[must_use]
    pub fn len(&self) -> usize {
        self.items.len()
    }

    /// Returns `true` when no items are indexed.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.items.is_empty()
    }

    /// Queries all item IDs intersecting `query_bounds` in deterministic ascending ID order.
    #[must_use]
    pub fn query_aabb(&self, query_bounds: Aabb) -> Vec<u64> {
        let mut slots = Vec::new();
        self.tree.query_aabb(query_bounds, &mut slots);
        let mut ids: Vec<u64> = slots.into_iter().map(|i| self.items[i].0).collect();
        ids.sort_unstable();
        ids
    }

    /// Queries all item IDs intersecting `frustum` in deterministic ascending ID order.
    #[must_use]
    pub fn query_frustum(&self, frustum: &Frustum) -> Vec<u64> {
        let mut slots = Vec::new();
        self.tree.query_frustum(frustum, &mut slots);
        let mut ids: Vec<u64> = slots.into_iter().map(|i| self.items[i].0).collect();
        ids.sort_unstable();
        ids
    }

    /// Brute-force frustum query over stored items (used for correctness equivalence checks).
    #[must_use]
    pub fn query_frustum_brute_force(&self, frustum: &Frustum) -> Vec<u64> {
        let mut ids: Vec<u64> = self
            .items
            .iter()
            .filter_map(|&(id, b)| frustum.intersects_aabb(b).then_some(id))
            .collect();
        ids.sort_unstable();
        ids
    }
}

/// Manages a collection of keyed [`LodGroup`]s with hysteresis relative to a camera position.
#[derive(Clone, Debug)]
pub struct LodController<T> {
    entries: BTreeMap<u64, (Vec3, LodGroup<T>, Option<usize>)>,
}

impl<T> Default for LodController<T> {
    fn default() -> Self {
        Self {
            entries: BTreeMap::new(),
        }
    }
}

impl<T> LodController<T> {
    /// Creates an empty LOD controller.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Registers or replaces an LOD group for `key` anchored at `position`.
    pub fn insert(&mut self, key: u64, position: Vec3, group: LodGroup<T>) {
        self.entries.insert(key, (position, group, None));
    }

    /// Updates the world position of `key`.
    pub fn set_position(&mut self, key: u64, position: Vec3) {
        if let Some(entry) = self.entries.get_mut(&key) {
            entry.0 = position;
        }
    }

    /// Removes `key` from the controller.
    pub fn remove(&mut self, key: u64) {
        self.entries.remove(&key);
    }

    /// Evaluates distance-based LOD selection with hysteresis for all entries.
    ///
    /// Returns `(key, new_level_index, &payload)` for every entry whose active level changed.
    pub fn update(&mut self, camera_pos: Vec3) -> Vec<(u64, usize, &T)> {
        let mut changes = Vec::new();
        for (&key, (pos, group, last)) in &mut self.entries {
            let dist = (*pos - camera_pos).length();
            if let Some((idx, payload)) = group.select(dist)
                && *last != Some(idx)
            {
                *last = Some(idx);
                changes.push((key, idx, payload));
            }
        }
        changes
    }
}
