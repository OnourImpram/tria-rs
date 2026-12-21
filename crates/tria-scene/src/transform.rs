use tria_math::{Mat4, Quat, Vec3};

/// Local-space transform represented as translation, rotation and scale.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Transform {
    translation: Vec3,
    rotation: Quat,
    scale: Vec3,
}

impl Default for Transform {
    fn default() -> Self {
        Self::IDENTITY
    }
}

impl Transform {
    /// Identity transform.
    pub const IDENTITY: Self = Self {
        translation: Vec3::ZERO,
        rotation: Quat::IDENTITY,
        scale: Vec3::ONE,
    };

    /// Creates a transform.
    #[must_use]
    pub const fn new(translation: Vec3, rotation: Quat, scale: Vec3) -> Self {
        Self {
            translation,
            rotation,
            scale,
        }
    }

    /// Decomposes an affine matrix into translation, rotation and scale.
    ///
    /// Rejects singular axes, projective transforms and shear. A reflection
    /// is represented by a negative X scale. Rotation and scale signs are
    /// not unique, but a successful decomposition reconstructs the matrix
    /// within the orthogonality tolerance of [`Quat::from_basis`].
    #[must_use]
    pub fn from_matrix(matrix: Mat4) -> Option<Self> {
        if !matrix.is_affine() {
            return None;
        }
        let m = matrix.elements;
        let mut x = Vec3::new(m[0], m[1], m[2]);
        let y = Vec3::new(m[4], m[5], m[6]);
        let z = Vec3::new(m[8], m[9], m[10]);
        let mut scale = Vec3::new(x.length(), y.length(), z.length());
        if !scale.is_finite() {
            return None;
        }
        x = x.try_normalize()?;
        let y = y.try_normalize()?;
        let z = z.try_normalize()?;
        if x.cross(y).dot(z) < 0.0 {
            x = -x;
            scale.x = -scale.x;
        }
        Some(Self::new(
            Vec3::new(m[12], m[13], m[14]),
            Quat::from_basis(x, y, z)?,
            scale,
        ))
    }

    /// Local translation.
    #[must_use]
    pub const fn translation(&self) -> Vec3 {
        self.translation
    }

    /// Local rotation.
    #[must_use]
    pub const fn rotation(&self) -> Quat {
        self.rotation
    }

    /// Local scale.
    #[must_use]
    pub const fn scale(&self) -> Vec3 {
        self.scale
    }

    /// Replaces local translation.
    pub fn set_translation(&mut self, value: Vec3) {
        self.translation = value;
    }

    /// Replaces local rotation.
    pub fn set_rotation(&mut self, value: Quat) {
        self.rotation = value;
    }

    /// Replaces local scale.
    pub fn set_scale(&mut self, value: Vec3) {
        self.scale = value;
    }

    /// Produces the local transformation matrix (T × R × S).
    #[must_use]
    pub fn matrix(self) -> Option<Mat4> {
        if !self.translation.is_finite() || !self.scale.is_finite() {
            return None;
        }
        if self.rotation == Quat::IDENTITY {
            let mut result = Mat4::from_scale(self.scale);
            result.elements[12..15].copy_from_slice(&self.translation.to_array());
            return Some(result);
        }
        let mut result = Mat4::from_quat(self.rotation)?;
        for (axis, factor) in result
            .elements
            .as_chunks_mut::<4>()
            .0
            .iter_mut()
            .zip(self.scale.to_array())
        {
            for component in &mut axis[..3] {
                *component *= factor;
            }
        }
        result.elements[12..15].copy_from_slice(&self.translation.to_array());
        result.is_finite().then_some(result)
    }
}

#[cfg(test)]
mod tests {
    use super::Transform;
    use tria_math::Vec3;

    #[test]
    fn identity_transform_preserves_position() {
        let transform = Transform::default();
        let transformed = transform
            .matrix()
            .unwrap()
            .transform_point(Vec3::new(3.0, 4.0, 5.0));

        assert_eq!(transformed, Some(Vec3::new(3.0, 4.0, 5.0)));
    }
}
