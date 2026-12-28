//! Explicit scalar height maps for the bounded native CPU triangle renderer.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    ColorSpace, Draw, Fog, Frame, FrameError, ShadingModel, Texture, TextureFilter,
    TextureTransform, ToneMapMode, baked_lightmap::bounded_uv_domain, raster::upper3_det,
    refraction::canonical_camera,
};

/// Mesh chart used by an explicit CPU height map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuBumpMapUv {
    /// The mesh's primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 if present.
    Complementary,
}

/// Borrowed decoded scalar height map for one original entry in `Frame::draws`.
///
/// Samples the red channel of one linear, nearest-filtered level. Other
/// channels and the texture's PBR secondary-UV view flag are ignored.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawBumpMap<'a> {
    /// Original draw ordinal, before layer/visibility filtering or band batching.
    pub draw_index: usize,
    /// Decoded linear RGBA8 texture containing scalar heights in red.
    pub source: &'a Texture,
    /// Explicit chart selection, independent of the material's UV selection.
    pub uv: CpuBumpMapUv,
    /// Applied to each of the three perspective-correct screen samples.
    pub transform: TextureTransform,
    /// Finite signed height multiplier in `[-1, 1]`; zero disables perturbation.
    pub scale: f32,
}

/// Rejected height-map binding, unsupported frame profile, or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuBumpMapError {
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
    /// Scale is outside the finite supported interval.
    InvalidScale {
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

impl fmt::Display for CpuBumpMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "bump mapping supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "bump map draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate bump map for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "bump map draw {draw_index} requires a supported static Standard or Normal triangle surface"),
            Self::UnsupportedSource { draw_index } => write!(f, "bump map draw {draw_index} requires a decoded linear nearest single-level source"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "bump map draw {draw_index} has no complementary UV chart"),
            Self::InvalidScale { draw_index } => write!(f, "bump map draw {draw_index} requires finite scale from -1 to 1"),
            Self::InvalidTransform { draw_index } => write!(f, "bump map draw {draw_index} requires a bounded finite UV transform"),
            Self::UnsupportedFrame => f.write_str("bump mapping requires a supported unjittered camera and neutral Linear post-processing without fog, shadows, outlines or overlays"),
            Self::Frame(source) => write!(f, "bump map rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuBumpMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuBumpMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedBumpMap<'a>(CpuDrawBumpMap<'a>);

impl PreparedBumpMap<'_> {
    pub(crate) fn draw_index(self) -> usize {
        self.0.draw_index
    }

    pub(crate) fn needs_complementary(self) -> bool {
        self.0.uv == CpuBumpMapUv::Complementary
    }

    pub(crate) fn height(self, uv: [f64; 2]) -> Option<f64> {
        let uv = uv.map(|v| v as f32);
        if !uv.iter().all(|v| v.is_finite()) {
            return None;
        }
        let coord = self.0.transform.apply(uv);
        if !coord.iter().all(|v| v.is_finite()) {
            return None;
        }
        // Level-zero nearest sampling uses the existing represented wrapping,
        // with linear decoding. No alpha or other RGB component enters height.
        Some(f64::from(self.0.source.sample(coord)[0]))
    }

    pub(crate) fn scale(self) -> f64 {
        f64::from(self.0.scale)
    }
}

// Shared admission for the standalone CPU height and object-normal routes.
pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    let projection = frame.unjittered_projection_matrix().elements;
    canonical_camera(frame)
        && projection[0] > 0.0
        && projection[5] > 0.0
        && p.tone_map == ToneMapMode::Linear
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
        && matches!(frame.lights.fog, Fog::None)
        && !frame.has_outline()
        && frame.csm.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
        && frame.instance_batches.is_empty()
}

pub(crate) fn positive_static_model(draw: &Draw) -> bool {
    if !draw.model.is_affine() || draw.model.inverse_transpose_affine() != Some(draw.normal) {
        return false;
    }
    // Retain the ordinary represented front-side policy; uncertain sign,
    // legacy f32 overflow and reflected models are outside this profile.
    let legacy = upper3_det(draw.model);
    if !legacy.is_finite() || legacy <= 0.0 {
        return false;
    }
    let e = draw.model.elements.map(f64::from);
    let terms = [
        e[0] * e[5] * e[10],
        e[4] * e[9] * e[2],
        e[8] * e[1] * e[6],
        -e[8] * e[5] * e[2],
        -e[4] * e[1] * e[10],
        -e[0] * e[9] * e[6],
    ];
    let determinant: f64 = terms.iter().sum();
    let magnitude: f64 = terms.iter().map(|term| term.abs()).sum();
    determinant > 16.0 * f64::EPSILON * magnitude
}

pub(crate) fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && !m.unlit
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Normal
        )
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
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
        && positive_static_model(draw)
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawBumpMap<'a>],
) -> Result<Vec<PreparedBumpMap<'a>>, CpuBumpMapError> {
    use CpuBumpMapError as Error;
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
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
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
        if !(-1.0..=1.0).contains(&request.scale) {
            return Err(Error::InvalidScale { draw_index });
        }
        let bounded = match request.uv {
            CpuBumpMapUv::Primary => {
                bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
            }
            CpuBumpMapUv::Complementary => {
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
        prepared.push(PreparedBumpMap(request));
    }
    prepared.sort_unstable_by_key(|p| p.draw_index());
    if let Some(pair) = prepared
        .windows(2)
        .find(|pair| pair[0].draw_index() == pair[1].draw_index())
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index(),
        });
    }
    // Validate all requests (including duplicates and zero scale) before
    // dropping no-op bindings. The frame's original draw order is untouched.
    prepared.retain(|p| p.scale() != 0.0);
    Ok(prepared)
}

pub(crate) fn for_draw<'a>(
    prepared: &[PreparedBumpMap<'a>],
    draw_index: usize,
) -> Option<PreparedBumpMap<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |p| p.draw_index())
        .ok()
        .map(|i| prepared[i])
}

// Scale before the length reduction, so extreme finite represented
// derivatives do not spuriously overflow or underflow the norm.
fn unit(v: [f64; 3]) -> Option<[f64; 3]> {
    let max = v.iter().map(|x| x.abs()).fold(0.0_f64, f64::max);
    if !v.iter().all(|x| x.is_finite()) || max <= 0.0 {
        return None;
    }
    let scaled = v.map(|x| x / max);
    let length = scaled.iter().map(|x| x * x).sum::<f64>().sqrt();
    Some(scaled.map(|x| x / length))
}

fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

/// Finite forward screen differences at one passing ordinary triangle sample.
#[derive(Clone, Copy)]
pub(crate) struct BumpStencil {
    sx: [f64; 3],
    sy: [f64; 3],
    height: [f64; 2],
}

impl BumpStencil {
    pub(crate) fn new(sx: [f64; 3], sy: [f64; 3], height: [f64; 2]) -> Option<Self> {
        // Preserve constant/zero height as the exact original normal.
        if height == [0.0; 2] || !height.iter().all(|h| h.is_finite()) {
            return None;
        }
        Some(Self {
            sx: unit(sx)?,
            sy: unit(sy)?,
            height,
        })
    }

    pub(crate) fn perturb(self, n: Vec3) -> Vec3 {
        let normal = n.to_array().map(f64::from);
        let r1 = cross(self.sy, normal);
        let r2 = cross(normal, self.sx);
        let det = self.sx.iter().zip(r1).map(|(&s, r)| s * r).sum::<f64>();
        // A near-singular represented screen-normal basis cannot define a
        // reliable local perturbation. Keep its ordinary oriented normal.
        if !det.is_finite() || det.abs() <= 16.0 * f64::EPSILON {
            return n;
        }
        let value = std::array::from_fn(|k| {
            det.abs() * normal[k] - det.signum() * (self.height[0] * r1[k] + self.height[1] * r2[k])
        });
        unit(value).map_or(n, |v| Vec3::from_array(v.map(|x| x as f32)))
    }
}
