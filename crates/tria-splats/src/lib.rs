//! 3D Gaussian Splatting core for Tria.rs: bounded splat clouds, 3D covariance
//! computation, true anisotropic 2D EWA Jacobian projection, degree 0-3 spherical
//! harmonics evaluation, deterministic depth sorting, bounded ASCII & binary
//! little-endian `.ply` loading, data-only standalone SPZ v3 decoding, and
//! procedural demo cloud generation.

mod ply;
mod spz;

use std::f32::consts::TAU;

use tria_geometry::Aabb;
use tria_math::{Mat3, Mat4, Quat, Vec3};

pub use ply::{MAX_3DGS_DECODED_BYTES, MAX_HEADER_BYTES, MAX_PLY_BYTES, MAX_PROPERTIES, SH_C0};
pub use spz::{DecodedSpz, MAX_SPZ_BYTES};

/// A single anisotropic 3D Gaussian splat primitive.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GaussianSplat {
    /// World-space Gaussian mean (center).
    pub position: Vec3,
    /// Linear standard deviations `(sx, sy, sz)` (> 0).
    pub scale: Vec3,
    /// Orientation quaternion (scalar-first).
    pub rotation: Quat,
    /// Opacity in `[0.0, 1.0]`.
    pub opacity: f32,
    /// Base linear RGB color (0th-order Spherical Harmonics DC term already mapped when loaded from `.ply`).
    /// With higher-order SH from the strict loader, the DC offset remains signed
    /// until all view-dependent terms have been added by `SplatCloud::evaluate_color`.
    pub color: [f32; 3],
}

impl GaussianSplat {
    /// Computes the symmetric 3D covariance matrix `Sigma = R S S^T R^T` as a [`Mat3`].
    #[must_use]
    pub fn covariance_3d(&self) -> Mat3 {
        let r = Mat3::from_quat(self.rotation).unwrap_or(Mat3::IDENTITY);
        let s = Mat3::from_cols(
            Vec3::new(self.scale.x.max(1e-5), 0.0, 0.0),
            Vec3::new(0.0, self.scale.y.max(1e-5), 0.0),
            Vec3::new(0.0, 0.0, self.scale.z.max(1e-5)),
        );
        let m = r.mul_mat3(&s);
        m.mul_mat3(&m.transpose())
    }
}

/// Screen-space projected 2D Gaussian ellipse ready for instanced quad rasterization.
///
/// The conic `(a, b, c)` corresponds to `Sigma_2d^{-1}` in pixel units centered on
/// `ndc_pos` with Y-up NDC orientation: `exp(-0.5 * (a*dx^2 + 2*b*dx*dy + c*dy^2))`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ProjectedSplat2D {
    /// Index in the source [`SplatCloud`].
    pub source_index: usize,
    /// NDC center `(x, y)` and view-space depth `z` (`> 0`).
    pub ndc_pos: [f32; 3],
    /// Symmetric 2D conic inverse covariance `(a, b, c)`.
    pub conic: [f32; 3],
    /// Conservative 3-sigma screen-space bounding radius in pixels.
    pub radius_px: f32,
    /// View-dependent linear RGBA color + opacity.
    pub rgba: [f32; 4],
}

/// Raw 3D Gaussian record layout matching `tria_render::SplatRecord` fields without creating a dependency cycle.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RawSplatExport {
    /// World-space mean `(x, y, z)`.
    pub position: [f32; 3],
    /// Opacity in `[0.0, 1.0]`.
    pub opacity: f32,
    /// 3D linear scale `(sx, sy, sz)`.
    pub scale: [f32; 3],
    /// Orientation quaternion `[x, y, z, w]`.
    pub rotation_xyzw: [f32; 4],
    /// Linear RGBA color (`rgb` + `opacity` in `a`).
    pub color: [f32; 4],
}

/// Bounded collection of 3D Gaussian splats with optional degree 1-3 SH coefficients and spatial bounds.
#[derive(Clone, Debug, Default)]
pub struct SplatCloud {
    splats: Vec<GaussianSplat>,
    sh_degree: u8,
    sh_rest: Option<Vec<[[f32; 3]; 15]>>,
    bounds: Option<Aabb>,
}

impl SplatCloud {
    /// Hard safety cap on splats loaded from untrusted input.
    pub const DEFAULT_MAX_SPLATS: usize = 2_000_000;

    /// Creates a new degree-0 [`SplatCloud`], filtering non-finite entries.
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
        let bounds = compute_bounds(&clean);
        Self {
            splats: clean,
            sh_degree: 0,
            sh_rest: None,
            bounds,
        }
    }

    /// Creates a [`SplatCloud`] carrying higher-order Spherical Harmonics coefficients (degree `1..=3`).
    #[must_use]
    pub fn from_splats_with_sh(
        splats: Vec<GaussianSplat>,
        sh_degree: u8,
        sh_rest: Vec<[[f32; 3]; 15]>,
    ) -> Self {
        let deg = sh_degree.min(3);
        let mut clean = Vec::with_capacity(splats.len());
        let mut clean_sh = Vec::with_capacity(splats.len());
        for (i, s) in splats.into_iter().enumerate() {
            if s.position.is_finite()
                && s.scale.is_finite()
                && s.opacity.is_finite()
                && s.color.iter().all(|c| c.is_finite())
            {
                clean.push(s);
                clean_sh.push(sh_rest.get(i).copied().unwrap_or([[0.0; 3]; 15]));
            }
        }
        let bounds = compute_bounds(&clean);
        Self {
            splats: clean,
            sh_degree: deg,
            sh_rest: if deg > 0 { Some(clean_sh) } else { None },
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

    /// Active Spherical Harmonics degree (`0..=3`).
    #[must_use]
    pub const fn sh_degree(&self) -> u8 {
        self.sh_degree
    }

    /// Optional per-splat higher-order SH coefficients (`f_rest` packed as `[coeff][rgb]`).
    #[must_use]
    pub fn sh_rest(&self) -> Option<&[[[f32; 3]; 15]]> {
        self.sh_rest.as_deref()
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

    /// Exports raw 3D Gaussian records ready to convert into `tria_render::SplatBatch`.
    #[must_use]
    pub fn raw_records(&self) -> Vec<RawSplatExport> {
        self.splats
            .iter()
            .map(|s| RawSplatExport {
                position: s.position.to_array(),
                opacity: s.opacity,
                scale: s.scale.to_array(),
                rotation_xyzw: [s.rotation.x, s.rotation.y, s.rotation.z, s.rotation.w],
                color: [s.color[0], s.color[1], s.color[2], s.opacity],
            })
            .collect()
    }

    /// Evaluates linear RGB color for splat `idx` viewed along unit direction `dir` (camera -> splat).
    #[must_use]
    pub fn evaluate_color(&self, idx: usize, dir: Vec3) -> [f32; 3] {
        let base = self.splats[idx].color;
        let Some(rest_all) = &self.sh_rest else {
            return base;
        };
        if self.sh_degree == 0 {
            return base;
        }
        let sh = &rest_all[idx];
        let x = dir.x;
        let y = dir.y;
        let z = dir.z;
        let mut r = base[0];
        let mut g = base[1];
        let mut b = base[2];
        let add = |r: &mut f32, g: &mut f32, b: &mut f32, basis: f32, c: [f32; 3]| {
            *r += basis * c[0];
            *g += basis * c[1];
            *b += basis * c[2];
        };

        // Degree 1 (indices 0..3)
        const C1: f32 = 0.488_602_5;
        add(&mut r, &mut g, &mut b, -C1 * y, sh[0]);
        add(&mut r, &mut g, &mut b, C1 * z, sh[1]);
        add(&mut r, &mut g, &mut b, -C1 * x, sh[2]);

        if self.sh_degree >= 2 {
            let xx = x * x;
            let yy = y * y;
            let zz = z * z;
            let xy = x * y;
            let yz = y * z;
            let xz = x * z;
            add(&mut r, &mut g, &mut b, 1.092_548_4 * xy, sh[3]);
            add(&mut r, &mut g, &mut b, -1.092_548_4 * yz, sh[4]);
            add(
                &mut r,
                &mut g,
                &mut b,
                0.315_391_57 * (2.0 * zz - xx - yy),
                sh[5],
            );
            add(&mut r, &mut g, &mut b, -1.092_548_4 * xz, sh[6]);
            add(&mut r, &mut g, &mut b, 0.546_274_2 * (xx - yy), sh[7]);

            if self.sh_degree >= 3 {
                add(
                    &mut r,
                    &mut g,
                    &mut b,
                    -0.590_043_6 * y * (3.0 * xx - yy),
                    sh[8],
                );
                add(&mut r, &mut g, &mut b, 2.890_611_4 * xy * z, sh[9]);
                add(
                    &mut r,
                    &mut g,
                    &mut b,
                    -0.457_045_8 * y * (4.0 * zz - xx - yy),
                    sh[10],
                );
                add(
                    &mut r,
                    &mut g,
                    &mut b,
                    0.373_176_34 * z * (2.0 * zz - 3.0 * xx - 3.0 * yy),
                    sh[11],
                );
                add(
                    &mut r,
                    &mut g,
                    &mut b,
                    -0.457_045_8 * x * (4.0 * zz - xx - yy),
                    sh[12],
                );
                add(&mut r, &mut g, &mut b, 1.445_305_7 * z * (xx - yy), sh[13]);
                add(
                    &mut r,
                    &mut g,
                    &mut b,
                    -0.590_043_6 * x * (xx - 3.0 * yy),
                    sh[14],
                );
            }
        }
        [r.max(0.0), g.max(0.0), b.max(0.0)]
    }

    /// Projects visible splats using TRUE anisotropic 2D EWA Jacobian covariance
    /// `Sigma' = J * W * Sigma3D * W^T * J^T + 0.3 * I` and sorts deterministically back-to-front.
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
        let p00 = proj.elements[0].max(1e-5);
        let p11 = proj.elements[5].max(1e-5);
        let fx = p00 * w * 0.5;
        let fy = p11 * h * 0.5;
        let lim_x = 1.3 / p00;
        let lim_y = 1.3 / p11;
        let w3 = Mat3::from_mat4(&view);
        let camera_pos = view
            .inverse()
            .and_then(|inv| inv.transform_point(Vec3::ZERO))
            .unwrap_or(Vec3::ZERO);

        let mut projected = Vec::new();
        for (idx, s) in self.splats.iter().enumerate() {
            if s.opacity < min_opacity {
                continue;
            }
            let Some(vpos) = view.transform_point(s.position) else {
                continue;
            };
            // Right-handed view looks down -Z, so depth d = -vpos.z.
            let depth = -vpos.z;
            if depth <= 0.05 {
                continue;
            }
            let Some(ndc) = vp.transform_point(s.position) else {
                continue;
            };
            if ndc.z < 0.0 || ndc.z > 1.0 {
                continue;
            }
            // Beyond the legacy guard band, allow only a capped quad
            // that intersects the viewport. Match the shader offset order.
            let outside_guard = ndc.x.abs() > 1.3 || ndc.y.abs() > 1.3;
            let intersects = |radius: f32| {
                radius.is_finite()
                    && ndc.x.abs() - (radius / w) * 2.0 <= 1.0
                    && ndc.y.abs() - (radius / h) * 2.0 <= 1.0
            };
            if outside_guard && !intersects(w.max(h)) {
                continue;
            }

            // Clamp grazing ratios to prevent EWA Jacobian blow-up outside guard band.
            let tx = (vpos.x / depth).clamp(-lim_x, lim_x) * depth;
            let ty = (vpos.y / depth).clamp(-lim_y, lim_y) * depth;
            let inv_d = 1.0 / depth;
            let inv_d2 = inv_d * inv_d;

            // Perspective projection Jacobian J (2x3) for Y-up NDC pixel coordinates:
            //   u = fx * tx / (-tz) + w/2  => d u / d t = [fx/d, 0,  fx*tx/d^2]
            //   v = fy * ty / (-tz) + h/2  => d v / d t = [0, fy/d,  fy*ty/d^2]
            let j0 = Vec3::new(fx * inv_d, 0.0, fx * tx * inv_d2);
            let j1 = Vec3::new(0.0, fy * inv_d, fy * ty * inv_d2);

            // Transform rows of J by W^T: T = J * W (rows t0, t1).
            let w_t = w3.transpose();
            let t0 = w_t.mul_vec3(j0);
            let t1 = w_t.mul_vec3(j1);

            let sigma_3d = s.covariance_3d();
            let st0 = sigma_3d.mul_vec3(t0);
            let st1 = sigma_3d.mul_vec3(t1);

            // Symmetric 2x2 covariance Sigma' = T * Sigma_3D * T^T + 0.3 * I (low-pass filter).
            let cov_xx = t0.dot(st0) + 0.3;
            let cov_xy = t0.dot(st1);
            let cov_yy = t1.dot(st1) + 0.3;

            let det = cov_xx * cov_yy - cov_xy * cov_xy;
            if !det.is_finite() || det <= 1e-6 {
                continue;
            }
            let inv_det = 1.0 / det;
            let conic = [cov_yy * inv_det, -cov_xy * inv_det, cov_xx * inv_det];

            // Exact eigenvalues of symmetric 2x2 matrix for conservative 3-sigma radius.
            let mid = 0.5 * (cov_xx + cov_yy);
            let diff = 0.5 * (cov_xx - cov_yy);
            let disc = (diff * diff + cov_xy * cov_xy).sqrt();
            let lambda1 = (mid + disc).max(0.0);
            let radius_px = (3.0 * lambda1.sqrt()).ceil().min(w.max(h));
            if outside_guard && !intersects(radius_px) {
                continue;
            }

            let rgb = if self.sh_degree > 0 {
                let dir = (s.position - camera_pos)
                    .try_normalize()
                    .unwrap_or(Vec3::new(0.0, 0.0, -1.0));
                self.evaluate_color(idx, dir)
            } else {
                s.color
            };

            projected.push(ProjectedSplat2D {
                source_index: idx,
                ndc_pos: [ndc.x, ndc.y, depth],
                conic,
                radius_px,
                rgba: [rgb[0], rgb[1], rgb[2], s.opacity],
            });
        }

        // Back-to-front deterministic sort (largest depth first, tie-break by source_index).
        projected.sort_by(|a, b| {
            b.ndc_pos[2]
                .total_cmp(&a.ndc_pos[2])
                .then_with(|| a.source_index.cmp(&b.source_index))
        });
        projected
    }

    /// Parses standard vertex-only float32 3DGS PLY (ASCII or binary little-endian).
    /// Requires complete XYZ, DC, logit opacity, log-scale and scalar-first quaternion
    /// properties, plus a complete degree 0–3 SH coefficient set. Validates every
    /// declared record; never returns a partially parsed cloud. The caller's count
    /// limit must not exceed `DEFAULT_MAX_SPLATS`; input and decoded storage have
    /// independent hard limits. Scale must decode to finite positive and is clamped
    /// to the existing operational range. Saturated opacity logits ±infinity are valid.
    /// A conservative magnitude bound prevents overflow when accumulating SH terms.
    /// Positions are not reoriented and numeric SH colors follow the linear render path.
    pub fn parse_3dgs_ply(bytes: &[u8], max_splats: usize) -> Result<Self, &'static str> {
        ply::parse_3dgs_ply_bytes(bytes, max_splats)
    }

    /// Decode one standalone gzip SPZ v3 member into Gaussian data and source metadata.
    ///
    /// Supports degrees 0–3, twelve fractional position bits, and the antialias
    /// flag as metadata only. Rejects other versions, extensions, malformed
    /// records, trailing/concatenated members and decompression checksum failures.
    /// The caller can lower the hard count limit; compressed input, declared
    /// packed bytes, gzip metadata and decoded resident storage are bounded.
    /// Preserves numeric source coordinates without an implicit rotation, and
    /// uses the same linear RGB/SH representation as strict 3DGS PLY. This
    /// data-only API does not add a Web/scene importer or antialias renderer.
    pub fn parse_spz_v3(bytes: &[u8], max_splats: usize) -> Result<DecodedSpz, &'static str> {
        spz::decode(bytes, max_splats)
    }

    /// Parses either an ASCII or binary little-endian 3DGS `.ply` byte buffer with strict caps.
    pub fn parse_ply(bytes: &[u8], max_splats: usize) -> Result<Self, &'static str> {
        ply::parse_ply_bytes(bytes, max_splats)
    }

    /// Parses an ASCII `.ply` point/splat cloud (`x y z [r g b] [opacity] [scale]` or 3DGS properties).
    pub fn parse_ascii_ply(text: &str, max_splats: usize) -> Result<Self, &'static str> {
        ply::parse_ply_bytes(text.as_bytes(), max_splats)
    }
}

fn compute_bounds(splats: &[GaussianSplat]) -> Option<Aabb> {
    if splats.is_empty() {
        return None;
    }
    let mut min = Vec3::new(f32::INFINITY, f32::INFINITY, f32::INFINITY);
    let mut max = Vec3::new(f32::NEG_INFINITY, f32::NEG_INFINITY, f32::NEG_INFINITY);
    for s in splats {
        min = min.min(s.position);
        max = max.max(s.position);
    }
    Aabb::new(min, max)
}

/// Generates a deterministic multi-cluster colored anisotropic 3DGS demo cloud.
#[must_use]
pub fn procedural_gallery_cloud(seed: u64, count: usize) -> SplatCloud {
    let mut state = seed.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut next_f32 = || {
        state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        let bits = z ^ (z >> 31);
        ((bits >> 40) as f32) * (1.0 / ((1_u32 << 24) as f32))
    };

    let n = count.min(SplatCloud::DEFAULT_MAX_SPLATS);
    let mut splats = Vec::with_capacity(n);
    for i in 0..n {
        let cluster = i % 4;
        let t = (i as f32 / n.max(1) as f32) * TAU;
        let r1 = next_f32();
        let r2 = next_f32();
        let r3 = next_f32();
        let (position, scale, rotation, opacity, color) = match cluster {
            0 => {
                let major = 1.6;
                let minor = 0.35;
                let u = t * 4.0 + r1 * 0.25;
                let v = r2 * TAU;
                let rad = major + minor * v.cos();
                let pos = Vec3::new(rad * u.cos(), minor * v.sin() + 1.1, rad * u.sin());
                let rot = Quat::from_axis_angle(Vec3::Y, -u).unwrap_or(Quat::IDENTITY);
                (
                    pos,
                    Vec3::new(0.06, 0.04, 0.16),
                    rot,
                    0.78 + 0.18 * r3,
                    [0.95, 0.56, 0.18],
                )
            }
            1 => {
                let ang = r1 * core::f32::consts::PI;
                let z = (r2 - 0.5) * 1.4;
                let pos = Vec3::new(ang.cos() * 2.4, ang.sin() * 2.2 + 0.2, z - 0.8);
                let rot = Quat::from_axis_angle(Vec3::Z, ang).unwrap_or(Quat::IDENTITY);
                (
                    pos,
                    Vec3::new(0.05, 0.18, 0.07),
                    rot,
                    0.72 + 0.22 * r3,
                    [0.20, 0.68, 0.96],
                )
            }
            2 => {
                let rad = r1.sqrt() * 3.0;
                let ang = r2 * TAU;
                let pos = Vec3::new(rad * ang.cos(), (r3 - 0.5) * 0.08, rad * ang.sin());
                (
                    pos,
                    Vec3::new(0.18, 0.025, 0.18),
                    Quat::IDENTITY,
                    0.55 + 0.25 * (1.0 - rad / 3.0).max(0.0),
                    [0.28 + 0.18 * r3, 0.34, 0.44],
                )
            }
            _ => {
                let ang = r1 * TAU;
                let rad = 0.5 + 0.9 * r2;
                let y = 0.6 + r3 * 2.0;
                let pos = Vec3::new(rad * ang.cos() * 0.8, y, rad * ang.sin() * 0.8);
                let rot = Quat::from_axis_angle(Vec3::new(r1 - 0.5, r2 - 0.5, r3 - 0.5), r1 * TAU)
                    .unwrap_or(Quat::IDENTITY);
                let tint = if i % 8 == 3 {
                    [0.24, 0.86, 0.54]
                } else {
                    [0.88, 0.36, 0.68]
                };
                (pos, Vec3::new(0.11, 0.04, 0.06), rot, 0.82, tint)
            }
        };
        splats.push(GaussianSplat {
            position,
            scale,
            rotation,
            opacity,
            color,
        });
    }
    SplatCloud::from_splats(splats)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn test_camera() -> (Mat4, Mat4) {
        let view = Mat4::look_at_rh(Vec3::ZERO, Vec3::new(0.0, 0.0, -1.0), Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
        (view, proj)
    }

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

        let (view, proj) = test_camera();
        let sorted = cloud.project_and_sort(view, proj, 1280, 720, 0.05);
        assert_eq!(sorted.len(), 2);
        assert_eq!(sorted[0].source_index, 1);
        assert_eq!(sorted[1].source_index, 0);
        assert!(sorted[0].ndc_pos[2] > sorted[1].ndc_pos[2]);
    }

    #[test]
    fn ewa_covariance_is_truly_anisotropic_and_rotation_covariant() {
        let view = Mat4::look_at_rh(Vec3::ZERO, Vec3::new(0.0, 0.0, -1.0), Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 100.0).unwrap();
        let s_id = SplatCloud::from_splats(vec![GaussianSplat {
            position: Vec3::new(0.0, 0.0, -4.0),
            scale: Vec3::new(0.6, 0.05, 0.05),
            rotation: Quat::IDENTITY,
            opacity: 1.0,
            color: [1.0, 1.0, 1.0],
        }]);
        let p0 = s_id.project_and_sort(view, proj, 800, 800, 0.0)[0];
        assert!(p0.conic[0] * 10.0 < p0.conic[2], "conic={:?}", p0.conic);
        assert!(p0.conic[1].abs() < 1e-4);

        let s_45 = SplatCloud::from_splats(vec![GaussianSplat {
            position: Vec3::new(0.0, 0.0, -4.0),
            scale: Vec3::new(0.6, 0.05, 0.05),
            rotation: Quat::from_axis_angle(Vec3::Z, core::f32::consts::FRAC_PI_4).unwrap(),
            opacity: 1.0,
            color: [1.0, 1.0, 1.0],
        }]);
        let p45 = s_45.project_and_sort(view, proj, 800, 800, 0.0)[0];
        assert!(
            p45.conic[1].abs() > 1e-4,
            "expected off-diagonal b != 0, got {:?}",
            p45.conic
        );
        assert!((p45.conic[0] - p45.conic[2]).abs() < 1e-4);

        let s_90 = SplatCloud::from_splats(vec![GaussianSplat {
            position: Vec3::new(0.0, 0.0, -4.0),
            scale: Vec3::new(0.6, 0.05, 0.05),
            rotation: Quat::from_axis_angle(Vec3::Z, core::f32::consts::FRAC_PI_2).unwrap(),
            opacity: 1.0,
            color: [1.0, 1.0, 1.0],
        }]);
        let p90 = s_90.project_and_sort(view, proj, 800, 800, 0.0)[0];
        assert!((p90.conic[0] - p0.conic[2]).abs() < 1e-3);
        assert!((p90.conic[2] - p0.conic[0]).abs() < 1e-3);
    }

    #[test]
    fn parses_ascii_ply_cloud_with_bounds() {
        let ply = "ply\nformat ascii 1.0\nelement vertex 2\nend_header\n0 0 0 255 128 0 0.9 0.05\n1 2 3 128 255 64 0.8 0.04\n";
        let cloud = SplatCloud::parse_ascii_ply(ply, 100).unwrap();
        assert_eq!(cloud.len(), 2);
        assert!(cloud.bounds().is_some());
    }

    #[test]
    fn parses_binary_little_endian_3dgs_ply_with_sh_and_rejects_malformed() {
        let mut bytes = Vec::new();
        let header = concat!(
            "ply\n",
            "format binary_little_endian 1.0\n",
            "element vertex 1\n",
            "property float x\nproperty float y\nproperty float z\n",
            "property float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\n",
            "property float f_rest_0\nproperty float f_rest_1\nproperty float f_rest_2\n",
            "property float f_rest_3\nproperty float f_rest_4\nproperty float f_rest_5\n",
            "property float f_rest_6\nproperty float f_rest_7\nproperty float f_rest_8\n",
            "property float opacity\n",
            "property float scale_0\nproperty float scale_1\nproperty float scale_2\n",
            "property float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\n",
            "end_header\n"
        );
        bytes.extend_from_slice(header.as_bytes());
        let vals: [f32; 23] = [
            0.0, 0.0, -3.0, // pos
            0.5, 0.0, -0.5, // f_dc
            0.2, 0.1, 0.3, // f_rest R (deg 1)
            0.0, 0.0, 0.0, // f_rest G
            0.0, 0.0, 0.0, // f_rest B
            2.0, // logit opacity => ~0.8808
            -1.0, -2.0, -3.0, // log scale => exp()
            1.0, 0.0, 0.0, 0.0, // rot (w, x, y, z)
        ];
        for v in vals {
            bytes.extend_from_slice(&v.to_le_bytes());
        }

        let cloud = SplatCloud::parse_ply(&bytes, 16).unwrap();
        assert_eq!(cloud.len(), 1);
        assert_eq!(cloud.sh_degree(), 1);
        let s = cloud.splats()[0];
        assert!((s.opacity - 0.880_797).abs() < 1e-4);
        assert!((s.scale.x - (-1.0_f32).exp()).abs() < 1e-5);
        assert!((s.scale.y - (-2.0_f32).exp()).abs() < 1e-5);

        let c_fwd = cloud.evaluate_color(0, Vec3::new(0.0, 0.0, 1.0));
        let c_back = cloud.evaluate_color(0, Vec3::new(0.0, 0.0, -1.0));
        assert!(c_fwd[0] > c_back[0], "SH deg-1 view dependence failed");

        assert!(SplatCloud::parse_ply(&bytes[..bytes.len() - 4], 16).is_err());
        assert!(SplatCloud::parse_ply(&bytes, 0).is_err());
        let bad = b"ply\nformat binary_big_endian 1.0\nelement vertex 0\nend_header\n";
        assert!(SplatCloud::parse_ply(bad, 10).is_err());
    }

    #[test]
    fn procedural_gallery_cloud_is_deterministic_and_rich() {
        let a = procedural_gallery_cloud(42, 256);
        let b = procedural_gallery_cloud(42, 256);
        assert_eq!(a.len(), 256);
        assert_eq!(a.splats()[0], b.splats()[0]);
        assert_eq!(a.raw_records().len(), 256);
    }
}
