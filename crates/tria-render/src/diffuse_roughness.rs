//! Explicit borrowed native CPU diffuse roughness for bounded direct lighting.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter, TextureTransform,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Original mesh chart selected for an independent diffuse roughness map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuDiffuseRoughnessMapUv {
    /// Primary sampling coordinates.
    Primary,
    /// Complementary sampling coordinates, including retained source UV0.
    Complementary,
}

/// Borrowed decoded linear RGBA8, nearest-filtered, single-level red-channel map.
#[derive(Clone, Copy, Debug)]
pub struct CpuDiffuseRoughnessMap<'a> {
    /// Caller-owned source; its PBR secondary-view metadata is ignored.
    pub source: &'a Texture,
    /// Explicit selected mesh chart.
    pub uv: CpuDiffuseRoughnessMapUv,
    /// Independent transform applied after perspective-correct interpolation.
    pub transform: TextureTransform,
}

/// Independent diffuse roughness for one original draw, not its GGX roughness.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawDiffuseRoughness<'a> {
    /// Original frame draw ordinal, before visibility filtering or batching.
    pub draw_index: usize,
    /// Finite authored diffuse roughness in the closed interval [0, 1].
    pub roughness: f32,
    /// Optional linear red-channel multiplier; scalar-only is supported.
    pub map: Option<CpuDiffuseRoughnessMap<'a>>,
}

/// Rejected diffuse roughness request or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuDiffuseRoughnessError {
    /// More than 256 original draw requests.
    TooManyDraws {
        /// Requested number of draws.
        count: usize,
    },
    /// Ordinal outside the original frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request targets the same original draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Diffuse roughness is not finite in [0, 1].
    InvalidRoughness {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Source is not decoded linear nearest single-level RGBA8.
    UnsupportedSource {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Requested complementary mesh chart is absent.
    MissingSecondaryUv {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Selected UV domain or transform exceeds the finite arithmetic bound.
    InvalidTransform {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Draw is outside the supported static opaque Physical profile.
    UnsupportedSurface {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Unsupported frame camera, lighting, post effect or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuDiffuseRoughnessError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "diffuse roughness supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "diffuse roughness draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate diffuse roughness request for draw {draw_index}"),
            Self::InvalidRoughness { draw_index } => write!(f, "diffuse roughness draw {draw_index} requires a finite scalar in [0, 1]"),
            Self::UnsupportedSource { draw_index } => write!(f, "diffuse roughness draw {draw_index} requires a decoded linear nearest single-level source"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "diffuse roughness draw {draw_index} has no complementary UV chart"),
            Self::InvalidTransform { draw_index } => write!(f, "diffuse roughness draw {draw_index} requires a bounded finite UV transform"),
            Self::UnsupportedSurface { draw_index } => write!(f, "diffuse roughness draw {draw_index} requires a supported static opaque Physical triangle surface"),
            Self::UnsupportedFrame => f.write_str("diffuse roughness requires an unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "diffuse roughness rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuDiffuseRoughnessError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuDiffuseRoughnessError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedDiffuseRoughness<'a>(CpuDrawDiffuseRoughness<'a>);

impl PreparedDiffuseRoughness<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        self.0
            .map
            .is_some_and(|map| map.uv == CpuDiffuseRoughnessMapUv::Complementary)
    }

    pub(crate) fn factor(self, primary: [f32; 2], complementary: [f32; 2]) -> f32 {
        let roughness = self.0.roughness;
        let Some(map) = self.0.map else {
            return roughness;
        };
        let coord = map.transform.apply(match map.uv {
            CpuDiffuseRoughnessMapUv::Primary => primary,
            CpuDiffuseRoughnessMapUv::Complementary => complementary,
        });
        if !coord.iter().all(|v| v.is_finite()) {
            return roughness;
        }
        // Recover the admitted linear RGBA8 red lattice from the represented
        // sampler ratio. Multiply in f64 and round once to f32; endpoint
        // zero and one never introduce a specular-roughness floor.
        let red = (f64::from(map.source.sample(coord)[0]) * 255.0).round();
        (f64::from(roughness) * red / 255.0) as f32
    }
}

// At and below this represented f32 threshold use the literal ordinary
// Lambert expression. It is independent of the existing GGX roughness floor.
pub(crate) const LAMBERT_THRESHOLD: f32 = 1.0e-7;

/// Private direct rough-diffuse lobe, not the legacy public EON approximation.
/// Evaluate represented dot products and polynomial compensation in f64, then
/// narrow each finite channel once. The caller supplies the ordinary direct
/// Fresnel and metallic weights outside this function.
pub(crate) fn direct_eon(
    albedo: [f32; 3],
    roughness: f32,
    n: Vec3,
    l: Vec3,
    v: Vec3,
) -> [f32; 3] {
    use std::f64::consts::PI;
    const EPSILON: f64 = 1.0e-7;
    let r = f64::from(roughness);
    let nl = f64::from(n.dot(l).clamp(0.0, 1.0));
    let nv = f64::from(n.dot(v).clamp(0.0, 1.0));
    let lv = f64::from(l.dot(v).clamp(-1.0, 1.0));
    let s = lv - nl * nv;
    let q = if s > 0.0 {
        s / nl.max(nv).max(EPSILON)
    } else {
        s
    };
    let a = 1.0 / (1.0 + (0.5 - 2.0 / (3.0 * PI)) * r);
    let directional = |mu: f64| {
        let x = 1.0 - mu;
        let poly = x * (0.0571085289 + x * (0.491881867 + x * (-0.332181442 + x * 0.0714429953)));
        a * (1.0 + r * poly)
    };
    let average = a * (1.0 + (2.0 / 3.0 - 28.0 / (15.0 * PI)) * r);
    let directional_share = (1.0 - directional(nv)).max(EPSILON)
        * (1.0 - directional(nl)).max(EPSILON)
        / (1.0 - average).max(EPSILON);
    albedo.map(|rho| {
        let rho = f64::from(rho);
        let single = rho * a * (1.0 + r * q) / PI;
        let multi = rho * rho * average / (1.0 - rho * (1.0 - average)).max(EPSILON)
            / PI
            * directional_share;
        (single + multi) as f32
    })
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
        && m.shading_model == ShadingModel::Physical
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.sheen_color == [0.0; 3]
        && m.clearcoat == 0.0
        && m.iridescence == 0.0
        && m.emissive == [0.0; 3]
        && m.ior >= 1.0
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
    map: CpuDiffuseRoughnessMap<'_>,
) -> Result<(), CpuDiffuseRoughnessError> {
    use CpuDiffuseRoughnessError as Error;
    let texture = map.source;
    if texture.color_space() != ColorSpace::Linear
        || texture.compressed_data().is_some()
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(Error::UnsupportedSource { draw_index });
    }
    let bounded = match map.uv {
        CpuDiffuseRoughnessMapUv::Primary => {
            bounded_uv_domain(map.transform, draw.mesh.vertices().iter().map(|v| v.uv))
        }
        CpuDiffuseRoughnessMapUv::Complementary => {
            let uv = draw
                .mesh
                .secondary_sampling_uv()
                .ok_or(Error::MissingSecondaryUv { draw_index })?;
            bounded_uv_domain(map.transform, uv.iter().copied())
        }
    };
    if !bounded {
        return Err(Error::InvalidTransform { draw_index });
    }
    Ok(())
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawDiffuseRoughness<'a>],
) -> Result<Vec<PreparedDiffuseRoughness<'a>>, CpuDiffuseRoughnessError> {
    use CpuDiffuseRoughnessError as Error;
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
    // All original ordinals, even hidden, zero-factor and fully metallic.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if !(0.0..=1.0).contains(&request.roughness) {
            return Err(Error::InvalidRoughness { draw_index });
        }
        if let Some(map) = request.map {
            validate_map(draw, draw_index, map)?;
        }
        prepared.push(PreparedDiffuseRoughness(request));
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
    prepared: &[PreparedDiffuseRoughness<'a>],
    draw_index: usize,
) -> Option<PreparedDiffuseRoughness<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.0.draw_index)
        .ok()
        .map(|i| prepared[i])
}
