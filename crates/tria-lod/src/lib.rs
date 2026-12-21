//! Mesh LOD simplification, hysteresis LOD switching, hierarchical Octree spatial
//! indexing, and frustum-culled instanced batching for Tria.rs.

use std::collections::BTreeMap;

use tria_geometry::{Aabb, Frustum, MeshData, MeshError, Vertex};
use tria_math::{Mat4, Vec3};

/// Simplifies a mesh by quantizing vertices into a uniform 3D cell grid of size `cell_size`
/// and removing degenerate collapsed triangles.
pub fn simplify_mesh_grid(mesh: &MeshData, cell_size: f32) -> Result<MeshData, MeshError> {
    if !cell_size.is_finite() || cell_size <= 0.0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let inv = 1.0 / cell_size;
    let mut cell_accum: BTreeMap<(i32, i32, i32), (Vec3, Vec3, [f32; 2], u32)> = BTreeMap::new();
    let mut vertex_keys = Vec::with_capacity(mesh.vertices().len());

    for v in mesh.vertices() {
        let key = (
            (v.position.x * inv).round() as i32,
            (v.position.y * inv).round() as i32,
            (v.position.z * inv).round() as i32,
        );
        vertex_keys.push(key);
        let entry = cell_accum
            .entry(key)
            .or_insert((Vec3::ZERO, Vec3::ZERO, [0.0, 0.0], 0));
        entry.0 += v.position;
        entry.1 += v.normal;
        entry.2[0] += v.uv[0];
        entry.2[1] += v.uv[1];
        entry.3 += 1;
    }

    let mut key_to_index = BTreeMap::new();
    let mut new_vertices = Vec::with_capacity(cell_accum.len());
    for (key, (pos_sum, n_sum, uv_sum, count)) in cell_accum {
        let inv_c = 1.0 / count as f32;
        let idx = new_vertices.len() as u32;
        key_to_index.insert(key, idx);
        new_vertices.push(Vertex {
            position: pos_sum * inv_c,
            normal: n_sum.try_normalize().unwrap_or(Vec3::Y),
            uv: [uv_sum[0] * inv_c, uv_sum[1] * inv_c],
        });
    }

    let mut new_indices = Vec::new();
    for tri in mesh.indices().chunks_exact(3) {
        let a = key_to_index[&vertex_keys[tri[0] as usize]];
        let b = key_to_index[&vertex_keys[tri[1] as usize]];
        let c = key_to_index[&vertex_keys[tri[2] as usize]];
        if a != b && b != c && a != c {
            new_indices.extend_from_slice(&[a, b, c]);
        }
    }

    MeshData::from_vertices(new_vertices, new_indices)
}

/// A single level of detail entry with its maximum camera distance.
#[derive(Clone, Debug)]
pub struct LodLevel<T> {
    /// Maximum distance at which this LOD level is active.
    pub max_distance: f32,
    /// Payload (e.g. mesh handle or `MeshData`).
    pub payload: T,
}

/// Distance-based LOD selector with hysteresis to eliminate popping at level boundaries.
#[derive(Clone, Debug)]
pub struct LodGroup<T> {
    levels: Vec<LodLevel<T>>,
    hysteresis: f32,
    active_index: usize,
}

impl<T> LodGroup<T> {
    /// Creates an LOD group sorted by ascending `max_distance`.
    #[must_use]
    pub fn new(mut levels: Vec<LodLevel<T>>, hysteresis: f32) -> Self {
        levels.sort_by(|a, b| a.max_distance.total_cmp(&b.max_distance));
        Self {
            levels,
            hysteresis: hysteresis.max(0.0),
            active_index: 0,
        }
    }

    /// Selects the active LOD level index for `distance`, applying hysteresis around transitions.
    pub fn select(&mut self, distance: f32) -> Option<(usize, &T)> {
        if self.levels.is_empty() {
            return None;
        }
        let current = self.active_index.min(self.levels.len() - 1);
        let mut target = self.levels.len() - 1;
        for (i, lvl) in self.levels.iter().enumerate() {
            if distance <= lvl.max_distance {
                target = i;
                break;
            }
        }
        if target != current {
            let boundary = if target > current {
                self.levels[current].max_distance + self.hysteresis
            } else {
                (self.levels[target].max_distance - self.hysteresis).max(0.0)
            };
            let should_switch = if target > current {
                distance > boundary
            } else {
                distance < boundary
            };
            if should_switch {
                self.active_index = target;
            }
        }
        Some((self.active_index, &self.levels[self.active_index].payload))
    }
}

/// Hierarchical 3D Octree for fast spatial queries over bounded items.
#[derive(Clone, Debug)]
pub struct Octree<T> {
    bounds: Aabb,
    max_depth: usize,
    capacity: usize,
    items: Vec<(Aabb, T)>,
    children: Option<Box<[Octree<T>; 8]>>,
}

impl<T: Copy> Octree<T> {
    /// Creates an empty Octree covering `bounds`.
    #[must_use]
    pub fn new(bounds: Aabb, capacity: usize, max_depth: usize) -> Self {
        Self {
            bounds,
            max_depth,
            capacity: capacity.max(1),
            items: Vec::new(),
            children: None,
        }
    }

    /// Inserts an item with its world-space `item_bounds`. Returns `true` if accepted.
    pub fn insert(&mut self, item_bounds: Aabb, item: T) -> bool {
        if self.bounds.intersection(item_bounds).is_none() {
            return false;
        }
        if self.children.is_none() && (self.items.len() < self.capacity || self.max_depth == 0) {
            self.items.push((item_bounds, item));
            return true;
        }
        if self.children.is_none() {
            self.subdivide();
        }
        if let Some(children) = &mut self.children {
            let mut inserted_child = false;
            for child in children.iter_mut() {
                if child.bounds.contains(item_bounds.min())
                    && child.bounds.contains(item_bounds.max())
                {
                    inserted_child = child.insert(item_bounds, item);
                    break;
                }
            }
            if !inserted_child {
                self.items.push((item_bounds, item));
            }
        }
        true
    }

    /// Queries all items whose bounds intersect `query_bounds`.
    pub fn query_aabb(&self, query_bounds: Aabb, out: &mut Vec<T>) {
        if self.bounds.intersection(query_bounds).is_none() {
            return;
        }
        for (b, item) in &self.items {
            if b.intersection(query_bounds).is_some() {
                out.push(*item);
            }
        }
        if let Some(children) = &self.children {
            for child in children.iter() {
                child.query_aabb(query_bounds, out);
            }
        }
    }

    fn subdivide(&mut self) {
        let min = self.bounds.min();
        let max = self.bounds.max();
        let mid = self.bounds.center();
        let xs = [min.x, mid.x, max.x];
        let ys = [min.y, mid.y, max.y];
        let zs = [min.z, mid.z, max.z];

        let mut octants = Vec::with_capacity(8);
        for ix in 0..2 {
            for iy in 0..2 {
                for iz in 0..2 {
                    let b = Aabb::new(
                        Vec3::new(xs[ix], ys[iy], zs[iz]),
                        Vec3::new(xs[ix + 1], ys[iy + 1], zs[iz + 1]),
                    )
                    .unwrap_or(self.bounds);
                    octants.push(Octree::new(b, self.capacity, self.max_depth - 1));
                }
            }
        }
        if let Ok(arr) = octants.try_into() {
            self.children = Some(Box::new(arr));
        }
    }
}

/// GPU-ready instanced mesh batch with automatic frustum culling.
#[derive(Clone, Debug, Default)]
pub struct InstancedBatch {
    instances: Vec<(Mat4, Aabb)>,
}

impl InstancedBatch {
    /// Creates an empty instanced batch.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Registers an instance with its world transform and local mesh bounds.
    pub fn push(&mut self, model: Mat4, local_bounds: Aabb) {
        let world_bounds = local_bounds.transformed(model).unwrap_or(local_bounds);
        self.instances.push((model, world_bounds));
    }

    /// Total registered instances.
    #[must_use]
    pub fn len(&self) -> usize {
        self.instances.len()
    }

    /// Returns `true` if no instances are registered.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.instances.is_empty()
    }

    /// Returns world matrices of all instances intersecting `frustum`.
    #[must_use]
    pub fn cull_visible(&self, frustum: &Frustum) -> Vec<Mat4> {
        self.instances
            .iter()
            .filter_map(|&(m, b)| frustum.intersects_aabb(b).then_some(m))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_geometry::icosahedron;

    #[test]
    fn grid_simplification_reduces_triangle_count() {
        let hi = icosahedron(1.0, 3).unwrap();
        let lo = simplify_mesh_grid(&hi, 0.35).unwrap();
        assert!(lo.triangle_count() < hi.triangle_count());
        assert!(lo.triangle_count() > 0);
    }

    #[test]
    fn lod_hysteresis_and_octree_query_work() {
        let mut lod = LodGroup::new(
            vec![
                LodLevel { max_distance: 10.0, payload: "high" },
                LodLevel { max_distance: 30.0, payload: "mid" },
                LodLevel { max_distance: 100.0, payload: "low" },
            ],
            1.5,
        );
        assert_eq!(lod.select(5.0).unwrap().0, 0);
        // Within hysteresis band (10.0..11.5): stays at level 0
        assert_eq!(lod.select(11.0).unwrap().0, 0);
        // Beyond hysteresis band: switches to level 1
        assert_eq!(lod.select(12.5).unwrap().0, 1);

        let world = Aabb::new(Vec3::new(-50.0, -50.0, -50.0), Vec3::new(50.0, 50.0, 50.0)).unwrap();
        let mut oct = Octree::new(world, 2, 4);
        for i in 0..10 {
            let p = Vec3::new(i as f32 * 3.0, 0.0, 0.0);
            oct.insert(Aabb::new(p - Vec3::ONE, p + Vec3::ONE).unwrap(), i);
        }
        let mut hits = Vec::new();
        oct.query_aabb(
            Aabb::new(Vec3::new(-2.0, -2.0, -2.0), Vec3::new(4.0, 2.0, 2.0)).unwrap(),
            &mut hits,
        );
        assert!(hits.contains(&0));
        assert!(hits.contains(&1));
        assert!(!hits.contains(&9));
    }
}
