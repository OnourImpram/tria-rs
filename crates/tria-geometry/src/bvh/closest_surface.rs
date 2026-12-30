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

// These fallbacks receive only finite represented f32 coordinates promoted
// to f64. Each coordinate product is exact; even triple products and their
// rounding residuals are far inside the normal f64 exponent range. Grow a
// nonoverlapping fixed-size expansion: its largest nonzero term gives the
// exact sign, with no geometric epsilon.
fn expansion_sign<const N: usize>(terms: [f64; N]) -> i8 {
    let mut expansion = [0.0; N];
    let mut len = 0;
    for term in terms {
        let previous = expansion;
        let previous_len = len;
        len = 0;
        let mut q = term;
        for &value in &previous[..previous_len] {
            let (high, low) = two_sum(q, value);
            if low != 0.0 {
                expansion[len] = low;
                len += 1;
            }
            q = high;
        }
        if q != 0.0 {
            expansion[len] = q;
            len += 1;
        }
    }
    let largest = expansion[..len].last().copied().unwrap_or(0.0);
    if largest > 0.0 {
        1
    } else if largest < 0.0 {
        -1
    } else {
        0
    }
}

fn represented_orientation(a: Wide, b: Wide, c: Wide, i: usize, j: usize) -> i8 {
    expansion_sign([
        a[i] * b[j],
        b[i] * c[j],
        c[i] * a[j],
        -(a[j] * b[i]),
        -(b[j] * c[i]),
        -(c[j] * a[i]),
    ])
}

fn represented_segment_zero(a: Wide, b: Wide, q: Wide) -> bool {
    (0..3).all(|i| (a[i].min(b[i])..=a[i].max(b[i])).contains(&q[i]))
        && [(0, 1), (1, 2), (2, 0)]
            .into_iter()
            .all(|(i, j)| represented_orientation(a, b, q, i, j) == 0)
}

fn signed_determinant_terms(a: Wide, b: Wide, c: Wide, sign: f64) -> [f64; 12] {
    let mut terms = [0.0; 12];
    for (n, (i, j, k, s)) in [
        (0, 1, 2, sign),
        (1, 2, 0, sign),
        (2, 0, 1, sign),
        (0, 2, 1, -sign),
        (1, 0, 2, -sign),
        (2, 1, 0, -sign),
    ]
    .into_iter()
    .enumerate()
    {
        let pair = a[i] * b[j];
        let high = pair * c[k];
        terms[2 * n] = s * high;
        terms[2 * n + 1] = s * pair.mul_add(c[k], -high);
    }
    terms
}

fn represented_face_zero([a, b, c]: [Wide; 3], q: Wide) -> bool {
    let Some((i, j, area)) = [(0, 1), (1, 2), (2, 0)].into_iter().find_map(|(i, j)| {
        let area = represented_orientation(a, b, c, i, j);
        (area != 0).then_some((i, j, area))
    }) else {
        return false;
    };
    // A nonzero projected area and all three closed oriented half-planes
    // certify projected membership, but not membership of the plane itself.
    if ![(a, b), (b, c), (c, a)].into_iter().all(|(u, v)| {
        let side = represented_orientation(u, v, q, i, j);
        side == 0 || side == area
    }) {
        return false;
    }

    // det(b-a,c-a,q-a) = det(b,c,q) - det(a,c,q)
    //                     + det(a,b,q) - det(a,b,c).
    // Expand the homogeneous determinant without losing small coordinate
    // differences first. Twenty-four triple products, each represented by
    // its rounded high word and exact FMA residual, need at most 48 terms.
    let mut plane = [0.0; 48];
    for (n, terms) in [
        signed_determinant_terms(b, c, q, 1.0),
        signed_determinant_terms(a, c, q, -1.0),
        signed_determinant_terms(a, b, q, 1.0),
        signed_determinant_terms(a, b, c, -1.0),
    ]
    .into_iter()
    .enumerate()
    {
        plane[n * 12..(n + 1) * 12].copy_from_slice(&terms);
    }
    expansion_sign(plane) == 0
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

#[cfg(test)]
std::thread_local! {
    static R99_PROJECTION_COUNT: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };
}

fn closest_on_triangle(vertices: [Wide; 3], query: Wide) -> Option<Candidate> {
    #[cfg(test)]
    R99_PROJECTION_COUNT.with(|count| count.set(count.get() + 1));
    let [a, b, c] = vertices;
    let mut best: Option<Candidate> = None;
    let mut unresolved = [None; 4];
    let mut consider =
        |weights: Wide, squared_distance: f64, certificate: Option<bool>, slot: usize| {
            if certificate.is_none()
                && squared_distance == 0.0
                && weights.into_iter().all(|w| (0.0..=1.0).contains(&w))
            {
                unresolved[slot] = Some(weights);
            }
            if let Some(candidate) = Candidate::new(
                vertices,
                weights,
                query,
                squared_distance,
                certificate == Some(true),
            ) && best.is_none_or(|old| candidate.squared_distance < old.squared_distance)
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
        let (squared_distance, certificate) = if t > 0.0 && t < 1.0 {
            let normal = cross(sub(query, vertices[i]), edge);
            let distance = dot(normal, normal) / length_squared;
            (
                distance,
                if distance == 0.0 {
                    certified_segment_zero(vertices[i], vertices[j], query)
                } else {
                    Some(false)
                },
            )
        } else {
            let endpoint = if t == 0.0 { vertices[i] } else { vertices[j] };
            let delta = sub(query, endpoint);
            (dot(delta, delta), Some(query == endpoint))
        };
        consider(weights, squared_distance, certificate, i);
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
            if distance == 0.0 {
                certified_face_zero(vertices, query)
            } else {
                Some(false)
            },
            3,
        );
    }

    // Preserve any previously certified zero, including the old same-triangle
    // representative. Only unresolved zero candidates are eligible for the
    // exact represented-coordinate fallback, in the original boundary/face
    // order with their existing widened weights.
    if best.is_some_and(|old| old.squared_distance == 0.0) {
        return best;
    }
    for (slot, weights) in unresolved.into_iter().enumerate() {
        let Some(weights) = weights else {
            continue;
        };
        let certified = if slot == 3 {
            represented_face_zero(vertices, query)
        } else {
            represented_segment_zero(vertices[slot], vertices[(slot + 1) % 3], query)
        };
        if certified {
            return Candidate::new(vertices, weights, query, 0.0, true);
        }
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
    // A candidate that could pass the original filter has h <= limit
    // and lower <= h + 32 * EPSILON * max(h, 1). That padded function
    // is monotone on the admitted nonnegative squared distances, so a
    // strict failure at limit proves that no such candidate can pass.
    // Equality or an uncertain comparison keeps the original projection.
    if lower > limit + 32.0 * f64::EPSILON * limit.max(1.0) {
        return None;
    }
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
    /// arithmetic certificate. If the ordinary certificate is unresolved,
    /// a bounded exact expansion can certify membership of the represented
    /// f32 segment or nondegenerate triangle, without widening the cutoff.
    /// The existing widened candidate and rounded weights are still required;
    /// unresolved or inconsistent candidates are rejected. Ordinary projection
    /// is f64, not exact real arithmetic. A necessary box bound can skip
    /// projections that cannot pass the existing candidate filter; the
    /// original inclusive cutoff and tie rule are unchanged.
    /// Use [`MeshBvh`] for repeated queries.
    #[must_use]
    pub fn closest_surface_point(
        &self,
        point: Vec3,
        max_distance: f32,
    ) -> Option<MeshClosestPoint> {
        let (query, limit) = domain(point, max_distance)?;
        let mut best: Option<(usize, Candidate)> = None;
        for i in 0..self.triangle_count() {
            // Later triangles cannot replace an equal or closer earlier
            // candidate. Cap this probe by its widened squared distance,
            // without narrowing a candidate before choosing the winner.
            let candidate_limit =
                best.map_or(limit, |(_, old)| limit.min(old.squared_distance));
            if let Some(candidate) = closest_in_mesh(self, i, query, candidate_limit)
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
    /// It still transforms each triangle before any projection-bound rejection.
    /// Equal widened distances prefer the lower original triangle ordinal.
    /// It does not evaluate skinning, morph poses or renderer visibility.
    /// Shares the local-space methods' represented-coordinate zero certificate.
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
            let candidate_limit =
                best.map_or(limit, |(_, old)| limit.min(old.squared_distance));
            if let Some(candidate) = closest_in_positions(positions, query, candidate_limit)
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

#[cfg(test)]
#[path = "r99_closest_surface_pruning_tests.rs"]
mod r99_closest_surface_pruning_tests;
