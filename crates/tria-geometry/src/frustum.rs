use tria_math::{Mat4, Vec3};

use crate::Aabb;

/// Six inward-facing clipping half-spaces for WebGPU clip coordinates.
/// Use this for conservative CPU culling, before projecting an object's vertices.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Frustum {
    planes: [[f64; 4]; 6],
}

/// Classification used only by the geometric triangle hierarchy.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum TriangleBoundsRelation {
    Outside,
    Uncertain,
    StrictlyInside,
}

impl Frustum {
    /// Extracts the half-spaces −w ≤ x,y ≤ w and 0 ≤ z ≤ w.
    /// A singular or non-finite view-projection matrix is rejected.
    #[must_use]
    pub fn from_view_projection(matrix: Mat4) -> Option<Self> {
        matrix.inverse()?;
        let rows = matrix.transpose().elements.map(f64::from);
        let plane = |a: usize, b: usize, scale: f64| {
            core::array::from_fn(|i| rows[a * 4 + i] + scale * rows[b * 4 + i])
        };
        Some(Self {
            planes: [
                plane(3, 0, 1.0),
                plane(3, 0, -1.0),
                plane(3, 1, 1.0),
                plane(3, 1, -1.0),
                plane(2, 2, 0.0),
                plane(3, 2, -1.0),
            ],
        })
    }

    /// A conservative six-plane test. Returns false when a plane separates
    /// the entire box from the frustum. Corner false positives are possible.
    #[must_use]
    pub fn intersects_aabb(self, bounds: Aabb) -> bool {
        let min = bounds.min().to_array().map(f64::from);
        let max = bounds.max().to_array().map(f64::from);
        self.planes.iter().all(|plane| {
            let mut support = plane[3];
            let mut magnitude = plane[3].abs();
            for axis in 0..3 {
                let v = if plane[axis] >= 0.0 {
                    max[axis]
                } else {
                    min[axis]
                };
                let term = plane[axis] * v;
                support += term;
                magnitude += term.abs();
            }
            support >= -8.0 * f64::from(f32::EPSILON) * magnitude
        })
    }

    /// Tests the closed geometric triangle against this frustum's six stored
    /// clipping half-spaces. An edge crossing or a boundary touch counts even
    /// when no triangle vertex is contained. Degenerate point and segment
    /// triangles follow the same closed-hull rule; nonfinite vertices are
    /// rejected.
    ///
    /// Clips a convex polygon in f64, retaining a small outward allowance for
    /// roundoff based on the whole represented triangle. Near numerical
    /// uncertainty this is conservative, not an exact-arithmetic promise for
    /// arbitrary coordinate scales. Unlike [`Self::intersects_aabb`], this
    /// tests the entire triangle rather than only its box.
    #[must_use]
    pub fn intersects_triangle(self, triangle: [Vec3; 3]) -> bool {
        if triangle.iter().any(|v| !v.is_finite()) {
            return false;
        }
        let [a, b, c] = triangle;
        let bounds =
            Aabb::new(a.min(b).min(c), a.max(b).max(c)).expect("finite ordered triangle bounds");
        // Check every plane's bound with the same conservative candidate
        // tolerance as the BVH before any uncertain clipping fallback. A
        // provably separating plane is decisive even when a different plane
        // produces an untrusted intermediate. Compute each constant narrow
        // margin once over the original triangle, not separately per vertex.
        let mut margins = [0.0; 6];
        for (&plane, margin) in self.planes.iter().zip(&mut margins) {
            let (support, magnitude) = wide_support(plane, bounds);
            if !triangle_support_possible(support, magnitude) {
                return false;
            }
            *margin = TRIANGLE_CLIP_ALLOWANCE * magnitude + f64::MIN_POSITIVE;
        }
        // A convex triangle clipped by six planes has at most nine distinct
        // vertices. Leave spare slots for roundoff; an unexpected excess or
        // nonfinite intermediate must retain, not falsely reject, geometry.
        let mut polygon = [[0.0_f64; 3]; 12];
        polygon[..3].copy_from_slice(&triangle.map(|v| v.to_array().map(f64::from)));
        let mut scratch = polygon;
        let mut count = 3;
        for (plane, margin) in self.planes.into_iter().zip(margins) {
            let signed = |v: [f64; 3]| {
                plane[3] + plane[0] * v[0] + plane[1] * v[1] + plane[2] * v[2] + margin
            };
            let mut previous = polygon[count - 1];
            let mut previous_distance = signed(previous);
            if !previous_distance.is_finite() {
                return true;
            }
            let mut next = 0;
            for &current in &polygon[..count] {
                let distance = signed(current);
                if !distance.is_finite() {
                    return true;
                }
                // On the retained side includes the boundary. Interpolate
                // the actual same expanded half-space on a crossing edge.
                if (distance < 0.0) != (previous_distance < 0.0) {
                    let t = previous_distance / (previous_distance - distance);
                    if !t.is_finite() {
                        return true;
                    }
                    let t = t.clamp(0.0, 1.0);
                    let intersection =
                        std::array::from_fn(|i| previous[i] + t * (current[i] - previous[i]));
                    if !push_distinct(&mut scratch, &mut next, intersection) {
                        return true;
                    }
                }
                if distance >= 0.0 && !push_distinct(&mut scratch, &mut next, current) {
                    return true;
                }
                previous = current;
                previous_distance = distance;
            }
            if next == 0 {
                return false;
            }
            if next > 1 && scratch[0] == scratch[next - 1] {
                next -= 1;
            }
            count = next;
            std::mem::swap(&mut polygon, &mut scratch);
        }
        true
    }

    /// Classifies a triangle-hierarchy node without changing the narrow
    /// triangle predicate. Separation uses exactly the original conservative
    /// upper-support test. Admission requires a strictly positive lower
    /// support on every plane beyond the wider whole-box arithmetic allowance.
    pub(crate) fn classify_triangle_bounds(self, bounds: Aabb) -> TriangleBoundsRelation {
        let mut strictly_inside = true;
        for plane in self.planes {
            let (support, magnitude) = wide_support(plane, bounds);
            if !triangle_support_possible(support, magnitude) {
                return TriangleBoundsRelation::Outside;
            }
            if strictly_inside {
                let lower = minimum_support(plane, bounds);
                let allowance = 2.0 * TRIANGLE_CLIP_ALLOWANCE * magnitude + f64::MIN_POSITIVE;
                strictly_inside = support.is_finite()
                    && lower.is_finite()
                    && allowance.is_finite()
                    && lower > allowance;
            }
            // A failed inclusion proof must not hide a later decisive
            // separation. Continue the original upper-support checks.
        }
        if strictly_inside {
            TriangleBoundsRelation::StrictlyInside
        } else {
            TriangleBoundsRelation::Uncertain
        }
    }

    /// Includes points on the clip boundary to floating-point tolerance.
    #[must_use]
    pub fn contains(self, point: Vec3) -> bool {
        Aabb::new(point, point).is_some_and(|bounds| self.intersects_aabb(bounds))
    }
}

// The stored planes are already f64. Bound roundoff over represented finite
// coordinates rather than assigning a world-scale epsilon or inheriting the
// legacy raster-oriented f32 AABB tolerance.
const TRIANGLE_CLIP_ALLOWANCE: f64 = 64.0 * f64::EPSILON;

/// Upper support and maximum absolute term magnitude over a whole AABB.
/// The latter is monotone for enclosing boxes even when the support corner
/// is very close to the clipping plane.
fn wide_support(plane: [f64; 4], bounds: Aabb) -> (f64, f64) {
    let min = bounds.min().to_array().map(f64::from);
    let max = bounds.max().to_array().map(f64::from);
    let mut support = plane[3];
    let mut magnitude = plane[3].abs();
    for i in 0..3 {
        let v = if plane[i] >= 0.0 { max[i] } else { min[i] };
        support += plane[i] * v;
        magnitude += plane[i].abs() * min[i].abs().max(max[i].abs());
    }
    (support, magnitude)
}

// The minimizing corner bounds the represented signed distance from below.
// Keep the same multiplication/addition order as intersects_triangle. The
// full-box magnitude from wide_support bounds the contained triangle's
// uncertainty; the strict two-sided traversal allowance declines cancellation
// or tangency rather than treating an uncertain vertex as proved interior.
fn minimum_support(plane: [f64; 4], bounds: Aabb) -> f64 {
    let min = bounds.min().to_array().map(f64::from);
    let max = bounds.max().to_array().map(f64::from);
    let mut support = plane[3];
    for i in 0..3 {
        let v = if plane[i] >= 0.0 { min[i] } else { max[i] };
        support += plane[i] * v;
    }
    support
}

fn triangle_support_possible(support: f64, magnitude: f64) -> bool {
    let allowance = 2.0 * TRIANGLE_CLIP_ALLOWANCE * magnitude + f64::MIN_POSITIVE;
    !support.is_finite() || !allowance.is_finite() || support >= -allowance
}

fn push_distinct(buffer: &mut [[f64; 3]; 12], count: &mut usize, point: [f64; 3]) -> bool {
    if !point.iter().all(|v| v.is_finite()) {
        return false;
    }
    if *count != 0 && buffer[*count - 1] == point {
        return true;
    }
    let Some(slot) = buffer.get_mut(*count) else {
        return false;
    };
    *slot = point;
    *count += 1;
    true
}
