use crate::{Quat, Vec3};

/// A 4×4 column-major matrix, multiplied by column vectors.
///
/// Translation occupies elements 12, 13 and 14. Projection helpers explicitly
/// target WebGPU's normalized depth range [0, 1].
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Mat4 {
    /// Column-major elements.
    pub elements: [f32; 16],
}

impl Default for Mat4 {
    fn default() -> Self {
        Self::IDENTITY
    }
}

/// `a * b` applies `b` first, like [`Mat4::mul_mat4`].
impl core::ops::Mul for Mat4 {
    type Output = Self;

    fn mul(self, rhs: Self) -> Self {
        self.mul_mat4(rhs)
    }
}

impl Mat4 {
    /// Identity matrix.
    pub const IDENTITY: Self = Self {
        elements: [
            1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
        ],
    };

    /// Constructs a matrix from column-major elements.
    #[must_use]
    pub const fn from_cols(elements: [f32; 16]) -> Self {
        Self { elements }
    }

    /// Whether every entry is finite.
    #[must_use]
    pub fn is_finite(self) -> bool {
        self.elements.iter().all(|v| v.is_finite())
    }

    /// Whether this is a finite affine matrix with bottom row (0, 0, 0, 1).
    #[must_use]
    pub fn is_affine(self) -> bool {
        self.is_finite()
            && self.elements[3] == 0.0
            && self.elements[7] == 0.0
            && self.elements[11] == 0.0
            && self.elements[15] == 1.0
    }

    /// Transposed matrix.
    #[must_use]
    pub fn transpose(self) -> Self {
        Self::from_cols(core::array::from_fn(|i| self.elements[(i % 4) * 4 + i / 4]))
    }

    /// Inverts an affine or projective matrix. An affine inverse uses the
    /// reciprocal basis. A projective inverse uses partial pivoting.
    ///
    /// Non-finite inputs, numerically singular axes and results outside the `f32` range
    /// yield `None`. As with any float inverse, near-singular inputs may lose precision.
    #[must_use]
    pub fn inverse(self) -> Option<Self> {
        if !self.is_finite() {
            return None;
        }
        if self.is_affine() {
            return self.inverse_affine();
        }
        // Work in f64 so e.g. a very small but invertible model scale is
        // not mistaken for a singular matrix due to determinant underflow.
        let mut rows = [[0.0_f64; 8]; 4];
        for (i, row) in rows.iter_mut().enumerate() {
            for (j, component) in row[..4].iter_mut().enumerate() {
                *component = f64::from(self.elements[j * 4 + i]);
            }
            row[4 + i] = 1.0;
        }
        for i in 0..4 {
            let mut pivot = i;
            for k in i + 1..4 {
                if rows[k][i].abs() > rows[pivot][i].abs() {
                    pivot = k;
                }
            }
            rows.swap(i, pivot);
            let divisor = rows[i][i];
            let magnitude = self.elements[i * 4..i * 4 + 4]
                .iter()
                .map(|v| f64::from(v.abs()))
                .fold(0.0, f64::max);
            if divisor.abs() <= 32.0 * f64::EPSILON * magnitude {
                return None;
            }
            for component in &mut rows[i] {
                *component /= divisor;
            }
            let normalized = rows[i];
            for (j, row) in rows.iter_mut().enumerate() {
                if j != i {
                    let factor = row[i];
                    for (entry, reference) in row.iter_mut().zip(normalized) {
                        *entry -= factor * reference;
                    }
                }
            }
        }
        let result = Self::from_cols(core::array::from_fn(|i| rows[i % 4][4 + i / 4] as f32));
        result.is_finite().then_some(result)
    }

    #[inline]
    fn inverse_affine(self) -> Option<Self> {
        let column = |i: usize| {
            [self.elements[i], self.elements[i + 1], self.elements[i + 2]].map(f64::from)
        };
        let [x, y, z, t] = [0, 4, 8, 12].map(column);
        let cross = |a: [f64; 3], b: [f64; 3]| {
            [
                a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0],
            ]
        };
        let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        let rows = [cross(y, z), cross(z, x), cross(x, y)];
        let determinant = dot(x, rows[0]);
        // Relative volume isolates nearly dependent axes without penalizing
        // anisotropic but well-separated basis vectors or large translations.
        let volume_scale = (dot(x, x) * dot(y, y) * dot(z, z)).sqrt();
        if determinant.abs() <= 32.0 * f64::EPSILON * volume_scale {
            return None;
        }
        let mut inverse = Self::IDENTITY;
        let reciprocal = 1.0 / determinant;
        for (i, row) in rows.into_iter().enumerate() {
            for (j, value) in row.into_iter().enumerate() {
                inverse.elements[j * 4 + i] = (value * reciprocal) as f32;
            }
            inverse.elements[12 + i] = (-dot(row, t) * reciprocal) as f32;
        }
        inverse.is_finite().then_some(inverse)
    }

    /// Inverse transpose of an invertible affine transform, which carries normals.
    ///
    /// Bit-identical to `inverse().map(transpose)` for affine input, at a lower cost.
    /// Returns `None` for projective, non-finite and singular matrices.
    #[must_use]
    pub fn inverse_transpose_affine(self) -> Option<Self> {
        self.is_affine()
            .then(|| self.inverse_affine())
            .flatten()
            .map(Self::transpose)
    }

    /// Returns a unit normal under an invertible affine transform, including
    /// non-uniform scale. Precompute the inverse transpose for batches.
    #[must_use]
    pub fn transform_normal(self, normal: Vec3) -> Option<Vec3> {
        if !self.is_affine() {
            return None;
        }
        self.inverse()?
            .transpose()
            .transform_vector(normal)
            .try_normalize()
    }

    /// Applies this matrix to a homogeneous vector without dividing by W.
    #[must_use]
    pub fn transform_vec4(self, vector: [f32; 4]) -> [f32; 4] {
        core::array::from_fn(|row| {
            self.elements[row] * vector[0]
                + self.elements[row + 4] * vector[1]
                + self.elements[row + 8] * vector[2]
                + self.elements[row + 12] * vector[3]
        })
    }

    /// Creates a translation matrix.
    #[must_use]
    pub fn from_translation(translation: Vec3) -> Self {
        let mut matrix = Self::IDENTITY;
        matrix.elements[12] = translation.x;
        matrix.elements[13] = translation.y;
        matrix.elements[14] = translation.z;
        matrix
    }

    /// Creates a non-uniform scale matrix.
    #[must_use]
    pub fn from_scale(scale: Vec3) -> Self {
        let mut matrix = Self::IDENTITY;
        matrix.elements[0] = scale.x;
        matrix.elements[5] = scale.y;
        matrix.elements[10] = scale.z;
        matrix
    }

    /// Creates a rotation matrix from a quaternion.
    #[must_use]
    pub fn from_quat(quaternion: Quat) -> Option<Self> {
        let quaternion = quaternion.try_normalize()?;
        let (x2, y2, z2) = (
            quaternion.x + quaternion.x,
            quaternion.y + quaternion.y,
            quaternion.z + quaternion.z,
        );
        let (xx, xy, xz) = (quaternion.x * x2, quaternion.x * y2, quaternion.x * z2);
        let (yy, yz, zz) = (quaternion.y * y2, quaternion.y * z2, quaternion.z * z2);
        let (wx, wy, wz) = (quaternion.w * x2, quaternion.w * y2, quaternion.w * z2);

        Some(Self::from_cols([
            1.0 - (yy + zz),
            xy + wz,
            xz - wy,
            0.0,
            xy - wz,
            1.0 - (xx + zz),
            yz + wx,
            0.0,
            xz + wy,
            yz - wx,
            1.0 - (xx + yy),
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
        ]))
    }

    /// Multiplies two matrices (`self * rhs`).
    ///
    /// Retains every ordinary finite component exactly. If the ordinary
    /// product is non-finite for finite inputs, retries only the failed
    /// components whose represented sums are certified exactly in f64.
    /// Returns the entire ordinary product if any retry cannot be certified
    /// or narrowed to a finite f32; this is not a general accuracy guarantee.
    #[must_use]
    #[allow(clippy::needless_range_loop)]
    pub fn mul_mat4(self, rhs: Self) -> Self {
        let mut output = [0.0; 16];
        for column in 0..4 {
            for row in 0..4 {
                output[column * 4 + row] = self.elements[row] * rhs.elements[column * 4]
                    + self.elements[4 + row] * rhs.elements[column * 4 + 1]
                    + self.elements[8 + row] * rhs.elements[column * 4 + 2]
                    + self.elements[12 + row] * rhs.elements[column * 4 + 3];
            }
        }
        let ordinary = Self::from_cols(output);
        if ordinary.is_finite() || !self.is_finite() || !rhs.is_finite() {
            return ordinary;
        }

        // Each product of represented finite f32 operands is exact in f64
        // across their full exponent range. Reuse the conservative four-term
        // sum certificate and publish no partial recovery on failure.
        for (index, component) in output.iter_mut().enumerate() {
            if component.is_finite() {
                continue;
            }
            let row = index % 4;
            let column = index / 4 * 4;
            let Some(sum) = certified_point_sum([
                f64::from(self.elements[row]) * f64::from(rhs.elements[column]),
                f64::from(self.elements[row + 4]) * f64::from(rhs.elements[column + 1]),
                f64::from(self.elements[row + 8]) * f64::from(rhs.elements[column + 2]),
                f64::from(self.elements[row + 12]) * f64::from(rhs.elements[column + 3]),
            ]) else {
                return ordinary;
            };
            let narrowed = sum as f32;
            if !narrowed.is_finite() {
                return ordinary;
            }
            *component = narrowed;
        }
        Self::from_cols(output)
    }

    /// Right-handed perspective projection with WebGPU depth range [0, 1].
    #[must_use]
    pub fn perspective_rh_zo(fov_y: f32, aspect: f32, near: f32, far: f32) -> Option<Self> {
        let valid_fov = fov_y > 0.0 && fov_y < core::f32::consts::PI;
        let valid_clip = near.is_finite() && far.is_finite() && near > 0.0 && far > near;
        if !valid_fov || !aspect.is_finite() || aspect <= 0.0 || !valid_clip {
            return None;
        }

        let focal = 1.0 / (0.5 * fov_y).tan();
        let depth = far / (near - far);
        let matrix = Self::from_cols([
            focal / aspect,
            0.0,
            0.0,
            0.0,
            0.0,
            focal,
            0.0,
            0.0,
            0.0,
            0.0,
            depth,
            -1.0,
            0.0,
            0.0,
            near * depth,
            0.0,
        ]);
        (matrix.is_finite() && matrix.elements[0] > 0.0).then_some(matrix)
    }

    /// Eight camera-space corners of a perspective frustum slice at positive
    /// forward depths `near` and `far`. Supports the standard right-handed
    /// [0, 1] perspective matrix, including its X/Y off-axis terms at
    /// elements 8 and 9. Corners run counterclockwise from lower-left at each
    /// depth. Depths need not equal the projection's clipping distances.
    ///
    /// Returns `None` for unsupported projection forms, invalid depths or
    /// unrepresentable corners.
    #[must_use]
    pub fn perspective_slice_corners(self, near: f32, far: f32) -> Option<[Vec3; 8]> {
        let e = self.elements;
        if !self.is_finite()
            || !near.is_finite()
            || !far.is_finite()
            || near <= 0.0
            || far <= near
            || e[0] <= 0.0
            || e[5] <= 0.0
            || e[11] != -1.0
            || [1, 2, 3, 4, 6, 7, 12, 13, 15].iter().any(|&i| e[i] != 0.0)
        {
            return None;
        }
        let e = e.map(f64::from);
        let xy = [[-1.0_f64, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]];
        let corners = core::array::from_fn(|i| {
            let d = f64::from(if i < 4 { near } else { far });
            let [x, y] = xy[i % 4];
            // NDC x = p00*x_view/depth - p02 (and analogously for Y).
            Vec3::new(
                ((x + e[8]) * d / e[0]) as f32,
                ((y + e[9]) * d / e[5]) as f32,
                -d as f32,
            )
        });
        corners.iter().all(|p| p.is_finite()).then_some(corners)
    }

    /// Right-handed orthographic projection with WebGPU depth range [0, 1].
    #[must_use]
    pub fn orthographic_rh_zo(
        left: f32,
        right: f32,
        bottom: f32,
        top: f32,
        near: f32,
        far: f32,
    ) -> Option<Self> {
        let values = [left, right, bottom, top, near, far];
        let finite = values.iter().all(|value| value.is_finite());
        let valid_bounds = right != left && top != bottom && far > near && near >= 0.0;
        if !finite || !valid_bounds {
            return None;
        }

        let [left, right, bottom, top, near, far] = values.map(f64::from);
        let inverse_width = 1.0 / (right - left);
        let inverse_height = 1.0 / (top - bottom);
        let inverse_depth = 1.0 / (far - near);
        let matrix = Self::from_cols([
            (2.0 * inverse_width) as f32,
            0.0,
            0.0,
            0.0,
            0.0,
            (2.0 * inverse_height) as f32,
            0.0,
            0.0,
            0.0,
            0.0,
            -inverse_depth as f32,
            0.0,
            (-(right + left) * inverse_width) as f32,
            (-(top + bottom) * inverse_height) as f32,
            (-near * inverse_depth) as f32,
            1.0,
        ]);
        matrix.is_finite().then_some(matrix)
    }

    /// Right-handed view matrix looking from `eye` toward `target`.
    ///
    /// Preserves the ordinary finite view. If that path fails for finite
    /// inputs, retries using certified widened displacement and unnormalized
    /// cross products, then widened unit axes and certified translation sums
    /// of the narrowed basis. Degenerate, uncertified or non-finite results
    /// remain denied.
    #[must_use]
    pub fn look_at_rh(eye: Vec3, target: Vec3, up: Vec3) -> Option<Self> {
        Self::look_at_legacy(eye, target, up).or_else(|| Self::look_at_wide(eye, target, up))
    }

    fn look_at_legacy(eye: Vec3, target: Vec3, up: Vec3) -> Option<Self> {
        let forward = (target - eye).try_normalize()?;
        let side = forward.cross(up.try_normalize()?).try_normalize()?;
        let corrected_up = side.cross(forward);

        let matrix = Self::from_cols([
            side.x,
            corrected_up.x,
            -forward.x,
            0.0,
            side.y,
            corrected_up.y,
            -forward.y,
            0.0,
            side.z,
            corrected_up.z,
            -forward.z,
            0.0,
            -side.dot(eye),
            -corrected_up.dot(eye),
            forward.dot(eye),
            1.0,
        ]);
        matrix.is_finite().then_some(matrix)
    }

    fn look_at_wide(eye: Vec3, target: Vec3, up: Vec3) -> Option<Self> {
        if !eye.is_finite() || !target.is_finite() || !up.is_finite() {
            return None;
        }

        let eye = eye.to_array().map(f64::from);
        let target = target.to_array().map(f64::from);
        let up = up.to_array().map(f64::from);
        let difference = |i: usize| {
            let (sum, residual) = point_two_sum(target[i], -eye[i]);
            (residual == 0.0).then_some(sum)
        };
        let delta = [difference(0)?, difference(1)?, difference(2)?];

        // Cross the certified unnormalized displacement and authored up:
        // normalizing both first can erase a small but nonzero determinant.
        // The fused residual records each widened product before subtraction.
        let cross = |i: usize, j: usize| {
            let a = delta[i] * up[j];
            let b = delta[j] * up[i];
            certified_point_sum([
                a,
                delta[i].mul_add(up[j], -a),
                -b,
                -delta[j].mul_add(up[i], -b),
            ])
        };
        let forward = look_at_unit(delta)?;
        let side = look_at_unit([cross(1, 2)?, cross(2, 0)?, cross(0, 1)?])?;
        let corrected_up = [
            side[1] * forward[2] - side[2] * forward[1],
            side[2] * forward[0] - side[0] * forward[2],
            side[0] * forward[1] - side[1] * forward[0],
        ];
        let side = side.map(|v| v as f32);
        let corrected_up = corrected_up.map(|v| v as f32);
        let forward = forward.map(|v| v as f32);

        // Translation must correspond to the represented output basis; its
        // finite sum can survive individually overflowing f32 dot products.
        let dot = |axis: [f32; 3]| {
            certified_point_sum([
                f64::from(axis[0]) * eye[0],
                f64::from(axis[1]) * eye[1],
                f64::from(axis[2]) * eye[2],
                0.0,
            ])
        };
        let matrix = Self::from_cols([
            side[0],
            corrected_up[0],
            -forward[0],
            0.0,
            side[1],
            corrected_up[1],
            -forward[1],
            0.0,
            side[2],
            corrected_up[2],
            -forward[2],
            0.0,
            -dot(side)? as f32,
            -dot(corrected_up)? as f32,
            dot(forward)? as f32,
            1.0,
        ]);
        matrix.is_finite().then_some(matrix)
    }

    /// Transforms a direction without applying translation.
    #[must_use]
    pub fn transform_vector(self, vector: Vec3) -> Vec3 {
        let elements = self.elements;
        Vec3::new(
            elements[0] * vector.x + elements[4] * vector.y + elements[8] * vector.z,
            elements[1] * vector.x + elements[5] * vector.y + elements[9] * vector.z,
            elements[2] * vector.x + elements[6] * vector.y + elements[10] * vector.z,
        )
    }

    /// Transforms a position, including translation and homogeneous divide.
    ///
    /// Preserves the ordinary finite result. If it fails for finite inputs,
    /// retries only when all four represented row sums are certified exactly
    /// representable in f64, W is nonzero and the narrowed position is finite.
    #[must_use]
    pub fn transform_point(self, point: Vec3) -> Option<Vec3> {
        let [x, y, z, w] = self.transform_vec4([point.x, point.y, point.z, 1.0]);

        if w != 0.0 && w.is_finite() {
            let transformed = Vec3::new(x / w, y / w, z / w);
            if transformed.is_finite() {
                return Some(transformed);
            }
        }

        if !self.is_finite() || !point.is_finite() {
            return None;
        }

        let [x, y, z] = [point.x, point.y, point.z].map(f64::from);
        let row = |i: usize| {
            // Each product of two represented finite f32 inputs is exact
            // in f64, including at either end of the f32 exponent range.
            certified_point_sum([
                f64::from(self.elements[i]) * x,
                f64::from(self.elements[i + 4]) * y,
                f64::from(self.elements[i + 8]) * z,
                f64::from(self.elements[i + 12]),
            ])
        };
        let w = row(3)?;
        if w == 0.0 {
            return None;
        }
        let transformed = Vec3::new(
            (row(0)? / w) as f32,
            (row(1)? / w) as f32,
            (row(2)? / w) as f32,
        );
        transformed.is_finite().then_some(transformed)
    }
}

fn look_at_unit(vector: [f64; 3]) -> Option<[f64; 3]> {
    let length = vector[0].hypot(vector[1]).hypot(vector[2]);
    (length > 0.0 && length.is_finite()).then(|| vector.map(|value| value / length))
}

// Error-free TwoSum within the exponent range of the promoted f32 products,
// certified displacements, and their widened partial sums/residuals.
fn point_two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let error = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, error)
}

fn certified_point_sum(terms: [f64; 4]) -> Option<f64> {
    let (mut high, mut low) = (0.0, 0.0);
    for term in terms {
        let (sum, error) = point_two_sum(high, term);
        let (residual, secondary) = point_two_sum(low, error);
        // Do not discard a secondary residual: that can lose or invent W
        // after cancellation. A noncertified row retains the old denial.
        if secondary != 0.0 {
            return None;
        }
        high = sum;
        low = residual;
    }
    let (sum, remainder) = point_two_sum(high, low);
    (remainder == 0.0 && sum.is_finite()).then_some(sum)
}

#[cfg(test)]
mod tests {
    use super::Mat4;
    use crate::Vec3;

    #[test]
    fn asymmetric_frustum_slice_corners_project_to_both_ndc_axes() {
        let mut proj = Mat4::perspective_rh_zo(1.2, 1.7, 0.1, 20.).unwrap();
        proj.elements[8] = 0.4;
        proj.elements[9] = -0.3;
        let xy = [[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]];
        let corners = proj.perspective_slice_corners(1.5, 9.0).unwrap();
        for (i, p) in corners.into_iter().enumerate() {
            let ndc = proj.transform_point(p).unwrap();
            assert!((ndc.x - xy[i % 4][0]).abs() < 1e-6);
            assert!((ndc.y - xy[i % 4][1]).abs() < 1e-6);
            assert_eq!(-p.z, if i < 4 { 1.5 } else { 9.0 });
        }
        assert!(proj.perspective_slice_corners(2., 1.).is_none());
        assert!(Mat4::IDENTITY.perspective_slice_corners(1., 2.).is_none());
    }

    #[test]
    fn translation_transforms_point() {
        let matrix = Mat4::from_translation(Vec3::new(2.0, -1.0, 4.0));
        let transformed = matrix.transform_point(Vec3::new(1.0, 2.0, 3.0));
        assert_eq!(transformed, Some(Vec3::new(3.0, 1.0, 7.0)));
    }

    #[test]
    fn multiplication_composes_translation_and_scale() {
        let translation = Mat4::from_translation(Vec3::new(1.0, 0.0, 0.0));
        let scale = Mat4::from_scale(Vec3::new(2.0, 2.0, 2.0));
        let transformed = translation
            .mul_mat4(scale)
            .transform_point(Vec3::X)
            .unwrap();
        assert_eq!(transformed, Vec3::new(3.0, 0.0, 0.0));
    }

    #[test]
    fn perspective_maps_near_and_far_to_webgpu_depth_range() {
        let projection =
            Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 1.0, 11.0).unwrap();
        let near = projection
            .transform_point(Vec3::new(0.0, 0.0, -1.0))
            .unwrap();
        let far = projection
            .transform_point(Vec3::new(0.0, 0.0, -11.0))
            .unwrap();

        assert!(near.z.abs() < 1.0e-6);
        assert!((far.z - 1.0).abs() < 1.0e-6);
    }

    #[test]
    fn look_at_maps_target_to_negative_view_z() {
        let view = Mat4::look_at_rh(Vec3::new(0.0, 0.0, 5.0), Vec3::ZERO, Vec3::Y).unwrap();
        let target = view.transform_point(Vec3::ZERO).unwrap();
        assert!((target.z + 5.0).abs() < 1.0e-6);
    }

    #[test]
    fn rejects_non_finite_transformed_positions() {
        let matrix = Mat4::from_scale(Vec3::new(f32::INFINITY, 1.0, 1.0));
        assert!(matrix.transform_point(Vec3::X).is_none());
    }

    #[test]
    fn rejects_degenerate_projection_parameters() {
        assert!(Mat4::perspective_rh_zo(1.0, 0.0, 0.1, 100.0).is_none());
        assert!(Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 1.0).is_none());
    }
}
