//! Column-major 3×3 matrix for rotations and normal transforms.

use core::ops::{Add, Mul, Sub};

use crate::{Mat4, MathError, Quat, Vec3};

const DET_EPSILON: f32 = 1e-8;

/// A column-major 3×3 single-precision matrix (`cols[col][row]`).
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(C)]
pub struct Mat3 {
    /// Column-major entries.
    pub cols: [[f32; 3]; 3],
}

impl Default for Mat3 {
    fn default() -> Self {
        Self::IDENTITY
    }
}

impl Mat3 {
    /// Identity 3×3 matrix.
    pub const IDENTITY: Self = Self {
        cols: [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
    };

    /// Zero 3×3 matrix.
    pub const ZERO: Self = Self {
        cols: [[0.0; 3]; 3],
    };

    /// Builds a matrix from column arrays.
    #[must_use]
    #[inline]
    pub const fn from_cols_array_2d(cols: [[f32; 3]; 3]) -> Self {
        Self { cols }
    }

    /// Builds a matrix from three column vectors.
    #[must_use]
    #[inline]
    pub const fn from_cols(c0: Vec3, c1: Vec3, c2: Vec3) -> Self {
        Self {
            cols: [[c0.x, c0.y, c0.z], [c1.x, c1.y, c1.z], [c2.x, c2.y, c2.z]],
        }
    }

    /// Returns column `idx` (`0..3`) as a [`Vec3`].
    #[must_use]
    #[inline]
    pub const fn col(&self, idx: usize) -> Vec3 {
        let c = self.cols[idx];
        Vec3::new(c[0], c[1], c[2])
    }

    /// Returns `true` when all elements are finite.
    #[must_use]
    pub fn is_finite(&self) -> bool {
        self.cols.iter().flatten().all(|v| v.is_finite())
    }

    /// Extracts the upper-left 3×3 block of a [`Mat4`].
    #[must_use]
    #[inline]
    pub const fn from_mat4(m: &Mat4) -> Self {
        let e = m.elements;
        Self {
            cols: [[e[0], e[1], e[2]], [e[4], e[5], e[6]], [e[8], e[9], e[10]]],
        }
    }

    /// Builds a rotation matrix from a quaternion (normalized internally).
    pub fn from_quat(q: Quat) -> Result<Self, MathError> {
        if !(q.w.is_finite() && q.x.is_finite() && q.y.is_finite() && q.z.is_finite()) {
            return Err(MathError::NonFiniteInput {
                context: "Mat3::from_quat",
            });
        }
        let len_sq = q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z;
        // Preserve ordinary normalization exactly. A finite, nonzero
        // quaternion represents the same rotation at every nonzero scale;
        // a small or overflowing squared norm is not a zero rotation.
        let (w, x, y, z) = if len_sq > DET_EPSILON && len_sq.is_finite() {
            let inv = 1.0 / len_sq.sqrt();
            (q.w * inv, q.x * inv, q.y * inv, q.z * inv)
        } else {
            let q = q.try_normalize().ok_or(MathError::DegenerateInput {
                context: "Mat3::from_quat",
            })?;
            (q.w, q.x, q.y, q.z)
        };

        let xx = x * x;
        let yy = y * y;
        let zz = z * z;
        let xy = x * y;
        let xz = x * z;
        let yz = y * z;
        let wx = w * x;
        let wy = w * y;
        let wz = w * z;

        Ok(Self {
            cols: [
                [1.0 - 2.0 * (yy + zz), 2.0 * (xy + wz), 2.0 * (xz - wy)],
                [2.0 * (xy - wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz + wx)],
                [2.0 * (xz + wy), 2.0 * (yz - wx), 1.0 - 2.0 * (xx + yy)],
            ],
        })
    }

    /// Converts an orthogonal rotation matrix back to a unit [`Quat`].
    pub fn to_quat(&self) -> Result<Quat, MathError> {
        if !self.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Mat3::to_quat",
            });
        }
        let m00 = self.cols[0][0];
        let m11 = self.cols[1][1];
        let m22 = self.cols[2][2];
        let m01 = self.cols[1][0];
        let m10 = self.cols[0][1];
        let m02 = self.cols[2][0];
        let m20 = self.cols[0][2];
        let m12 = self.cols[2][1];
        let m21 = self.cols[1][2];

        let trace = m00 + m11 + m22;
        let (w, x, y, z) = if trace > 0.0 {
            let s = (trace + 1.0).sqrt() * 2.0;
            (0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s)
        } else if m00 > m11 && m00 > m22 {
            let s = (1.0 + m00 - m11 - m22).sqrt() * 2.0;
            ((m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s)
        } else if m11 > m22 {
            let s = (1.0 + m11 - m00 - m22).sqrt() * 2.0;
            ((m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s)
        } else {
            let s = (1.0 + m22 - m00 - m11).sqrt() * 2.0;
            ((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s)
        };
        let len = (w * w + x * x + y * y + z * z).sqrt();
        if len <= DET_EPSILON {
            return Err(MathError::DegenerateInput {
                context: "Mat3::to_quat",
            });
        }
        Ok(Quat::new(w / len, x / len, y / len, z / len))
    }

    /// Diagonal scale matrix.
    #[must_use]
    #[inline]
    pub const fn from_scale(sx: f32, sy: f32, sz: f32) -> Self {
        Self {
            cols: [[sx, 0.0, 0.0], [0.0, sy, 0.0], [0.0, 0.0, sz]],
        }
    }

    /// Determinant.
    #[must_use]
    pub const fn determinant(&self) -> f32 {
        let c0 = self.cols[0];
        let c1 = self.cols[1];
        let c2 = self.cols[2];
        c0[0] * (c1[1] * c2[2] - c2[1] * c1[2]) - c1[0] * (c0[1] * c2[2] - c2[1] * c0[2])
            + c2[0] * (c0[1] * c1[2] - c1[1] * c0[2])
    }

    /// Transposed matrix.
    #[must_use]
    pub const fn transpose(&self) -> Self {
        let c = self.cols;
        Self {
            cols: [
                [c[0][0], c[1][0], c[2][0]],
                [c[0][1], c[1][1], c[2][1]],
                [c[0][2], c[1][2], c[2][2]],
            ],
        }
    }

    /// Matrix inverse. Preserves the ordinary finite single-precision result;
    /// if that path rejects or overflows, retries using the widened affine
    /// reciprocal basis of [`Mat4::inverse`]. Numerically singular bases and
    /// non-finite narrowed inverses yield [`MathError::SingularMatrix`].
    pub fn inverse(&self) -> Result<Self, MathError> {
        if !self.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Mat3::inverse",
            });
        }
        if let Some(inverse) = self.inverse_legacy().filter(Self::is_finite) {
            return Ok(inverse);
        }

        // A zero-translation affine embedding has exactly this linear basis.
        // Reuse the existing relative-volume guard and finite inverse check,
        // without bringing any other model entries into the normal transform.
        let [x, y, z] = self.cols;
        let affine = Mat4::from_cols([
            x[0], x[1], x[2], 0.0, y[0], y[1], y[2], 0.0, z[0], z[1], z[2], 0.0, 0.0, 0.0, 0.0, 1.0,
        ]);
        let inverse = affine.inverse().ok_or(MathError::SingularMatrix)?;
        Ok(Self::from_mat4(&inverse))
    }

    fn inverse_legacy(&self) -> Option<Self> {
        let det = self.determinant();
        if !det.is_finite() || det.abs() <= DET_EPSILON {
            return None;
        }
        let inv_det = 1.0 / det;
        let c = self.cols;
        Some(Self {
            cols: [
                [
                    (c[1][1] * c[2][2] - c[2][1] * c[1][2]) * inv_det,
                    (c[2][1] * c[0][2] - c[0][1] * c[2][2]) * inv_det,
                    (c[0][1] * c[1][2] - c[1][1] * c[0][2]) * inv_det,
                ],
                [
                    (c[2][0] * c[1][2] - c[1][0] * c[2][2]) * inv_det,
                    (c[0][0] * c[2][2] - c[2][0] * c[0][2]) * inv_det,
                    (c[1][0] * c[0][2] - c[0][0] * c[1][2]) * inv_det,
                ],
                [
                    (c[1][0] * c[2][1] - c[2][0] * c[1][1]) * inv_det,
                    (c[2][0] * c[0][1] - c[0][0] * c[2][1]) * inv_det,
                    (c[0][0] * c[1][1] - c[1][0] * c[0][1]) * inv_det,
                ],
            ],
        })
    }

    /// Normal matrix `(M_3x3^-1)^T` derived from a model [`Mat4`].
    pub fn normal_matrix(model: &Mat4) -> Result<Self, MathError> {
        Ok(Self::from_mat4(model).inverse()?.transpose())
    }

    /// Multiplies this matrix by a [`Vec3`].
    #[must_use]
    #[inline]
    pub const fn mul_vec3(&self, v: Vec3) -> Vec3 {
        let c = self.cols;
        Vec3::new(
            c[0][0] * v.x + c[1][0] * v.y + c[2][0] * v.z,
            c[0][1] * v.x + c[1][1] * v.y + c[2][1] * v.z,
            c[0][2] * v.x + c[1][2] * v.y + c[2][2] * v.z,
        )
    }

    /// Multiplies two 3×3 matrices.
    #[must_use]
    pub const fn mul_mat3(&self, rhs: &Self) -> Self {
        let mut out = [[0.0; 3]; 3];
        let mut col = 0;
        while col < 3 {
            let mut row = 0;
            while row < 3 {
                out[col][row] = self.cols[0][row] * rhs.cols[col][0]
                    + self.cols[1][row] * rhs.cols[col][1]
                    + self.cols[2][row] * rhs.cols[col][2];
                row += 1;
            }
            col += 1;
        }
        Self { cols: out }
    }
}

impl Mul<Mat3> for Mat3 {
    type Output = Self;
    fn mul(self, rhs: Self) -> Self {
        self.mul_mat3(&rhs)
    }
}
impl Mul<Vec3> for Mat3 {
    type Output = Vec3;
    fn mul(self, rhs: Vec3) -> Vec3 {
        self.mul_vec3(rhs)
    }
}
impl Add for Mat3 {
    type Output = Self;
    fn add(self, rhs: Self) -> Self {
        let mut out = self.cols;
        for (dst_col, rhs_col) in out.iter_mut().zip(rhs.cols) {
            for (dst, src) in dst_col.iter_mut().zip(rhs_col) {
                *dst += src;
            }
        }
        Self { cols: out }
    }
}
impl Sub for Mat3 {
    type Output = Self;
    fn sub(self, rhs: Self) -> Self {
        let mut out = self.cols;
        for (dst_col, rhs_col) in out.iter_mut().zip(rhs.cols) {
            for (dst, src) in dst_col.iter_mut().zip(rhs_col) {
                *dst -= src;
            }
        }
        Self { cols: out }
    }
}
