//! Intrinsic Euler angles with all six rotation orders.

use crate::{Mat3, MathError, Quat, Vec3};

/// Intrinsic rotation order for [`Euler`].
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub enum EulerOrder {
    /// X then Y then Z.
    #[default]
    XYZ,
    /// Y then X then Z.
    YXZ,
    /// Z then X then Y.
    ZXY,
    /// Z then Y then X.
    ZYX,
    /// Y then Z then X.
    YZX,
    /// X then Z then Y.
    XZY,
}

/// Intrinsic Euler angles in radians with an explicit [`EulerOrder`].
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct Euler {
    /// Rotation around X in radians.
    pub x: f32,
    /// Rotation around Y in radians.
    pub y: f32,
    /// Rotation around Z in radians.
    pub z: f32,
    /// Application order.
    pub order: EulerOrder,
}

impl Euler {
    /// Creates Euler angles in radians.
    #[must_use]
    #[inline]
    pub const fn new(x: f32, y: f32, z: f32, order: EulerOrder) -> Self {
        Self { x, y, z, order }
    }

    /// Checked constructor rejecting non-finite angles.
    pub fn try_new(x: f32, y: f32, z: f32, order: EulerOrder) -> Result<Self, MathError> {
        if !(x.is_finite() && y.is_finite() && z.is_finite()) {
            return Err(MathError::NonFiniteInput {
                context: "Euler::try_new",
            });
        }
        Ok(Self::new(x, y, z, order))
    }

    /// Converts these intrinsic Euler angles to a unit [`Quat`].
    #[must_use]
    pub fn to_quat(self) -> Quat {
        let qx = Quat::from_axis_angle(Vec3::X, self.x).unwrap_or(Quat::IDENTITY);
        let qy = Quat::from_axis_angle(Vec3::Y, self.y).unwrap_or(Quat::IDENTITY);
        let qz = Quat::from_axis_angle(Vec3::Z, self.z).unwrap_or(Quat::IDENTITY);
        let q = match self.order {
            EulerOrder::XYZ => qx * qy * qz,
            EulerOrder::YXZ => qy * qx * qz,
            EulerOrder::ZXY => qz * qx * qy,
            EulerOrder::ZYX => qz * qy * qx,
            EulerOrder::YZX => qy * qz * qx,
            EulerOrder::XZY => qx * qz * qy,
        };
        let len = (q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z).sqrt();
        if len > 1e-8 {
            Quat::new(q.w / len, q.x / len, q.y / len, q.z / len)
        } else {
            Quat::IDENTITY
        }
    }

    /// Converts these Euler angles directly to a [`Mat3`].
    #[must_use]
    pub fn to_mat3(self) -> Mat3 {
        Mat3::from_quat(self.to_quat()).unwrap_or(Mat3::IDENTITY)
    }

    /// Extracts intrinsic Euler angles in the requested `order` from a [`Quat`].
    pub fn from_quat(q: Quat, order: EulerOrder) -> Result<Self, MathError> {
        let m = Mat3::from_quat(q)?;
        Ok(Self::from_mat3(&m, order))
    }

    /// Extracts intrinsic Euler angles in the requested `order` from a rotation [`Mat3`].
    #[must_use]
    pub fn from_mat3(m: &Mat3, order: EulerOrder) -> Self {
        // Column-major: m.cols[col][row] -> m_{row}{col}
        let m11 = m.cols[0][0];
        let m12 = m.cols[1][0];
        let m13 = m.cols[2][0];
        let m21 = m.cols[0][1];
        let m22 = m.cols[1][1];
        let m23 = m.cols[2][1];
        let m31 = m.cols[0][2];
        let m32 = m.cols[1][2];
        let m33 = m.cols[2][2];
        // The reference cutoff is exactly 0.9999999, between the two
        // largest f32 values strictly below one. Comparing against the
        // rounded-down literal would collapse one extra representable
        // rotation to the canonical gimbal-lock branch.
        let limit = f32::from_bits(0x3f7f_ffff);

        let (x, y, z) = match order {
            EulerOrder::XYZ => {
                let y = m13.clamp(-1.0, 1.0).asin();
                if m13.abs() < limit {
                    ((-m23).atan2(m33), y, (-m12).atan2(m11))
                } else {
                    (m32.atan2(m22), y, 0.0)
                }
            }
            EulerOrder::YXZ => {
                let x = (-m23).clamp(-1.0, 1.0).asin();
                if m23.abs() < limit {
                    (x, m13.atan2(m33), m21.atan2(m22))
                } else {
                    (x, (-m31).atan2(m11), 0.0)
                }
            }
            EulerOrder::ZXY => {
                let x = m32.clamp(-1.0, 1.0).asin();
                if m32.abs() < limit {
                    (x, (-m31).atan2(m33), (-m12).atan2(m22))
                } else {
                    (x, 0.0, m21.atan2(m11))
                }
            }
            EulerOrder::ZYX => {
                let y = (-m31).clamp(-1.0, 1.0).asin();
                if m31.abs() < limit {
                    (m32.atan2(m33), y, m21.atan2(m11))
                } else {
                    (0.0, y, (-m12).atan2(m22))
                }
            }
            EulerOrder::YZX => {
                let z = m21.clamp(-1.0, 1.0).asin();
                if m21.abs() < limit {
                    ((-m23).atan2(m22), (-m31).atan2(m11), z)
                } else {
                    (0.0, m13.atan2(m33), z)
                }
            }
            EulerOrder::XZY => {
                let z = (-m12).clamp(-1.0, 1.0).asin();
                if m12.abs() < limit {
                    (m32.atan2(m22), m13.atan2(m11), z)
                } else {
                    ((-m23).atan2(m33), 0.0, z)
                }
            }
        };
        Self::new(x, y, z, order)
    }
}
