//! Mesh LOD simplification (Garland-Heckbert QEM edge collapse and fast uniform
//! grid clustering), hysteresis LOD switching, hierarchical Octree spatial
//! indexing, and frustum-culled instanced batching for Tria.rs.

mod controller;
mod qem;

use std::collections::BTreeMap;

use tria_geometry::{Aabb, Frustum, MeshData, MeshError, Vertex};
use tria_math::{Mat4, Vec3};

pub use controller::{LodController, OctreeCullingIndex};
pub use qem::simplify_mesh_qem;

/// Simplifies a mesh by quantizing vertices into a uniform 3D cell grid of size `cell_size`
/// and removing degenerate collapsed triangles. The derived mesh retains sampled
/// positions, normals and primary UVs only, not secondary or authored UV metadata.
///
/// For editable source UVs, keep the unsimplified mesh alongside this LOD.
pub fn simplify_mesh_grid(mesh: &MeshData, cell_size: f32) -> Result<MeshData, MeshError> {
    if !cell_size.is_finite() || cell_size <= 0.0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let inv = 1.0 / cell_size;
    type CellAccum = (Vec3, Vec3, [f32; 2], u32);
    let mut cell_accum: BTreeMap<(i32, i32, i32), CellAccum> = BTreeMap::new();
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
    for tri in mesh.indices().as_chunks::<3>().0 {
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

/// Hierarchical 3D Octree for O(log N) spatial queries over bounded items.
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

    /// Clears all items from the tree.
    pub fn clear(&mut self) {
        self.items.clear();
        self.children = None;
    }

    /// Total number of stored items across the tree.
    #[must_use]
    pub fn len(&self) -> usize {
        self.items.len()
            + self
                .children
                .as_ref()
                .map_or(0, |c| c.iter().map(Self::len).sum())
    }

    /// Returns `true` when the tree stores no items.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.items.is_empty()
            && self
                .children
                .as_ref()
                .is_none_or(|c| c.iter().all(Self::is_empty))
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
            for child in children.iter_mut() {
                if child.bounds.contains(item_bounds.min())
                    && child.bounds.contains(item_bounds.max())
                {
                    return child.insert(item_bounds, item);
                }
            }
        }
        self.items.push((item_bounds, item));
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

    /// Queries all items whose bounds intersect `frustum`.
    pub fn query_frustum(&self, frustum: &Frustum, out: &mut Vec<T>) {
        if !frustum.intersects_aabb(self.bounds) {
            return;
        }
        for (b, item) in &self.items {
            if frustum.intersects_aabb(*b) {
                out.push(*item);
            }
        }
        if let Some(children) = &self.children {
            for child in children.iter() {
                child.query_frustum(frustum, out);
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
        if let Ok(mut arr) = octants.try_into() {
            let old = core::mem::take(&mut self.items);
            let mut kept = Vec::new();
            for (item_bounds, item) in old {
                let mut placed = false;
                let children: &mut [Octree<T>; 8] = &mut arr;
                for child in children.iter_mut() {
                    if child.bounds.contains(item_bounds.min())
                        && child.bounds.contains(item_bounds.max())
                    {
                        placed = child.insert(item_bounds, item);
                        break;
                    }
                }
                if !placed {
                    kept.push((item_bounds, item));
                }
            }
            self.items = kept;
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

    fn make_open_grid(w: f32, d: f32, nx: usize, nz: usize) -> MeshData {
        let mut verts = Vec::with_capacity((nx + 1) * (nz + 1));
        for z in 0..=nz {
            let v = z as f32 / nz as f32;
            for x in 0..=nx {
                let u = x as f32 / nx as f32;
                verts.push(Vertex {
                    position: Vec3::new((u - 0.5) * w, 0.0, (v - 0.5) * d),
                    normal: Vec3::Y,
                    uv: [u, v],
                });
            }
        }
        let mut indices = Vec::with_capacity(nx * nz * 6);
        let row = (nx + 1) as u32;
        for z in 0..nz as u32 {
            for x in 0..nx as u32 {
                let i0 = z * row + x;
                let i1 = i0 + 1;
                let i2 = i0 + row;
                let i3 = i2 + 1;
                indices.extend_from_slice(&[i0, i2, i1, i1, i2, i3]);
            }
        }
        MeshData::from_vertices(verts, indices).unwrap()
    }

    #[test]
    fn grid_simplification_reduces_triangle_count() {
        let hi = icosahedron(1.0, 3).unwrap();
        let lo = simplify_mesh_grid(&hi, 0.35).unwrap();
        assert!(lo.triangle_count() < hi.triangle_count());
        assert!(lo.triangle_count() > 0);
    }

    #[test]
    fn qem_simplification_reduces_sphere_and_preserves_shape() {
        let hi = icosahedron(1.0, 3).unwrap();
        let target = hi.triangle_count() / 4;
        let lo = simplify_mesh_qem(&hi, target).unwrap();
        assert!(lo.triangle_count() <= target);
        assert!(lo.triangle_count() > 0);
        let max_radial_err = lo
            .vertices()
            .iter()
            .map(|v| (v.position.length() - 1.0).abs())
            .fold(0.0_f32, f32::max);
        assert!(
            max_radial_err < 0.15,
            "expected tight QEM surface approximation, max_radial_err={max_radial_err}"
        );
    }

    #[test]
    fn qem_preserves_open_plane_boundary_corners() {
        let plane = make_open_grid(4.0, 4.0, 6, 6);
        let lo = simplify_mesh_qem(&plane, 16).unwrap();
        assert!(lo.triangle_count() <= 16);
        let b = lo.bounds().unwrap();
        assert!((b.min().x + 2.0).abs() < 0.05 && (b.max().x - 2.0).abs() < 0.05);
        assert!((b.min().z + 2.0).abs() < 0.05 && (b.max().z - 2.0).abs() < 0.05);
    }

    #[test]
    fn lod_hysteresis_and_octree_10k_equivalence() {
        let mut lod = LodGroup::new(
            vec![
                LodLevel {
                    max_distance: 10.0,
                    payload: "high",
                },
                LodLevel {
                    max_distance: 30.0,
                    payload: "mid",
                },
                LodLevel {
                    max_distance: 100.0,
                    payload: "low",
                },
            ],
            1.5,
        );
        assert_eq!(lod.select(5.0).unwrap().0, 0);
        assert_eq!(lod.select(11.0).unwrap().0, 0);
        assert_eq!(lod.select(12.5).unwrap().0, 1);

        let world = Aabb::new(
            Vec3::new(-120.0, -40.0, -120.0),
            Vec3::new(120.0, 40.0, 120.0),
        )
        .unwrap();
        let mut idx = OctreeCullingIndex::new(world, 16, 6);
        let mut seed = 0x1234_5678_u64;
        let mut next = || {
            seed = seed
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((seed >> 40) as f32) / ((1_u32 << 24) as f32)
        };
        for i in 0..10_000_u64 {
            let p = Vec3::new(
                next() * 200.0 - 100.0,
                next() * 40.0 - 20.0,
                next() * 200.0 - 100.0,
            );
            let h = Vec3::new(0.5 + next(), 0.5 + next(), 0.5 + next());
            assert!(idx.insert(i, Aabb::new(p - h, p + h).unwrap()));
        }
        assert_eq!(idx.len(), 10_000);

        let view = Mat4::look_at_rh(Vec3::new(0.0, 10.0, 50.0), Vec3::ZERO, Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(0.9, 16.0 / 9.0, 0.5, 90.0).unwrap();
        let frustum = Frustum::from_view_projection(proj.mul_mat4(view)).unwrap();
        let oct_hits = idx.query_frustum(&frustum);
        let brute_hits = idx.query_frustum_brute_force(&frustum);
        assert_eq!(oct_hits, brute_hits);
        assert!(!oct_hits.is_empty() && oct_hits.len() < 10_000);
    }
}
