//! Explicit standalone CPU straight-alpha additive blending on original draw ordinals.
use std::fmt;

use tria_geometry::Topology;

use crate::{
    Blending, Frame, FrameError, ShadingModel, TextureFilter, ToneMapMode,
    baked_lightmap::bounded_uv_domain,
};

/// Rejected additive draw binding, unsupported frame profile, or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuAdditiveBlendError {
    /// More than 256 original draw ordinals were requested.
    TooManyDraws {
        /// Number of requested ordinals.
        count: usize,
    },
    /// An ordinal is outside the original frame draw list.
    InvalidDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// An ordinal was requested more than once.
    DuplicateDraw {
        /// Repeated original ordinal.
        draw_index: usize,
    },
    /// A requested draw is outside the static unlit additive profile.
    UnsupportedDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// The frame uses an unsupported post effect, active outline or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuAdditiveBlendError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(f, "additive blending supports at most 256 draws, got {count}")
            }
            Self::InvalidDraw { draw_index } => {
                write!(f, "additive draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate additive draw {draw_index}")
            }
            Self::UnsupportedDraw { draw_index } => {
                write!(f, "additive draw {draw_index} requires a supported static unlit blended triangle")
            }
            Self::UnsupportedFrame => {
                f.write_str("additive blending requires neutral Linear post-processing without outlines or overlays")
            }
            Self::Frame(source) => write!(f, "additive blending: {source}"),
        }
    }
}

impl std::error::Error for CpuAdditiveBlendError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuAdditiveBlendError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    p.tone_map == ToneMapMode::Linear
        && p.exposure == 1.0
        && !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && p.film_grain == 0.0
        && !frame.has_outline()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
        && frame.instance_batches.is_empty()
}

pub(crate) fn prepare(
    frame: &Frame,
    requests: &[usize],
) -> Result<Vec<usize>, CpuAdditiveBlendError> {
    use CpuAdditiveBlendError as Error;
    if requests.len() > 256 {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for &draw_index in requests {
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        let m = &draw.material;
        // The generic existing unlit shader supplies all RGB and coverage.
        // Honor the authored model too: the legacy unlit override must not
        // silently admit a custom, diagnostic or other authored shading model.
        if draw.mesh.topology() != Topology::TriangleList
            || !m.is_unlit()
            || !matches!(
                m.shading_model,
                ShadingModel::Standard | ShadingModel::Unlit
            )
            || !m.alpha_blended()
            || m.blending != Blending::Normal
            || m.transmission != 0.0
            || m.normal_texture.is_some()
            || m.metallic_roughness_texture.is_some()
            || m.occlusion_texture.is_some()
            || m.emissive_texture.is_some()
            || m.matcap_texture.is_some()
            || draw.selected
            || draw.shadows.cast
            || draw.skin_index.is_some()
            || draw.mesh.joints().is_some()
            || draw.mesh.weights().is_some()
            || !draw.morph_weights.is_empty()
            || !draw.mesh.morph_targets().is_empty()
            || draw
                .mesh
                .colors()
                .is_some_and(|colors| colors.iter().flatten().any(|v| !(0.0..=1.0).contains(v)))
        {
            return Err(Error::UnsupportedDraw { draw_index });
        }
        // A bounded decoded level-zero nearest base map may modulate straight
        // RGB and alpha through the same existing primary-UV shader. Do not
        // reinterpret compressed placeholders, other UV streams or minification.
        if m.texture.as_ref().is_some_and(|texture| {
            texture.compressed_data().is_some()
                || texture.filter() != TextureFilter::Nearest
                || texture.mip_levels() != 1
                || texture.cpu_mip_sampling()
                || texture.cpu_nearest_mip_sampling()
                || texture.uses_secondary_uv()
                || !bounded_uv_domain(m.base_color_uv, draw.mesh.vertices().iter().map(|v| v.uv))
        }) {
            return Err(Error::UnsupportedDraw { draw_index });
        }
        prepared.push(draw_index);
    }
    // Only the sidecar is sorted. Frame order and the ordinary visibility
    // filter are untouched, including original ordinals of hidden draws.
    prepared.sort_unstable();
    if let Some(pair) = prepared.windows(2).find(|pair| pair[0] == pair[1]) {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0],
        });
    }
    Ok(prepared)
}
