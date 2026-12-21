use tria_math::{Mat4, Vec3};

use crate::Aabb;

/// Six inward-facing clipping half-spaces for WebGPU clip coordinates.
/// Use this for conservative CPU culling, before projecting an object's vertices.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Frustum {
    planes: [[f64; 4]; 6],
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

    /// Includes points on the clip boundary to floating-point tolerance.
    #[must_use]
    pub fn contains(self, point: Vec3) -> bool {
        Aabb::new(point, point).is_some_and(|bounds| self.intersects_aabb(bounds))
    }
}
