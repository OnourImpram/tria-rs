//! Explicit borrowed clearcoat-layer tangent-space normal maps for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter, TextureTransform,
    anisotropy_map::{mapped_axes, valid_tangent_basis},
    baked_lightmap::bounded_uv_domain,
    bump_map,
};

/// Original mesh chart selected for the clearcoat normal map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuClearcoatNormalMapUv {
    /// The primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Borrowed decoded linear nearest RGBA8 normal map for one original draw.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawClearcoatNormalMap<'a> {
    /// Original ordinal in the frame before visibility filtering or batching.
    pub draw_index: usize,
    /// Caller-owned signed RGB tangent-space direction; alpha is ignored.
    pub source: &'a Texture,
    /// Explicit sampling chart, independent of the source's PBR view metadata.
    pub uv: CpuClearcoatNormalMapUv,
    /// Applied after perspective-correct chart interpolation.
    pub transform: TextureTransform,
    /// Independent signed X/Y scales, each in [-8, 8].
    pub scale: [f32; 2],
}

/// Rejected clearcoat normal binding, unsupported frame, or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuClearcoatNormalMapError {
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
    /// Requested surface falls outside the static opaque profile.
    UnsupportedSurface {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Missing, mixed-handed or ill-conditioned authored tangent basis.
    InvalidTangentBasis {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Source is not decoded linear nearest single-level RGBA8.
    UnsupportedSource {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Selected complementary chart is absent.
    MissingSecondaryUv {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Either signed XY scale is nonfinite or outside [-8, 8].
    InvalidScale {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Selected UV domain or transform is outside the finite arithmetic bound.
    InvalidTransform {
        /// Affected original draw.
        draw_index: usize,
    },
    /// Frame uses an unsupported camera, lighting, post effect or overlay.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuClearcoatNormalMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "clearcoat normal maps support at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "clearcoat normal map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate clearcoat normal map request for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "clearcoat normal map draw {draw_index} requires a supported static opaque Standard or Physical triangle surface"),
            Self::InvalidTangentBasis { draw_index } => write!(f, "clearcoat normal map draw {draw_index} requires a conditioned authored tangent basis and consistent unit hand per triangle"),
            Self::UnsupportedSource { draw_index } => write!(f, "clearcoat normal map draw {draw_index} requires decoded linear nearest single-level RGBA8"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "clearcoat normal map draw {draw_index} has no complementary UV chart"),
            Self::InvalidScale { draw_index } => write!(f, "clearcoat normal map draw {draw_index} requires finite signed XY scales in [-8, 8]"),
            Self::InvalidTransform { draw_index } => write!(f, "clearcoat normal map draw {draw_index} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("clearcoat normal maps require a supported unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "clearcoat normal map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuClearcoatNormalMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuClearcoatNormalMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedClearcoatNormalMap<'a>(CpuDrawClearcoatNormalMap<'a>);

impl PreparedClearcoatNormalMap<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        self.0.uv == CpuClearcoatNormalMapUv::Complementary
    }

    // Coat uses the face-oriented authored normal before the base map
    // perturbs it. This explicit route never substitutes a UV derivative basis.
    pub(crate) fn normal(
        self,
        n: Vec3,
        tangent: [f32; 4],
        primary: [f32; 2],
        complementary: [f32; 2],
    ) -> Option<Vec3> {
        let uv = self.0.transform.apply(match self.0.uv {
            CpuClearcoatNormalMapUv::Primary => primary,
            CpuClearcoatNormalMapUv::Complementary => complementary,
        });
        if !uv.iter().all(|v| v.is_finite()) {
            return None;
        }
        let [r, g, b, _] = self.0.source.sample(uv);
        // Decoded nearest linear RGBA8 is admitted before writes. Recover
        // the represented byte lattice, retaining symmetric 127/128 and a
        // signed nonzero Z even when both XY scales are zero.
        let signed = |v: f32| (255.0 * v).round() * 2.0 - 255.0;
        let x = signed(r) * self.0.scale[0];
        let y = signed(g) * self.0.scale[1];
        let z = signed(b);
        if x == 0.0 && y == 0.0 {
            // Preserve the ordinary normal exactly for the positive pure-Z
            // direction; negative Z is not reflected to the base hemisphere.
            return Some(if z > 0.0 { n } else { -n });
        }
        let [t, b] = mapped_axes(n, tangent)?;
        (t * x + b * y + n * z).try_normalize()
    }
}

fn bounded_scale(v: f32) -> bool {
    (-8.0..=8.0).contains(&v)
}

fn supported_source(texture: &Texture) -> bool {
    texture.color_space() == ColorSpace::Linear
        && texture.compressed_data().is_none()
        && texture.filter() == TextureFilter::Nearest
        && texture.mip_levels() == 1
        && !texture.cpu_mip_sampling()
        && !texture.cpu_nearest_mip_sampling()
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
        && m.iridescence == 0.0
        && m.emissive == [0.0; 3]
        && m.texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && m.normal_texture.as_deref().is_none_or(|texture| {
            supported_source(texture)
                && !texture.uses_secondary_uv()
                && bounded_scale(m.normal_scale)
                && bounded_uv_domain(m.normal_uv, draw.mesh.vertices().iter().map(|v| v.uv))
        })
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
    request: CpuDrawClearcoatNormalMap<'_>,
) -> Result<(), CpuClearcoatNormalMapError> {
    use CpuClearcoatNormalMapError as Error;
    let draw_index = request.draw_index;
    if !supported_source(request.source) {
        return Err(Error::UnsupportedSource { draw_index });
    }
    if !request.scale.into_iter().all(bounded_scale) {
        return Err(Error::InvalidScale { draw_index });
    }
    let bounded = match request.uv {
        CpuClearcoatNormalMapUv::Primary => {
            bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
        }
        CpuClearcoatNormalMapUv::Complementary => {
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
    Ok(())
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawClearcoatNormalMap<'a>],
) -> Result<Vec<PreparedClearcoatNormalMap<'a>>, CpuClearcoatNormalMapError> {
    use CpuClearcoatNormalMapError as Error;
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
    // Validate every original ordinal, including hidden and zero-factor draws.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if !valid_tangent_basis(draw) {
            return Err(Error::InvalidTangentBasis { draw_index });
        }
        validate_map(draw, request)?;
        prepared.push(PreparedClearcoatNormalMap(request));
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
    prepared: &[PreparedClearcoatNormalMap<'a>],
    draw_index: usize,
) -> Option<PreparedClearcoatNormalMap<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.0.draw_index)
        .ok()
        .map(|i| prepared[i])
}

// The existing scalar coat's direct GGX approximation, using the independent
// layer normal's N.H and the same ordinary view/light half-vector Fresnel.
pub(crate) fn direct_specular(amount: f32, roughness: f32, nh: f32, f_pow: f32) -> f32 {
    let ca2 = roughness.powi(4);
    let cd = nh * nh * (ca2 - 1.0) + 1.0;
    let d_cc = ca2 / (std::f32::consts::PI * cd * cd).max(1e-5);
    let f_cc = 0.04 + 0.96 * f_pow;
    amount * d_cc * f_cc * 0.25
}
