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
        let mut min = Vec3::ONE * f32::INFINITY;
        let mut max = Vec3::ONE * f32::NEG_INFINITY;
        for x in [self.min.x, self.max.x] {
            for y in [self.min.y, self.max.y] {
                for z in [self.min.z, self.max.z] {
                    let point = world.transform_point(Vec3::new(x, y, z))?;
                    min = min.min(point);
                    max = max.max(point);
                }
            }
        }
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

    /// Center point. Widens before halving when an endpoint half can underflow.
    #[must_use]
    pub fn center(self) -> Vec3 {
        let midpoint = |lo: f32, hi: f32| {
            let (a, b) = (lo * 0.5, hi * 0.5);
            if (a.is_normal() || lo == 0.0) && (b.is_normal() || hi == 0.0) {
                a + b
            } else {
                ((f64::from(lo) + f64::from(hi)) * 0.5) as f32
            }
        };
        Vec3::new(
            midpoint(self.min.x, self.max.x),
            midpoint(self.min.y, self.max.y),
            midpoint(self.min.z, self.max.z),
        )
    }

    /// Half extents. Widens before halving when an endpoint half can underflow.
    #[must_use]
    pub fn half_extents(self) -> Vec3 {
        let half_extent = |lo: f32, hi: f32| {
            let (a, b) = (lo * 0.5, hi * 0.5);
            if (a.is_normal() || lo == 0.0) && (b.is_normal() || hi == 0.0) {
                b - a
            } else {
                ((f64::from(hi) - f64::from(lo)) * 0.5) as f32
            }
        };
        Vec3::new(
            half_extent(self.min.x, self.max.x),
            half_extent(self.min.y, self.max.y),
            half_extent(self.min.z, self.max.z),
        )
    }

    /// Surface area. Preserves ordinary finite arithmetic, widening when
    /// a face product can underflow or an intermediate can overflow.
    /// An area beyond the f32 rounding range returns positive infinity.
    #[must_use]
    pub fn surface_area(self) -> f32 {
        let extent = self.max - self.min;
        let (x, y, z) = (extent.x, extent.y, extent.z);
        let (xy, yz, zx) = (x * y, y * z, z * x);
        let area = 2.0 * (xy + yz + zx);
        let normal_or_zero = |product: f32, a: f32, b: f32| {
            product.is_normal() || (product == 0.0 && (a == 0.0 || b == 0.0))
        };
        if area.is_finite()
            && normal_or_zero(xy, x, y)
            && normal_or_zero(yz, y, z)
            && normal_or_zero(zx, z, x)
        {
            return area;
        }

        // The represented f32 endpoints and their products have ample
        // exponent headroom in f64. Widen before taking the differences.
        let lo = self.min.to_array().map(f64::from);
        let hi = self.max.to_array().map(f64::from);
        let [x, y, z] = std::array::from_fn(|i| hi[i] - lo[i]);
        (2.0 * (x * y + y * z + z * x)) as f32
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
    use tria_math::Vec3;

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
}
