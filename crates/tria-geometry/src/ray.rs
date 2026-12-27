use tria_math::Vec3;

use crate::Aabb;

/// Ray represented by an origin and normalized direction.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ray {
    origin: Vec3,
    direction: Vec3,
}

/// Ray/AABB intersection interval in world-distance units.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RayHit {
    /// Entry distance (zero when the origin is inside).
    pub near: f32,
    /// Exit distance.
    pub far: f32,
}

/// Intersection between a ray and a triangle.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RayTriangleHit {
    /// Distance from the ray origin, rounded to f32.
    pub distance: f32,
    /// Barycentric weights in vertex order `(a, b, c)`.
    pub barycentric: [f32; 3],
    /// Intersection point, narrowed separately from the internal ray parameter.
    /// It need not equal `Ray::at(distance)` after distance rounding.
    pub position: Vec3,
}

impl Ray {
    /// Creates a ray, rejecting invalid origin or zero/non-finite direction.
    #[must_use]
    pub fn new(origin: Vec3, direction: Vec3) -> Option<Self> {
        let finite_origin = [origin.x, origin.y, origin.z]
            .iter()
            .all(|component| component.is_finite());
        if !finite_origin {
            return None;
        }

        Some(Self {
            origin,
            direction: direction.try_normalize()?,
        })
    }

    /// Origin.
    #[must_use]
    pub const fn origin(self) -> Vec3 {
        self.origin
    }

    /// Unit direction.
    #[must_use]
    pub const fn direction(self) -> Vec3 {
        self.direction
    }

    /// Point at parameter distance `t`.
    #[must_use]
    pub fn at(self, t: f32) -> Vec3 {
        self.origin + self.direction * t
    }

    /// Double-sided triangle intersection in ray-aligned coordinates.
    ///
    /// The dominant axis defines a shear that projects the ray to the origin.
    /// Oppositely oriented shared edges evaluate the same products, reducing
    /// cracks. Double precision avoids an absolute epsilon that would discard
    /// small triangles. Parallel, degenerate and behind-origin hits are excluded.
    #[must_use]
    pub fn intersect_triangle(self, a: Vec3, b: Vec3, c: Vec3) -> Option<RayTriangleHit> {
        self.intersect_triangle_wide(a, b, c).map(|(_, hit)| hit)
    }

    // Keep the represented shear, edge and parameter tests. Mesh
    // queries must rank its internal parameter before narrowing the payload.
    pub(crate) fn intersect_triangle_wide(
        self,
        a: Vec3,
        b: Vec3,
        c: Vec3,
    ) -> Option<(f64, RayTriangleHit)> {
        let direction = self.direction.to_array().map(f64::from);
        let origin = self.origin.to_array().map(f64::from);
        let mut z = 0;
        if direction[1].abs() > direction[z].abs() {
            z = 1;
        }
        if direction[2].abs() > direction[z].abs() {
            z = 2;
        }
        let x = (z + 1) % 3;
        let y = (z + 2) % 3;
        let project = |p: Vec3| {
            let p = p.to_array().map(f64::from);
            let t = (p[z] - origin[z]) / direction[z];
            [
                p[x] - origin[x] - t * direction[x],
                p[y] - origin[y] - t * direction[y],
                t,
            ]
        };
        let [a, b, c] = [a, b, c].map(project);
        let edge = |p: [f64; 3], q: [f64; 3]| p[0] * q[1] - p[1] * q[0];
        let weights = [edge(b, c), edge(c, a), edge(a, b)];
        if weights.iter().any(|&w| w < 0.0) && weights.iter().any(|&w| w > 0.0) {
            return None;
        }
        let denominator = weights.iter().sum::<f64>();
        if denominator == 0.0 || !denominator.is_finite() {
            return None;
        }
        let t = (weights[0] * a[2] + weights[1] * b[2] + weights[2] * c[2]) / denominator;
        if t < 0.0 || !(t as f32).is_finite() {
            return None;
        }
        let distance = t as f32;
        // Do not reconstruct a surface point from a rounded public distance:
        // distinct layers can have the same distance word. The represented
        // origin, direction and already-computed parameter are widened here.
        let position = Vec3::new(
            (origin[0] + direction[0] * t) as f32,
            (origin[1] + direction[1] * t) as f32,
            (origin[2] + direction[2] * t) as f32,
        );
        position.is_finite().then_some((
            t,
            RayTriangleHit {
                distance,
                barycentric: weights.map(|v| (v / denominator) as f32),
                position,
            },
        ))
    }

    /// Slab-method intersection with an AABB. Exact zero directions use a
    /// parallel slab check. A small nonzero slope can still reach a distant box.
    #[must_use]
    pub fn intersect_aabb(self, bounds: Aabb) -> Option<RayHit> {
        self.intersect_aabb_wide(bounds).map(|(near, far)| RayHit {
            near: near as f32,
            far: far.min(f64::from(f32::MAX)) as f32,
        })
    }

    // Same slab admission as the public interval, but not rounded to f32
    // for the private nearest-triangle traversal.
    pub(crate) fn intersect_aabb_wide(self, bounds: Aabb) -> Option<(f64, f64)> {
        self.intersect_aabb_interval(bounds)
            .filter(|(near, _)| *near <= f64::from(f32::MAX))
    }

    // Only the per-triangle calculation decides distance admission for
    // all-hit queries. Its represented weighting can round differently
    // from the slab entry, even at the f32 overflow midpoint.
    // Keep the original public/nearest slab admission separate.
    pub(crate) fn may_intersect_triangle_bounds(self, bounds: Aabb) -> bool {
        self.intersect_aabb_interval(bounds).is_some()
    }

    fn intersect_aabb_interval(self, bounds: Aabb) -> Option<(f64, f64)> {
        let origin = self.origin.to_array().map(f64::from);
        let direction = self.direction.to_array().map(f64::from);
        let min = bounds.min().to_array().map(f64::from);
        let max = bounds.max().to_array().map(f64::from);
        let (mut near, mut far) = (0.0_f64, f64::INFINITY);
        for axis in 0..3 {
            if direction[axis] == 0.0 {
                if origin[axis] < min[axis] || origin[axis] > max[axis] {
                    return None;
                }
            } else {
                let t0 = (min[axis] - origin[axis]) / direction[axis];
                let t1 = (max[axis] - origin[axis]) / direction[axis];
                near = near.max(t0.min(t1));
                far = far.min(t0.max(t1));
                if near > far {
                    return None;
                }
            }
        }
        Some((near, far))
    }
}

#[cfg(test)]
mod tests {
    use super::Ray;
    use crate::Aabb;
    use tria_math::Vec3;

    #[test]
    fn ray_hits_bounds() {
        let bounds = Aabb::new(Vec3::ZERO, Vec3::new(2.0, 2.0, 2.0)).unwrap();
        let ray = Ray::new(Vec3::new(-2.0, 1.0, 1.0), Vec3::X).unwrap();
        let hit = ray.intersect_aabb(bounds).unwrap();

        assert!((hit.near - 2.0).abs() < 1.0e-6);
        assert!((hit.far - 4.0).abs() < 1.0e-6);
    }

    #[test]
    fn ray_intersects_triangle_and_returns_barycentric_coordinates() {
        let ray = Ray::new(Vec3::new(0.25, 0.25, 1.0), -Vec3::Z).unwrap();
        let hit = ray
            .intersect_triangle(Vec3::ZERO, Vec3::X, Vec3::Y)
            .unwrap();

        assert!((hit.distance - 1.0).abs() < 1.0e-6);
        assert!((hit.barycentric[0] - 0.5).abs() < 1.0e-6);
        assert!((hit.barycentric[1] - 0.25).abs() < 1.0e-6);
        assert!((hit.barycentric[2] - 0.25).abs() < 1.0e-6);
        assert_eq!(hit.position, Vec3::new(0.25, 0.25, 0.0));
    }

    #[test]
    fn rejects_triangle_behind_ray_and_degenerate_triangle() {
        let ray = Ray::new(Vec3::new(0.25, 0.25, 1.0), Vec3::Z).unwrap();
        assert!(
            ray.intersect_triangle(Vec3::ZERO, Vec3::X, Vec3::Y)
                .is_none()
        );
        assert!(
            ray.intersect_triangle(Vec3::ZERO, Vec3::ZERO, Vec3::ZERO)
                .is_none()
        );
    }

    #[test]
    fn handles_parallel_slabs_and_misses_behind_the_ray() {
        let bounds = Aabb::new(Vec3::ZERO, Vec3::ONE).unwrap();
        let parallel_ray = Ray::new(Vec3::new(0.5, -1.0, 0.5), Vec3::Y).unwrap();
        let backwards_ray = Ray::new(Vec3::new(-2.0, 0.5, 0.5), -Vec3::X).unwrap();

        assert!(parallel_ray.intersect_aabb(bounds).is_some());
        assert!(backwards_ray.intersect_aabb(bounds).is_none());
    }
}
