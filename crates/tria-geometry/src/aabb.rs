use tria_math::{Mat4, Vec3};

/// Axis-aligned bounding box.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Aabb {
    min: Vec3,
    max: Vec3,
}

impl Aabb {
    /// Creates bounds when all components are finite and min is no greater than max.
    #[must_use]
    pub fn new(min: Vec3, max: Vec3) -> Option<Self> {
        let components = [min.x, min.y, min.z, max.x, max.y, max.z];
        let finite = components.iter().all(|value| value.is_finite());
        let ordered = min.x <= max.x && min.y <= max.y && min.z <= max.z;

        if finite && ordered {
            Some(Self { min, max })
        } else {
            None
        }
    }

    /// Tight enclosing box after an affine transform. Projective transforms
    /// require clipping and are rejected. Invalid corner results return `None`.
    #[must_use]
    pub fn transformed(self, world: Mat4) -> Option<Self> {
        if !world.is_affine() {
            return None;
        }
        // `Mat4::transform_point` for the eight corners with each product made once, and
        // without the division: W of an affine matrix is exactly 1 for a finite point. The
        // sums keep their order, so every bit of the result stays the same.
        let e = world.elements;
        let column = |i: usize, value: f32| [e[i] * value, e[i + 1] * value, e[i + 2] * value];
        let xs = [column(0, self.min.x), column(0, self.max.x)];
        let ys = [column(4, self.min.y), column(4, self.max.y)];
        let zs = [column(8, self.min.z), column(8, self.max.z)];
        let mut min = [f32::INFINITY; 3];
        let mut max = [f32::NEG_INFINITY; 3];
        for x in xs {
            for y in ys {
                for z in zs {
                    for i in 0..3 {
                        let value = x[i] + y[i] + z[i] + e[12 + i];
                        if !value.is_finite() {
                            return None;
                        }
                        if value < min[i] {
                            min[i] = value;
                        }
                        if value > max[i] {
                            max[i] = value;
                        }
                    }
                }
            }
        }
        let [min, max] = [min, max].map(|[x, y, z]| Vec3::new(x, y, z));
        Self::new(min, max)
    }

    /// Minimum corner.
    #[must_use]
    pub const fn min(self) -> Vec3 {
        self.min
    }

    /// Maximum corner.
    #[must_use]
    pub const fn max(self) -> Vec3 {
        self.max
    }

    /// Center point.
    #[must_use]
    pub fn center(self) -> Vec3 {
        self.min * 0.5 + self.max * 0.5
    }

    /// Half extents.
    #[must_use]
    pub fn half_extents(self) -> Vec3 {
        self.max * 0.5 - self.min * 0.5
    }

    /// Surface area.
    #[must_use]
    pub fn surface_area(self) -> f32 {
        let extent = self.max - self.min;
        2.0 * (extent.x * extent.y + extent.y * extent.z + extent.z * extent.x)
    }

    /// Whether a point lies inside or on the box.
    #[must_use]
    pub fn contains(self, point: Vec3) -> bool {
        point.x >= self.min.x
            && point.x <= self.max.x
            && point.y >= self.min.y
            && point.y <= self.max.y
            && point.z >= self.min.z
            && point.z <= self.max.z
    }

    /// Whether the boxes share at least one point.
    #[must_use]
    pub fn touches(self, other: Self) -> bool {
        let below = |a: Vec3, b: Vec3| a.x <= b.x && a.y <= b.y && a.z <= b.z;
        below(self.min, other.max) && below(other.min, self.max)
    }

    /// Union of two boxes.
    #[must_use]
    pub fn union(self, other: Self) -> Self {
        Self {
            min: Vec3::new(
                self.min.x.min(other.min.x),
                self.min.y.min(other.min.y),
                self.min.z.min(other.min.z),
            ),
            max: Vec3::new(
                self.max.x.max(other.max.x),
                self.max.y.max(other.max.y),
                self.max.z.max(other.max.z),
            ),
        }
    }

    /// Intersection, or `None` when the boxes are disjoint.
    #[must_use]
    pub fn intersection(self, other: Self) -> Option<Self> {
        let min = Vec3::new(
            self.min.x.max(other.min.x),
            self.min.y.max(other.min.y),
            self.min.z.max(other.min.z),
        );
        let max = Vec3::new(
            self.max.x.min(other.max.x),
            self.max.y.min(other.max.y),
            self.max.z.min(other.max.z),
        );
        Self::new(min, max)
    }
}

#[cfg(test)]
mod tests {
    use super::Aabb;
    use tria_math::{Mat4, Vec3};

    #[test]
    fn intersection_and_union() {
        let a = Aabb::new(Vec3::ZERO, Vec3::new(2.0, 2.0, 2.0)).unwrap();
        let b = Aabb::new(Vec3::ONE, Vec3::new(3.0, 3.0, 3.0)).unwrap();

        assert_eq!(a.intersection(b).unwrap().max(), Vec3::new(2.0, 2.0, 2.0));
        assert_eq!(a.union(b).max(), Vec3::new(3.0, 3.0, 3.0));
    }

    #[test]
    fn rejects_inverted_bounds() {
        assert!(Aabb::new(Vec3::X, Vec3::ZERO).is_none());
    }

    #[test]
    fn transformed_box_matches_the_eight_transformed_corners() {
        let mut seed = 7_u32;
        let mut next = |scale: f32| {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (seed >> 8) as f32 / 16_777_216.0 * 2.0 * scale - scale
        };
        for round in 0..2000 {
            let scale = [1.0, 1e-20, 3e4, 2e38][round % 4];
            let corners = [0; 2].map(|_| Vec3::new(next(3.0), next(3.0), next(3.0)));
            let [a, b] = corners;
            let bounds = Aabb::new(a.min(b), a.max(b)).unwrap();
            let mut world = Mat4::IDENTITY;
            for i in [0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14] {
                world.elements[i] = next(scale);
            }
            let mut expected = Some((Vec3::ONE * f32::INFINITY, Vec3::ONE * f32::NEG_INFINITY));
            for i in 0..8 {
                let pick = |bit: usize, low: f32, high: f32| if i & bit == 0 { low } else { high };
                let corner = Vec3::new(
                    pick(1, bounds.min.x, bounds.max.x),
                    pick(2, bounds.min.y, bounds.max.y),
                    pick(4, bounds.min.z, bounds.max.z),
                );
                expected = expected
                    .zip(world.transform_point(corner))
                    .map(|((low, high), p)| (low.min(p), high.max(p)));
            }
            let expected = expected.and_then(|(low, high)| Aabb::new(low, high));
            assert_eq!(bounds.transformed(world), expected, "round {round}");
        }
        let unit = Aabb::new(Vec3::ZERO, Vec3::ONE).unwrap();
        let mut projective = Mat4::IDENTITY;
        projective.elements[3] = 0.5;
        assert!(unit.transformed(projective).is_none());
    }
}
