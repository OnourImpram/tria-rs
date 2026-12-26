//! Explicit per-render decoded green opacity masks for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;

use crate::baked_lightmap::bounded_uv_domain;
use crate::{ColorSpace, Frame, FrameError, ShadingModel, Texture, TextureTransform};

/// Explicit sampling chart for a native CPU opacity mask.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuOpacityMaskUv {
    /// The mesh's primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 when present.
    Complementary,
}

/// Borrowed decoded green opacity multiplier for one original frame draw.
///
/// The linear RGBA8 source is sampled at level zero using its configured
/// wrapping and filter. Only green contributes to coverage; source alpha,
/// other color channels and the texture's own secondary-view flag are ignored.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawOpacityMask<'a> {
    /// Original index in `Frame::draws`, before visibility and band filtering.
    pub draw_index: usize,
    /// Decoded linear RGBA8 source, borrowed for this render.
    pub source: &'a Texture,
    /// Sampling chart chosen independently of the base-color or PBR textures.
    pub uv: CpuOpacityMaskUv,
    /// Applied to the chosen interpolated UV immediately before sampling.
    pub transform: TextureTransform,
}

/// Rejected opacity binding or ordinary framebuffer rendering error.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuOpacityMaskError {
    /// Draw ordinal outside the frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Requested complementary chart is absent.
    MissingSecondaryUv {
        /// Affected draw.
        draw_index: usize,
    },
    /// Source is not decoded linear RGBA8.
    UnsupportedSource {
        /// Affected draw.
        draw_index: usize,
    },
    /// Draw is not an admitted static, ordinary, noncaster, nonselected MASK.
    UnsupportedSurface {
        /// Affected draw.
        draw_index: usize,
    },
    /// UV chart or transform exceeds the finite arithmetic bound.
    InvalidTransform {
        /// Affected draw.
        draw_index: usize,
    },
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuOpacityMaskError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidDraw { draw_index } => {
                write!(f, "opacity mask draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate opacity mask for draw {draw_index}")
            }
            Self::MissingSecondaryUv { draw_index } => write!(
                f,
                "opacity mask draw {draw_index} has no complementary UV chart"
            ),
            Self::UnsupportedSource { draw_index } => write!(
                f,
                "opacity mask draw {draw_index} requires a decoded linear RGBA source"
            ),
            Self::UnsupportedSurface { draw_index } => write!(
                f,
                "opacity mask draw {draw_index} requires a static ordinary noncaster, nonselected MASK triangle surface"
            ),
            Self::InvalidTransform { draw_index } => write!(
                f,
                "opacity mask draw {draw_index} requires a bounded finite UV transform"
            ),
            Self::Frame(source) => write!(f, "opacity mask rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuOpacityMaskError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuOpacityMaskError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedOpacityMask<'a> {
    draw_index: usize,
    source: &'a Texture,
    uv: CpuOpacityMaskUv,
    transform: TextureTransform,
}

impl PreparedOpacityMask<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        self.uv == CpuOpacityMaskUv::Complementary
    }

    pub(crate) fn sample(self, uv: [f32; 2], secondary_uv: [f32; 2]) -> Option<f32> {
        let coord = self.transform.apply(if self.needs_complementary() {
            secondary_uv
        } else {
            uv
        });
        // Reject an exceptional nonfinite interpolated coordinate rather than
        // allowing the new mask path to sample an invalid position.
        if coord.iter().any(|c| !c.is_finite()) {
            return None;
        }
        Some(self.source.sample_opacity_green(coord))
    }
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawOpacityMask<'a>],
) -> Result<Vec<PreparedOpacityMask<'a>>, CpuOpacityMaskError> {
    use CpuOpacityMaskError as Error;
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        let material = &draw.material;
        if draw.mesh.topology() != Topology::TriangleList
            || !matches!(
                material.effective_shading_model(),
                ShadingModel::Standard | ShadingModel::Unlit
            )
            || material.alpha_cutoff.is_none()
            || material.blend
            || material.transmission != 0.0
            || draw.selected
            || draw.shadows.cast
            || draw.skin_index.is_some()
            || draw.mesh.joints().is_some()
            || draw.mesh.weights().is_some()
            || !draw.morph_weights.is_empty()
            || !draw.mesh.morph_targets().is_empty()
        {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if request.source.color_space() != ColorSpace::Linear
            || request.source.compressed_data().is_some()
        {
            return Err(Error::UnsupportedSource { draw_index });
        }
        let valid_uv = match request.uv {
            CpuOpacityMaskUv::Primary => {
                bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
            }
            CpuOpacityMaskUv::Complementary => bounded_uv_domain(
                request.transform,
                draw.mesh
                    .secondary_sampling_uv()
                    .ok_or(Error::MissingSecondaryUv { draw_index })?
                    .iter()
                    .copied(),
            ),
        };
        if !valid_uv {
            return Err(Error::InvalidTransform { draw_index });
        }
        prepared.push(PreparedOpacityMask {
            draw_index,
            source: request.source,
            uv: request.uv,
            transform: request.transform,
        });
    }
    prepared.sort_unstable_by_key(|binding| binding.draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|p| p[0].draw_index == p[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw<'a>(
    masks: &[PreparedOpacityMask<'a>],
    draw_index: usize,
) -> Option<PreparedOpacityMask<'a>> {
    masks
        .binary_search_by_key(&draw_index, |mask| mask.draw_index)
        .ok()
        .map(|i| masks[i])
}
