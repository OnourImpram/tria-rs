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
    #[must_use]
    pub fn rotate_vec3(self, vector: Vec3) -> Option<Vec3> {
        let quaternion = self.try_normalize()?;
        let axis = Vec3::new(quaternion.x, quaternion.y, quaternion.z);
        let twice_cross = axis.cross(vector) * 2.0;
        let result = vector + twice_cross * quaternion.w + axis.cross(twice_cross);
        result.is_finite().then_some(result)
    }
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
