//! Explicit, ephemeral depth-only draws for the CPU reference renderer.
use std::fmt;

use crate::{Frame, FrameError, ShadingModel, ToneMapMode, raster::plain_unlit_triangle};

/// Rejected depth-only draw request, unsupported frame profile or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuDepthOnlyError {
    /// More than 256 draw ordinals were requested.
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
    /// A requested draw is not an eligible static plain unlit triangle draw.
    UnsupportedDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// The frame uses an unsupported post effect, active outline or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuDepthOnlyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(f, "depth-only rendering supports at most 256 draws, got {count}")
            }
            Self::InvalidDraw { draw_index } => {
                write!(f, "depth-only draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate depth-only draw {draw_index}")
            }
            Self::UnsupportedDraw { draw_index } => {
                write!(f, "depth-only draw {draw_index} requires a static plain unlit triangle")
            }
            Self::UnsupportedFrame => {
                f.write_str("depth-only rendering requires neutral post-processing without outlines or overlays")
            }
            Self::Frame(source) => write!(f, "depth-only rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuDepthOnlyError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuDepthOnlyError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

// Neutral display conversion may use either of the existing Linear or
// default Reinhard paths, but no depth-derived or image-wide effect.
fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && p.exposure == 1.0
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && p.film_grain == 0.0
        && matches!(p.tone_map, ToneMapMode::Linear | ToneMapMode::Reinhard)
        && !p.fxaa_enabled
        && !frame.has_outline()
        && frame.debug_lines.is_empty()
        && frame.instance_batches.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
}

pub(crate) fn prepare(frame: &Frame, requests: &[usize]) -> Result<Vec<usize>, CpuDepthOnlyError> {
    use CpuDepthOnlyError as Error;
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
        // Use the exact ordinary plain-unlit coverage admission. Also reject
        // authored nonstandard models even if the legacy unlit bit overrides
        // them, and any posed/selected/caster target.
        if !plain_unlit_triangle(draw)
            || !matches!(
                draw.material.shading_model,
                ShadingModel::Standard | ShadingModel::Unlit
            )
            || draw.selected
            || draw.shadows.cast
            || draw.skin_index.is_some()
            || draw.mesh.joints().is_some()
            || draw.mesh.weights().is_some()
            || !draw.morph_weights.is_empty()
            || !draw.mesh.morph_targets().is_empty()
        {
            return Err(Error::UnsupportedDraw { draw_index });
        }
        prepared.push(draw_index);
    }
    // Sorting only the sidecar does not reorder the original frame draws.
    prepared.sort_unstable();
    if let Some(pair) = prepared.windows(2).find(|pair| pair[0] == pair[1]) {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0],
        });
    }
    Ok(prepared)
}
