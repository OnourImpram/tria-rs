//! Higher-level scene helpers, debug wireframes, and ergonomic utilities for Tria.rs.

use tria_geometry::Aabb;
use tria_math::Vec3;
use tria_render::{DebugLineBatch, DebugLineVertex};

/// Generates a world-space XZ reference grid as a [`DebugLineBatch`].
#[must_use]
pub fn grid_helper(half_extent: f32, divisions: u32, color: [f32; 4]) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::new(),
        depth_test: true,
    };
    if !half_extent.is_finite() || half_extent <= 0.0 || divisions == 0 {
        return batch;
    }
    let step = (half_extent * 2.0) / divisions as f32;
    for i in 0..=divisions {
        let offset = -half_extent + step * i as f32;
        batch.vertices.push(DebugLineVertex {
            position: [offset, 0.0, -half_extent],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [offset, 0.0, half_extent],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [-half_extent, 0.0, offset],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [half_extent, 0.0, offset],
            color,
        });
    }
    batch
}

/// Generates RGB coordinate axes (`+X` red, `+Y` green, `+Z` blue) at `origin`.
#[must_use]
pub fn axes_helper(origin: Vec3, length: f32) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::with_capacity(6),
        depth_test: true,
    };
    if !origin.is_finite() || !length.is_finite() || length <= 0.0 {
        return batch;
    }
    let axes = [
        (Vec3::X * length, [1.0, 0.15, 0.15, 1.0]),
        (Vec3::Y * length, [0.15, 1.0, 0.15, 1.0]),
        (Vec3::Z * length, [0.15, 0.45, 1.0, 1.0]),
    ];
    for (dir, color) in axes {
        batch.push_line(origin, origin + dir, color);
    }
    batch
}

/// Generates a 12-edge wireframe box for an [`Aabb`].
#[must_use]
pub fn aabb_helper(aabb: Aabb, color: [f32; 4]) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::with_capacity(24),
        depth_test: true,
    };
    batch.push_aabb(aabb, color);
    batch
}

#[cfg(test)]
mod tests {
    use super::{aabb_helper, axes_helper, grid_helper};
    use tria_geometry::Aabb;
    use tria_math::Vec3;

    #[test]
    fn helpers_produce_even_line_segment_counts() {
        assert_eq!(grid_helper(5.0, 4, [0.5, 0.5, 0.5, 1.0]).vertices.len(), 20);
        assert_eq!(axes_helper(Vec3::ZERO, 1.0).vertices.len(), 6);
        let aabb = Aabb::new(-Vec3::ONE, Vec3::ONE).unwrap();
        assert_eq!(aabb_helper(aabb, [1.0, 1.0, 0.0, 1.0]).vertices.len(), 24);
    }
}
