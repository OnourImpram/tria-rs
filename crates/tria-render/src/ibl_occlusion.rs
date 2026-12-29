//! Explicit native CPU indirect visibility for bounded existing authored AO.
use std::fmt;

use tria_geometry::Topology;

use crate::{
    ColorSpace, Draw, EnvironmentMap, Frame, FrameError, IblData, ShadingModel, TextureFilter,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Rejected explicit indirect occlusion request or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuIblOcclusionError {
    /// More than 256 original draw requests.
    TooManyDraws {
        /// Requested count.
        count: usize,
    },
    /// Original ordinal is outside the frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request targets the same original draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// No authored decoded linear nearest single-level occlusion texture.
    UnsupportedSource {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// Authored UV and transform exceed the finite arithmetic domain.
    InvalidTransform {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// Draw is outside the supported static opaque Standard/Physical profile.
    UnsupportedSurface {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// Frame lacks bounded authored IBL or has incompatible camera, lights or effects.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuIblOcclusionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "IBL occlusion supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "IBL occlusion draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate IBL occlusion request for draw {draw_index}"),
            Self::UnsupportedSource { draw_index } => write!(f, "IBL occlusion draw {draw_index} requires an authored decoded linear nearest single-level source"),
            Self::InvalidTransform { draw_index } => write!(f, "IBL occlusion draw {draw_index} requires bounded finite sampling UVs"),
            Self::UnsupportedSurface { draw_index } => write!(f, "IBL occlusion draw {draw_index} requires a supported static opaque Standard or Physical triangle surface"),
            Self::UnsupportedFrame => f.write_str("IBL occlusion requires bounded authored IBL, an unjittered camera and neutral Linear post-processing without competing indirect lighting, shadows, local lights, fog or overlays"),
            Self::Frame(source) => write!(f, "IBL occlusion rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuIblOcclusionError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuIblOcclusionError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

// Keep exact neutral endpoints. Rounded published polynomial constants can
// slightly exceed one; constrain the compensation to a visibility factor.
pub(crate) fn multi_bounce(visibility: f32, color: f32) -> f32 {
    if visibility == 0.0 || visibility == 1.0 {
        return visibility;
    }
    let v = f64::from(visibility);
    let color = f64::from(color.clamp(0.0, 1.0));
    let a = 2.0404 * color - 0.3324;
    let b = 0.6417 - 4.7951 * color;
    let c = 2.7552 * color + 0.6903;
    (((v * a + b) * v + c) * v).clamp(v, 1.0) as f32
}

pub(crate) fn specular_visibility(nv: f32, visibility: f32, roughness: f32) -> f32 {
    if visibility == 0.0 || visibility == 1.0 {
        return visibility;
    }
    let a = f64::from(visibility);
    let nv = f64::from(nv.clamp(0.0, 1.0));
    let exponent = (-16.0 * f64::from(roughness) - 1.0).exp2();
    ((nv + a).powf(exponent) - 1.0 + a).clamp(0.0, 1.0) as f32
}

const MAX_RADIANCE: f32 = 64.0;
const MAX_HDR_PIXELS: u64 = 1024 * 1024;

fn bounded_radiance(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=MAX_RADIANCE).contains(&v))
}

fn bounded_ibl(ibl: &IblData) -> bool {
    if !(0.0..=MAX_RADIANCE).contains(&ibl.intensity)
        || !(0.0..=MAX_RADIANCE).contains(&ibl.sh9.intensity)
        || !ibl.sh9.sh_coefficients.iter().flatten().all(|&v| {
            v.abs() <= MAX_RADIANCE
                && f64::from(v).abs() * f64::from(ibl.intensity) <= f64::from(MAX_RADIANCE)
        })
    {
        return false;
    }
    let bounded = |v: f32| {
        (0.0..=MAX_RADIANCE).contains(&v)
            && f64::from(v) * f64::from(ibl.intensity) <= f64::from(MAX_RADIANCE)
    };
    match &ibl.map {
        EnvironmentMap::ProceduralSky {
            zenith,
            horizon,
            ground,
        } => [zenith, horizon, ground]
            .into_iter()
            .flatten()
            .copied()
            .all(bounded),
        EnvironmentMap::EquirectangularHdr {
            width,
            height,
            data,
        } => {
            let pixels = u64::from(*width) * u64::from(*height);
            (1..=MAX_HDR_PIXELS).contains(&pixels)
                && pixels * 3 == data.len() as u64
                && data.iter().copied().all(bounded)
        }
    }
}

fn supported_frame(frame: &Frame) -> bool {
    bump_map::supported_frame(frame)
        && frame.ambient == [0.0; 3]
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.as_ref().is_some_and(bounded_ibl)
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
        && m.iridescence == 0.0
        && bounded_radiance(m.emissive.map(|v| v * m.emissive_strength))
        && (1.0..=4.0).contains(&m.ior)
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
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
        && draw.mesh.vertices().iter().all(|vertex| {
            draw.normal
                .transform_vector(vertex.normal)
                .try_normalize()
                .is_some()
        })
}

pub(crate) fn prepare(
    frame: &Frame,
    draw_indices: &[usize],
) -> Result<Vec<usize>, CpuIblOcclusionError> {
    use CpuIblOcclusionError as Error;
    if draw_indices.len() > 256 {
        return Err(Error::TooManyDraws {
            count: draw_indices.len(),
        });
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(draw_indices.len())
        .map_err(|_| FrameError::Size)?;
    // Validate every original draw, including hidden, zero strength and metal-only.
    for &draw_index in draw_indices {
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        let m = &draw.material;
        let texture = m
            .occlusion_texture
            .as_deref()
            .ok_or(Error::UnsupportedSource { draw_index })?;
        if texture.color_space() != ColorSpace::Linear
            || texture.compressed_data().is_some()
            || texture.filter() != TextureFilter::Nearest
            || texture.mip_levels() != 1
            || texture.cpu_mip_sampling()
            || texture.cpu_nearest_mip_sampling()
        {
            return Err(Error::UnsupportedSource { draw_index });
        }
        // Ordinary Frame validation already rejects a missing complementary chart.
        let bounded = if texture.uses_secondary_uv() {
            draw.mesh
                .secondary_sampling_uv()
                .is_some_and(|uv| bounded_uv_domain(m.occlusion_uv, uv.iter().copied()))
        } else {
            bounded_uv_domain(m.occlusion_uv, draw.mesh.vertices().iter().map(|v| v.uv))
        };
        if !bounded {
            return Err(Error::InvalidTransform { draw_index });
        }
        prepared.push(draw_index);
    }
    prepared.sort_unstable();
    if let Some(pair) = prepared.windows(2).find(|pair| pair[0] == pair[1]) {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0],
        });
    }
    Ok(prepared)
}
