use core::ops::Mul;

use crate::Vec3;

/// Quaternion in scalar-first order. Rotation operations normalize their inputs.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Quat {
    /// Scalar component.
    pub w: f32,
    /// X component.
    pub x: f32,
    /// Y component.
    pub y: f32,
    /// Z component.
    pub z: f32,
}

impl Default for Quat {
    fn default() -> Self {
        Self::IDENTITY
    }
}

impl Quat {
    /// Identity rotation.
    pub const IDENTITY: Self = Self::new(1.0, 0.0, 0.0, 0.0);

    /// Creates a quaternion. This does not normalize its input.
    #[must_use]
    pub const fn new(w: f32, x: f32, y: f32, z: f32) -> Self {
        Self { w, x, y, z }
    }

    /// Creates a rotation from an axis and angle in radians.
    #[must_use]
    pub fn from_axis_angle(axis: Vec3, angle: f32) -> Option<Self> {
        if !angle.is_finite() {
            return None;
        }
        let axis = axis.try_normalize()?;
        let half_angle = angle * 0.5;
        let sine = half_angle.sin();
        Some(Self::new(
            half_angle.cos(),
            axis.x * sine,
            axis.y * sine,
            axis.z * sine,
        ))
    }

    /// Normalizes this quaternion, returning `None` for invalid length.
    #[must_use]
    pub fn try_normalize(self) -> Option<Self> {
        let squared = self.dot(self);
        if squared.is_normal() {
            return Some(self.scaled(1.0 / squared.sqrt()));
        }
        let scale = self
            .w
            .abs()
            .max(self.x.abs())
            .max(self.y.abs())
            .max(self.z.abs());
        if scale == 0.0 || !scale.is_finite() || squared.is_nan() {
            return None;
        }
        let unit_range = Self::new(
            self.w / scale,
            self.x / scale,
            self.y / scale,
            self.z / scale,
        );
        Some(unit_range.scaled(1.0 / unit_range.dot(unit_range).sqrt()))
    }

    /// Four-component dot product.
    #[must_use]
    pub fn dot(self, rhs: Self) -> f32 {
        self.w * rhs.w + self.x * rhs.x + self.y * rhs.y + self.z * rhs.z
    }

    fn scaled(self, factor: f32) -> Self {
        Self::new(
            self.w * factor,
            self.x * factor,
            self.y * factor,
            self.z * factor,
        )
    }

    /// Spherical interpolation along the shortest rotation arc.
    /// Returns `None` for invalid rotations or a fraction outside [0, 1].
    #[must_use]
    pub fn slerp(self, rhs: Self, t: f32) -> Option<Self> {
        if !(0.0..=1.0).contains(&t) {
            return None;
        }
        let a = self.try_normalize()?;
        let mut b = rhs.try_normalize()?;
        let mut cosine = a.dot(b);
        if cosine < 0.0 {
            b = b.scaled(-1.0);
            cosine = -cosine;
        }
        let (first, second) = if cosine > 0.9995 {
            (1.0 - t, t)
        } else {
            let angle = cosine.acos();
            let denominator = angle.sin();
            (
                ((1.0 - t) * angle).sin() / denominator,
                (t * angle).sin() / denominator,
            )
        };
        let a = a.scaled(first);
        let b = b.scaled(second);
        Self::new(a.w + b.w, a.x + b.x, a.y + b.y, a.z + b.z).try_normalize()
    }

    /// Constructs a rotation from the columns of a right-handed orthonormal basis.
    /// Rejects reflection, shear and non-unit axes outside a 1e-5 tolerance.
    #[must_use]
    pub fn from_basis(x: Vec3, y: Vec3, z: Vec3) -> Option<Self> {
        const TOLERANCE: f32 = 1e-5;
        if [x, y, z]
            .iter()
            .any(|v| !v.is_finite() || (v.length_squared() - 1.0).abs() > TOLERANCE)
            || x.dot(y).abs() > TOLERANCE
            || x.dot(z).abs() > TOLERANCE
            || y.dot(z).abs() > TOLERANCE
            || x.cross(y).dot(z) <= 0.0
        {
            return None;
        }
        // Select a large diagonal term to avoid division near a half-turn.
        let trace = x.x + y.y + z.z;
        let q = if trace > 0.0 {
            Self::new(1.0 + trace, y.z - z.y, z.x - x.z, x.y - y.x)
        } else if x.x >= y.y && x.x >= z.z {
            Self::new(y.z - z.y, 1.0 + x.x - y.y - z.z, y.x + x.y, z.x + x.z)
        } else if y.y >= z.z {
            Self::new(z.x - x.z, y.x + x.y, 1.0 + y.y - x.x - z.z, z.y + y.z)
        } else {
            Self::new(x.y - y.x, z.x + x.z, z.y + y.z, 1.0 + z.z - x.x - y.y)
        };
        q.try_normalize()
    }

    /// Rotates a vector by this quaternion. The quaternion is normalized first.
    ///
    /// Preserves the ordinary finite result. If it fails for finite inputs,
    /// retries only when the represented rotation coefficients, products and
    /// row sums are certified exact in f64 and the narrowed vector is finite.
    #[must_use]
    pub fn rotate_vec3(self, vector: Vec3) -> Option<Vec3> {
        let quaternion = self.try_normalize()?;
        let axis = Vec3::new(quaternion.x, quaternion.y, quaternion.z);
        let twice_cross = axis.cross(vector) * 2.0;
        let result = vector + twice_cross * quaternion.w + axis.cross(twice_cross);
        result
            .is_finite()
            .then_some(result)
            .or_else(|| certified_rotation(quaternion, vector))
    }
}

fn certified_rotation(quaternion: Quat, vector: Vec3) -> Option<Vec3> {
    let [w, x, y, z] = [quaternion.w, quaternion.x, quaternion.y, quaternion.z].map(f64::from);
    if !vector.is_finite() || ![w, x, y, z].into_iter().all(f64::is_finite) {
        return None;
    }

    // Expand the existing cross-product expression for the already normalized
    // represented quaternion. Products of two finite f32 components, including
    // the factor of two, are exact in f64.
    let (xx, yy, zz) = (2.0 * x * x, 2.0 * y * y, 2.0 * z * z);
    let (xy, xz, yz) = (2.0 * x * y, 2.0 * x * z, 2.0 * y * z);
    let (wx, wy, wz) = (2.0 * w * x, 2.0 * w * y, 2.0 * w * z);
    let rows = [
        [
            certified_rotation_sum([1.0, -yy, -zz])?,
            certified_rotation_sum([xy, -wz])?,
            certified_rotation_sum([xz, wy])?,
        ],
        [
            certified_rotation_sum([xy, wz])?,
            certified_rotation_sum([1.0, -xx, -zz])?,
            certified_rotation_sum([yz, -wx])?,
        ],
        [
            certified_rotation_sum([xz, -wy])?,
            certified_rotation_sum([yz, wx])?,
            certified_rotation_sum([1.0, -xx, -yy])?,
        ],
    ];
    let vector = [vector.x, vector.y, vector.z].map(f64::from);
    let row = |coefficients: [f64; 3]| {
        let mut terms = [0.0; 3];
        for ((term, coefficient), component) in terms.iter_mut().zip(coefficients).zip(vector) {
            let product = coefficient * component;
            // The finite represented input exponent range leaves room for
            // the exact product residual in f64. Reject any lost product.
            if !product.is_finite() || coefficient.mul_add(component, -product) != 0.0 {
                return None;
            }
            *term = product;
        }
        certified_rotation_sum(terms)
    };
    let result = Vec3::new(
        row(rows[0])? as f32,
        row(rows[1])? as f32,
        row(rows[2])? as f32,
    );
    result.is_finite().then_some(result)
}

// Error-free TwoSum for the bounded represented products and their residuals.
fn rotation_two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let error = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, error)
}

fn certified_rotation_sum<const N: usize>(terms: [f64; N]) -> Option<f64> {
    let (mut high, mut low) = (0.0, 0.0);
    for term in terms {
        let (sum, error) = rotation_two_sum(high, term);
        let (residual, secondary) = rotation_two_sum(low, error);
        if secondary != 0.0 {
            return None;
        }
        high = sum;
        low = residual;
    }
    let (sum, remainder) = rotation_two_sum(high, low);
    (remainder == 0.0 && sum.is_finite()).then_some(sum)
}

impl Mul for Quat {
    type Output = Self;

    fn mul(self, rhs: Self) -> Self {
        Self::new(
            self.w * rhs.w - self.x * rhs.x - self.y * rhs.y - self.z * rhs.z,
            self.w * rhs.x + self.x * rhs.w + self.y * rhs.z - self.z * rhs.y,
            self.w * rhs.y - self.x * rhs.z + self.y * rhs.w + self.z * rhs.x,
            self.w * rhs.z + self.x * rhs.y - self.y * rhs.x + self.z * rhs.w,
        )
    }
}

#[cfg(test)]
mod tests {
    use super::Quat;
    use crate::Vec3;

    #[test]
    fn rejects_non_finite_axis_angle() {
        assert!(Quat::from_axis_angle(Vec3::Z, f32::NAN).is_none());
    }

    #[test]
    fn quarter_turn_about_z_maps_x_to_y() {
        let rotation = Quat::from_axis_angle(Vec3::Z, core::f32::consts::FRAC_PI_2).unwrap();
        let rotated = rotation.rotate_vec3(Vec3::X).unwrap();

        assert!(rotated.x.abs() < 1.0e-6);
        assert!((rotated.y - 1.0).abs() < 1.0e-6);
        assert!(rotated.z.abs() < 1.0e-6);
    }
}
