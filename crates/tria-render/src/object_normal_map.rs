//! Explicit object-space normal maps for the bounded CPU triangle renderer.
use std::fmt;

use tria_math::Vec3;

use crate::{
    ColorSpace, Frame, FrameError, Texture, TextureFilter, TextureTransform,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Mesh chart used by an explicit CPU object-space normal map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuObjectNormalMapUv {
    /// The mesh's primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Borrowed decoded object-space normal map for one original entry in `Frame::draws`.
///
/// Encodes object-axis XYZ as linear RGB in [0, 1]. Neither alpha, the
/// texture's PBR secondary-UV view flag, authored tangent frames, nor
/// the material's tangent-space normal scale affect this binding.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawObjectNormalMap<'a> {
    /// Original draw ordinal, before layer/visibility filtering or band batching.
    pub draw_index: usize,
    /// Decoded linear RGBA8 source with the object normal in RGB.
    pub source: &'a Texture,
    /// Explicit chart selection, independent of material UV selection.
    pub uv: CpuObjectNormalMapUv,
    /// Transform applied after perspective-correct chart interpolation.
    pub transform: TextureTransform,
}

/// Rejected object-normal binding, unsupported frame profile, or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuObjectNormalMapError {
    /// More than 256 requests.
    TooManyDraws {
        /// Number of requested original draw ordinals.
        count: usize,
    },
    /// The ordinal is outside the original frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// A requested draw is outside the bounded static Standard/Normal surface profile.
    UnsupportedSurface {
        /// Affected draw.
        draw_index: usize,
    },
    /// The source is not decoded, linear, nearest-filtered and single-level.
    UnsupportedSource {
        /// Affected draw.
        draw_index: usize,
    },
    /// The requested complementary chart is absent.
    MissingSecondaryUv {
        /// Affected draw.
        draw_index: usize,
    },
    /// Transform or selected chart exceeds the finite arithmetic bound.
    InvalidTransform {
        /// Affected draw.
        draw_index: usize,
    },
    /// The frame uses an unsupported camera, post effect, shadow profile or overlay.
    UnsupportedFrame,
    /// Ordinary validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuObjectNormalMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "object normal mapping supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "object normal map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate object normal map for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "object normal map draw {draw_index} requires a supported static Standard or Normal triangle surface"),
            Self::UnsupportedSource { draw_index } => write!(f, "object normal map draw {draw_index} requires a decoded linear nearest single-level source"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "object normal map draw {draw_index} has no complementary UV chart"),
            Self::InvalidTransform { draw_index } => write!(f, "object normal map draw {draw_index} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("object normal mapping requires a supported unjittered camera and neutral Linear post-processing without fog, shadows, outlines or overlays"),
            Self::Frame(source) => write!(f, "object normal map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuObjectNormalMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuObjectNormalMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

/// One admitted binding. The represented inverse-transpose's upper three
/// rows are widened once, before any draw or band work.
pub(crate) struct PreparedObjectNormalMap<'a> {
    request: CpuDrawObjectNormalMap<'a>,
    normal_rows: [[f64; 3]; 3],
}

impl PreparedObjectNormalMap<'_> {
    pub(crate) fn draw_index(&self) -> usize {
        self.request.draw_index
    }

    pub(crate) fn needs_complementary(&self) -> bool {
        self.request.uv == CpuObjectNormalMapUv::Complementary
    }

    pub(crate) fn normal(&self, primary: [f32; 2], complementary: [f32; 2]) -> Option<Vec3> {
        let uv = self.request.transform.apply(if self.needs_complementary() {
            complementary
        } else {
            primary
        });
        if !uv.iter().all(|v| v.is_finite()) {
            return None;
        }
        // Existing level-zero nearest addressing and linear decoding.
        // Alpha and the original material's tangent basis are immaterial.
        let [r, g, b, _] = self.request.source.sample(uv);
        let [x, y, z] = [r, g, b].map(|v| 2.0 * f64::from(v) - 1.0);
        let world = self
            .normal_rows
            .map(|row| row[0] * x + row[1] * y + row[2] * z);
        // Preserve the represented inverse-transpose direction even for
        // finite but highly anisotropic admitted model scales. Normalize
        // in widened, scale-relative space rather than an f32 squared norm.
        let max = world.iter().map(|v| v.abs()).fold(0.0_f64, f64::max);
        if max <= 0.0 || !world.iter().all(|v| v.is_finite()) {
            return None;
        }
        let scaled = world.map(|v| v / max);
        let length = scaled.iter().map(|v| v * v).sum::<f64>().sqrt();
        Some(Vec3::from_array(scaled.map(|v| (v / length) as f32)))
    }
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawObjectNormalMap<'a>],
) -> Result<Vec<PreparedObjectNormalMap<'a>>, CpuObjectNormalMapError> {
    use CpuObjectNormalMapError as Error;
    if requests.len() > 256 {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    // The scalar-height and object-normal routes share exactly the same
    // bounded static surface and camera/profile admission. Neither calls
    // into the other's sample path.
    if !bump_map::supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !bump_map::supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        let source = request.source;
        if source.color_space() != ColorSpace::Linear
            || source.compressed_data().is_some()
            || source.filter() != TextureFilter::Nearest
            || source.mip_levels() != 1
            || source.cpu_mip_sampling()
            || source.cpu_nearest_mip_sampling()
        {
            return Err(Error::UnsupportedSource { draw_index });
        }
        let bounded = match request.uv {
            CpuObjectNormalMapUv::Primary => {
                bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
            }
            CpuObjectNormalMapUv::Complementary => {
                let uv = draw
                    .mesh
                    .secondary_sampling_uv()
                    .ok_or(Error::MissingSecondaryUv { draw_index })?;
                bounded_uv_domain(request.transform, uv.iter().copied())
            }
        };
        if !bounded {
            return Err(Error::InvalidTransform { draw_index });
        }
        let normal_rows = std::array::from_fn(|row| {
            [row, row + 4, row + 8].map(|i| f64::from(draw.normal.elements[i]))
        });
        prepared.push(PreparedObjectNormalMap {
            request,
            normal_rows,
        });
    }
    prepared.sort_unstable_by_key(PreparedObjectNormalMap::draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|pair| pair[0].draw_index() == pair[1].draw_index())
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index(),
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw<'a>(
    prepared: &'a [PreparedObjectNormalMap<'a>],
    draw_index: usize,
) -> Option<&'a PreparedObjectNormalMap<'a>> {
    prepared
        .binary_search_by_key(&draw_index, PreparedObjectNormalMap::draw_index)
        .ok()
        .map(|i| &prepared[i])
}
