//! Explicit borrowed sheen roughness and color maps for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;

use crate::{
    ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter, TextureTransform,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Original mesh chart selected for a sheen map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuSheenMapUv {
    /// The primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Logical sheen map slot, independent of shared texture identity.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuSheenMapSlot {
    /// Linear alpha-channel sheen roughness.
    Roughness,
    /// Decoded RGB sheen tint.
    Color,
}

/// Borrowed decoded RGBA8, nearest-filtered, single-level map.
#[derive(Clone, Copy, Debug)]
pub struct CpuSheenMap<'a> {
    /// Caller-owned source; PBR secondary-view metadata is not used.
    pub source: &'a Texture,
    /// Explicit sampling chart.
    pub uv: CpuSheenMapUv,
    /// Applied after perspective-correct chart interpolation.
    pub transform: TextureTransform,
}

/// Optional independent sheen roughness and tint for one original draw.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawSheenMaps<'a> {
    /// Original ordinal in `Frame::draws`, before any visibility or batching.
    pub draw_index: usize,
    /// Multiply authored sheen roughness by the sampled linear alpha channel.
    pub roughness: Option<CpuSheenMap<'a>>,
    /// Multiply authored sheen RGB by sampled decoded RGB.
    pub color: Option<CpuSheenMap<'a>>,
}

/// Rejected sheen map binding, unsupported frame, or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuSheenMapError {
    /// More than 256 original draw requests.
    TooManyDraws {
        /// Number of requested draws.
        count: usize,
    },
    /// Draw ordinal is outside the original frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same original draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Neither optional map is supplied.
    MissingMaps {
        /// Affected original draw.
        draw_index: usize,
    },
    /// A requested surface is outside the supported static opaque profile.
    UnsupportedSurface {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Not a decoded nearest single-level source, or a non-linear roughness source.
    UnsupportedSource {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuSheenMapSlot,
    },
    /// The selected complementary chart is absent.
    MissingSecondaryUv {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuSheenMapSlot,
    },
    /// The selected UV domain or transform is outside the finite arithmetic bound.
    InvalidTransform {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuSheenMapSlot,
    },
    /// The frame uses an unsupported camera, lighting, post effect or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuSheenMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "sheen maps support at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "sheen map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate sheen map request for draw {draw_index}"),
            Self::MissingMaps { draw_index } => write!(f, "sheen map draw {draw_index} has neither roughness nor color map"),
            Self::UnsupportedSurface { draw_index } => write!(f, "sheen map draw {draw_index} requires a supported static opaque Standard or Physical triangle surface"),
            Self::UnsupportedSource { draw_index, slot } => write!(f, "sheen map draw {draw_index} {slot:?} requires a decoded nearest single-level source, linear for roughness"),
            Self::MissingSecondaryUv { draw_index, slot } => write!(f, "sheen map draw {draw_index} {slot:?} has no complementary UV chart"),
            Self::InvalidTransform { draw_index, slot } => write!(f, "sheen map draw {draw_index} {slot:?} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("sheen maps require a supported unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "sheen map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuSheenMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuSheenMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedSheenMaps<'a>(CpuDrawSheenMaps<'a>);

impl PreparedSheenMaps<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        [self.0.roughness, self.0.color]
            .into_iter()
            .flatten()
            .any(|map| map.uv == CpuSheenMapUv::Complementary)
    }

    pub(crate) fn factors(
        self,
        roughness: f32,
        tint: [f32; 3],
        primary: [f32; 2],
        complementary: [f32; 2],
    ) -> (f32, [f32; 3]) {
        let sample = |map: CpuSheenMap<'_>| {
            let coord = map.transform.apply(match map.uv {
                CpuSheenMapUv::Primary => primary,
                CpuSheenMapUv::Complementary => complementary,
            });
            // Never send nonfinite represented interpolation to the sampler.
            coord
                .iter()
                .all(|v| v.is_finite())
                .then(|| map.source.sample(coord))
        };
        (
            self.0
                .roughness
                .and_then(sample)
                .map_or(roughness, |v| roughness * v[3]),
            self.0
                .color
                .and_then(sample)
                .map_or(tint, |v| std::array::from_fn(|i| tint[i] * v[i])),
        )
    }
}

fn bounded_radiance(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=64.0).contains(&v))
}

fn supported_frame(frame: &Frame) -> bool {
    bump_map::supported_frame(frame)
        && frame.ambient == [0.0; 3]
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.is_none()
        && frame.lights.points.is_empty()
        && frame.lights.spots.is_empty()
        && frame.lights.rects.is_empty()
        && frame.shadow_casters.is_empty()
        && frame.lights.directionals.len() <= 4
        && frame
            .lights
            .directionals
            .iter()
            .all(|light| bounded_radiance(light.radiance()))
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && !m.unlit
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Physical
        )
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.iridescence == 0.0
        && m.clearcoat == 0.0
        && m.emissive == [0.0; 3]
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
        && draw.mesh.colors().is_none_or(|colors| {
            colors
                .iter()
                .all(|color| color[3] == 1.0 && color[..3].iter().all(|v| (0.0..=1.0).contains(v)))
        })
        && bump_map::positive_static_model(draw)
}

fn validate_map(
    draw: &Draw,
    draw_index: usize,
    slot: CpuSheenMapSlot,
    map: CpuSheenMap<'_>,
) -> Result<(), CpuSheenMapError> {
    use CpuSheenMapError as Error;
    let texture = map.source;
    if (slot == CpuSheenMapSlot::Roughness && texture.color_space() != ColorSpace::Linear)
        || texture.compressed_data().is_some()
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(Error::UnsupportedSource { draw_index, slot });
    }
    let bounded = match map.uv {
        CpuSheenMapUv::Primary => {
            bounded_uv_domain(map.transform, draw.mesh.vertices().iter().map(|v| v.uv))
        }
        CpuSheenMapUv::Complementary => {
            let uv = draw
                .mesh
                .secondary_sampling_uv()
                .ok_or(Error::MissingSecondaryUv { draw_index, slot })?;
            bounded_uv_domain(map.transform, uv.iter().copied())
        }
    };
    if !bounded {
        return Err(Error::InvalidTransform { draw_index, slot });
    }
    Ok(())
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawSheenMaps<'a>],
) -> Result<Vec<PreparedSheenMaps<'a>>, CpuSheenMapError> {
    use CpuSheenMapError as Error;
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
    // Validate every original ordinal, even hidden and zero authored factors.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if request.roughness.is_none() && request.color.is_none() {
            return Err(Error::MissingMaps { draw_index });
        }
        if let Some(map) = request.roughness {
            validate_map(draw, draw_index, CpuSheenMapSlot::Roughness, map)?;
        }
        if let Some(map) = request.color {
            validate_map(draw, draw_index, CpuSheenMapSlot::Color, map)?;
        }
        prepared.push(PreparedSheenMaps(request));
    }
    prepared.sort_unstable_by_key(|p| p.0.draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|pair| pair[0].0.draw_index == pair[1].0.draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].0.draw_index,
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw<'a>(
    prepared: &[PreparedSheenMaps<'a>],
    draw_index: usize,
) -> Option<PreparedSheenMaps<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.0.draw_index)
        .ok()
        .map(|i| prepared[i])
}
