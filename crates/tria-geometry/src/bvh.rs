use tria_math::{Mat4, Vec3};

use crate::{Aabb, Frustum, MeshData, Ray, Vertex};

/// Nearest intersection, including attributes interpolated in triangle order.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MeshHit {
    /// Triangle ordinal in the original index buffer.
    pub triangle: usize,
    /// Distance in the input ray's coordinate space.
    pub distance: f32,
    /// Position in the input ray's coordinate space.
    pub position: Vec3,
    /// Normalized interpolated normal, or a face normal when no shading normal exists.
    pub normal: Vec3,
    /// Weights corresponding to the three indexed vertices.
    pub barycentric: [f32; 3],
    /// Interpolated texture coordinates.
    pub uv: [f32; 2],
}

impl MeshData {
    fn triangle(&self, triangle: usize) -> [Vertex; 3] {
        core::array::from_fn(|i| self.vertices()[self.indices()[3 * triangle + i] as usize])
    }

    fn hit(&self, triangle: usize, ray: Ray) -> Option<MeshHit> {
        let [a, b, c] = self.triangle(triangle);
        let hit = ray.intersect_triangle(a.position, b.position, c.position)?;
        let [u, v, w] = hit.barycentric;
        let normal = (a.normal * u + b.normal * v + c.normal * w)
            .try_normalize()
            .or_else(|| {
                let ab = (b.position - a.position).try_normalize()?;
                let ac = (c.position - a.position).try_normalize()?;
                ab.cross(ac).try_normalize()
            })
            .unwrap_or(Vec3::ZERO);
        Some(MeshHit {
            triangle,
            distance: hit.distance,
            position: hit.position,
            barycentric: hit.barycentric,
            normal,
            uv: core::array::from_fn(|i| a.uv[i] * u + b.uv[i] * v + c.uv[i] * w),
        })
    }

    /// Brute-force nearest double-sided hit, with ties resolved by original
    /// triangle ordinal. Use [`MeshBvh`] for repeated queries.
    #[must_use]
    pub fn intersect(&self, ray: Ray) -> Option<MeshHit> {
        let mut best: Option<MeshHit> = None;
        for i in 0..self.triangle_count() {
            if let Some(hit) = self.hit(i, ray)
                && best.is_none_or(|current| hit.distance < current.distance)
            {
                best = Some(hit);
            }
        }
        best
    }

    /// One-off world-space query. The mesh bounds reject clear misses before
    /// scanning triangles. Use [`MeshBvh::intersect_world`] for repeated queries.
    #[must_use]
    pub fn intersect_world(&self, ray: Ray, world: Mat4) -> Option<MeshHit> {
        if !world.is_affine() {
            return None;
        }
        with_inverse(ray, world.inverse()?, |local| {
            local.intersect_aabb(self.bounds()?)?;
            self.intersect(local)
        })
    }
}

fn with_inverse(
    ray: Ray,
    inverse: Mat4,
    query: impl FnOnce(Ray) -> Option<MeshHit>,
) -> Option<MeshHit> {
    let direction = inverse.transform_vector(ray.direction());
    let local = Ray::new(inverse.transform_point(ray.origin())?, direction)?;
    let mut hit = query(local)?;
    let [x, y, z] = direction.to_array().map(f64::from);
    hit.distance = (f64::from(hit.distance) / (x * x + y * y + z * z).sqrt()) as f32;
    hit.position = ray.at(hit.distance);
    hit.normal = inverse
        .transpose()
        .transform_vector(hit.normal)
        .try_normalize()
        .unwrap_or(Vec3::ZERO);
    (hit.distance.is_finite() && hit.position.is_finite()).then_some(hit)
}

#[derive(Clone, Copy, Debug)]
struct Primitive {
    id: usize,
    bounds: Aabb,
}

#[derive(Clone, Copy, Debug)]
struct Node {
    bounds: Aabb,
    contents: Contents,
}

#[derive(Clone, Copy, Debug)]
enum Contents {
    Branch { left: usize, right: usize },
    Leaf { start: usize, count: usize },
}

/// Balanced bounding volume hierarchy over caller-supplied object IDs.
/// Median splits along the widest spread of centers bound recursive depth even
/// when many objects share a center. Leaves contain at most four IDs.
#[derive(Clone, Debug, Default)]
pub struct BoundsBvh {
    nodes: Vec<Node>,
    ids: Vec<usize>,
}

impl BoundsBvh {
    /// Builds a spatial index. Bounds must enclose every possible hit on
    /// their associated object. Empty input is supported.
    #[must_use]
    pub fn new(items: impl IntoIterator<Item = (usize, Aabb)>) -> Self {
        let mut primitives: Vec<_> = items
            .into_iter()
            .map(|(id, bounds)| Primitive { id, bounds })
            .collect();
        let mut tree = Self {
            nodes: Vec::new(),
            ids: Vec::with_capacity(primitives.len()),
        };
        if !primitives.is_empty() {
            tree.build(&mut primitives);
        }
        tree
    }

    fn build(&mut self, primitives: &mut [Primitive]) -> usize {
        let bounds = primitives
            .iter()
            .map(|p| p.bounds)
            .reduce(Aabb::union)
            .expect("nonempty partition");
        let contents = if primitives.len() <= 4 {
            let start = self.ids.len();
            self.ids.extend(primitives.iter().map(|p| p.id));
            Contents::Leaf {
                start,
                count: primitives.len(),
            }
        } else {
            // The spread of the centers, since large objects around one center cannot be told
            // apart along their own length.
            let center = |p: &Primitive| p.bounds.center();
            let (low, high) = primitives.iter().map(center).fold(
                (center(&primitives[0]), center(&primitives[0])),
                |(low, high), c| (low.min(c), high.max(c)),
            );
            let extents = (high * 0.5 - low * 0.5).to_array();
            let axis = if extents[0] >= extents[1] && extents[0] >= extents[2] {
                0
            } else if extents[1] >= extents[2] {
                1
            } else {
                2
            };
            let mid = primitives.len() / 2;
            primitives.select_nth_unstable_by(mid, |a, b| {
                let center = |p: &Primitive| p.bounds.center().to_array()[axis];
                center(a).total_cmp(&center(b)).then(a.id.cmp(&b.id))
            });
            let (left, right) = primitives.split_at_mut(mid);
            Contents::Branch {
                left: self.build(left),
                right: self.build(right),
            }
        };
        let index = self.nodes.len();
        self.nodes.push(Node { bounds, contents });
        index
    }

    /// Number of branch and leaf nodes, useful for measuring tree size.
    #[must_use]
    pub fn node_count(&self) -> usize {
        self.nodes.len()
    }

    /// Finds the closest exact hit by querying candidate IDs. The callback
    /// returns a nonnegative ray distance and an arbitrary payload, or `None`.
    /// Non-finite and negative distances are ignored. Ties prefer the smaller
    /// ID. A leaf may test an object even if the ray misses its individual box.
    pub fn nearest<T>(
        &self,
        ray: Ray,
        mut query: impl FnMut(usize) -> Option<(f32, T)>,
    ) -> Option<(usize, T)> {
        let root = self.nodes.last()?;
        ray.intersect_aabb(root.bounds)?;
        let mut nearest = None;
        self.trace(root.contents, ray, &mut query, &mut nearest);
        nearest.map(|(_, id, hit)| (id, hit))
    }

    /// Finds the nearest exact hit using caller-provided f64 entry bounds
    /// and hit parameters. This permits a relative-coordinate or transformed
    /// query to keep its precise parameter until final result conversion.
    ///
    /// Return a nonnegative conservative lower bound from `entry`, or
    /// `None` when the box cannot intersect the query. The object callback
    /// returns the true hit parameter and its payload. Nonfinite or negative
    /// parameters are ignored, and equal hits prefer the smaller object ID.
    #[must_use]
    pub fn nearest_by_entry<T>(
        &self,
        entry: impl Fn(Aabb) -> Option<f64>,
        mut query: impl FnMut(usize) -> Option<(f64, T)>,
    ) -> Option<(usize, T)> {
        let root = self.nodes.len().checked_sub(1)?;
        let bound = |i: usize| {
            entry(self.nodes[i].bounds)
                .filter(|n| n.is_finite() && *n >= 0.0)
                .map(|n| (n, i))
        };
        let mut open = vec![bound(root)?];
        let mut best: Option<(f64, usize, T)> = None;
        while let Some((near, index)) = open.pop() {
            // Preserve equal-distance branches in the presence of a little
            // floating-point rounding in the conservative entry calculation.
            if best
                .as_ref()
                .is_some_and(|&(d, _, _)| near > d + 32.0 * f64::EPSILON * d.max(1.0))
            {
                continue;
            }
            match self.nodes[index].contents {
                Contents::Leaf { start, count } => {
                    for &id in &self.ids[start..start + count] {
                        if let Some((distance, hit)) = query(id)
                            && distance.is_finite()
                            && distance >= 0.0
                            && best.as_ref().is_none_or(|&(d, old, _)| {
                                distance < d || (distance == d && id < old)
                            })
                        {
                            best = Some((distance, id, hit));
                        }
                    }
                }
                Contents::Branch { left, right } => {
                    let mut pair = [bound(left), bound(right)];
                    if let [Some((a, _)), Some((b, _))] = pair
                        && a > b
                    {
                        pair.swap(0, 1);
                    }
                    // LIFO stack: visit the nearer box first, then prune the
                    // farther one if its entry exceeds the exact hit.
                    open.extend(pair.into_iter().rev().flatten());
                }
            }
        }
        best.map(|(_, id, hit)| (id, hit))
    }

    /// Visits the IDs in every leaf whose box `touches` accepts, until `visit` returns
    /// `false`. A leaf may hold objects whose own box would not be accepted, so `visit`
    /// tests them.
    ///
    /// ```
    /// use tria_geometry::{Aabb, BoundsBvh};
    /// use tria_math::Vec3;
    /// let cell = |i: usize| {
    ///     let at = Vec3::X * i as f32 * 2.0;
    ///     (i, Aabb::new(at, at + Vec3::ONE).unwrap())
    /// };
    /// let tree = BoundsBvh::new((0..100).map(cell));
    /// let mut found = Vec::new();
    /// tree.search(
    ///     |bounds| bounds.touches(cell(40).1),
    ///     |id| {
    ///         found.push(id);
    ///         true
    ///     },
    /// );
    /// assert!(found.contains(&40) && found.len() < 10);
    /// ```
    pub fn search(&self, touches: impl Fn(Aabb) -> bool, mut visit: impl FnMut(usize) -> bool) {
        let mut open: Vec<usize> = self.nodes.len().checked_sub(1).into_iter().collect();
        while let Some(at) = open.pop() {
            let node = self.nodes[at];
            if !touches(node.bounds) {
                continue;
            }
            match node.contents {
                Contents::Branch { left, right } => open.extend([right, left]),
                Contents::Leaf { start, count } => {
                    if !self.ids[start..start + count].iter().all(|id| visit(*id)) {
                        return;
                    }
                }
            }
        }
    }

    /// Visits every pair of IDs whose leaves touch, each pair once and in no useful order.
    /// As with [`Self::search`], the callback tests the boxes of the two objects.
    ///
    /// The work grows with the objects and the overlaps between them, wherever they are
    /// and however much their sizes differ.
    pub fn pairs(&self, visit: impl FnMut(usize, usize)) {
        self.pairs_impl(|_, _| true, |_, _| true, visit);
    }

    /// Visits only pairs with compatible groups, pruning incompatible subtrees
    /// before traversing their Cartesian products.
    ///
    /// The callback supplies each object's (membership mask, accepted partner
    /// mask), with up to 64 independent group bits. An unordered pair is
    /// compatible when either membership mask intersects the other's accepted
    /// partner mask. A zero mask contributes no bits. Like [`Self::pairs`], this
    /// checks leaf bounds, so callers still check individual object bounds.
    /// No ordering is imposed; each compatible pair is visited at most once.
    pub fn pairs_with_groups(
        &self,
        groups: impl Fn(usize) -> (u64, u64),
        visit: impl FnMut(usize, usize),
    ) {
        let entries: Vec<_> = self.ids.iter().map(|&id| groups(id)).collect();
        let union = |a: (u64, u64), b: (u64, u64)| (a.0 | b.0, a.1 | b.1);
        let mut nodes = Vec::with_capacity(self.nodes.len());
        // Nodes are stored in postorder, so each child mask is ready first.
        for node in &self.nodes {
            nodes.push(match node.contents {
                Contents::Branch { left, right } => union(nodes[left], nodes[right]),
                Contents::Leaf { start, count } => entries[start..start + count]
                    .iter()
                    .copied()
                    .fold((0, 0), union),
            });
        }
        let compatible = |a: (u64, u64), b: (u64, u64)| (a.0 & b.1) != 0 || (b.0 & a.1) != 0;
        self.pairs_impl(
            |a, b| compatible(nodes[a], nodes[b]),
            |a, b| compatible(entries[a], entries[b]),
            visit,
        );
    }

    fn pairs_impl(
        &self,
        accept_nodes: impl Fn(usize, usize) -> bool,
        accept_entries: impl Fn(usize, usize) -> bool,
        mut visit: impl FnMut(usize, usize),
    ) {
        let mut open: Vec<[usize; 2]> = Vec::new();
        open.extend(self.nodes.len().checked_sub(1).map(|root| [root; 2]));
        while let Some([a, b]) = open.pop() {
            if !accept_nodes(a, b) {
                continue;
            }
            let (one, two) = (self.nodes[a], self.nodes[b]);
            if a == b {
                match one.contents {
                    Contents::Branch { left, right } => {
                        open.extend([[left, right], [left, left], [right, right]]);
                    }
                    Contents::Leaf { start, count } => {
                        let ids = &self.ids[start..start + count];
                        for (i, &id) in ids.iter().enumerate() {
                            ids[..i].iter().enumerate().for_each(|(j, &other)| {
                                if accept_entries(start + j, start + i) {
                                    visit(other, id);
                                }
                            });
                        }
                    }
                }
                continue;
            }
            if !one.bounds.touches(two.bounds) {
                continue;
            }
            match (one.contents, two.contents) {
                (
                    Contents::Leaf { start, count },
                    Contents::Leaf {
                        start: from,
                        count: length,
                    },
                ) => {
                    for (i, &id) in self.ids[start..start + count].iter().enumerate() {
                        for (j, &other) in self.ids[from..from + length].iter().enumerate() {
                            if accept_entries(start + i, from + j) {
                                visit(id, other);
                            }
                        }
                    }
                }
                (Contents::Branch { left, right }, Contents::Leaf { .. }) => {
                    open.extend([[left, b], [right, b]]);
                }
                (Contents::Leaf { .. }, Contents::Branch { left, right }) => {
                    open.extend([[a, left], [a, right]]);
                }
                (
                    Contents::Branch { left, right },
                    Contents::Branch {
                        left: from,
                        right: to,
                    },
                ) => {
                    // Splitting the larger box first separates the two soonest.
                    let size = |b: Aabb| b.half_extents().dot(Vec3::ONE);
                    open.extend(if size(one.bounds) >= size(two.bounds) {
                        [[left, b], [right, b]]
                    } else {
                        [[a, from], [a, to]]
                    });
                }
            }
        }
    }

    fn trace<T>(
        &self,
        contents: Contents,
        ray: Ray,
        query: &mut impl FnMut(usize) -> Option<(f32, T)>,
        best: &mut Option<(f32, usize, T)>,
    ) {
        match contents {
            Contents::Leaf { start, count } => {
                for &id in &self.ids[start..start + count] {
                    let Some((distance, hit)) = query(id) else {
                        continue;
                    };
                    if distance.is_finite()
                        && distance >= 0.0
                        && best
                            .as_ref()
                            .is_none_or(|&(d, old, _)| distance < d || (distance == d && id < old))
                    {
                        *best = Some((distance, id, hit));
                    }
                }
            }
            Contents::Branch { left, right } => {
                let entry = |index| {
                    let node: Node = self.nodes[index];
                    ray.intersect_aabb(node.bounds)
                        .map(|hit| (hit.near, node.contents))
                };
                let mut pair = [entry(left), entry(right)];
                if let [Some((a, _)), Some((b, _))] = pair
                    && b < a
                {
                    pair.swap(0, 1);
                }
                for (near, child) in pair.into_iter().flatten() {
                    // Converting a local hit back to world distance can round
                    // down. Leave a small margin before pruning tied branches.
                    if best
                        .as_ref()
                        .is_none_or(|&(d, _, _)| near <= d + 8.0 * f32::EPSILON * d.max(1.0))
                    {
                        self.trace(child, ray, query, best);
                    }
                }
            }
        }
    }
}

#[derive(Clone, Debug)]
enum IndexedMesh<'a> {
    Borrowed(&'a MeshData),
    Owned(std::sync::Arc<MeshData>),
}

impl IndexedMesh<'_> {
    fn get(&self) -> &MeshData {
        match self {
            Self::Borrowed(mesh) => mesh,
            Self::Owned(mesh) => mesh,
        }
    }
}

/// Balanced, median-split bounding volume hierarchy over an immutable mesh.
///
/// Nearest-ray queries are allocation-free. Frustum region queries allocate
/// their triangle-index result and traversal storage. Rebuild after deformation.
/// An empty mesh has no ray hit and no intersecting triangle indices.
#[derive(Clone, Debug)]
pub struct MeshBvh<'a> {
    mesh: IndexedMesh<'a>,
    tree: BoundsBvh,
}

impl MeshBvh<'static> {
    /// Owns and indexes a mesh, e.g. a baked pose with no separate owner.
    /// Cloning the tree still shares its immutable mesh data.
    #[must_use]
    pub fn from_owned(mesh: MeshData) -> Self {
        Self::build(IndexedMesh::Owned(std::sync::Arc::new(mesh)))
    }
}

impl<'a> MeshBvh<'a> {
    /// Borrows and indexes a mesh without altering it or reordering its indices.
    #[must_use]
    pub fn new(mesh: &'a MeshData) -> Self {
        Self::build(IndexedMesh::Borrowed(mesh))
    }

    fn build(source: IndexedMesh<'a>) -> Self {
        let mesh = source.get();
        let tree = BoundsBvh::new((0..mesh.triangle_count()).map(|triangle| {
            let [a, b, c] = mesh.triangle(triangle).map(|v| v.position);
            let bounds =
                Aabb::new(a.min(b).min(c), a.max(b).max(c)).expect("finite mesh positions");
            (triangle, bounds)
        }));
        Self { mesh: source, tree }
    }

    /// Number of branch and leaf nodes.
    #[must_use]
    pub fn node_count(&self) -> usize {
        self.tree.node_count()
    }

    /// Nearest object-space intersection. Equal distances prefer the smaller triangle ordinal.
    #[must_use]
    pub fn intersect(&self, ray: Ray) -> Option<MeshHit> {
        self.tree
            .nearest(ray, |id| {
                self.mesh.get().hit(id, ray).map(|hit| (hit.distance, hit))
            })
            .map(|(_, hit)| hit)
    }

    /// Returns the original indices of all triangles whose closed geometry
    /// overlaps a frustum in this mesh's coordinate space, sorted by triangle
    /// ordinal. Empty and non-triangle meshes return an empty list.
    ///
    /// Traverses the existing conservative bounds hierarchy, then tests
    /// actual triangles using [`Frustum::intersects_triangle`]. Boundary-near
    /// results share that method's numerical allowance. This is geometric
    /// selection, not visibility, alpha, back-face or occlusion testing.
    #[must_use]
    pub fn triangles_in_frustum(&self, frustum: Frustum) -> Vec<usize> {
        let mut result = Vec::new();
        self.tree.search(
            |bounds| frustum.may_overlap_triangle_bounds(bounds),
            |id| {
                let triangle = self.mesh.get().triangle(id).map(|v| v.position);
                if frustum.intersects_triangle(triangle) {
                    result.push(id);
                }
                true
            },
        );
        result.sort_unstable();
        result
    }

    /// Intersects a transformed mesh in world space. The returned normal uses
    /// the inverse transpose and distance accounts for non-uniform scale.
    /// Singular, projective or non-finite transforms yield no hit.
    #[must_use]
    pub fn intersect_world(&self, ray: Ray, world: Mat4) -> Option<MeshHit> {
        if !world.is_affine() {
            return None;
        }
        self.intersect_with_inverse(ray, world.inverse()?)
    }

    /// Reuses an already computed world-to-object matrix. The caller must
    /// supply the inverse of an invertible affine model transform.
    #[must_use]
    pub fn intersect_with_inverse(&self, ray: Ray, inverse: Mat4) -> Option<MeshHit> {
        if !inverse.is_affine() {
            return None;
        }
        with_inverse(ray, inverse, |local| self.intersect(local))
    }
}
