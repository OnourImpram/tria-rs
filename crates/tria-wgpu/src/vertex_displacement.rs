//! Native explicit vertex red displacement on the resident original mesh.
//! The bounded preflight samples no texture and makes no displaced mesh copy.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, ShadingModel, Texture, TextureFilter, TextureTransform,
};
use wgpu::{Adapter, Device, Limits};

use crate::{
    GpuError, baked_lightmap, lighting_yaw, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Explicit sampling chart of an independent native vertex height map.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GpuDisplacementMapUv {
    /// Authored primary vertex UV.
    Primary,
    /// Retained complementary sampling chart (source UV0, otherwise UV1).
    Complementary,
}

/// One original draw's borrowed linear nearest level-zero height map.
/// Only red displaces the original authored local normal direction.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawDisplacementMap<'a> {
    /// Original Frame::draws ordinal, before renderer filtering or grouping.
    pub draw_index: usize,
    /// Borrowed decoded linear RGBA8 source; address modes are retained.
    pub source: &'a Arc<Texture>,
    /// Explicit chart, independent of the source texture's own UV-view flag.
    pub uv: GpuDisplacementMapUv,
    /// Independent bounded UV transform.
    pub transform: TextureTransform,
    /// Signed local displacement multiplier in [-1, 1].
    pub scale: f32,
    /// Signed local displacement addition in [-1, 1].
    pub bias: f32,
}

/// Rejected bounded native displacement profile or ordinary rendering error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDisplacementMapError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Unsupported device, samples or bounded frame/camera profile.
    UnsupportedProfile,
    /// Request, retained geometry, logical source or target budget exceeded.
    ResourceBudget,
    /// Absent, filtered or empty original draw.
    InvalidDraw(usize),
    /// More than one request for an original draw.
    DuplicateDraw(usize),
    /// Unsupported original static surface, topology, model or base texture.
    UnsupportedSurface(usize),
    /// Requested complementary chart is not authored.
    MissingSecondaryUv(usize),
    /// Unsupported independent height texture for the original draw.
    UnsupportedSource(usize),
    /// Invalid independent UV transform or chart domain.
    InvalidTransform(usize),
    /// Nonfinite or out-of-range displacement scale.
    InvalidScale(usize),
    /// Nonfinite or out-of-range displacement bias.
    InvalidBias(usize),
    /// Unsupported original authored normal, including unreferenced vertices.
    InvalidNormal {
        /// Original frame draw ordinal.
        draw_index: usize,
        /// Original mesh vertex index.
        vertex_index: usize,
    },
    /// Original vertex or possible-red position lacks a positive interior witness.
    InvalidPosition {
        /// Original frame draw ordinal.
        draw_index: usize,
        /// Original mesh vertex index.
        vertex_index: usize,
    },
    /// Ordinary validation, resource, target or observed backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuDisplacementMapError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native displacement maps require the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native displacement map profile"),
            Self::ResourceBudget => f.write_str("native displacement map resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered displacement draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate displacement map for draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported displacement surface {i}"),
            Self::MissingSecondaryUv(i) => {
                write!(f, "displacement draw {i} has no complementary UV")
            }
            Self::UnsupportedSource(i) => write!(f, "unsupported displacement source for draw {i}"),
            Self::InvalidTransform(i) => write!(f, "invalid displacement transform for draw {i}"),
            Self::InvalidScale(i) => write!(f, "invalid displacement scale for draw {i}"),
            Self::InvalidBias(i) => write!(f, "invalid displacement bias for draw {i}"),
            Self::InvalidNormal {
                draw_index,
                vertex_index,
            } => write!(
                f,
                "invalid normal at vertex {vertex_index} in displacement draw {draw_index}"
            ),
            Self::InvalidPosition {
                draw_index,
                vertex_index,
            } => write!(
                f,
                "invalid possible position at vertex {vertex_index} in displacement draw {draw_index}"
            ),
            Self::Gpu(e) => write!(f, "native displacement maps: {e}"),
        }
    }
}

impl std::error::Error for GpuDisplacementMapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuDisplacementMapError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_TEXELS: u64 = 1_048_576;
const MAX_TEXTURE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_TARGET_AXIS: u32 = 2048;
const MAX_COORD: f64 = 16.0;
const NORMAL_SQUARED_MIN: f64 = 1.0 / 256.0;
const NORMAL_SQUARED_MAX: f64 = 256.0;
// Much larger than the accumulated relative error of the multiply/add
// operations: two for distance, two for local position, and at most seven
// for each subsequent four-term matrix row. The absolute floor also covers
// possible subnormal flush in these bounded represented f32 operations.
const F32_MARGIN: f64 = 64.0 * f32::EPSILON as f64;
const ERROR_FLOOR: f64 = 1.0 / (1_u64 << 40) as f64;

fn limits_eligible(l: &Limits) -> bool {
    // Five existing material pairs remain fragment-visible. The sixth
    // pair and 32-byte uniform are vertex-visible, not extra fragment slots.
    l.max_bind_groups >= 4
        && l.max_bindings_per_bind_group >= 13
        && l.max_sampled_textures_per_shader_stage >= 8
        && l.max_samplers_per_shader_stage >= 7
        && l.max_uniform_buffers_per_shader_stage >= 4
        && l.max_storage_buffers_per_shader_stage >= 4
        && l.max_uniform_buffer_binding_size >= 256
        && l.max_buffer_size >= 256
}

pub(crate) fn supported_gpu(adapter: &Adapter, device: &Device, samples: u32) -> bool {
    use wgpu::{TextureFormat, TextureFormatFeatureFlags as Flags, TextureUsages as Usages};
    limits_eligible(&device.limits())
        && lighting_yaw::supported_gpu(adapter, device, samples)
        && [TextureFormat::Rgba8Unorm, TextureFormat::Rgba8UnormSrgb]
            .into_iter()
            .all(|format| {
                [
                    adapter.get_texture_format_features(format),
                    format.guaranteed_format_features(device.features()),
                ]
                .into_iter()
                .all(|f| {
                    f.allowed_usages
                        .contains(Usages::TEXTURE_BINDING | Usages::COPY_DST)
                        && f.flags.contains(Flags::FILTERABLE)
                })
            })
}

pub(crate) fn within_target_budget(width: u32, height: u32) -> bool {
    (1..=MAX_TARGET_AXIS).contains(&width) && (1..=MAX_TARGET_AXIS).contains(&height)
}

fn bounded(v: f32) -> bool {
    f64::from(v).abs() <= MAX_COORD
}

fn bounded_vec(v: Vec3) -> bool {
    v.to_array().into_iter().all(bounded)
}

fn bounded_matrix(m: Mat4) -> bool {
    m.elements.into_iter().all(bounded)
}

fn affine_row(m: Mat4) -> bool {
    let e = m.elements;
    [e[3], e[7], e[11], e[15]] == [0.0, 0.0, 0.0, 1.0]
}

// The existing f32 winding predicate and a widened, conservative determinant
// sign witness must agree. Near-cancellation is a portable typed denial.
fn positive_model(m: Mat4) -> bool {
    if !m.is_affine() || !affine_row(m) || !bounded_matrix(m) {
        return false;
    }
    let det = crate::scene::upper3_det(m);
    if !det.is_finite() || det <= 0.0 {
        return false;
    }
    let e = m.elements.map(f64::from);
    let terms = [
        e[0] * e[5] * e[10],
        e[4] * e[9] * e[2],
        e[8] * e[1] * e[6],
        -e[8] * e[5] * e[2],
        -e[4] * e[1] * e[10],
        -e[0] * e[9] * e[6],
    ];
    let sum: f64 = terms.iter().sum();
    let magnitudes: f64 = terms.iter().map(|x| x.abs()).sum();
    sum > F32_MARGIN * magnitudes + 1.0 / (1_u64 << 30) as f64
}

pub(crate) fn supported_frame(frame: &Frame) -> bool {
    // Exactly the existing bounded opaque, direct-light, coherent native
    // frame profile, narrowed to ordinary positive-W orthographic projection.
    crate::world_clip::supported_frame(frame)
        && frame.orthographic_mesh_view_direction().is_some()
        && affine_row(frame.unjittered_projection_matrix())
        && affine_row(frame.view_projection)
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && positive_model(draw.model)
        && bounded_matrix(draw.normal)
        && bounded_matrix(draw.prev_model)
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && m.base_color[3] == 1.0
        && m.base_color[..3].iter().all(|v| (0.0..=1.0).contains(v))
        && m.alpha_cutoff.is_none()
        && !m.blend
        && !m.transparent()
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && (1.0..=4.0).contains(&m.ior)
        && (m.effective_shading_model() != ShadingModel::Standard
            || (0.25..=1.0).contains(&m.roughness))
        && m.specular_color.iter().all(|v| (0.0..=1.0).contains(v))
        && m.emissive
            .map(|v| v * m.emissive_strength)
            .into_iter()
            .all(|v| (0.0..=64.0).contains(&v))
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && m.line.is_none()
        && m.point.is_none()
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
                .all(|c| c[3] == 1.0 && c[..3].iter().all(|v| (0.0..=1.0).contains(v)))
        })
}

fn level_zero_bytes(t: &Texture) -> Option<u64> {
    let texels = u64::from(t.width()).checked_mul(u64::from(t.height()))?;
    if !(1..=MAX_TEXELS).contains(&texels)
        || t.filter() != TextureFilter::Nearest
        || t.mip_levels() != 1
        || t.compressed_data().is_some()
        || t.cpu_mip_sampling()
        || t.cpu_nearest_mip_sampling()
    {
        return None;
    }
    let bytes = texels.checked_mul(4)?;
    (usize::try_from(bytes).ok()? == t.rgba().len()).then_some(bytes)
}

fn charge(
    source: &Arc<Texture>,
    amount: u64,
    seen: &mut HashSet<usize>,
    bytes: &mut u64,
) -> Result<(), GpuDisplacementMapError> {
    if seen.insert(Arc::as_ptr(source) as usize) {
        *bytes = bytes
            .checked_add(amount)
            .filter(|n| *n <= MAX_TEXTURE_BYTES)
            .ok_or(GpuDisplacementMapError::ResourceBudget)?;
    }
    Ok(())
}

fn bounded_uv(uv: [f32; 2]) -> bool {
    uv.into_iter().all(bounded)
}

fn bounded_transform(t: TextureTransform) -> bool {
    t.rotation.abs() <= std::f32::consts::TAU && t.scale.into_iter().chain(t.offset).all(bounded)
    // |scale*uv| <= 256; the two signed terms and offset are <=528.
    // The private shader clamps sin/cos to [-1,1].
}

fn request_chart(q: GpuDrawDisplacementMap<'_>, draw: &Draw) -> bool {
    bounded_transform(q.transform)
        && match q.uv {
            GpuDisplacementMapUv::Primary => draw.mesh.vertices().iter().all(|v| bounded_uv(v.uv)),
            GpuDisplacementMapUv::Complementary => draw
                .mesh
                .secondary_sampling_uv()
                .is_some_and(|uvs| uvs.iter().copied().all(bounded_uv)),
        }
}

fn ordinary_charts(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.vertices().iter().all(|v| bounded_uv(v.uv))
        && draw
            .mesh
            .secondary_sampling_uv()
            .is_none_or(|uvs| uvs.iter().copied().all(bounded_uv))
        && [
            m.base_color_uv,
            m.normal_uv,
            m.metallic_roughness_uv,
            m.occlusion_uv,
            m.emissive_uv,
        ]
        .into_iter()
        .all(bounded_transform)
}

fn normal_admitted(n: Vec3, selected: bool) -> bool {
    if !bounded_vec(n) {
        return false;
    }
    if !selected {
        return true;
    }
    let wide = n.to_array().map(f64::from);
    let squared: f64 = wide.into_iter().map(|v| v * v).sum();
    let represented = n.length_squared();
    (NORMAL_SQUARED_MIN..=NORMAL_SQUARED_MAX).contains(&squared)
        && (NORMAL_SQUARED_MIN..=NORMAL_SQUARED_MAX).contains(&f64::from(represented))
}

fn factor_valid(value: f32) -> bool {
    value.abs() <= 1.0
}

type Wide = [f64; 4];

// Signed mathematical range of red*scale+bias, expanded for the represented
// multiply and add. The shader's explicit [0,1] clamp on normalized red and
// [0,1] magnitude clamp on the direction establish the interval without
// reading or sampling any height texel on the CPU.
fn distance_interval(scale: f32, bias: f32) -> (f64, f64) {
    let s = f64::from(scale);
    let b = f64::from(bias);
    let e = F32_MARGIN * (s.abs() + b.abs()) + ERROR_FLOOR;
    (b.min(b + s) - e, b.max(b + s) + e)
}

fn local_envelope(pos: Vec3, normal: Vec3, factors: Option<(f32, f32)>) -> (Wide, Wide) {
    let mut center = [f64::from(pos.x), f64::from(pos.y), f64::from(pos.z), 1.0];
    let mut error = [0.0; 4];
    let Some((s, b)) = factors.filter(|(s, b)| *s != 0.0 || *b != 0.0) else {
        return (center, error);
    };
    let (lo, hi) = distance_interval(s, b);
    for (i, n) in normal.to_array().into_iter().enumerate() {
        // The private shader explicitly retains zero lanes and restores the
        // authored direction sign after clamping normalization magnitude.
        // This includes zero in nonzero lanes for FTZ/rounding headroom.
        let (lo, hi) = if n > 0.0 {
            (lo.min(0.0), hi.max(0.0))
        } else if n < 0.0 {
            ((-hi).min(0.0), (-lo).max(0.0))
        } else {
            continue;
        };
        let mid = (lo + hi) * 0.5;
        let extent = lo.abs().max(hi.abs());
        error[i] = (hi - lo) * 0.5 + F32_MARGIN * (center[i].abs() + extent) + ERROR_FLOOR;
        center[i] += mid;
    }
    (center, error)
}

// Conservative outward propagation through the actual column-major
// represented model, view and combined view-projection operations.
fn widened(m: Mat4, v: Wide, e: Wide) -> (Wide, Wide) {
    let m = m.elements.map(f64::from);
    let mut result = [0.0; 4];
    let mut error = [0.0; 4];
    for i in 0..4 {
        let mut magnitude = 0.0;
        for j in 0..4 {
            let a = m[4 * j + i];
            let b = a * v[j];
            result[i] += b;
            magnitude += b.abs();
            error[i] += a.abs() * e[j];
        }
        error[i] += F32_MARGIN * (magnitude + error[i]) + ERROR_FLOOR;
    }
    (result, error)
}

fn bounded_witness(v: Wide, e: Wide) -> bool {
    v.into_iter()
        .zip(e)
        .all(|(x, er)| x.is_finite() && er.is_finite() && x.abs() + er <= MAX_COORD)
}

fn positive_interior(view: Wide, ve: Wide, clip: Wide, ce: Wide) -> bool {
    let w_min = clip[3] - ce[3];
    bounded_witness(view, ve)
        && bounded_witness(clip, ce)
        && view[3] == 1.0
        && -view[2] > ve[2] + 1.0e-6
        && w_min > 1.0e-6
        && clip[2] > ce[2]
        && clip[2] + ce[2] < w_min
        && (0..2).all(|i| clip[i].abs() + ce[i] < w_min)
}

fn position_admitted(
    frame: &Frame,
    draw: &Draw,
    pos: Vec3,
    normal: Vec3,
    factors: Option<(f32, f32)>,
) -> bool {
    if !bounded_vec(pos) {
        return false;
    }
    let (local, local_error) = local_envelope(pos, normal, factors);
    if !bounded_witness(local, local_error) {
        return false;
    }
    let (world, mut world_error) = widened(draw.model, local, local_error);
    if !bounded_witness(world, world_error) || world[3] != 1.0 {
        return false;
    }
    // Admitted affine rows make this component exactly 1, for every possible
    // local position; no spurious homogeneous uncertainty accumulates.
    world_error[3] = 0.0;
    let (view, ve) = widened(frame.view, world, world_error);
    let (clip, ce) = widened(frame.view_projection, world, world_error);
    positive_interior(view, ve, clip, ce)
}

fn transformed_vector_bounded(v: Vec3) -> bool {
    // Bounded matrices and authored components can produce a larger
    // direction under inverse nonuniform scale (e.g. dense shared meshes).
    v.to_array().into_iter().all(|x| x.abs() <= 1024.0)
}

fn geometry(
    frame: &Frame,
    draw: &Draw,
    index: usize,
    selected: Option<GpuDrawDisplacementMap<'_>>,
) -> Result<(), GpuDisplacementMapError> {
    use GpuDisplacementMapError as E;
    let factors = selected.map(|q| (q.scale, q.bias));
    for (vertex_index, v) in draw.mesh.vertices().iter().enumerate() {
        if !normal_admitted(v.normal, selected.is_some())
            || !transformed_vector_bounded(draw.normal.transform_vector(v.normal))
        {
            return Err(E::InvalidNormal {
                draw_index: index,
                vertex_index,
            });
        }
        if !position_admitted(frame, draw, v.position, v.normal, factors) {
            return Err(E::InvalidPosition {
                draw_index: index,
                vertex_index,
            });
        }
        if let Some(tangents) = draw.mesh.tangents() {
            let t = tangents[vertex_index];
            if !t.into_iter().all(bounded)
                || !transformed_vector_bounded(
                    draw.model.transform_vector(Vec3::new(t[0], t[1], t[2])),
                )
            {
                return Err(E::UnsupportedSurface(index));
            }
        }
    }
    Ok(())
}

pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawDisplacementMap<'a>],
    device: &Device,
) -> Result<opacity_map::RecordMap<'a>, GpuDisplacementMapError> {
    use GpuDisplacementMapError as E;
    if requests.len() > MAX_REQUESTS || frame.draws.len() > MAX_VERTICES {
        return Err(E::ResourceBudget);
    }
    // All original occurrences, even hidden or unreferenced, are charged.
    // Establish both loop bounds before scanning any vertex or chart.
    let mut vertices = 0_usize;
    let mut indices = 0_usize;
    for d in &frame.draws {
        vertices = vertices
            .checked_add(d.mesh.vertices().len())
            .ok_or(E::ResourceBudget)?;
        indices = indices
            .checked_add(d.mesh.indices().len())
            .ok_or(E::ResourceBudget)?;
        if vertices > MAX_VERTICES || indices > MAX_INDICES {
            return Err(E::ResourceBudget);
        }
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    let mut seen = HashSet::new();
    let mut bytes = 0_u64;
    for (i, q) in requests.iter().copied().enumerate() {
        let index = q.draw_index;
        let draw = frame
            .draws
            .get(index)
            .filter(|d| {
                d.layer_mask & frame.layer_mask != 0
                    && !d.mesh.indices().is_empty()
                    && !d.material.fully_masked()
            })
            .ok_or(E::InvalidDraw(index))?;
        if by_draw.insert(draw as *const Draw as usize, i).is_some() {
            return Err(E::DuplicateDraw(index));
        }
        if !factor_valid(q.scale) {
            return Err(E::InvalidScale(index));
        }
        if !factor_valid(q.bias) {
            return Err(E::InvalidBias(index));
        }
        let amount = level_zero_bytes(q.source).ok_or(E::UnsupportedSource(index))?;
        if q.source.color_space() != ColorSpace::Linear {
            return Err(E::UnsupportedSource(index));
        }
        if q.uv == GpuDisplacementMapUv::Complementary
            && draw.mesh.secondary_sampling_uv().is_none()
        {
            return Err(E::MissingSecondaryUv(index));
        }
        if !request_chart(q, draw) {
            return Err(E::InvalidTransform(index));
        }
        crate::gpu::check_extent(device, q.source.width(), q.source.height())?;
        charge(q.source, amount, &mut seen, &mut bytes)?;
    }
    // Validate every original draw before a caller view or any renderer
    // mutation. Ordinary base and selected height can share the same Arc.
    for (index, draw) in frame.draws.iter().enumerate() {
        if !supported_draw(draw) || !ordinary_charts(draw) {
            return Err(E::UnsupportedSurface(index));
        }
        if let Some(t) = &draw.material.texture {
            let amount = level_zero_bytes(t).ok_or(E::UnsupportedSurface(index))?;
            if t.uses_secondary_uv() || t.constant_alpha_byte() != Some(255) {
                return Err(E::UnsupportedSurface(index));
            }
            crate::gpu::check_extent(device, t.width(), t.height())?;
            charge(t, amount, &mut seen, &mut bytes)?;
        }
        let selected = by_draw
            .get(&(draw as *const Draw as usize))
            .map(|&i| requests[i]);
        geometry(frame, draw, index, selected)?;
    }
    Ok(opacity_map::RecordMap::for_displacement(
        requests.to_vec(),
        by_draw,
    ))
}

// Exact represented bits are the frame-local key. The shader evaluates
// sin/cos on the bounded rotation angle; chart identity is not source metadata.
pub(crate) fn uniform(q: GpuDrawDisplacementMap<'_>) -> [f32; 8] {
    [
        q.transform.offset[0],
        q.transform.offset[1],
        q.transform.scale[0],
        q.transform.scale[1],
        q.transform.rotation,
        q.scale,
        q.bias,
        if q.uv == GpuDisplacementMapUv::Complementary {
            1.0
        } else {
            0.0
        },
    ]
}

const ENTRY: &str = "fn vs_main(@builtin(vertex_index) vid: u32, v: VertexIn) -> VertexOut";
const SELECTED_ENTRY: &str =
    "fn vs_displaced(@builtin(vertex_index) vid: u32, v: VertexIn) -> VertexOut";
const MODEL: &str = "    let world = rec.model * vec4<f32>(pos, 1.0);";
const DISPLACED_MODEL: &str = "    pos = displace_local_vertex(pos, norm, vec4<f32>(v.uv, v.uv1));\n    let world = rec.model * vec4<f32>(pos, 1.0);";
const DISPLACEMENT_SHADER: &str = include_str!("../shaders/vertex_displacement.wgsl");

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    for seam in [ENTRY, MODEL] {
        assert_eq!(
            source.matches(seam).count(),
            1,
            "native vertex displacement shader seam changed"
        );
    }
    source = source.replacen(ENTRY, SELECTED_ENTRY, 1);
    source = source.replacen(MODEL, DISPLACED_MODEL, 1);
    source.push_str(DISPLACEMENT_SHADER);
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_displacement_variant(
        device,
        pipe,
        samples,
        compose(),
        [
            "Tria native displacement material",
            "Tria native displacement layout",
            "Tria native displacement shader",
            "Tria opaque displaced vertex",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r99_displacement_private_vertex_binding_scope() {
        let ordinary = compose_pbr_wgsl(RenderTier::WebGpuFull);
        let source = compose();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let info = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
        let mut private: Vec<_> = module
            .global_variables
            .iter()
            .filter_map(|(h, v)| {
                let b = v.binding.as_ref()?;
                (b.group == 2 && b.binding >= 10).then_some((h, b.binding, v.ty))
            })
            .collect();
        private.sort_by_key(|r| r.1);
        assert_eq!(
            private.iter().map(|r| r.1).collect::<Vec<_>>(),
            [10, 11, 12]
        );
        assert!(matches!(
            &module.types[private[0].2].inner,
            naga::TypeInner::Image { .. }
        ));
        assert!(matches!(
            &module.types[private[1].2].inner,
            naga::TypeInner::Sampler { comparison: false }
        ));
        assert!(matches!(
            &module.types[private[2].2].inner,
            naga::TypeInner::Struct { span: 32, .. }
        ));
        for (i, ep) in module.entry_points.iter().enumerate() {
            for (h, _, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[*h].is_empty(),
                    ep.name == "vs_displaced"
                );
            }
        }
        assert!(
            module
                .entry_points
                .iter()
                .any(|e| e.name == "fs_main" && e.stage == naga::ShaderStage::Fragment)
        );
        assert!(
            module
                .entry_points
                .iter()
                .any(|e| e.name == "vs_displaced" && e.stage == naga::ShaderStage::Vertex)
        );
        assert_eq!(
            source
                .strip_suffix(DISPLACEMENT_SHADER)
                .unwrap()
                .replacen(SELECTED_ENTRY, ENTRY, 1)
                .replacen(DISPLACED_MODEL, MODEL, 1),
            ordinary.as_ref()
        );
    }

    #[test]
    fn r99_displacement_private_interval_and_limits() {
        assert!(limits_eligible(&Limits::default()));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 12,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_storage_buffers_per_shader_stage: 3,
            ..Limits::default()
        }));
        assert!(normal_admitted(Vec3::X * 4.0, true));
        assert!(!normal_admitted(Vec3::ZERO, true));
        assert!(!normal_admitted(Vec3::X * (1.0 / 1024.0), true));
        assert!(!normal_admitted(Vec3::X * 32.0, true));
        assert!(normal_admitted(Vec3::ZERO, false));
        let p = Vec3::new(-0.5, -0.5, -3.0);
        let (c, e) = local_envelope(p, Vec3::X * 4.0, Some((0.75, 0.0)));
        assert!(c[0] - e[0] <= -0.5 && c[0] + e[0] >= 0.25 && c[0] + e[0] < 0.251);
        assert_eq!((c[1], e[1], c[2], e[2]), (-0.5, 0.0, -3.0, 0.0));
        let (c, e) = local_envelope(p, -Vec3::X * 4.0, Some((0.25, 0.0)));
        assert!(c[0] - e[0] <= -0.75 && c[0] + e[0] >= -0.5 && c[0] + e[0] < -0.499);
        let (c, e) = local_envelope(p, Vec3::Z, Some((-1.0, 0.0)));
        assert!(c[2] - e[2] <= -4.0 && c[2] + e[2] >= -3.0);
        assert_eq!(
            local_envelope(p, Vec3::X, Some((-0.0, 0.0))),
            ([-0.5, -0.5, -3.0, 1.0], [0.0; 4])
        );
        let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.5, 8.0).unwrap();
        let check = |p, n, s| {
            let (v, e) = local_envelope(p, n, Some((s, 0.0)));
            let (clip, ce) = widened(projection, v, e);
            positive_interior(v, e, clip, ce)
        };
        assert!(check(p, Vec3::X, 0.75));
        assert!(!check(Vec3::new(0.875, 0.0, -3.0), Vec3::X, 0.25));
        assert!(!check(Vec3::new(0.0, 0.0, -1.0), Vec3::Z, 1.0));
        assert!(!check(Vec3::new(0.0, 0.0, -7.5), Vec3::Z, -1.0));
        assert!(positive_model(Mat4::from_scale(Vec3::new(
            0.125, 0.125, 1.0
        ))));
        assert!(!positive_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0))));
        assert!(within_target_budget(2048, 2048));
        assert!(!within_target_budget(2049, 1));
        assert_eq!(size_of::<[f32; 8]>(), 32);
    }
}
