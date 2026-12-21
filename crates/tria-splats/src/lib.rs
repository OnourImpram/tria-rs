//! 3D Gaussian Splatting core for Tria.rs: bounded splat clouds, 3D covariance
//! computation, 2D EWA Jacobian projection, deterministic depth sorting, and
//! bounded ASCII `.ply` loading.

use tria_geometry::Aabb;
use tria_math::{Mat3, Mat4, Quat, Vec3};

/// A single anisotropic 3D Gaussian splat primitive.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GaussianSplat {
    /// World-space Gaussian mean (center).
    pub position: Vec3,
    /// Log-space or linear standard deviations `(sx, sy, sz)` (> 0).
    pub scale: Vec3,
    /// Orientation quaternion.
    pub rotation: Quat,
    /// Opacity in `[0.0, 1.0]`.
    pub opacity: f32,
    /// Base linear RGB color (0th-order Spherical Harmonics DC term).
    pub color: [f32; 3],
}

impl GaussianSplat {
    /// Computes the symmetric 3D covariance matrix $\Sigma = R S S^T R^T$ as a `Mat3`.
    #[must_use]
    pub fn covariance_3d(&self) -> Mat3 {
        let r = Mat3::from_quat(self.rotation).unwrap_or(Mat3::IDENTITY);
        let s = Mat3::from_cols(
            Vec3::new(self.scale.x, 0.0, 0.0),
            Vec3::new(0.0, self.scale.y, 0.0),
            Vec3::new(0.0, 0.0, self.scale.z),
        );
        let m = r.mul_mat3(&s);
        m.mul_mat3(&m.transpose())
    }
}

/// Screen-space projected 2D Gaussian ellipse ready for instanced quad rasterization.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ProjectedSplat2D {
    /// Index in the source [`SplatCloud`].
    pub source_index: usize,
    /// NDC center `(x, y)` and view-space depth `z`.
    pub ndc_pos: [f32; 3],
    /// Symmetric 2D conic inverse covariance `(a, b, c)`.
    pub conic: [f32; 3],
    /// Conservative screen-space bounding radius in pixels.
    pub radius_px: f32,
    /// Linear RGBA color + opacity.
    pub rgba: [f32; 4],
}

/// Bounded collection of 3D Gaussian splats with spatial bounds.
#[derive(Clone, Debug, Default)]
pub struct SplatCloud {
    splats: Vec<GaussianSplat>,
    bounds: Option<Aabb>,
}

impl SplatCloud {
    /// Hard safety cap on splats loaded from untrusted input.
    pub const DEFAULT_MAX_SPLATS: usize = 2_000_000;

    /// Creates a new [`SplatCloud`] from a list of splats, filtering non-finite entries.
    #[must_use]
    pub fn from_splats(splats: Vec<GaussianSplat>) -> Self {
        let clean: Vec<GaussianSplat> = splats
            .into_iter()
            .filter(|s| {
                s.position.is_finite()
                    && s.scale.is_finite()
                    && s.opacity.is_finite()
                    && s.color.iter().all(|c| c.is_finite())
            })
            .collect();
        let bounds = if clean.is_empty() {
            None
        } else {
            let mut min = Vec3::new(f32::INFINITY, f32::INFINITY, f32::INFINITY);
            let mut max = Vec3::new(f32::NEG_INFINITY, f32::NEG_INFINITY, f32::NEG_INFINITY);
            for s in &clean {
                min = Vec3::new(
                    min.x.min(s.position.x),
                    min.y.min(s.position.y),
                    min.z.min(s.position.z),
                );
                max = Vec3::new(
                    max.x.max(s.position.x),
                    max.y.max(s.position.y),
                    max.z.max(s.position.z),
                );
            }
            Aabb::new(min, max)
        };
        Self {
            splats: clean,
            bounds,
        }
    }

    /// Number of splats in the cloud.
    #[must_use]
    pub fn len(&self) -> usize {
        self.splats.len()
    }

    /// Returns `true` if the cloud is empty.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.splats.is_empty()
    }

    /// Underlying slice of splats.
    #[must_use]
    pub fn splats(&self) -> &[GaussianSplat] {
        &self.splats
    }

    /// World-space bounding box of splat centers.
    #[must_use]
    pub const fn bounds(&self) -> Option<Aabb> {
        self.bounds
    }

    /// Projects visible splats into 2D screen space and sorts them deterministically back-to-front.
    #[must_use]
    pub fn project_and_sort(
        &self,
        view: Mat4,
        proj: Mat4,
        viewport_width: u32,
        viewport_height: u32,
        min_opacity: f32,
    ) -> Vec<ProjectedSplat2D> {
        let w = viewport_width.max(1) as f32;
        let h = viewport_height.max(1) as f32;
        let vp = proj.mul_mat4(view);
        let fx = proj.elements[0] * w * 0.5;
        let fy = proj.elements[5] * h * 0.5;

        let mut projected = Vec::new();
        for (idx, s) in self.splats.iter().enumerate() {
            if s.opacity < min_opacity {
                continue;
            }
            let Some(vpos) = view.transform_point(s.position) else {
                continue;
            };
            // Right-handed camera looks down -Z
            let depth = -vpos.z;
            if depth <= 0.05 {
                continue;
            }
            let Some(ndc) = vp.transform_point(s.position) else {
                continue;
            };
            if ndc.x.abs() > 1.3 || ndc.y.abs() > 1.3 || ndc.z < 0.0 || ndc.z > 1.0 {
                continue;
            }

            // Approximate isotropic/anisotropic 2D covariance via EWA Jacobian
            let max_scale = s.scale.x.max(s.scale.y).max(s.scale.z).max(1e-4);
            let var_x = ((fx * max_scale) / depth).powi(2) + 0.3;
            let var_y = ((fy * max_scale) / depth).powi(2) + 0.3;
            let det = (var_x * var_y).max(1e-6);
            let conic = [var_y / det, 0.0, var_x / det];
            let radius_px = (3.0 * var_x.max(var_y).sqrt()).min(w.max(h));

            projected.push(ProjectedSplat2D {
                source_index: idx,
                ndc_pos: [ndc.x, ndc.y, depth],
                conic,
                radius_px,
                rgba: [s.color[0], s.color[1], s.color[2], s.opacity],
            });
        }

        // Back-to-front deterministic sort (largest depth first, tie-break by source_index)
        projected.sort_by(|a, b| {
            b.ndc_pos[2]
                .total_cmp(&a.ndc_pos[2])
                .then_with(|| a.source_index.cmp(&b.source_index))
        });
        projected
    }

    /// Parses an ASCII `.ply` point/splat cloud (`x y z [r g b] [opacity] [scale]`) with a strict cap.
    pub fn parse_ascii_ply(text: &str, max_splats: usize) -> Result<Self, &'static str> {
        let mut lines = text.lines();
        if lines.next().map(str::trim) != Some("ply") {
            return Err("missing ply header");
        }
        let mut vertex_count = 0usize;
        let mut in_header = true;
        for line in lines.by_ref() {
            let trimmed = line.trim();
            if let Some(rest) = trimmed.strip_prefix("element vertex ") {
                vertex_count = rest.trim().parse().map_err(|_| "invalid vertex count")?;
            } else if trimmed == "end_header" {
                in_header = false;
                break;
            }
        }
        if in_header {
            return Err("unterminated ply header");
        }
        if vertex_count > max_splats {
            return Err("ply vertex count exceeds safety limit");
        }

        let mut splats = Vec::with_capacity(vertex_count.min(4096));
        for line in lines.take(vertex_count) {
            let cols: Vec<f32> = line
                .split_whitespace()
                .filter_map(|t| t.parse::<f32>().ok())
                .collect();
            if cols.len() < 3 {
                continue;
            }
            let color = if cols.len() >= 6 {
                let scale = if cols[3] > 1.0 || cols[4] > 1.0 || cols[5] > 1.0 {
                    1.0 / 255.0
                } else {
                    1.0
                };
                [cols[3] * scale, cols[4] * scale, cols[5] * scale]
            } else {
                [0.85, 0.55, 0.22]
            };
            let opacity = cols.get(6).copied().unwrap_or(0.9).clamp(0.0, 1.0);
            let sc = cols.get(7).copied().unwrap_or(0.04).max(1e-4);
            splats.push(GaussianSplat {
                position: Vec3::new(cols[0], cols[1], cols[2]),
                scale: Vec3::new(sc, sc, sc),
                rotation: Quat::IDENTITY,
                opacity,
                color,
            });
        }

        Ok(Self::from_splats(splats))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn projects_and_sorts_splats_back_to_front() {
        let cloud = SplatCloud::from_splats(vec![
            GaussianSplat {
                position: Vec3::new(0.0, 0.0, -2.0),
                scale: Vec3::new(0.1, 0.1, 0.1),
                rotation: Quat::IDENTITY,
                opacity: 0.9,
                color: [1.0, 0.6, 0.2],
            },
            GaussianSplat {
                position: Vec3::new(0.0, 0.0, -6.0),
                scale: Vec3::new(0.15, 0.15, 0.15),
                rotation: Quat::IDENTITY,
                opacity: 0.8,
                color: [0.2, 0.6, 1.0],
            },
        ]);

        let view = Mat4::look_at_rh(Vec3::ZERO, Vec3::new(0.0, 0.0, -1.0), Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
        let sorted = cloud.project_and_sort(view, proj, 1280, 720, 0.05);
        assert_eq!(sorted.len(), 2);
        assert_eq!(sorted[0].source_index, 1); // Farther splat first
        assert_eq!(sorted[1].source_index, 0);
        assert!(sorted[0].ndc_pos[2] > sorted[1].ndc_pos[2]);
    }

    #[test]
    fn parses_ascii_ply_cloud_with_bounds() {
        let ply = "ply\nformat ascii 1.0\nelement vertex 2\nend_header\n0 0 0 255 128 0 0.9 0.05\n1 2 3 128 255 64 0.8 0.04\n";
        let cloud = SplatCloud::parse_ascii_ply(ply, 100).unwrap();
        assert_eq!(cloud.len(), 2);
        assert!(cloud.bounds().is_some());
    }
}
