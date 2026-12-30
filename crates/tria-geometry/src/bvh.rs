use tria_math::{Mat4, Vec3};

use crate::frustum::TriangleBoundsRelation;
use crate::{Aabb, Frustum, MeshData, Ray, Vertex};

mod closest_surface;
pub use closest_surface::{MeshClosestPoint, MeshWorldClosestPoint};

/// Nearest intersection, including attributes interpolated in triangle order.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MeshHit {
    /// Triangle ordinal in the original index buffer.
    pub triangle: usize,
    /// Distance in the input ray's coordinate space, rounded to f32.
    pub distance: f32,
    /// Position in the input ray's coordinate space.
    /// Object-space queries narrow the point separately from the distance.
    /// World-space nearest queries also recover a finite represented offset
    /// lost when narrowing the local ray parameter; the public distance
    /// conversion itself is unchanged. See the world-query methods.
    pub position: Vec3,
    /// Normalized interpolated normal, or a winding-oriented geometric face
    /// normal when no shading normal can be formed. The geometric fallback
    /// retries in widened arithmetic if the ordinary face calculation fails.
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

    fn hit(&self, triangle: usize, ray: Ray) -> Option<(f64, MeshHit)> {
        let [a, b, c] = self.triangle(triangle);
        let (parameter, hit) = ray.intersect_triangle_wide(a.position, b.position, c.position)?;
        let [u, v, w] = hit.barycentric;
        let normal = (a.normal * u + b.normal * v + c.normal * w)
            .try_normalize()
            .or_else(|| {
                let ab = (b.position - a.position).try_normalize()?;
                let ac = (c.position - a.position).try_normalize()?;
                ab.cross(ac).try_normalize()
            })
            .or_else(|| widened_hit_face_normal([a.position, b.position, c.position]))
            .unwrap_or(Vec3::ZERO);
        Some((
            parameter,
            MeshHit {
                triangle,
                distance: hit.distance,
                position: hit.position,
                barycentric: hit.barycentric,
                normal,
                uv: core::array::from_fn(|i| a.uv[i] * u + b.uv[i] * v + c.uv[i] * w),
            },
        ))
    }

    /// Brute-force nearest double-sided hit, ranked before distance rounding.
    /// Equal internal ray parameters prefer the smaller original triangle
    /// ordinal. Use [`MeshBvh`] for repeated queries.
    #[must_use]
    pub fn intersect(&self, ray: Ray) -> Option<MeshHit> {
        self.intersect_wide(ray).map(|(_, hit)| hit)
    }

    fn intersect_wide(&self, ray: Ray) -> Option<(f64, MeshHit)> {
        let mut best: Option<(f64, MeshHit)> = None;
        for i in 0..self.triangle_count() {
            if let Some((parameter, hit)) = self.hit(i, ray)
                && best.is_none_or(|(current, _)| parameter < current)
            {
                best = Some((parameter, hit));
            }
        }
        best
    }

    /// All admitted double-sided triangle hits in object space, nearest
    /// first. Equal internal ray parameters prefer the smaller original
    /// triangle ordinal, including numeric ties between signed zeros.
    ///
    /// Returns one hit per intersecting triangle, without merging coincident
    /// or shared-edge hits. Sorting uses the widened ray parameter before
    /// narrowing the public distance. The point and other attributes use
    /// the same calculations as [`Self::intersect`]. Empty and non-triangle
    /// meshes return an empty vector.
    ///
    /// This is a static geometry query, not a material, pose or scene query.
    /// Use [`MeshBvh::intersect_all`] for repeated queries.
    #[must_use]
    pub fn intersect_all(&self, ray: Ray) -> Vec<MeshHit> {
        ordered_triangle_hits(
            (0..self.triangle_count())
                .filter_map(|i| self.hit(i, ray))
                .collect(),
        )
    }

    /// One-off world-space query. The mesh bounds reject clear misses before
    /// scanning triangles. Use [`MeshBvh::intersect_world`] for repeated queries.
    /// The point recovers the represented local-parameter narrowing residual
    /// without changing the public distance or affine inverse policy.
    #[must_use]
    pub fn intersect_world(&self, ray: Ray, world: Mat4) -> Option<MeshHit> {
        if !world.is_affine() {
            return None;
        }
        with_inverse(
            ray,
            world.inverse()?,
            Some(model_translation(world)),
            |local| {
                local.intersect_aabb(self.bounds()?)?;
                self.intersect_wide(local)
            },
        )
    }
}

// Keep both existing shading and normalized-edge f32 results untouched.
// Retry only a failed face calculation, widening the original represented
// positions before subtraction and crossing the unnormalized edges so a
// finite extreme span or a nonzero sliver area is not lost prematurely.
fn widened_hit_face_normal(p: [Vec3; 3]) -> Option<Vec3> {
    let [a, b, c] = p.map(|v| v.to_array().map(f64::from));
    let ab: [f64; 3] = core::array::from_fn(|i| b[i] - a[i]);
    let ac: [f64; 3] = core::array::from_fn(|i| c[i] - a[i]);
    let [x, y, z] = [
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    ];
    // Finite represented f32 positions have ample f64 exponent headroom
    // for these differences, products and squared area.
    let length = (x * x + y * y + z * z).sqrt();
    if !(length > 0.0 && length.is_finite()) {
        return None;
    }
    let normal = Vec3::new(
        (x / length) as f32,
        (y / length) as f32,
        (z / length) as f32,
    );
    normal.is_finite().then_some(normal)
}

// The private triangle calculation admits only finite nonnegative parameters.
// Numeric equality must precede total_cmp so -0 and +0 are true ties, while
// each returned payload retains its original distance and point bits.
fn ordered_triangle_hits(mut hits: Vec<(f64, MeshHit)>) -> Vec<MeshHit> {
    hits.sort_unstable_by(|a, b| {
        if a.0 == b.0 {
            a.1.triangle.cmp(&b.1.triangle)
        } else {
            a.0.total_cmp(&b.0)
        }
    });
    hits.into_iter().map(|(_, hit)| hit).collect()
}

fn model_translation(world: Mat4) -> Vec3 {
    Vec3::new(world.elements[12], world.elements[13], world.elements[14])
}

// Error-free addition of finite promoted f32 terms. The possible magnitudes
// here are far inside f64's normal exponent range.
fn two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let error = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, error)
}

/// A fixed-size expansion of the six exact products in a represented f32
/// inverse row dotted with (origin - translation). Grow an error-free
/// expansion, then estimate it from low to high magnitude. Used only when
/// ordinary relative arithmetic may lose a cancellation residual.
fn relative_row_sum(a: [f64; 3], o: [f64; 3], t: [f64; 3]) -> f64 {
    let terms = [
        a[0] * o[0],
        -(a[0] * t[0]),
        a[1] * o[1],
        -(a[1] * t[1]),
        a[2] * o[2],
        -(a[2] * t[2]),
    ];
    let mut expansion = [0.0; 6];
    for (i, mut q) in terms.into_iter().enumerate() {
        for e in &mut expansion[..i] {
            let (sum, error) = two_sum(q, *e);
            *e = error;
            q = sum;
        }
        expansion[i] = q;
    }
    expansion.into_iter().sum()
}

/// Apply the inverse linear basis to a world-relative origin, rather than
/// adding the rounded translation of a precomputed f32 inverse to a large
/// product. The original model translation is known for world-space queries.
fn relative_inverse_origin(origin: Vec3, translation: Vec3, inverse: Mat4) -> Option<Vec3> {
    let o = origin.to_array().map(f64::from);
    let t = translation.to_array().map(f64::from);
    let delta: [(f64, f64); 3] = std::array::from_fn(|i| two_sum(o[i], -t[i]));
    // Widen subtraction and the three products before narrowing the result;
    // a relative component may exceed f32 even if its transformed value fits.
    let local = std::array::from_fn::<_, 3, _>(|i| {
        let a = [i, i + 4, i + 8].map(|j| f64::from(inverse.elements[j]));
        let products: [f64; 3] = std::array::from_fn(|j| a[j] * delta[j].0);
        let value = products.iter().sum::<f64>();
        let magnitude = products.iter().map(|v| v.abs()).sum::<f64>();
        let lost_delta = (0..3).any(|j| a[j] != 0.0 && delta[j].1 != 0.0);
        // The six direct f32 × f32 products are exact in f64. Recover
        // their residuals if a relative subtraction lost a term or a row
        // nearly cancels. Do not replace a genuine small result with zero.
        let relative = if lost_delta
            || (magnitude > 0.0 && value.abs() <= 16.0 * f64::from(f32::EPSILON) * magnitude)
        {
            relative_row_sum(a, o, t)
        } else {
            value
        };
        relative as f32
    });
    let local = Vec3::new(local[0], local[1], local[2]);
    local.is_finite().then_some(local)
}

fn with_inverse(
    ray: Ray,
    inverse: Mat4,
    translation: Option<Vec3>,
    query: impl FnOnce(Ray) -> Option<(f64, MeshHit)>,
) -> Option<MeshHit> {
    let direction = inverse.transform_vector(ray.direction());
    let origin = if let Some(translation) = translation {
        relative_inverse_origin(ray.origin(), translation, inverse)?
    } else {
        // The inverse-only API has no original translation. Preserve its
        // existing interpretation of the supplied inverse.
        inverse.transform_point(ray.origin())?
    };
    let local = Ray::new(origin, direction)?;
    let (parameter, mut hit) = query(local)?;
    let [x, y, z] = direction.to_array().map(f64::from);
    let length = (x * x + y * y + z * z).sqrt();
    let rounded_local = f64::from(hit.distance);
    hit.distance = (rounded_local / length) as f32;
    hit.position = ray.at(hit.distance);

    // Recover only the represented residual lost by the local narrowing.
    // Anchor it to the established world point, rather than redividing the
    // entire wide parameter by a rounded inverse direction magnitude. The
    // latter can invent a false residual even for previously exact points
    // under non-dyadic scales. Zero residual keeps all prior point bits.
    let residual = (parameter - rounded_local) / length;
    if residual != 0.0 && hit.position.is_finite() {
        let [px, py, pz] = hit.position.to_array().map(f64::from);
        let [dx, dy, dz] = ray.direction().to_array().map(f64::from);
        let point = Vec3::new(
            (px + dx * residual) as f32,
            (py + dy * residual) as f32,
            (pz + dz * residual) as f32,
        );
        if point.is_finite() {
            hit.position = point;
        }
    }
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

    // The immutable builder appends every left subtree's leaf IDs before
    // appending its right subtree's IDs. No other IDs are inserted between
    // them, so the first and last leaf of a subtree delimit an exact slice.
    // Follow only its two boundary paths; no per-node storage or rebuild.
    fn subtree_ids(&self, index: usize) -> &[usize] {
        let mut at = index;
        let start = loop {
            match self.nodes[at].contents {
                Contents::Branch { left, .. } => at = left,
                Contents::Leaf { start, .. } => break start,
            }
        };
        let mut at = index;
        let end = loop {
            match self.nodes[at].contents {
                Contents::Branch { right, .. } => at = right,
                Contents::Leaf { start, count } => break start + count,
            }
        };
        &self.ids[start..end]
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

    // Mesh ray intersections already compute a widened parameter. Keep a
    // private recursive traversal for them: the public generic f32 callback
    // contract stays unchanged and the balanced mesh query stays allocation-free.
    fn nearest_ray_wide<T>(
        &self,
        ray: Ray,
        mut query: impl FnMut(usize) -> Option<(f64, T)>,
    ) -> Option<(f64, T)> {
        let root = self.nodes.last()?;
        ray.intersect_aabb_wide(root.bounds)?;
        let mut best = None;
        self.trace_ray_wide(root.contents, ray, &mut query, &mut best);
        best.map(|(parameter, _, hit)| (parameter, hit))
    }

    fn trace_ray_wide<T>(
        &self,
        contents: Contents,
        ray: Ray,
        query: &mut impl FnMut(usize) -> Option<(f64, T)>,
        best: &mut Option<(f64, usize, T)>,
    ) {
        match contents {
            Contents::Leaf { start, count } => {
                for &id in &self.ids[start..start + count] {
                    if let Some((parameter, hit)) = query(id)
                        && parameter.is_finite()
                        && parameter >= 0.0
                        && best.as_ref().is_none_or(|&(t, old, _)| {
                            parameter < t || (parameter == t && id < old)
                        })
                    {
                        *best = Some((parameter, id, hit));
                    }
                }
            }
            Contents::Branch { left, right } => {
                let entry = |index| {
                    let node: Node = self.nodes[index];
                    ray.intersect_aabb_wide(node.bounds)
                        .map(|(near, _)| (near, node.contents))
                };
                let mut pair = [entry(left), entry(right)];
                if let [Some((a, _)), Some((b, _))] = pair
                    && b < a
                {
                    pair.swap(0, 1);
                }
                for (near, child) in pair.into_iter().flatten() {
                    // Keep the prior conservative pruning allowance for
                    // represented slab/shear comparisons. The allowance is
                    // solely for traversal, never acceptance or hit ordering.
                    if best.as_ref().is_none_or(|&(t, _, _)| {
                        near <= t + 8.0 * f64::from(f32::EPSILON) * t.max(1.0)
                    }) {
                        self.trace_ray_wide(child, ray, query, best);
                    }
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

    /// Nearest object-space intersection, ranked before distance rounding.
    /// Equal internal ray parameters prefer the smaller triangle ordinal.
    #[must_use]
    pub fn intersect(&self, ray: Ray) -> Option<MeshHit> {
        self.intersect_wide(ray).map(|(_, hit)| hit)
    }

    fn intersect_wide(&self, ray: Ray) -> Option<(f64, MeshHit)> {
        self.tree
            .nearest_ray_wide(ray, |id| self.mesh.get().hit(id, ray))
    }

    /// All admitted object-space triangle hits, in the same widened
    /// distance and original ordinal order as [`MeshData::intersect_all`].
    ///
    /// Traverses the existing ray/bounds hierarchy, without discarding
    /// farther branches after a hit. Slab candidates have no distance cap:
    /// only the represented per-triangle calculation decides whether a
    /// contact has a finite rounded distance. The nearest/public slab
    /// policy is unchanged. Each visited triangle uses the same
    /// double-sided calculation as the nearest query. Coincident and
    /// shared-edge hits stay separate; empty and non-triangle meshes
    /// return an empty vector.
    #[must_use]
    pub fn intersect_all(&self, ray: Ray) -> Vec<MeshHit> {
        let mut hits = Vec::new();
        self.tree.search(
            |bounds| ray.may_intersect_triangle_bounds(bounds),
            |triangle| {
                if let Some(hit) = self.mesh.get().hit(triangle, ray) {
                    hits.push(hit);
                }
                true
            },
        );
        ordered_triangle_hits(hits)
    }

    /// Returns the original indices of all triangles whose closed geometry
    /// overlaps a frustum in this mesh's coordinate space, sorted by triangle
    /// ordinal. Empty and non-triangle meshes return an empty list.
    ///
    /// Traverses the existing conservative bounds hierarchy. Strictly
    /// contained subtrees contribute their original IDs directly; uncertain
    /// leaves still test actual triangles using [`Frustum::intersects_triangle`].
    /// Boundary-near results share that method's numerical allowance. This is
    /// geometric selection, not visibility, alpha, back-face or occlusion testing.
    #[must_use]
    pub fn triangles_in_frustum(&self, frustum: Frustum) -> Vec<usize> {
        self.triangles_in_frustum_observed(frustum, || {}, || {})
    }

    // Observe actual node classifications and narrow triangle calls in the
    // same path used by the public entry. Ordinary calls supply no-op observers.
    fn triangles_in_frustum_observed(
        &self,
        frustum: Frustum,
        classify: impl Fn(),
        mut clip: impl FnMut(),
    ) -> Vec<usize> {
        let mut result = Vec::new();
        let mut open: Vec<usize> = self.tree.nodes.len().checked_sub(1).into_iter().collect();
        while let Some(at) = open.pop() {
            let node = self.tree.nodes[at];
            classify();
            match frustum.classify_triangle_bounds(node.bounds) {
                TriangleBoundsRelation::Outside => {}
                TriangleBoundsRelation::StrictlyInside => {
                    result.extend_from_slice(self.tree.subtree_ids(at));
                }
                TriangleBoundsRelation::Uncertain => match node.contents {
                    Contents::Branch { left, right } => open.extend([right, left]),
                    Contents::Leaf { start, count } => {
                        for &id in &self.tree.ids[start..start + count] {
                            let triangle = self.mesh.get().triangle(id).map(|v| v.position);
                            clip();
                            if frustum.intersects_triangle(triangle) {
                                result.push(id);
                            }
                        }
                    }
                },
            }
        }
        result.sort_unstable();
        result
    }

    /// Intersects a transformed mesh in world space. The returned normal uses
    /// the inverse transpose and distance accounts for non-uniform scale.
    /// Singular, projective or non-finite transforms yield no hit.
    /// A finite represented local-parameter residual is applied to the
    /// established world point in world-ray units, then narrowed separately.
    /// Distance, inverse interpretation, and nearest ordering are unchanged.
    #[must_use]
    pub fn intersect_world(&self, ray: Ray, world: Mat4) -> Option<MeshHit> {
        if !world.is_affine() {
            return None;
        }
        self.intersect_with_world_inverse(ray, world, world.inverse()?)
    }

    /// Reuses an inverse of the supplied affine model. The caller must
    /// supply the inverse of `world`, as for [`Self::intersect_with_inverse`].
    /// Retaining the original model translation permits a relative-origin
    /// calculation without cancellation from a rounded inverse translation.
    #[must_use]
    pub fn intersect_with_world_inverse(
        &self,
        ray: Ray,
        world: Mat4,
        inverse: Mat4,
    ) -> Option<MeshHit> {
        if !world.is_affine() || !inverse.is_affine() {
            return None;
        }
        with_inverse(ray, inverse, Some(model_translation(world)), |local| {
            self.intersect_wide(local)
        })
    }

    /// Reuses an already computed world-to-object matrix. The caller must
    /// supply the inverse of an invertible affine model transform.
    /// When the original model is available, [`Self::intersect_with_world_inverse`]
    /// avoids cancellation in the world-space origin at large translations.
    #[must_use]
    pub fn intersect_with_inverse(&self, ray: Ray, inverse: Mat4) -> Option<MeshHit> {
        if !inverse.is_affine() {
            return None;
        }
        with_inverse(ray, inverse, None, |local| self.intersect_wide(local))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn relative_world_inverse_retains_inverse_only_contract_and_transformed_hit() {
        let mesh = MeshData::plane(0.4, 2.0).unwrap();
        let tree = MeshBvh::new(&mesh);
        let world = Mat4::from_translation(Vec3::new(10_000_000.0, 0.0, 2.0))
            .mul_mat4(Mat4::from_scale(Vec3::new(3.0, 1.0, 4.0)));
        let inverse = world.inverse().unwrap();
        let ray = Ray::new(Vec3::new(10_000_000.0, 0.0, 7.0), -Vec3::Z).unwrap();
        // The existing inverse-only API operates on the rounded supplied
        // matrix, without inventing the original world translation.
        assert!(tree.intersect_with_inverse(ray, inverse).is_none());
        let hit = tree
            .intersect_with_world_inverse(ray, world, inverse)
            .unwrap();
        assert_eq!(hit.triangle, 0);
        assert_eq!(hit.distance, 5.0);
        assert_eq!(hit.position, Vec3::new(10_000_000.0, 0.0, 2.0));
        assert_eq!(hit.uv, [0.5, 0.5]);
        assert_eq!(hit.normal, Vec3::Z);
        assert_eq!(tree.intersect_world(ray, world), Some(hit));
        assert_eq!(mesh.intersect_world(ray, world), Some(hit));

        let invalid = Mat4::from_translation(Vec3::new(f32::INFINITY, 0.0, 0.0));
        assert!(
            tree.intersect_with_world_inverse(ray, invalid, inverse)
                .is_none()
        );
        assert!(
            tree.intersect_with_world_inverse(ray, world, invalid)
                .is_none()
        );
    }

    #[test]
    fn relative_origin_preserves_extreme_cancellation_residuals() {
        let h = (1_u64 << 56) as f32;
        let world = Mat4::from_cols([
            1.0, 0.0, 0.0, 0.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0,
        ]);
        let inverse = world.inverse().unwrap();
        let origin = Vec3::new(h, -h, 5.0);
        let expected = Vec3::new(-1.0, -h, 5.0);
        assert_eq!(inverse.transform_point(origin), Some(expected));
        let ray = Ray::new(origin, -Vec3::Z).unwrap();
        let dy = (1_u64 << 34) as f32;
        let mesh = MeshData::from_vertices(
            [
                (Vec3::new(-1.5, -h - dy, 0.0), [0.0, 0.0]),
                (Vec3::new(-0.5, -h - dy, 0.0), [1.0, 0.0]),
                (Vec3::new(-1.0, -h + dy, 0.0), [0.5, 1.0]),
            ]
            .map(|(position, uv)| Vertex {
                position,
                normal: Vec3::Z,
                uv,
            })
            .to_vec(),
            vec![0, 1, 2],
        )
        .unwrap();
        let tree = MeshBvh::new(&mesh);
        // This is an ideal affine geometry-query control, not an assertion
        // that this extreme transformed triangle remains visible in f32.
        let old = tree.intersect_with_inverse(ray, inverse).unwrap();
        assert_eq!(old.barycentric, [0.25, 0.25, 0.5]);
        assert_eq!(old.distance, 5.0);
        let current = relative_inverse_origin(origin, model_translation(world), inverse);
        println!("R49_EXTREME_RELATIVE subtraction old={expected:?} actual={current:?}");
        assert_eq!(current, Some(expected));
        assert_eq!(
            tree.intersect_with_world_inverse(ray, world, inverse),
            Some(old)
        );
        assert_eq!(tree.intersect_world(ray, world), Some(old));
        assert_eq!(mesh.intersect_world(ray, world), Some(old));
    }

    #[test]
    fn relative_origin_preserves_row_cancellation_residuals() {
        // Every relative subtraction is exact, but a large row product
        // cancels another across a small term. A subtraction-only check
        // would not preserve the middle residual.
        let h = (1_u64 << 56) as f32;
        let reciprocal = 1.0 / h;
        let world = Mat4::from_cols([
            reciprocal,
            0.0,
            0.0,
            0.0,
            -reciprocal,
            1.0,
            0.0,
            0.0,
            1.0,
            0.0,
            1.0,
            0.0,
            0.0,
            1.0,
            0.0,
            1.0,
        ]);
        let inverse = world.inverse().unwrap();
        let origin = Vec3::new(1.0, 0.0, 1.0);
        let expected = Vec3::new(-1.0, -1.0, 1.0);
        assert_eq!(inverse.transform_point(origin), Some(expected));
        let current = relative_inverse_origin(origin, model_translation(world), inverse);
        println!("R49_EXTREME_RELATIVE row old={expected:?} actual={current:?}");
        assert_eq!(current, Some(expected));
    }

    #[test]
    fn relative_origin_checks_final_finite_coordinate() {
        let origin = Vec3::new(f32::MAX, 0.0, 0.0);
        let translation = -origin;
        let contracted = Mat4::from_scale(Vec3::new(0.5, 1.0, 1.0));
        assert_eq!(
            relative_inverse_origin(origin, translation, contracted),
            Some(origin)
        );
        assert!(relative_inverse_origin(origin, translation, Mat4::IDENTITY).is_none());
    }
}

#[cfg(test)]
mod contained_subtree_tests {
    use super::*;

    #[test]
    fn contained_subtree_id_interval_matches_descendant_walk() {
        // Non-power-of-two partitions, uneven leaf sizes and repeated caller
        // IDs: compare each exact slice with an independent leaf traversal.
        for count in 1..38 {
            let tree = BoundsBvh::new((0..count).map(|i| {
                let center = Vec3::new((i % 5) as f32, (i % 3) as f32, 0.0);
                (i % 7, Aabb::new(center, center).unwrap())
            }));
            for index in 0..tree.nodes.len() {
                let mut expected = Vec::new();
                let mut stack = vec![index];
                while let Some(at) = stack.pop() {
                    match tree.nodes[at].contents {
                        Contents::Branch { left, right } => stack.extend([right, left]),
                        Contents::Leaf { start, count } => {
                            expected.extend_from_slice(&tree.ids[start..start + count]);
                        }
                    }
                }
                assert_eq!(tree.subtree_ids(index), expected.as_slice());
            }
        }
    }

    #[test]
    fn contained_subtree_degenerate_hulls_keep_original_ordinals() {
        // One closed point hull, one closed segment hull, and a duplicate
        // geometric segment with its own original index, all strictly inside.
        let a = Vec3::new(-0.25, 0.0, 0.5);
        let b = Vec3::new(0.25, 0.0, 0.5);
        let vertices = [a, a, a, a, b, a, a, b, a]
            .map(|position| Vertex {
                position,
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .to_vec();
        let mesh = MeshData::from_vertices(vertices, (0..9).collect()).unwrap();
        let tree = MeshBvh::new(&mesh);
        let region = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
        assert!(
            (0..3).all(|i| region.intersects_triangle(mesh.triangle(i).map(|v| v.position)))
        );
        let nodes = std::cell::Cell::new(0);
        let clips = std::cell::Cell::new(0);
        assert_eq!(
            tree.triangles_in_frustum_observed(
                region,
                || nodes.set(nodes.get() + 1),
                || clips.set(clips.get() + 1),
            ),
            vec![0, 1, 2]
        );
        assert_eq!(tree.triangles_in_frustum(region), vec![0, 1, 2]);
        assert_eq!((nodes.get(), clips.get()), (1, 0));
    }
}

#[cfg(test)]
mod r100_frustum_subtree_tests;
