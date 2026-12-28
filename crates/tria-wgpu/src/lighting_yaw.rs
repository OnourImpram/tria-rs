//! Explicit native authored HDR IBL yaw admission. No visible backdrop or material ABI changes.
use std::f32::consts::{FRAC_PI_2, PI};

use tria_geometry::Topology;
use tria_math::Vec3;
use tria_render::{Draw, Fog, Frame, ShadingModel, ToneMapMode};
use wgpu::{TextureFormatFeatureFlags as Flags, TextureUsages as Usages};

use crate::{
    GpuError,
    pipeline::{DEPTH_FORMAT, HDR_FORMAT},
};

/// Denial of an explicit native authored HDR IBL yaw request.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuEnvironmentLightingYawError {
    /// The represented yaw was outside the finite interval [-PI, PI].
    InvalidYaw,
    /// The renderer is not native Full tier.
    UnsupportedTier,
    /// Missing, procedural, malformed, negative or nonfinite authored HDR data.
    InvalidSource,
    /// The bounded HDR source, coefficient, intensity or prefiltered range was exceeded.
    SourceRange,
    /// A camera, authored draw, profile or enabled device capability was outside this route.
    UnsupportedFrame,
    /// An ordinary frame, target or graphics backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuEnvironmentLightingYawError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidYaw => f.write_str("IBL yaw must be finite in [-PI, PI]"),
            Self::UnsupportedTier => f.write_str("IBL yaw requires native Full tier"),
            Self::InvalidSource => {
                f.write_str("IBL yaw requires valid authored linear HDR source data")
            }
            Self::SourceRange => f.write_str("IBL yaw source or lighting range exceeded"),
            Self::UnsupportedFrame => {
                f.write_str("IBL yaw requires the admitted static opaque HDR profile")
            }
            Self::Gpu(e) => std::fmt::Display::fmt(e, f),
        }
    }
}

impl std::error::Error for GpuEnvironmentLightingYawError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuEnvironmentLightingYawError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

// Previously-zero private IBL flag and SH padding; exact cardinal modes
// avoid residual sin(PI)/cos(PI/2) and both signed zeros keep literal old bits.
pub(crate) fn yaw_parameters(yaw: f32) -> Result<(u32, f32, f32), GpuEnvironmentLightingYawError> {
    if !(-PI..=PI).contains(&yaw) {
        return Err(GpuEnvironmentLightingYawError::InvalidYaw);
    }
    Ok(if yaw == 0.0 {
        (0, 0.0, 0.0)
    } else if yaw == FRAC_PI_2 {
        (1, 0.0, 0.0)
    } else if yaw == -FRAC_PI_2 {
        (2, 0.0, 0.0)
    } else if yaw.abs() == PI {
        (3, 0.0, 0.0)
    } else {
        let (sin, cos) = yaw.sin_cos();
        (4, cos, sin)
    })
}

pub(crate) fn supported_gpu(adapter: &wgpu::Adapter, device: &wgpu::Device, samples: u32) -> bool {
    let features = |format: wgpu::TextureFormat| {
        [
            adapter.get_texture_format_features(format),
            format.guaranteed_format_features(device.features()),
        ]
    };
    matches!(samples, 1 | 4)
        && features(HDR_FORMAT).into_iter().all(|f| {
            f.allowed_usages
                .contains(Usages::TEXTURE_BINDING | Usages::COPY_DST | Usages::RENDER_ATTACHMENT)
                && f.flags.contains(Flags::FILTERABLE | Flags::BLENDABLE)
        })
        && (samples != 4
            || [
                (
                    HDR_FORMAT,
                    Flags::MULTISAMPLE_X4 | Flags::MULTISAMPLE_RESOLVE,
                ),
                (DEPTH_FORMAT, Flags::MULTISAMPLE_X4),
            ]
            .into_iter()
            .all(|(format, flags)| {
                features(format).into_iter().all(|f| {
                    f.allowed_usages.contains(Usages::RENDER_ATTACHMENT) && f.flags.contains(flags)
                })
            }))
        && device.limits().max_texture_dimension_2d >= 64
        && device.limits().max_texture_array_layers >= 6
}

// Same represented rigid camera proof as the existing explicit CPU optical
// profiles; keep it private to native GPU admission (no new shared API).
pub(crate) fn canonical_camera(frame: &Frame) -> bool {
    if frame.jitter_offset != [0.0; 2]
        || frame.view_projection != frame.unjittered_view_projection()
    {
        return false;
    }
    let projection = frame.unjittered_projection_matrix();
    if !projection.is_finite()
        || !frame.view.is_finite()
        || projection.mul_mat4(frame.view) != frame.view_projection
    {
        return false;
    }
    let e = frame.view.elements;
    if [e[3], e[7], e[11], e[15]] != [0.0, 0.0, 0.0, 1.0] {
        return false;
    }
    let right = Vec3::new(e[0], e[4], e[8]);
    let up = Vec3::new(e[1], e[5], e[9]);
    let back = Vec3::new(e[2], e[6], e[10]);
    const TOLERANCE: f32 = 1e-4;
    if [right, up, back]
        .into_iter()
        .any(|axis| (axis.length_squared() - 1.0).abs() > TOLERANCE)
        || right.dot(up).abs() > TOLERANCE
        || right.dot(back).abs() > TOLERANCE
        || up.dot(back).abs() > TOLERANCE
        || right.cross(up).dot(back) <= 0.0
    {
        return false;
    }
    let eye = frame
        .view
        .transform_vec4([frame.eye.x, frame.eye.y, frame.eye.z, 1.0]);
    if !eye.iter().all(|v| v.is_finite())
        || eye[..3].iter().any(|v| v.abs() > TOLERANCE)
        || eye[3] != 1.0
    {
        return false;
    }
    let p = projection.elements;
    if p[0] <= 0.0 || p[5] <= 0.0 {
        return false;
    }
    if frame.orthographic_mesh_view_direction().is_some() {
        return true;
    }
    // Conventional finite symmetric RH perspective, not custom or combined-only.
    p[10] < -1.0
        && p[14] < 0.0
        && p[11] == -1.0
        && p[15] == 0.0
        && [p[1], p[2], p[3], p[4], p[6], p[7], p[8], p[9], p[12], p[13]]
            .into_iter()
            .all(|v| v == 0.0)
}

pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    canonical_camera(frame)
        && p.tone_map == ToneMapMode::Linear && p.exposure == 1.0
        && !p.bloom_enabled && !p.ssao_enabled && !p.taa_enabled && !p.ssr_enabled
        && !p.volumetric_fog_enabled && !p.dof_enabled && !p.motion_blur_enabled && !p.fxaa_enabled
        && p.vignette == 0.0 && p.chromatic_aberration == 0.0 && p.film_grain == 0.0
        && frame.clear[3] == 1.0 && matches!(frame.lights.fog, Fog::None)
        && !frame.has_outline()
        && frame.csm.is_none() && frame.shadow_casters.is_empty() && frame.caster_bounds.is_none()
        && frame.lights.spot_shadows.is_empty() && frame.lights.point_shadows.is_empty()
        && frame.debug_lines.is_empty() && frame.particle_batches.is_empty() && frame.splat_batches.is_empty()
        && frame.custom_shaders.is_empty() && frame.skin_palettes.is_empty()
        // Check every original draw, not only the visible prepared stream.
        && frame.draws.iter().all(supported_draw)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    let det = crate::scene::upper3_det(draw.model);
    draw.mesh.topology() == Topology::TriangleList
        && draw.model.is_affine()
        && det.is_finite()
        && det > 0.0
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && m.base_color[3] == 1.0
        && m.base_color[..3].iter().all(|v| (0.0..=1.0).contains(v))
        && !m.blend
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.mesh.colors().is_none()
}
