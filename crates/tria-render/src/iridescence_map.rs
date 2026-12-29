//! Explicit borrowed iridescence intensity and thickness maps for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;

use crate::{
    ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter, TextureTransform,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Original mesh chart selected for an iridescence map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuIridescenceMapUv {
    /// The primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Logical iridescence map slot, independent of shared texture identity.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuIridescenceMapSlot {
    /// Linear red-channel iridescence intensity.
    Intensity,
    /// Linear green-channel film thickness in an authored range.
    Thickness,
}

/// Borrowed decoded linear RGBA8, nearest-filtered, single-level map.
#[derive(Clone, Copy, Debug)]
pub struct CpuIridescenceMap<'a> {
    /// Caller-owned source; PBR secondary-view metadata is not used.
    pub source: &'a Texture,
    /// Explicit sampling chart.
    pub uv: CpuIridescenceMapUv,
    /// Applied after perspective-correct chart interpolation.
    pub transform: TextureTransform,
}

/// A film thickness chart and its closed nanometer range.
#[derive(Clone, Copy, Debug)]
pub struct CpuIridescenceThicknessMap<'a> {
    /// Linear green-channel source and explicit chart.
    pub map: CpuIridescenceMap<'a>,
    /// Thickness at green zero; finite in [0, 2000].
    pub minimum_nm: f32,
    /// Thickness at green one; finite in [minimum_nm, 2000].
    pub maximum_nm: f32,
}

/// Optional independent intensity and thickness maps for one original draw.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawIridescenceMaps<'a> {
    /// Original ordinal in the frame, before visibility or batching.
    pub draw_index: usize,
    /// Multiply authored iridescence intensity by sampled linear red.
    pub intensity: Option<CpuIridescenceMap<'a>>,
    /// Replace authored film thickness with the mapped nanometer value.
    pub thickness: Option<CpuIridescenceThicknessMap<'a>>,
}

/// Rejected iridescence map binding, unsupported frame, or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuIridescenceMapError {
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
    /// Authored film IOR or scalar thickness is outside the supported bound.
    InvalidFilmParameters {
        /// Affected original draw.
        draw_index: usize,
    },
    /// The supplied film thickness range is not finite, ordered or bounded.
    InvalidThicknessRange {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Not a decoded linear nearest single-level source.
    UnsupportedSource {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuIridescenceMapSlot,
    },
    /// The selected complementary chart is absent.
    MissingSecondaryUv {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuIridescenceMapSlot,
    },
    /// The selected UV domain or transform is outside the finite arithmetic bound.
    InvalidTransform {
        /// Affected original draw.
        draw_index: usize,
        /// Affected logical map slot.
        slot: CpuIridescenceMapSlot,
    },
    /// The frame uses an unsupported camera, lighting, post effect or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuIridescenceMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "iridescence maps support at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "iridescence map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate iridescence map request for draw {draw_index}"),
            Self::MissingMaps { draw_index } => write!(f, "iridescence map draw {draw_index} has neither intensity nor thickness map"),
            Self::UnsupportedSurface { draw_index } => write!(f, "iridescence map draw {draw_index} requires a supported static opaque Standard or Physical triangle surface"),
            Self::InvalidFilmParameters { draw_index } => write!(f, "iridescence map draw {draw_index} requires authored film IOR in [1, 4] and thickness in [0, 2000] nm"),
            Self::InvalidThicknessRange { draw_index } => write!(f, "iridescence map draw {draw_index} requires an ordered finite thickness range in [0, 2000] nm"),
            Self::UnsupportedSource { draw_index, slot } => write!(f, "iridescence map draw {draw_index} {slot:?} requires a decoded linear nearest single-level source"),
            Self::MissingSecondaryUv { draw_index, slot } => write!(f, "iridescence map draw {draw_index} {slot:?} has no complementary UV chart"),
            Self::InvalidTransform { draw_index, slot } => write!(f, "iridescence map draw {draw_index} {slot:?} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("iridescence maps require a supported unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "iridescence map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuIridescenceMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuIridescenceMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedIridescenceMaps<'a>(CpuDrawIridescenceMaps<'a>);

impl PreparedIridescenceMaps<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        [self.0.intensity, self.0.thickness.map(|map| map.map)]
            .into_iter()
            .flatten()
            .any(|map| map.uv == CpuIridescenceMapUv::Complementary)
    }

    pub(crate) fn factors(
        self,
        intensity: f32,
        thickness: f32,
        primary: [f32; 2],
        complementary: [f32; 2],
    ) -> (f32, f32) {
        let sample = |map: CpuIridescenceMap<'_>, channel: usize| {
            let coord = map.transform.apply(match map.uv {
                CpuIridescenceMapUv::Primary => primary,
                CpuIridescenceMapUv::Complementary => complementary,
            });
            // Admitted maps are decoded linear nearest RGBA8. Recover the
            // selected byte from the ordinary sampler's represented ratio,
            // so the factor interpolation can round only once to f32.
            coord
                .iter()
                .all(|v| v.is_finite())
                .then(|| (f64::from(map.source.sample(coord)[channel]) * 255.0).round())
        };
        let intensity = self
            .0
            .intensity
            .and_then(|map| sample(map, 0))
            .map_or(intensity, |red| (f64::from(intensity) * red / 255.0) as f32);
        let thickness = self
            .0
            .thickness
            .and_then(|map| sample(map.map, 1).map(|green| (map, green)))
            .map_or(thickness, |(map, green)| {
                // Preserve the endpoints and the degenerate range exactly,
                // even when the two represented bounds differ greatly.
                if green == 0.0 || map.minimum_nm == map.maximum_nm {
                    map.minimum_nm
                } else if green == 255.0 {
                    map.maximum_nm
                } else {
                    let lo = f64::from(map.minimum_nm);
                    let hi = f64::from(map.maximum_nm);
                    (lo + (hi - lo) * (green / 255.0)) as f32
                }
            });
        // The explicit mapped profile distinguishes zero film from arbitrarily
        // small positive film. The ordinary scalar path does not use this rule.
        (if thickness == 0.0 { 0.0 } else { intensity }, thickness)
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
        && m.sheen_color == [0.0; 3]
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
    slot: CpuIridescenceMapSlot,
    map: CpuIridescenceMap<'_>,
) -> Result<(), CpuIridescenceMapError> {
    use CpuIridescenceMapError as Error;
    let texture = map.source;
    if texture.color_space() != ColorSpace::Linear
        || texture.compressed_data().is_some()
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(Error::UnsupportedSource { draw_index, slot });
    }
    let bounded = match map.uv {
        CpuIridescenceMapUv::Primary => {
            bounded_uv_domain(map.transform, draw.mesh.vertices().iter().map(|v| v.uv))
        }
        CpuIridescenceMapUv::Complementary => {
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
    requests: &[CpuDrawIridescenceMaps<'a>],
) -> Result<Vec<PreparedIridescenceMaps<'a>>, CpuIridescenceMapError> {
    use CpuIridescenceMapError as Error;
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
        if request.intensity.is_none() && request.thickness.is_none() {
            return Err(Error::MissingMaps { draw_index });
        }
        let m = &draw.material;
        if !(1.0..=4.0).contains(&m.iridescence_ior)
            || !(0.0..=2000.0).contains(&m.iridescence_thickness)
        {
            return Err(Error::InvalidFilmParameters { draw_index });
        }
        if let Some(map) = request.intensity {
            validate_map(draw, draw_index, CpuIridescenceMapSlot::Intensity, map)?;
        }
        if let Some(map) = request.thickness {
            if !(0.0..=2000.0).contains(&map.minimum_nm)
                || !(map.minimum_nm..=2000.0).contains(&map.maximum_nm)
            {
                return Err(Error::InvalidThicknessRange { draw_index });
            }
            validate_map(draw, draw_index, CpuIridescenceMapSlot::Thickness, map.map)?;
        }
        prepared.push(PreparedIridescenceMaps(request));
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
    prepared: &[PreparedIridescenceMaps<'a>],
    draw_index: usize,
) -> Option<PreparedIridescenceMaps<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.0.draw_index)
        .ok()
        .map(|i| prepared[i])
}
