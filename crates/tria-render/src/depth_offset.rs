//! Explicit, ephemeral normalized polygon depth offsets for the CPU reference renderer.
use std::fmt;

use crate::{Frame, FrameError, ShadingModel, ToneMapMode, raster::plain_unlit_triangle};

/// A bounded constant normalized depth offset for one original CPU draw.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuDrawDepthOffset {
    /// Original index in `Frame::draws`, including draws outside the active layer.
    pub draw_index: usize,
    /// Added once to each eligible represented depth sample; finite in [-1/16, 1/16].
    pub offset: f32,
}

/// Rejected draw offset, unsupported frame profile, or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuDepthOffsetError {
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
    /// An ordinal was requested more than once, including zero offsets.
    DuplicateDraw {
        /// Repeated original ordinal.
        draw_index: usize,
    },
    /// An offset is nonfinite or outside the supported normalized interval.
    InvalidOffset {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// A requested draw is outside the static plain unlit triangle profile.
    UnsupportedDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// The frame uses an unsupported post effect, active outline or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuDepthOffsetError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(f, "depth offsets support at most 256 draws, got {count}")
            }
            Self::InvalidDraw { draw_index } => {
                write!(f, "depth-offset draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate depth-offset draw {draw_index}")
            }
            Self::InvalidOffset { draw_index } => {
                write!(
                    f,
                    "depth-offset draw {draw_index} requires a finite offset in [-1/16, 1/16]"
                )
            }
            Self::UnsupportedDraw { draw_index } => {
                write!(
                    f,
                    "depth-offset draw {draw_index} requires a static plain unlit triangle"
                )
            }
            Self::UnsupportedFrame => f.write_str(
                "depth offsets require neutral Linear post-processing without outlines or overlays",
            ),
            Self::Frame(source) => write!(f, "depth-offset rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuDepthOffsetError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuDepthOffsetError {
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
    requests: &[CpuDrawDepthOffset],
) -> Result<Vec<CpuDrawDepthOffset>, CpuDepthOffsetError> {
    use CpuDepthOffsetError as Error;
    const LIMIT: f32 = 1.0 / 16.0;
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
    for &request in requests {
        let CpuDrawDepthOffset { draw_index, offset } = request;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !(-LIMIT..=LIMIT).contains(&offset) {
            return Err(Error::InvalidOffset { draw_index });
        }
        // Preserve ordinary plain-unlit raster admission. The authored model,
        // rather than only the effective unlit override, must also qualify.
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
        prepared.push(request);
    }
    // Validate even hidden and zero-offset targets, and reject duplicates
    // before dropping signed zeros. The original frame is never reordered.
    prepared.sort_unstable_by_key(|request| request.draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|pair| pair[0].draw_index == pair[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    prepared.retain(|request| request.offset != 0.0);
    Ok(prepared)
}

pub(crate) fn for_draw(prepared: &[CpuDrawDepthOffset], draw_index: usize) -> f32 {
    prepared
        .binary_search_by_key(&draw_index, |request| request.draw_index)
        .map_or(0.0, |index| prepared[index].offset)
}
