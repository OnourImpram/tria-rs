use tria_math::{Mat4, Vec3};

use super::{MeshBvh, two_sum};
use crate::{Aabb, MeshData};

/// Closest point on the closed indexed triangle surface, in mesh-local units.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MeshClosestPoint {
    /// Triangle ordinal in the original index buffer.
    pub triangle: usize,
    /// Euclidean distance to the query, rounded from the widened calculation.
    pub distance: f32,
    /// Closest position in mesh-local coordinates.
    pub position: Vec3,
    /// Weights corresponding to the three indexed vertices, in their original order.
    pub barycentric: [f32; 3],
}

/// Closest point on the closed indexed static triangle surface, in world units.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MeshWorldClosestPoint {
    /// Triangle ordinal in the original index buffer.
    pub triangle: usize,
    /// Euclidean world distance to the query, rounded from the widened calculation.
    pub distance: f32,
    /// Closest position in the represented transformed world geometry.
    pub position: Vec3,
    /// Barycentric weights in the triangle's original index order.
    pub barycentric: [f32; 3],
}

type Wide = [f64; 3];

fn sub(a: Wide, b: Wide) -> Wide {
    core::array::from_fn(|i| a[i] - b[i])
}

fn dot(a: Wide, b: Wide) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: Wide, b: Wide) -> Wide {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

// Zero distance is a strict public threshold. Certify equality using
// error-free operations when their inputs permit it; do not use an epsilon
// or round an ambiguous nonzero separation to a hit.
fn exact_sub(a: f64, b: f64) -> Option<f64> {
    let (value, error) = two_sum(a, -b);
    (error == 0.0).then_some(value)
}

fn exact_delta(a: Wide, b: Wide) -> Option<Wide> {
    Some([
        exact_sub(a[0], b[0])?,
        exact_sub(a[1], b[1])?,
        exact_sub(a[2], b[2])?,
    ])
}

fn exact_product(a: f64, b: f64) -> Option<f64> {
    let product = a * b;
    (a.mul_add(b, -product) == 0.0).then_some(product)
}

fn exact_cross(a: Wide, b: Wide) -> Option<Wide> {
    let component =
        |i: usize, j: usize| exact_sub(exact_product(a[i], b[j])?, exact_product(a[j], b[i])?);
    Some([component(1, 2)?, component(2, 0)?, component(0, 1)?])
}

fn exact_dot(a: Wide, b: Wide) -> Option<f64> {
    let (ab, e0) = two_sum(exact_product(a[0], b[0])?, exact_product(a[1], b[1])?);
    let (abc, e1) = two_sum(ab, exact_product(a[2], b[2])?);
    (e0 == 0.0 && e1 == 0.0).then_some(abc)
}

fn certified_segment_zero(a: Wide, b: Wide, q: Wide) -> Option<bool> {
    let edge = exact_delta(b, a)?;
    let aq = exact_delta(q, a)?;
    let normal = exact_cross(aq, edge)?;
    Some(normal == [0.0; 3] && (0..3).all(|i| (a[i].min(b[i])..=a[i].max(b[i])).contains(&q[i])))
}

fn certified_face_zero([a, b, c]: [Wide; 3], q: Wide) -> Option<bool> {
    let ab = exact_delta(b, a)?;
    let ac = exact_delta(c, a)?;
    let aq = exact_delta(q, a)?;
    let normal = exact_cross(ab, ac)?;
    if exact_dot(normal, aq)? != 0.0 {
        return Some(false);
    }
    // Project onto a nonzero normal component. The three exact oriented
    // numerators must have the same sign as the common area denominator.
    let axis = normal.iter().position(|&v| v != 0.0)?;
    let denominator = normal[axis];
    let u = exact_cross(aq, ac)?[axis];
    let v = exact_cross(ab, aq)?[axis];
    let w = exact_sub(exact_sub(denominator, u)?, v)?;
    Some([u, v, w].into_iter().all(|value| {
        if denominator > 0.0 {
            value >= 0.0
        } else {
            value <= 0.0
        }
    }))
}

fn domain(point: Vec3, max_distance: f32) -> Option<(Wide, f64)> {
    if !point.is_finite() || !max_distance.is_finite() || max_distance < 0.0 {
        return None;
    }
    let radius = f64::from(max_distance);
    Some((point.to_array().map(f64::from), radius * radius))
}

#[derive(Clone, Copy)]
struct Candidate {
    position: Wide,
    barycentric: Wide,
    squared_distance: f64,
}

impl Candidate {
    fn new(
        vertices: [Wide; 3],
        weights: Wide,
        query: Wide,
        squared_distance: f64,
        certified_zero: bool,
    ) -> Option<Self> {
        if !weights.into_iter().all(|w| (0.0..=1.0).contains(&w))
            || !squared_distance.is_finite()
            || squared_distance < 0.0
            || (squared_distance == 0.0 && !certified_zero)
        {
            return None;
        }
        if squared_distance == 0.0 {
            return Some(Self {
                position: query,
                barycentric: weights,
                squared_distance,
            });
        }
        let position = core::array::from_fn(|i| {
            if vertices[0][i] == vertices[1][i] && vertices[1][i] == vertices[2][i] {
                return vertices[0][i];
            }
            let [a, b, c] = core::array::from_fn(|j| vertices[j][i] * weights[j]);
            // Retain the low sum terms when weighted coordinates cancel;
            // the weights and products themselves remain f64 approximations.
            let (ab, err_ab) = two_sum(a, b);
            let (abc, err_abc) = two_sum(ab, c);
            abc + (err_ab + err_abc)
        });
        let residual = sub(query, position);
        let reconstructed = dot(residual, residual).sqrt();
        let analytic = squared_distance.sqrt();
        let scale = vertices
            .iter()
            .flatten()
            .chain(query.iter())
            .fold(0.0_f64, |max, v| max.max(v.abs()));
        // Reject an ill-conditioned candidate if its analytic separation
        // and reconstructed point disagree beyond rounding-scale error.
        // This checks candidate consistency, not admission at the cutoff.
        ((analytic - reconstructed).abs() <= 64.0 * f64::EPSILON * scale).then_some(Self {
            position,
            barycentric: weights,
            squared_distance,
        })
    }

    fn finish(self, triangle: usize) -> Option<MeshClosestPoint> {
        let [x, y, z] = self.position.map(|v| v as f32);
        let position = Vec3::new(x, y, z);
        let distance = self.squared_distance.sqrt() as f32;
        let barycentric = self.barycentric.map(|v| v as f32);
        (position.is_finite()
            && distance.is_finite()
            && (distance > 0.0 || self.squared_distance == 0.0))
            .then_some(MeshClosestPoint {
                triangle,
                position,
                distance,
                barycentric,
            })
    }
}

fn closest_on_triangle(vertices: [Wide; 3], query: Wide) -> Option<Candidate> {
    let [a, b, c] = vertices;
    let mut best: Option<Candidate> = None;
    let mut consider = |weights, squared_distance, certified_zero| {
        if let Some(candidate) =
            Candidate::new(vertices, weights, query, squared_distance, certified_zero)
            && best.is_none_or(|old| candidate.squared_distance < old.squared_distance)
        {
            best = Some(candidate);
        }
    };

    // Every boundary is a closed segment, including zero-length edges.
    // Stable AB, BC, CA order also defines a representative barycentric
    // result when the entire triangle degenerates to a segment or point.
    for (i, j) in [(0, 1), (1, 2), (2, 0)] {
        let edge = sub(vertices[j], vertices[i]);
        let length_squared = dot(edge, edge);
        let t = if length_squared > 0.0 {
            (dot(sub(query, vertices[i]), edge) / length_squared).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let mut weights = [0.0; 3];
        weights[i] = 1.0 - t;
        weights[j] = t;
        let (squared_distance, certified_zero) = if t > 0.0 && t < 1.0 {
            let normal = cross(sub(query, vertices[i]), edge);
            let distance = dot(normal, normal) / length_squared;
            (
                distance,
                distance == 0.0
                    && certified_segment_zero(vertices[i], vertices[j], query) == Some(true),
            )
        } else {
            let endpoint = if t == 0.0 { vertices[i] } else { vertices[j] };
            let delta = sub(query, endpoint);
            (dot(delta, delta), query == endpoint)
        };
        consider(weights, squared_distance, certified_zero);
    }

    // If orthogonal projection onto the supporting plane is interior, it
    // is the remaining candidate. Cross products avoid subtracting two
    // nearly equal Gram determinant terms. Promote before subtracting.
    let ab = sub(b, a);
    let ac = sub(c, a);
    let aq = sub(query, a);
    let normal = cross(ab, ac);
    let normal_squared = dot(normal, normal);
    if normal_squared > 0.0 {
        let u = dot(cross(aq, ac), normal) / normal_squared;
        let v = dot(cross(ab, aq), normal) / normal_squared;
        let height = dot(aq, normal);
        let distance = height * height / normal_squared;
        consider(
            [1.0 - u - v, u, v],
            distance,
            distance == 0.0 && certified_face_zero(vertices, query) == Some(true),
        );
    }

    best
}

fn closest_in_mesh(mesh: &MeshData, triangle: usize, query: Wide, limit: f64) -> Option<Candidate> {
    closest_in_positions(
        mesh.triangle(triangle).map(|vertex| vertex.position),
        query,
        limit,
    )
}

fn closest_in_positions(positions: [Vec3; 3], query: Wide, limit: f64) -> Option<Candidate> {
    let [a, b, c] = positions;
    let bounds = Aabb::new(a.min(b).min(c), a.max(b).max(c))?;
    let vertices = positions.map(|position| position.to_array().map(f64::from));
    let lower = box_entry(bounds, query);
    closest_on_triangle(vertices, query).filter(|hit| {
        hit.squared_distance <= limit
            && lower <= hit.squared_distance + 32.0 * f64::EPSILON * hit.squared_distance.max(1.0)
    })
}

fn box_entry(bounds: Aabb, query: Wide) -> f64 {
    let lo = bounds.min().to_array().map(f64::from);
    let hi = bounds.max().to_array().map(f64::from);
    let delta = core::array::from_fn(|i| {
        let outside = (lo[i] - query[i]).max(query[i] - hi[i]).max(0.0);
        // The point candidate is a rounded convex weighted sum, so a
        // coordinate can differ from a box endpoint by a few f64 ulps.
        // Widen the search bound outward, never the exact query cutoff.
        let margin = 128.0 * f64::EPSILON * (lo[i].abs().max(hi[i].abs()) + query[i].abs());
        (outside - margin).max(0.0)
    });
    dot(delta, delta)
}

impl MeshData {
    /// Closest point on an indexed triangle, considering both windings and
    /// closed edges/vertices. Equal widened distances prefer the smaller
    /// original triangle ordinal; degenerate triangles are closed segments
    /// or points with a deterministic boundary representative.
    ///
    /// Distances use mesh-local coordinates and an inclusive finite,
    /// nonnegative `max_distance` cutoff, evaluated before narrowing to f32.
    /// Nonfinite inputs, empty or non-triangle meshes and unrepresentable
    /// results return `None`. Unused vertices are not surface geometry.
    /// Analytic segment/plane separation avoids measuring a rounded projected
    /// position as a nonzero offset. Zero separation requires an exact
    /// arithmetic certificate; unresolved ill-conditioned candidates are
    /// rejected rather than widening the cutoff. Calculations otherwise
    /// widen represented f32 geometry to f64, not exact real arithmetic or
    /// a world transform. Use [`MeshBvh`] for repeated queries.
    #[must_use]
    pub fn closest_surface_point(
        &self,
        point: Vec3,
        max_distance: f32,
    ) -> Option<MeshClosestPoint> {
        let (query, limit) = domain(point, max_distance)?;
        let mut best: Option<(usize, Candidate)> = None;
        for i in 0..self.triangle_count() {
            if let Some(candidate) = closest_in_mesh(self, i, query, limit)
                && best.is_none_or(|(_, old)| candidate.squared_distance < old.squared_distance)
            {
                best = Some((i, candidate));
            }
        }
        let (triangle, candidate) = best?;
        candidate.finish(triangle)
    }

    /// One-off closest point on the static indexed triangle surface after a
    /// finite affine world transform. The query, result position, distance and
    /// finite nonnegative inclusive cutoff are in world units.
    ///
    /// Each referenced rest vertex is transformed using represented f32
    /// `Mat4::transform_point` coordinates before the existing widened
    /// triangle distance and exact-zero certificate are applied. Nonuniform
    /// scale, reflection, shear and singular affine transforms are allowed;
    /// collapsed triangles retain the closed segment/point policy. Invalid
    /// models, unrepresentable referenced vertices, empty/nontriangle meshes
    /// or invalid queries return `None`. Unreferenced vertices do not count.
    ///
    /// This linear scan allocates no transformed mesh. It preflights every
    /// referenced vertex before testing triangles, even for a zero cutoff.
    /// Equal widened distances prefer the lower original triangle ordinal.
    /// It does not evaluate skinning, morph poses or renderer visibility.
    /// The local-space methods and their BVH acceleration remain unchanged.
    #[must_use]
    pub fn closest_surface_point_world(
        &self,
        point: Vec3,
        max_distance: f32,
        model: Mat4,
    ) -> Option<MeshWorldClosestPoint> {
        let (query, limit) = domain(point, max_distance)?;
        let triangles = self.triangle_count();
        if triangles == 0 || !model.is_affine() {
            return None;
        }

        // No hit may conceal a later unrepresentable referenced vertex.
        // Validate each index occurrence without allocating a world mesh.
        for &index in self.indices() {
            model.transform_point(self.vertices()[index as usize].position)?;
        }

        let mut best: Option<(usize, Candidate)> = None;
        for i in 0..triangles {
            let [a, b, c] = self.triangle(i);
            let positions = [
                model.transform_point(a.position)?,
                model.transform_point(b.position)?,
                model.transform_point(c.position)?,
            ];
            if let Some(candidate) = closest_in_positions(positions, query, limit)
                && best.is_none_or(|(_, old)| candidate.squared_distance < old.squared_distance)
            {
                best = Some((i, candidate));
            }
        }
        let (triangle, candidate) = best?;
        // Share the strict result narrowing policy without conflating the
        // existing local result's public coordinate-space contract.
        let result = candidate.finish(triangle)?;
        Some(MeshWorldClosestPoint {
            triangle: result.triangle,
            distance: result.distance,
            position: result.position,
            barycentric: result.barycentric,
        })
    }
}

impl MeshBvh<'_> {
    /// Accelerated form of [`MeshData::closest_surface_point`], sharing its
    /// local-space geometry, inclusive cutoff and original triangle tie rule.
    /// Traverses conservative AABB distance bounds rather than box centers.
    /// Rebuild the immutable tree when mesh positions or indices change.
    #[must_use]
    pub fn closest_surface_point(
        &self,
        point: Vec3,
        max_distance: f32,
    ) -> Option<MeshClosestPoint> {
        let (query, limit) = domain(point, max_distance)?;
        let (triangle, candidate) = self.tree.nearest_by_entry(
            |bounds| {
                let lower = box_entry(bounds, query);
                // Match the traversal's existing roundoff allowance; actual
                // candidates still use the strictly inclusive cutoff.
                (lower <= limit + 32.0 * f64::EPSILON * limit.max(1.0)).then_some(lower)
            },
            |triangle| {
                let candidate = closest_in_mesh(self.mesh.get(), triangle, query, limit)?;
                Some((candidate.squared_distance, candidate))
            },
        )?;
        candidate.finish(triangle)
    }
}
