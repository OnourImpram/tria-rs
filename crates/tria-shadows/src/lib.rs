//! Cascaded Shadow Maps (CSM), Practical Split Scheme (PSSM), texel-snapped
//! stabilization, and deterministic CPU PCF shadow rasterization for Tria.rs.

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};

/// Maximum number of shadow cascades supported by the CSM controller.
pub const MAX_CASCADES: usize = 4;

/// Configuration for Cascaded Shadow Maps.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CsmConfig {
    /// Number of cascades (`1..=4`).
    pub cascade_count: usize,
    /// Practical Split Scheme blend factor (`0.0` = uniform, `1.0` = logarithmic, `0.65` recommended).
    pub lambda: f32,
    /// Shadow map resolution in texels per cascade (e.g. `1024`, `2048`).
    pub resolution: u32,
    /// Maximum shadow distance from camera.
    pub max_distance: f32,
    /// Constant depth bias to prevent shadow acne.
    pub depth_bias: f32,
    /// Normal-offset bias along surface normal.
    pub normal_bias: f32,
}

impl Default for CsmConfig {
    fn default() -> Self {
        Self {
            cascade_count: 4,
            lambda: 0.65,
            resolution: 1024,
            max_distance: 120.0,
            depth_bias: 0.0015,
            normal_bias: 0.02,
        }
    }
}

/// Computed light-space projection for a single shadow cascade.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ShadowCascade {
    /// Near view-space split distance.
    pub split_near: f32,
    /// Far view-space split distance.
    pub split_far: f32,
    /// Combined light view-projection matrix (WebGPU `[0, 1]` depth).
    pub light_view_proj: Mat4,
    /// World-space radius of the bounding sphere enclosing this frustum slice.
    pub bounding_radius: f32,
    /// World-space texel size for normal-offset bias scaling.
    pub texel_size: f32,
}

/// Computes PSSM split depths between `near` and `far` for `cascade_count` cascades.
#[must_use]
pub fn compute_pssm_splits(near: f32, far: f32, cascade_count: usize, lambda: f32) -> Vec<f32> {
    let n = cascade_count.clamp(1, MAX_CASCADES);
    let near = near.max(1e-3);
    let far = far.max(near + 1e-2);
    let l = lambda.clamp(0.0, 1.0);
    let mut splits = Vec::with_capacity(n + 1);
    splits.push(near);
    for i in 1..=n {
        let p = i as f32 / n as f32;
        let log_split = near * (far / near).powf(p);
        let uni_split = near + (far - near) * p;
        splits.push(l * log_split + (1.0 - l) * uni_split);
    }
    splits
}

/// Computes stabilized, texel-snapped [`ShadowCascade`] matrices for a directional light.
///
/// Snapping the orthographic projection center to shadow-map texel increments eliminates
/// shimmering ("shadow swimming") when the camera translates.
#[must_use]
pub fn compute_cascades(
    camera_view: Mat4,
    fov_y: f32,
    aspect: f32,
    near: f32,
    far: f32,
    light_direction: Vec3,
    config: CsmConfig,
) -> Vec<ShadowCascade> {
    compute_cascades_impl(
        camera_view,
        (fov_y, aspect, near, far),
        None,
        light_direction,
        config,
    )
}

fn compute_cascades_impl(
    camera_view: Mat4,
    (fov_y, aspect, near, far): (f32, f32, f32, f32),
    asymmetric_projection: Option<Mat4>,
    light_direction: Vec3,
    config: CsmConfig,
) -> Vec<ShadowCascade> {
    let clamped_far = far.min(config.max_distance.max(near + 1.0));
    let splits = compute_pssm_splits(near, clamped_far, config.cascade_count, config.lambda);
    let inv_view = camera_view.inverse().unwrap_or(Mat4::IDENTITY);
    let l_dir = light_direction
        .try_normalize()
        .unwrap_or(Vec3::new(0.0, -1.0, 0.0));
    let up = if l_dir.y.abs() > 0.98 {
        Vec3::Z
    } else {
        Vec3::Y
    };
    let res = config.resolution.max(16) as f32;

    let mut cascades = Vec::with_capacity(splits.len().saturating_sub(1));
    let tan_half_y = (fov_y * 0.5).tan();
    let tan_half_x = tan_half_y * aspect.max(0.1);

    for pair in splits.windows(2) {
        let zn = pair[0];
        let zf = pair[1];

        // 8 frustum corners in view space (right-handed, looking along -Z)
        let xn = zn * tan_half_x;
        let yn = zn * tan_half_y;
        let xf = zf * tan_half_x;
        let yf = zf * tan_half_y;
        let symmetric_corners = [
            Vec3::new(-xn, -yn, -zn),
            Vec3::new(xn, -yn, -zn),
            Vec3::new(xn, yn, -zn),
            Vec3::new(-xn, yn, -zn),
            Vec3::new(-xf, -yf, -zf),
            Vec3::new(xf, -yf, -zf),
            Vec3::new(xf, yf, -zf),
            Vec3::new(-xf, yf, -zf),
        ];

        let view_corners = asymmetric_projection
            .and_then(|p| p.perspective_slice_corners(zn, zf))
            .unwrap_or(symmetric_corners);

        let mut world_corners = [Vec3::ZERO; 8];
        let mut center = Vec3::ZERO;
        for (i, c) in view_corners.iter().enumerate() {
            let wc = inv_view.transform_point(*c).unwrap_or(*c);
            world_corners[i] = wc;
            center += wc;
        }
        center /= 8.0;

        let mut radius = 0.0_f32;
        for wc in &world_corners {
            radius = radius.max((*wc - center).length());
        }
        // Round radius up slightly for rotation invariance and reserve margin for texel snapping.
        radius = (radius * 16.0).ceil() / 16.0;
        let half = radius * (1.0 + 2.0 / res);
        let texel_size = (half * 2.0) / res;

        let raw_light_view =
            Mat4::look_at_rh(center - l_dir * (radius * 2.5), center, up).unwrap_or(Mat4::IDENTITY);

        // Snap the world origin in light space to exact shadow-map texel increments so
        // world-space texels remain locked under camera translation (zero shimmer).
        let origin_ls = raw_light_view
            .transform_point(Vec3::ZERO)
            .unwrap_or(Vec3::ZERO);
        let snapped_origin_x = (origin_ls.x / texel_size).round() * texel_size;
        let snapped_origin_y = (origin_ls.y / texel_size).round() * texel_size;
        let offset_x = snapped_origin_x - origin_ls.x;
        let offset_y = snapped_origin_y - origin_ls.y;

        let ortho = Mat4::orthographic_rh_zo(
            -half - offset_x,
            half - offset_x,
            -half - offset_y,
            half - offset_y,
            0.1,
            radius * 6.0,
        )
        .unwrap_or(Mat4::IDENTITY);

        cascades.push(ShadowCascade {
            split_near: zn,
            split_far: zf,
            light_view_proj: ortho.mul_mat4(raw_light_view),
            bounding_radius: half,
            texel_size,
        });
    }

    cascades
}

/// Extracts `(fov_y, aspect, near, far)` from a right-handed WebGPU (`[0, 1]` Z) perspective matrix.
///
/// Returns `None` for orthographic or non-perspective matrices.
#[must_use]
pub fn extract_perspective_params(projection: Mat4) -> Option<(f32, f32, f32, f32)> {
    let e = projection.elements;
    if (e[11] + 1.0).abs() > 1e-4 || e[15].abs() > 1e-4 || e[0] <= 1e-6 || e[5] <= 1e-6 {
        return None;
    }
    let m22 = e[10];
    let m32 = e[14];
    if m22.abs() < 1e-6 || (m22 + 1.0).abs() < 1e-6 {
        return None;
    }
    let near = m32 / m22;
    let far = m32 / (m22 + 1.0);
    let fov_y = 2.0 * (1.0 / e[5]).atan();
    let aspect = e[5] / e[0];
    if near.is_finite()
        && far.is_finite()
        && fov_y.is_finite()
        && aspect.is_finite()
        && near > 0.0
        && far > near
        && fov_y > 0.0
        && aspect > 0.0
    {
        Some((fov_y, aspect, near, far))
    } else {
        None
    }
}

/// Computes cascades directly from a camera's `view` and perspective `projection` matrices.
/// Includes standard off-axis X/Y shears, such as the per-eye stereo frustum.
///
/// Falls back to a default perspective frustum when `projection` is not a perspective matrix.
#[must_use]
pub fn compute_cascades_for_camera(
    camera_view: Mat4,
    camera_projection: Mat4,
    light_direction: Vec3,
    config: CsmConfig,
) -> Vec<ShadowCascade> {
    let params = extract_perspective_params(camera_projection);
    let asymmetric = params
        .is_some_and(|_| {
            camera_projection.elements[8] != 0.0 || camera_projection.elements[9] != 0.0
        })
        .then_some(camera_projection);
    compute_cascades_impl(
        camera_view,
        params.unwrap_or((1.0, 1.0, 0.1, config.max_distance)),
        asymmetric,
        light_direction,
        config,
    )
}

/// Deterministic CPU depth-only shadow map with 3x3 PCF sampling for reference rendering and testing.
#[derive(Clone, Debug)]
pub struct ShadowMap {
    width: u32,
    height: u32,
    depth: Vec<f32>,
    light_view_proj: Mat4,
}

impl ShadowMap {
    /// Creates a cleared shadow map (`depth = 1.0`).
    #[must_use]
    pub fn new(width: u32, height: u32, light_view_proj: Mat4) -> Self {
        let w = width.max(1);
        let h = height.max(1);
        Self {
            width: w,
            height: h,
            depth: vec![1.0; (w as usize) * (h as usize)],
            light_view_proj,
        }
    }

    /// Rasterizes a mesh's triangles into the shadow depth buffer.
    pub fn rasterize_mesh(&mut self, mesh: &MeshData, model: Mat4) {
        let mvp = self.light_view_proj.mul_mat4(model);
        let verts = mesh.vertices();
        let w = self.width as f32;
        let h = self.height as f32;

        for tri in mesh.indices().as_chunks::<3>().0 {
            let Some(p0) = mvp.transform_point(verts[tri[0] as usize].position) else {
                continue;
            };
            let Some(p1) = mvp.transform_point(verts[tri[1] as usize].position) else {
                continue;
            };
            let Some(p2) = mvp.transform_point(verts[tri[2] as usize].position) else {
                continue;
            };

            let s0 = [(p0.x * 0.5 + 0.5) * w, (0.5 - p0.y * 0.5) * h, p0.z];
            let s1 = [(p1.x * 0.5 + 0.5) * w, (0.5 - p1.y * 0.5) * h, p1.z];
            let s2 = [(p2.x * 0.5 + 0.5) * w, (0.5 - p2.y * 0.5) * h, p2.z];

            let min_x = s0[0].min(s1[0]).min(s2[0]).floor().max(0.0) as u32;
            let max_x = s0[0].max(s1[0]).max(s2[0]).ceil().min(w - 1.0) as u32;
            let min_y = s0[1].min(s1[1]).min(s2[1]).floor().max(0.0) as u32;
            let max_y = s0[1].max(s1[1]).max(s2[1]).ceil().min(h - 1.0) as u32;

            let area = (s1[0] - s0[0]) * (s2[1] - s0[1]) - (s2[0] - s0[0]) * (s1[1] - s0[1]);
            if area.abs() < 1e-6 {
                continue;
            }
            let inv_area = 1.0 / area;

            for y in min_y..=max_y {
                for x in min_x..=max_x {
                    let px = x as f32 + 0.5;
                    let py = y as f32 + 0.5;
                    let w0 = ((s1[0] - px) * (s2[1] - py) - (s2[0] - px) * (s1[1] - py)) * inv_area;
                    let w1 = ((s2[0] - px) * (s0[1] - py) - (s0[0] - px) * (s2[1] - py)) * inv_area;
                    let w2 = 1.0 - w0 - w1;
                    if w0 >= 0.0 && w1 >= 0.0 && w2 >= 0.0 {
                        let z = w0 * s0[2] + w1 * s1[2] + w2 * s2[2];
                        if (0.0..=1.0).contains(&z) {
                            let idx = (y as usize) * (self.width as usize) + (x as usize);
                            if z < self.depth[idx] {
                                self.depth[idx] = z;
                            }
                        }
                    }
                }
            }
        }
    }

    /// Samples visibility in `[0.0, 1.0]` using a 3x3 PCF kernel (`1.0` = fully lit, `0.0` = shadowed).
    #[must_use]
    pub fn sample_pcf(&self, world_pos: Vec3, bias: f32) -> f32 {
        let Some(ndc) = self.light_view_proj.transform_point(world_pos) else {
            return 1.0;
        };
        if ndc.x < -1.0 || ndc.x > 1.0 || ndc.y < -1.0 || ndc.y > 1.0 || ndc.z < 0.0 || ndc.z > 1.0
        {
            return 1.0;
        }
        let cx = ((ndc.x * 0.5 + 0.5) * self.width as f32) as i32;
        let cy = ((0.5 - ndc.y * 0.5) * self.height as f32) as i32;
        let mut lit = 0.0_f32;
        for oy in -1..=1 {
            for ox in -1..=1 {
                let sx = (cx + ox).clamp(0, self.width as i32 - 1) as usize;
                let sy = (cy + oy).clamp(0, self.height as i32 - 1) as usize;
                let stored = self.depth[sy * self.width as usize + sx];
                if ndc.z - bias <= stored {
                    lit += 1.0;
                }
            }
        }
        lit / 9.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pssm_splits_are_strictly_increasing() {
        let splits = compute_pssm_splits(0.1, 100.0, 4, 0.65);
        assert_eq!(splits.len(), 5);
        assert!((splits[0] - 0.1).abs() < 1e-5);
        assert!((splits[4] - 100.0).abs() < 1e-4);
        for w in splits.windows(2) {
            assert!(w[1] > w[0]);
        }
    }

    #[test]
    fn cascades_and_pcf_shadow_occluder_work() {
        let view = Mat4::look_at_rh(Vec3::new(0.0, 4.0, 8.0), Vec3::ZERO, Vec3::Y).unwrap();
        let cascades = compute_cascades(
            view,
            1.0,
            16.0 / 9.0,
            0.1,
            100.0,
            Vec3::new(0.0, -1.0, 0.0),
            CsmConfig::default(),
        );
        assert_eq!(cascades.len(), 4);
        assert!(cascades[0].texel_size < cascades[3].texel_size);

        // Occluder box at y=2 casts shadow onto origin y=0 from overhead sun
        let light_vp = Mat4::orthographic_rh_zo(-4.0, 4.0, -4.0, 4.0, 0.1, 20.0)
            .unwrap()
            .mul_mat4(Mat4::look_at_rh(Vec3::new(0.0, 10.0, 0.0), Vec3::ZERO, Vec3::Z).unwrap());
        let mut sm = ShadowMap::new(128, 128, light_vp);
        let box_mesh = MeshData::cuboid(2.0, 1.0, 2.0).unwrap();
        sm.rasterize_mesh(&box_mesh, Mat4::from_translation(Vec3::new(0.0, 2.0, 0.0)));

        let shadowed = sm.sample_pcf(Vec3::new(0.0, 0.0, 0.0), 0.005);
        let sunlit = sm.sample_pcf(Vec3::new(3.0, 0.0, 3.0), 0.005);
        assert!(shadowed < 0.2, "expected shadowed point, got {shadowed}");
        assert!(sunlit > 0.9, "expected sunlit point, got {sunlit}");
    }

    #[test]
    fn texel_snapping_locks_world_point_to_integer_texel_shifts() {
        let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
        let (fov, aspect, near, far) = extract_perspective_params(proj).unwrap();
        assert!((fov - 1.0).abs() < 1e-4);
        assert!((aspect - 16.0 / 9.0).abs() < 1e-4);
        assert!((near - 0.1).abs() < 1e-4);
        assert!((far - 100.0).abs() < 1e-2);

        let cfg = CsmConfig {
            resolution: 512,
            ..Default::default()
        };
        let sun = Vec3::new(-0.3, -0.9, 0.2).try_normalize().unwrap();
        let v1 = Mat4::look_at_rh(Vec3::new(0.0, 4.0, 8.0), Vec3::ZERO, Vec3::Y).unwrap();
        let shift = Vec3::new(0.137, 0.0, -0.291);
        let v2 = Mat4::look_at_rh(Vec3::new(0.0, 4.0, 8.0) + shift, shift, Vec3::Y).unwrap();
        let c1 = compute_cascades_for_camera(v1, proj, sun, cfg);
        let c2 = compute_cascades_for_camera(v2, proj, sun, cfg);
        let probe = Vec3::new(1.25, 0.5, -0.75);
        for (a, b) in c1.iter().zip(c2.iter()) {
            let p1 = a.light_view_proj.transform_point(probe).unwrap();
            let p2 = b.light_view_proj.transform_point(probe).unwrap();
            let du = (p2.x - p1.x) * 0.5 * cfg.resolution as f32;
            let dv = (p2.y - p1.y) * 0.5 * cfg.resolution as f32;
            assert!(
                (du - du.round()).abs() < 1e-3 && (dv - dv.round()).abs() < 1e-3,
                "shadow texel drift must be integer: du={du}, dv={dv}"
            );
        }
    }
}
