//! Explicit authored vertex displacement into an owned retained frame snapshot.
use std::{fmt, sync::Arc};

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::Vec3;

use crate::{
    ColorSpace, Draw, Frame, FrameError, LightingRig, ShadingModel, Texture, TextureFilter,
    TextureTransform, baked_lightmap::bounded_uv_domain, bump_map,
};

const MAX_REQUESTS: usize = 256;
const MAX_DRAWS: usize = 4096;
const MAX_LIGHTS: usize = 4096;
const MAX_VERTICES: usize = 262_144;
const MAX_INDICES: usize = 786_432;
const MAX_SOURCE_TEXELS: u64 = 1_048_576;
const MAX_TOTAL_SOURCE_TEXELS: u64 = 4_194_304;
const MAX_POSITION: f64 = 1_048_576.0;
const MAX_FACTOR: f32 = 16.0;

/// Authored coordinate stream for an explicit vertex displacement map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuDisplacementMapUv {
    /// The primary coordinates stored in each vertex.
    Primary,
    /// The existing complementary stream, preferring retained source UV0.
    Complementary,
}

/// Borrowed level-zero red height source bound to one original retained draw.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawDisplacementMap<'a> {
    /// Original index in [`Frame::draws`], before any layer or visibility filter.
    pub draw_index: usize,
    /// Decoded linear RGBA8, nearest-filtered, single-level data texture.
    pub source: &'a Texture,
    /// Explicit authored coordinate stream (ignores the source's PBR view flag).
    pub uv: CpuDisplacementMapUv,
    /// Independent UV transform before the source's existing nearest addressing.
    pub transform: TextureTransform,
    /// Signed local-space displacement multiplier, in `[-16, 16]`.
    pub scale: f32,
    /// Signed local-space displacement offset, in `[-16, 16]`.
    pub bias: f32,
}

/// Rejected geometry displacement request or ordinary frame validation failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuDisplacementMapError {
    /// More requests than the supported 256 original draws.
    TooManyDraws {
        /// Requested count.
        count: usize,
    },
    /// Requested original ordinal is outside the retained frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request targets the same original ordinal.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Requested complementary coordinates are absent.
    MissingSecondaryUv {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Scale is nonfinite or outside the supported signed range.
    InvalidScale {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Bias is nonfinite or outside the supported signed range.
    InvalidBias {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Selected coordinates or transformation exceed the bounded sampling domain.
    InvalidTransform {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Source is not an admitted decoded linear nearest single-level texture.
    UnsupportedSource {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Authored normal is zero or nonfinite, including on an unreferenced vertex.
    InvalidNormal {
        /// Affected ordinal.
        draw_index: usize,
        /// Original vertex index.
        vertex_index: usize,
    },
    /// Source or displaced position is outside the finite supported domain.
    InvalidPosition {
        /// Affected ordinal.
        draw_index: usize,
        /// Original vertex index.
        vertex_index: usize,
    },
    /// Selected draw is outside the supported static opaque triangle profile.
    UnsupportedSurface {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Frame uses unsupported poses, shadows, camera, effects or overlays.
    UnsupportedFrame,
    /// Aggregate retained draw, vertex, index, source or light budget exceeded.
    BudgetExceeded,
    /// Ordinary frame validation or fallible allocation failure.
    Frame(FrameError),
}

impl fmt::Display for CpuDisplacementMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(f, "displacement supports at most 256 requests, got {count}")
            }
            Self::InvalidDraw { draw_index } => write!(f, "displacement draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate displacement request for draw {draw_index}"),
            Self::MissingSecondaryUv { draw_index } => write!(f, "displacement draw {draw_index} lacks complementary UVs"),
            Self::InvalidScale { draw_index } => write!(f, "displacement draw {draw_index} needs a finite scale in [-16, 16]"),
            Self::InvalidBias { draw_index } => write!(f, "displacement draw {draw_index} needs a finite bias in [-16, 16]"),
            Self::InvalidTransform { draw_index } => write!(f, "displacement draw {draw_index} needs bounded finite sampling UVs"),
            Self::UnsupportedSource { draw_index } => write!(f, "displacement draw {draw_index} needs a decoded linear nearest single-level source of at most 1,048,576 texels"),
            Self::InvalidNormal { draw_index, vertex_index } => write!(f, "displacement draw {draw_index} vertex {vertex_index} needs a finite nonzero authored normal"),
            Self::InvalidPosition { draw_index, vertex_index } => write!(f, "displacement draw {draw_index} vertex {vertex_index} is outside the finite supported position domain"),
            Self::UnsupportedSurface { draw_index } => write!(f, "displacement draw {draw_index} needs a static opaque Unlit, Standard or Physical triangle surface with a positive affine model"),
            Self::UnsupportedFrame => f.write_str("displacement requires a static retained frame with a supported unjittered camera and neutral Linear post-processing, without shadow bounds, palettes, custom shaders or overlays"),
            Self::BudgetExceeded => f.write_str("displacement exceeds the aggregate retained draw, vertex, index, source or light budget"),
            Self::Frame(source) => write!(f, "displacement snapshot: {source}"),
        }
    }
}

impl std::error::Error for CpuDisplacementMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuDisplacementMapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

use CpuDisplacementMapError as Error;

fn supported_frame(frame: &Frame) -> bool {
    bump_map::supported_frame(frame)
        && frame.shadow_casters.is_empty()
        && frame.caster_bounds.is_none()
        && frame.skin_palettes.is_empty()
        && frame.custom_shaders.is_empty()
        && frame
            .draws
            .iter()
            .all(|draw| draw.skin_index.is_none() && draw.morph_weights.is_empty())
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Unlit | ShadingModel::Standard | ShadingModel::Physical
        )
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && m.texture
            .as_ref()
            .is_none_or(|source| source.constant_alpha_byte() == Some(255))
        && draw
            .mesh
            .colors()
            .is_none_or(|colors| colors.iter().all(|c| c[3] == 1.0))
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.mesh.morph_targets().is_empty()
        && bump_map::positive_static_model(draw)
}

fn source_texels(source: &Texture) -> Option<u64> {
    let count = u64::from(source.width()) * u64::from(source.height());
    (source.color_space() == ColorSpace::Linear
        && source.filter() == TextureFilter::Nearest
        && source.compressed_data().is_none()
        && source.mip_levels() == 1
        && !source.cpu_mip_sampling()
        && !source.cpu_nearest_mip_sampling()
        && (1..=MAX_SOURCE_TEXELS).contains(&count)
        && source.rgba().len() as u64 == count * 4)
        .then_some(count)
}

fn preflight(frame: &Frame, requests: &[CpuDrawDisplacementMap<'_>]) -> Result<(), Error> {
    if requests.len() > MAX_REQUESTS {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    let lights = &frame.lights;
    let light_count = [
        lights.directionals.len(),
        lights.points.len(),
        lights.spots.len(),
        lights.rects.len(),
    ]
    .into_iter()
    .try_fold(0usize, usize::checked_add)
    .ok_or(Error::BudgetExceeded)?;
    if frame.draws.len() > MAX_DRAWS || light_count > MAX_LIGHTS {
        return Err(Error::BudgetExceeded);
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }

    // Check every original ordinal and aggregate all occurrences before making
    // any new geometry. A hidden or zero-contribution request is not exempt.
    let mut seen = [false; MAX_DRAWS];
    let (mut vertices, mut indices, mut texels) = (0usize, 0usize, 0u64);
    for request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if std::mem::replace(&mut seen[draw_index], true) {
            return Err(Error::DuplicateDraw { draw_index });
        }
        if !(-MAX_FACTOR..=MAX_FACTOR).contains(&request.scale) {
            return Err(Error::InvalidScale { draw_index });
        }
        if !(-MAX_FACTOR..=MAX_FACTOR).contains(&request.bias) {
            return Err(Error::InvalidBias { draw_index });
        }
        let count = source_texels(request.source).ok_or(Error::UnsupportedSource { draw_index })?;
        vertices = vertices
            .checked_add(draw.mesh.vertices().len())
            .ok_or(Error::BudgetExceeded)?;
        indices = indices
            .checked_add(draw.mesh.indices().len())
            .ok_or(Error::BudgetExceeded)?;
        texels = texels.checked_add(count).ok_or(Error::BudgetExceeded)?;
        if vertices > MAX_VERTICES || indices > MAX_INDICES || texels > MAX_TOTAL_SOURCE_TEXELS {
            return Err(Error::BudgetExceeded);
        }
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        let bounded = match request.uv {
            CpuDisplacementMapUv::Primary => {
                bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
            }
            CpuDisplacementMapUv::Complementary => {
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
    }
    Ok(())
}

fn copy_slice<T: Copy>(values: &[T]) -> Result<Vec<T>, Error> {
    let mut copy = Vec::new();
    copy.try_reserve_exact(values.len())
        .map_err(|_| FrameError::Size)?;
    copy.extend_from_slice(values);
    Ok(copy)
}

fn copy_stream<T: Copy>(values: Option<&[T]>) -> Result<Option<Vec<T>>, Error> {
    values.map(copy_slice).transpose()
}

fn supported_position(frame: &Frame, draw: &Draw, position: Vec3) -> bool {
    position
        .to_array()
        .into_iter()
        .all(|v| f64::from(v).abs() <= MAX_POSITION)
        && draw.model.transform_point(position).is_some_and(|world| {
            frame
                .view_projection
                .transform_vec4([world.x, world.y, world.z, 1.0])
                .iter()
                .all(|v| v.is_finite())
        })
}

fn displace_mesh(
    frame: &Frame,
    draw: &Draw,
    request: CpuDrawDisplacementMap<'_>,
) -> Result<Option<Arc<MeshData>>, Error> {
    let draw_index = request.draw_index;
    let mesh = &draw.mesh;
    let complementary = match request.uv {
        CpuDisplacementMapUv::Primary => None,
        CpuDisplacementMapUv::Complementary => Some(
            mesh.secondary_sampling_uv()
                .ok_or(Error::MissingSecondaryUv { draw_index })?,
        ),
    };
    let mut displaced: Option<Vec<Vertex>> = None;
    for (vertex_index, vertex) in mesh.vertices().iter().enumerate() {
        let pos_error = Error::InvalidPosition {
            draw_index,
            vertex_index,
        };
        if !supported_position(frame, draw, vertex.position) {
            return Err(pos_error);
        }
        // Squares of all represented finite f32 components fit in f64, even
        // for subnormal or large authored normals. Do not use an epsilon or
        // infer a geometric face normal.
        let n = vertex.normal.to_array().map(f64::from);
        let length = n.iter().map(|v| v * v).sum::<f64>().sqrt();
        if !length.is_finite() || length == 0.0 {
            return Err(Error::InvalidNormal {
                draw_index,
                vertex_index,
            });
        }
        let uv = complementary.map_or(vertex.uv, |stream| stream[vertex_index]);
        let coord = request.transform.apply(uv);
        if !coord.iter().all(|v| v.is_finite()) {
            return Err(Error::InvalidTransform { draw_index });
        }
        // Nearest linear level zero is a represented byte lattice. Recover
        // the byte from the existing sampler, then widen the exact red/255
        // ratio instead of compounding its intermediate f32 rounding.
        let red = (255.0 * f64::from(request.source.sample(coord)[0])).round() / 255.0;
        let distance = red * f64::from(request.scale) + f64::from(request.bias);
        if distance == 0.0 {
            continue;
        }
        let original = vertex.position.to_array();
        let delta = n.map(|v| v / length * distance);
        let mut result = original;
        for ((out, old), step) in result.iter_mut().zip(original).zip(delta) {
            if step != 0.0 {
                let value = f64::from(old) + step;
                if value.abs() > MAX_POSITION || !value.is_finite() {
                    return Err(pos_error);
                }
                *out = value as f32;
            }
        }
        let position = Vec3::new(result[0], result[1], result[2]);
        if !supported_position(frame, draw, position) {
            return Err(pos_error);
        }
        // Retain the original Arc and every signed position bit if the whole
        // map is neutral; allocate only when a vertex has a nonzero distance.
        if displaced.is_none() {
            displaced = Some(copy_slice(mesh.vertices())?);
        }
        if let Some(vertices) = &mut displaced {
            vertices[vertex_index].position = position;
        }
    }
    let Some(vertices) = displaced else {
        return Ok(None);
    };
    let unsupported = |_| Error::UnsupportedSurface { draw_index };
    let mut result =
        MeshData::from_vertices(vertices, copy_slice(mesh.indices())?).map_err(unsupported)?;
    // Recompute local bounds by the ordinary constructor, while preserving
    // every admitted optional stream and index/vertex ordering literally.
    result
        .set_tangents(copy_stream(mesh.tangents())?)
        .map_err(unsupported)?;
    result
        .set_uv1(copy_stream(mesh.uv1())?)
        .map_err(unsupported)?;
    result
        .set_source_uv0(copy_stream(mesh.source_uv0())?)
        .map_err(unsupported)?;
    result
        .set_colors(copy_stream(mesh.colors())?)
        .map_err(unsupported)?;
    Ok(Some(Arc::new(result)))
}

// Nonempty admission has bounded all copied vector lengths and excluded
// nonempty pose/overlay/shader/shadow storage. Large ordinary HDR data is an
// existing immutable SharedBuffer and remains shared.
fn snapshot(frame: &Frame) -> Result<Frame, Error> {
    let l = &frame.lights;
    let mut draws = Vec::new();
    draws
        .try_reserve_exact(frame.draws.len())
        .map_err(|_| FrameError::Size)?;
    draws.extend(frame.draws.iter().cloned());
    Ok(Frame {
        view_projection: frame.view_projection,
        view: frame.view,
        projection: frame.projection,
        unjittered_projection: frame.unjittered_projection,
        jitter_offset: frame.jitter_offset,
        prev_view_projection: frame.prev_view_projection,
        eye: frame.eye,
        time: frame.time,
        clear: frame.clear,
        ambient: frame.ambient,
        sun: frame.sun,
        lights: LightingRig {
            sun: l.sun,
            directionals: copy_slice(&l.directionals)?,
            points: copy_slice(&l.points)?,
            spots: copy_slice(&l.spots)?,
            rects: copy_slice(&l.rects)?,
            spot_shadows: Vec::new(),
            point_shadows: Vec::new(),
            hemisphere: l.hemisphere,
            environment: l.environment,
            fog: l.fog,
        },
        environment: frame.environment.clone(),
        csm: None,
        post_process: frame.post_process,
        draws,
        shadow_casters: Vec::new(),
        caster_bounds: None,
        skin_palettes: Vec::new(),
        particle_batches: Vec::new(),
        splat_batches: Vec::new(),
        custom_shaders: Default::default(),
        debug_lines: Vec::new(),
        layer_mask: frame.layer_mask,
    })
}

impl Frame {
    /// Returns an owned retained native frame with explicitly displaced vertices.
    ///
    /// Each unique original draw ordinal samples the selected authored UV at
    /// every original vertex. The decoded nearest red byte, divided by 255,
    /// times the signed scale plus bias specifies local distance along the
    /// widened normalized authored normal. Neither source meshes nor textures,
    /// materials, attributes, transforms, ordering or visibility are edited.
    /// A wholly neutral map retains the original geometry allocation.
    ///
    /// Ordinary frame validation comes first; an empty request slice returns
    /// an unchanged clone. Nonempty requests admit at most 256 bindings,
    /// 4096 retained draws and lights each, 262,144 selected vertex and 786,432
    /// selected index occurrences, 1,048,576 texels per source and 4,194,304
    /// source texel occurrences in total. All selected draws, including hidden
    /// and neutral ones, must be static opaque triangles with positive affine
    /// models. Local position components must remain within ±1,048,576.
    ///
    /// The resulting frame uses ordinary retained triangle rendering and
    /// geometric queries. No reculling of the mutable stage, tessellation,
    /// normal rebuilding, temporal deformation, shadow displacement, or new
    /// GPU/Web/material wire behavior is provided. Re-extract unculled draws
    /// when off-camera geometry is needed.
    pub fn with_displacement_maps(
        &self,
        requests: &[CpuDrawDisplacementMap<'_>],
    ) -> Result<Self, CpuDisplacementMapError> {
        self.validate()?;
        if requests.is_empty() {
            return Ok(self.clone());
        }
        preflight(self, requests)?;
        let mut result = snapshot(self)?;
        for &request in requests {
            if let Some(mesh) = displace_mesh(self, &self.draws[request.draw_index], request)? {
                result.draws[request.draw_index].mesh = mesh;
            }
        }
        Ok(result)
    }
}
