//! Explicit borrowed tangent-space anisotropy maps for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter, TextureTransform,
    baked_lightmap::bounded_uv_domain, bump_map,
};

/// Original mesh chart selected for an anisotropy map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuAnisotropyMapUv {
    /// The primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Borrowed decoded linear nearest RGBA8 map for one original draw.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawAnisotropyMap<'a> {
    /// Original ordinal in the frame before visibility filtering or batching.
    pub draw_index: usize,
    /// Caller-owned source: signed RG direction, blue strength, ignored alpha.
    pub source: &'a Texture,
    /// Explicit sampling chart, independent of the source's PBR view metadata.
    pub uv: CpuAnisotropyMapUv,
    /// Applied after perspective-correct chart interpolation.
    pub transform: TextureTransform,
}

/// Rejected anisotropy binding, unsupported frame, or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuAnisotropyMapError {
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

impl fmt::Display for CpuAnisotropyMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "anisotropy maps support at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "anisotropy map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate anisotropy map request for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "anisotropy map draw {draw_index} requires a supported static opaque Standard or Physical triangle surface"),
            Self::InvalidTangentBasis { draw_index } => write!(f, "anisotropy map draw {draw_index} requires a finite well-conditioned authored tangent basis and consistent unit hand per triangle"),
            Self::UnsupportedSource { draw_index } => write!(f, "anisotropy map draw {draw_index} requires decoded linear nearest single-level RGBA8"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "anisotropy map draw {draw_index} has no complementary UV chart"),
            Self::InvalidTransform { draw_index } => write!(f, "anisotropy map draw {draw_index} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("anisotropy maps require a supported unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "anisotropy map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuAnisotropyMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuAnisotropyMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedAnisotropyMap<'a>(CpuDrawAnisotropyMap<'a>);

impl PreparedAnisotropyMap<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        self.0.uv == CpuAnisotropyMapUv::Complementary
    }

    pub(crate) fn factors(
        self,
        strength: f32,
        rotation: f32,
        primary: [f32; 2],
        complementary: [f32; 2],
    ) -> Option<(f32, f32)> {
        if strength == 0.0 {
            return None;
        }
        let uv = self.0.transform.apply(match self.0.uv {
            CpuAnisotropyMapUv::Primary => primary,
            CpuAnisotropyMapUv::Complementary => complementary,
        });
        if !uv.iter().all(|v| v.is_finite()) {
            return None;
        }
        let [r, g, b, _] = self.0.source.sample(uv);
        // This source is admitted as linear nearest RGBA8 only. Recover its
        // exact byte lattice before the signed conversion so 127 and 128
        // are equally far from zero, including the near-center orientations.
        let byte = |v: f32| f64::from((255.0 * v).round());
        let strength = (f64::from(strength) * byte(b) / 255.0) as f32;
        if strength == 0.0 {
            // Zero mapped strength must reach the existing isotropic lobe.
            return None;
        }
        let x = byte(r) * 2.0 - 255.0;
        let y = byte(g) * 2.0 - 255.0;
        // The RG8 lattice has no zero signed pair. atan2 normalizes its
        // orientation without scaling strength by its distance from center.
        // Reduce large finite authored angles first through their actual
        // phase, so adding a bounded map angle does not disappear in f32.
        let authored = f64::from(rotation);
        let authored = if authored.abs() > std::f64::consts::PI {
            let (sin, cos) = authored.sin_cos();
            sin.atan2(cos)
        } else {
            authored
        };
        Some((strength, (authored + y.atan2(x)) as f32))
    }
}

// Do not silently substitute the UV derivative basis on the explicit map
// route. Admission proves a bounded authored basis; a defensive represented
// interpolation failure falls back to the ordinary isotropic lobe.
pub(crate) fn mapped_axes(n: Vec3, tangent: [f32; 4]) -> Option<[Vec3; 2]> {
    let t = Vec3::new(tangent[0], tangent[1], tangent[2]);
    let along = (t - n * n.dot(t)).try_normalize()?;
    let across = n.cross(along);
    if !across.is_finite() || across.length_squared() < BASIS_MARGIN * BASIS_MARGIN {
        return None;
    }
    Some([along, if tangent[3] < 0.0 { -across } else { across }])
}

const BASIS_MARGIN: f32 = 1.0 / 1024.0;

fn represented_axes(draw: &Draw, n: Vec3, t: [f32; 4]) -> Option<[Vec3; 2]> {
    let authored = Vec3::new(t[0], t[1], t[2]);
    let source_sq = authored.length_squared();
    if (t[3] != -1.0 && t[3] != 1.0) || !source_sq.is_finite() || source_sq <= 0.25 {
        return None;
    }
    let n = draw.normal.transform_vector(n);
    let t = draw.model.transform_vector(authored);
    // Explicit bounds on both represented magnitudes, before interpolation.
    // Normalized directions below are only admission witnesses, not vertices.
    if ![n, t]
        .into_iter()
        .all(|v| (1.0e-12..=1.0e12).contains(&v.length_squared()))
    {
        return None;
    }
    let n = n.try_normalize()?;
    let t = t.try_normalize()?;
    (n.cross(t).length_squared() >= BASIS_MARGIN * BASIS_MARGIN).then_some([n, t])
}

pub(crate) fn valid_tangent_basis(draw: &Draw) -> bool {
    let Some(tangents) = draw.mesh.tangents() else {
        return false;
    };
    let verts = draw.mesh.vertices();
    if tangents.len() != verts.len()
        || verts
            .iter()
            .zip(tangents)
            .any(|(v, &t)| represented_axes(draw, v.normal, t).is_none())
    {
        return false;
    }
    // A nonzero corner alone does not certify an interpolated basis. For
    // every triangle's three normals and tangents, require all nine pairwise
    // crosses to point into a common binormal hemisphere with a safe margin.
    // Positive perspective weights preserve that sign and rule out internal
    // cancellation or parallel directions in the admitted chart.
    for tri in draw.mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = tri.map(|i| i as usize);
        if tangents[a][3] != tangents[b][3] || tangents[a][3] != tangents[c][3] {
            return false;
        }
        let [Some(aa), Some(bb), Some(cc)] =
            [a, b, c].map(|i| represented_axes(draw, verts[i].normal, tangents[i]))
        else {
            return false;
        };
        let axes = [aa, bb, cc];
        let Some(binormal) = aa[0].cross(aa[1]).try_normalize() else {
            return false;
        };
        if !axes.iter().all(|n| {
            axes.iter()
                .all(|t| n[0].cross(t[1]).dot(binormal) > BASIS_MARGIN)
        }) {
            return false;
        }
    }
    true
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
        && m.iridescence == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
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
    request: CpuDrawAnisotropyMap<'_>,
) -> Result<(), CpuAnisotropyMapError> {
    use CpuAnisotropyMapError as Error;
    let draw_index = request.draw_index;
    let texture = request.source;
    if texture.color_space() != ColorSpace::Linear
        || texture.compressed_data().is_some()
        || texture.filter() != TextureFilter::Nearest
        || texture.mip_levels() != 1
        || texture.cpu_mip_sampling()
        || texture.cpu_nearest_mip_sampling()
    {
        return Err(Error::UnsupportedSource { draw_index });
    }
    let bounded = match request.uv {
        CpuAnisotropyMapUv::Primary => {
            bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
        }
        CpuAnisotropyMapUv::Complementary => {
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
    requests: &[CpuDrawAnisotropyMap<'a>],
) -> Result<Vec<PreparedAnisotropyMap<'a>>, CpuAnisotropyMapError> {
    use CpuAnisotropyMapError as Error;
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
    // Validate every original ordinal, even hidden draws and zero factors.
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
        prepared.push(PreparedAnisotropyMap(request));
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
    prepared: &[PreparedAnisotropyMap<'a>],
    draw_index: usize,
) -> Option<PreparedAnisotropyMap<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.0.draw_index)
        .ok()
        .map(|i| prepared[i])
}
