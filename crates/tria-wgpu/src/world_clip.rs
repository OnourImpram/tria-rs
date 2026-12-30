//! Native world-space binary sections on explicitly selected static draws.
//! No authored geometry, ordinary shader, material payload or public Web ABI changes.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, ShadingModel, TextureFilter, ToneMapMode};
use wgpu::{Adapter, Device, Limits};

use crate::{
    GpuError, baked_lightmap, clearcoat_factors, lighting_yaw, opacity_map,
    pipeline::Pipelines,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// One represented world-space half-space: normal.dot(position) + constant >= 0.
/// The coefficients are used as supplied, without normalization.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GpuWorldClipPlane {
    /// Finite nonzero world-space normal with bounded maximum absolute component.
    pub normal: Vec3,
    /// Finite signed plane constant.
    pub constant: f32,
}

/// Keep the intersection or union of the authored half-spaces.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GpuClipKeep {
    /// Keep when every plane includes the fragment center.
    All,
    /// Keep when at least one plane includes the fragment center.
    Any,
}

/// Borrowed explicit section of one original frame draw, before filtering.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GpuDrawClipVolume<'a> {
    /// Original ordinal in Frame::draws.
    pub draw_index: usize,
    /// One to six bounded half-spaces, including their boundary.
    pub planes: &'a [GpuWorldClipPlane],
    /// Intersection or union of those half-spaces.
    pub keep: GpuClipKeep,
}

/// Denial of the selected native section profile or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuWorldClipVolumeError {
    /// Nonempty requests require the native Full tier.
    UnsupportedTier,
    /// Unsupported device, samples or bounded coherent camera/frame.
    UnsupportedProfile,
    /// Request, geometry occurrence, logical source or target budget exceeded.
    ResourceBudget,
    /// Absent, filtered or empty original draw.
    InvalidDraw(usize),
    /// More than one request for an original draw.
    DuplicateDraw(usize),
    /// Plane count outside one through six.
    InvalidPlaneCount(usize),
    /// Invalid original plane coefficients.
    InvalidPlane {
        /// Original draw ordinal.
        draw_index: usize,
        /// Plane ordinal within its request.
        plane_index: usize,
    },
    /// Unsupported static surface, topology, model, chart or texture.
    UnsupportedSurface(usize),
    /// Invalid original vertex, including unreferenced or clipped vertices.
    InvalidVertex {
        /// Original draw ordinal.
        draw_index: usize,
        /// Original mesh vertex index.
        vertex_index: usize,
    },
    /// Uncertified nondegenerate interior projected triangle.
    InvalidTriangle {
        /// Original draw ordinal.
        draw_index: usize,
        /// Original indexed triangle number.
        triangle_index: usize,
    },
    /// Ordinary frame, target, resource or observed backend error.
    Gpu(GpuError),
}

impl std::fmt::Display for GpuWorldClipVolumeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native world clip requires the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native world clip profile"),
            Self::ResourceBudget => f.write_str("native world clip resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered world clip draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate world clip draw {i}"),
            Self::InvalidPlaneCount(i) => write!(f, "invalid world clip plane count for draw {i}"),
            Self::InvalidPlane {
                draw_index,
                plane_index,
            } => {
                write!(
                    f,
                    "invalid world clip plane {plane_index} in draw {draw_index}"
                )
            }
            Self::UnsupportedSurface(i) => write!(f, "unsupported world clip surface {i}"),
            Self::InvalidVertex {
                draw_index,
                vertex_index,
            } => {
                write!(
                    f,
                    "invalid world clip vertex {vertex_index} in draw {draw_index}"
                )
            }
            Self::InvalidTriangle {
                draw_index,
                triangle_index,
            } => {
                write!(
                    f,
                    "invalid world clip triangle {triangle_index} in draw {draw_index}"
                )
            }
            Self::Gpu(e) => write!(f, "native world clip: {e}"),
        }
    }
}

impl std::error::Error for GpuWorldClipVolumeError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuWorldClipVolumeError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

const MAX_REQUESTS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_TEXTURE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_TARGET_AXIS: u32 = 2048;
const MAX_COORD: f64 = 16.0;
const F32_MARGIN: f64 = 64.0 * f32::EPSILON as f64;
const ERROR_FLOOR: f64 = 1.0 / (1_u64 << 40) as f64;

fn limits_eligible(l: &Limits) -> bool {
    // Existing Full bindings and one private 112-byte material uniform.
    l.max_bind_groups >= 4
        && l.max_bindings_per_bind_group >= 11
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
    [v.x, v.y, v.z].into_iter().all(bounded)
}

fn bounded_matrix(m: Mat4) -> bool {
    m.elements.into_iter().all(bounded)
}

fn positive_model(m: Mat4) -> bool {
    if !m.is_affine() || !bounded_matrix(m) {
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
    let p = &frame.post_process;
    let projection = frame.unjittered_projection_matrix();
    if !(lighting_yaw::canonical_camera(frame)
        && bounded_matrix(frame.view)
        && bounded_matrix(frame.view_projection)
        && bounded_matrix(projection)
        && [projection.elements[0], projection.elements[5]]
            .into_iter()
            .all(|v| (0.25..=4.0).contains(&v))
        && bounded_vec(frame.eye)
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
        && p.outline_width == 0.0
        && frame.clear[3] == 1.0
        && frame.clear[..3].iter().all(|v| (0.0..=1.0).contains(v))
        && frame.ambient == [0.0; 3]
        && frame.sun.color == [0.0; 3]
        && frame.lights.sun.is_none()
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.is_none()
        && matches!(frame.lights.fog, Fog::None)
        && frame.lights.directionals.len() <= 4
        && frame.lights.points.is_empty()
        && frame.lights.spots.is_empty()
        && frame.lights.rects.is_empty()
        && frame.csm.is_none()
        && frame.shadow_casters.is_empty()
        && frame.caster_bounds.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.custom_shaders.is_empty()
        && frame.skin_palettes.is_empty())
    {
        return false;
    }
    let mut sum = [0.0_f64; 3];
    for light in &frame.lights.directionals {
        if light.direction.try_normalize().is_none() {
            return false;
        }
        for (s, r) in sum.iter_mut().zip(light.radiance()) {
            if !(0.0..=64.0).contains(&r) {
                return false;
            }
            *s += f64::from(r);
        }
    }
    sum.into_iter().all(|v| v <= 64.0)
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

fn valid_texture(d: &Draw) -> bool {
    d.material.texture.as_ref().is_none_or(|t| {
        t.filter() == TextureFilter::Nearest
            && t.mip_levels() == 1
            && t.compressed_data().is_none()
            && !t.cpu_mip_sampling()
            && !t.cpu_nearest_mip_sampling()
            && !t.uses_secondary_uv()
            && t.constant_alpha_byte() == Some(255)
    })
}

fn charts_bounded(draw: &Draw) -> bool {
    let m = &draw.material;
    let Some(max) = clearcoat_factors::primary_uv_max(draw) else {
        return false;
    };
    [
        m.base_color_uv,
        m.normal_uv,
        m.metallic_roughness_uv,
        m.occlusion_uv,
        m.emissive_uv,
    ]
    .into_iter()
    .all(|t| clearcoat_factors::bounded_transform(t, max))
        && draw
            .mesh
            .secondary_sampling_uv()
            .is_none_or(|uvs| clearcoat_factors::uv_max(uvs.iter().copied()).is_some())
}

// Conservative f64 witnesses of column-major represented f32 arithmetic.
// This is preflight geometry, not an alternative renderer or mesh expansion.
fn widened(m: Mat4, v: [f64; 4], e: [f64; 4]) -> ([f64; 4], [f64; 4]) {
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

fn bounded_witness(v: [f64; 4], e: [f64; 4], bound: f64) -> bool {
    v.into_iter()
        .zip(e)
        .all(|(x, er)| x.is_finite() && er.is_finite() && x.abs() + er <= bound)
}

#[derive(Clone, Copy)]
struct Witness {
    ndc: [f64; 4],
    ndc_error: [f64; 4],
}

fn vertex_position(frame: &Frame, draw: &Draw, pos: Vec3) -> Option<Witness> {
    if !bounded_vec(pos) {
        return None;
    }
    let v = [pos.x, pos.y, pos.z, 1.0];
    let (world, mut world_error) = widened(draw.model, v.map(f64::from), [0.0; 4]);
    let w32 = draw.model.transform_vec4(v);
    if !bounded_witness(world, world_error, MAX_COORD)
        || !w32.into_iter().all(bounded)
        || world[3] != 1.0
        || w32[3] != 1.0
    {
        return None;
    }
    world_error[3] = 0.0;
    let (view, view_error) = widened(frame.view, world, world_error);
    let (clip, clip_error) = widened(frame.view_projection, world, world_error);
    let v32 = frame.view.transform_vec4(w32);
    let c32 = frame.view_projection.transform_vec4(w32);
    let w_min = clip[3] - clip_error[3];
    if !(bounded_witness(view, view_error, MAX_COORD)
        && bounded_witness(clip, clip_error, MAX_COORD)
        && v32.into_iter().chain(c32).all(bounded)
        && view[3] == 1.0
        && v32[3] == 1.0
        && -view[2] > view_error[2] + 1.0e-6
        && v32[2] < -1.0e-6
        && w_min > 1.0e-6
        && c32[3] > 1.0e-6
        && clip[2] > clip_error[2]
        && clip[2] + clip_error[2] < w_min
        && c32[2] > 0.0
        && c32[2] < c32[3]
        && (0..2).all(|i| clip[i].abs() + clip_error[i] < w_min && c32[i].abs() < c32[3]))
    {
        return None;
    }
    // With certified positive W, |(c+dc)/(w+dw) - c/w| is bounded
    // by (|dc| + |c/w|*|dw|)/(w-|dw|). Include represented division.
    // Every original vertex is interior, so all indexed triangles remain
    // in the convex homogeneous frustum and interpolate positive weights.
    let mut ndc = [0.0, 0.0, 0.0, 1.0];
    let mut ndc_error = [0.0; 4];
    for i in 0..3 {
        let q = clip[i] / clip[3];
        let inherited = (clip_error[i] + q.abs() * clip_error[3]) / w_min;
        ndc[i] = q;
        ndc_error[i] = inherited + F32_MARGIN * (q.abs() + inherited) + ERROR_FLOOR;
    }
    bounded_witness(ndc, ndc_error, 1.0).then_some(Witness { ndc, ndc_error })
}

fn edge(a: [f64; 4], ea: [f64; 4], b: [f64; 4], eb: [f64; 4]) -> ([f64; 3], [f64; 3]) {
    let value = std::array::from_fn(|i| b[i] - a[i]);
    let error = std::array::from_fn(|i| {
        ea[i] + eb[i] + F32_MARGIN * (a[i].abs() + b[i].abs() + ea[i] + eb[i]) + ERROR_FLOOR
    });
    (value, error)
}

fn cross_witness(a: ([f64; 3], [f64; 3]), b: ([f64; 3], [f64; 3])) -> ([f64; 3], [f64; 3]) {
    let (u, eu) = a;
    let (v, ev) = b;
    let mut value = [0.0; 3];
    let mut error = [0.0; 3];
    for (i, (j, k)) in [(1, 2), (2, 0), (0, 1)].into_iter().enumerate() {
        let p = u[j] * v[k];
        let q = u[k] * v[j];
        value[i] = p - q;
        let inherited = u[j].abs() * ev[k]
            + v[k].abs() * eu[j]
            + eu[j] * ev[k]
            + u[k].abs() * ev[j]
            + v[j].abs() * eu[k]
            + eu[k] * ev[j];
        error[i] = inherited + F32_MARGIN * (p.abs() + q.abs() + inherited) + ERROR_FLOOR;
    }
    (value, error)
}

fn triangle_certified([a, b, c]: [Witness; 3], width: u32, height: u32) -> bool {
    let (projected, pe) = cross_witness(
        edge(a.ndc, a.ndc_error, b.ndc, b.ndc_error),
        edge(a.ndc, a.ndc_error, c.ndc, c.ndc_error),
    );
    let min_area = 4.0 / (f64::from(width) * f64::from(height));
    projected[2].abs() > pe[2] + min_area
}

fn geometry(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
    width: u32,
    height: u32,
) -> Result<(), GpuWorldClipVolumeError> {
    use GpuWorldClipVolumeError as E;
    let vertices = draw.mesh.vertices();
    for (vertex_index, v) in vertices.iter().enumerate() {
        if !bounded_vec(v.normal)
            || !bounded_vec(draw.normal.transform_vector(v.normal))
            || clearcoat_factors::uv_max(std::iter::once(v.uv)).is_none()
            || vertex_position(frame, draw, v.position).is_none()
        {
            return Err(E::InvalidVertex {
                draw_index,
                vertex_index,
            });
        }
        if let Some(tangents) = draw.mesh.tangents() {
            let t = tangents[vertex_index];
            if !t.into_iter().all(bounded)
                || !bounded_vec(draw.model.transform_vector(Vec3::new(t[0], t[1], t[2])))
            {
                return Err(E::InvalidVertex {
                    draw_index,
                    vertex_index,
                });
            }
        }
    }
    if !charts_bounded(draw) {
        return Err(E::UnsupportedSurface(draw_index));
    }
    for (triangle_index, tri) in draw.mesh.indices().as_chunks::<3>().0.iter().enumerate() {
        let [Some(a), Some(b), Some(c)] =
            tri.map(|i| vertex_position(frame, draw, vertices[i as usize].position))
        else {
            return Err(E::InvalidTriangle {
                draw_index,
                triangle_index,
            });
        };
        // No transformed vertex buffer or expanded indexed mesh is made.
        if !triangle_certified([a, b, c], width, height) {
            return Err(E::InvalidTriangle {
                draw_index,
                triangle_index,
            });
        }
    }
    Ok(())
}

fn checked_texture_budget(bytes: u64, width: u32, height: u32) -> Option<u64> {
    u64::from(width)
        .checked_mul(u64::from(height))
        .and_then(|n| n.checked_mul(4))
        .and_then(|n| bytes.checked_add(n))
        .filter(|&n| n <= MAX_TEXTURE_BYTES)
}

pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuDrawClipVolume<'a>],
    device: &Device,
    width: u32,
    height: u32,
) -> Result<opacity_map::RecordMap<'a>, GpuWorldClipVolumeError> {
    use GpuWorldClipVolumeError as E;
    if requests.len() > MAX_REQUESTS || frame.draws.len() > MAX_VERTICES {
        return Err(E::ResourceBudget);
    }
    let mut by_draw = HashMap::with_capacity(requests.len());
    for (request, q) in requests.iter().enumerate() {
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
        if by_draw
            .insert(draw as *const Draw as usize, request)
            .is_some()
        {
            return Err(E::DuplicateDraw(index));
        }
        if !(1..=6).contains(&q.planes.len()) {
            return Err(E::InvalidPlaneCount(index));
        }
        for (plane_index, plane) in q.planes.iter().enumerate() {
            if !valid_plane(*plane) {
                return Err(E::InvalidPlane {
                    draw_index: index,
                    plane_index,
                });
            }
        }
    }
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
    // Validate every original authored draw, including hidden and unbound,
    // before a caller-target view, upload, or encoder is created.
    let mut sources = HashSet::new();
    let mut bytes = 0_u64;
    for (index, draw) in frame.draws.iter().enumerate() {
        if !supported_draw(draw) || !valid_texture(draw) {
            return Err(E::UnsupportedSurface(index));
        }
        if let Some(t) = &draw.material.texture
            && sources.insert(Arc::as_ptr(t) as usize)
        {
            crate::gpu::check_extent(device, t.width(), t.height())?;
            bytes =
                checked_texture_budget(bytes, t.width(), t.height()).ok_or(E::ResourceBudget)?;
            if u64::from(t.width()) * u64::from(t.height()) * 4 != t.rgba().len() as u64 {
                return Err(E::UnsupportedSurface(index));
            }
        }
        geometry(frame, draw, index, width, height)?;
    }
    Ok(opacity_map::RecordMap::for_world_clip(
        requests.to_vec(),
        by_draw,
    ))
}

fn valid_plane(p: GpuWorldClipPlane) -> bool {
    let n = [p.normal.x, p.normal.y, p.normal.z];
    n.into_iter().all(f32::is_finite)
        && (1.0 / 256.0..=16.0).contains(&n.into_iter().map(f32::abs).fold(0.0, f32::max))
        && p.constant.abs() <= 256.0
}

/// Six vec4<f32> coefficients followed by a vec4<u32> control.
/// Exact bits (including signed zero) are the immutable frame-local key.
pub(crate) fn uniform(q: GpuDrawClipVolume<'_>) -> [u32; 28] {
    let mut bits = [0; 28];
    for (i, p) in q.planes.iter().enumerate() {
        let coefficients = [p.normal.x, p.normal.y, p.normal.z, p.constant];
        bits[i * 4..i * 4 + 4].copy_from_slice(&coefficients.map(f32::to_bits));
    }
    bits[24] = q.planes.len() as u32;
    bits[25] = u32::from(q.keep == GpuClipKeep::Any);
    bits
}

const ENTRY: &str = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)";
const SELECTED_ENTRY: &str =
    "fn fs_world_clip(p: VertexOut, @builtin(front_facing) front_facing: bool)";
const BASE: &str = "let base = tex_base * mat.base_color * p.vertex_color;";
const CLIPPED_BASE: &str = "if (!world_clip_keeps(p.world_pos)) { discard; }\n    let base = tex_base * mat.base_color * p.vertex_color;";
const CLIP_SHADER: &str = include_str!("../shaders/world_clip.wgsl");

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    for seam in [ENTRY, BASE] {
        assert_eq!(
            source.matches(seam).count(),
            1,
            "world clip shader seam changed"
        );
    }
    source = source.replacen(ENTRY, SELECTED_ENTRY, 1);
    // Every ordinary implicit derivative/sample (including constant_uv)
    // has executed before this selected discard. Later samples use explicit LOD.
    source = source.replacen(BASE, CLIPPED_BASE, 1);
    source.push_str(CLIP_SHADER);
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_world_clip_variant(
        device,
        pipe,
        samples,
        compose(),
        "fs_world_clip",
        [
            "Tria private world clip material",
            "Tria native world clip layout",
            "Tria native world clip shader",
            "Tria opaque world clip",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r98_world_clip_private_shader_binding_scope() {
        let ordinary = compose_pbr_wgsl(RenderTier::WebGpuFull);
        let source = compose();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let info = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
        let private: Vec<_> = module
            .global_variables
            .iter()
            .filter_map(|(h, v)| {
                let b = v.binding.as_ref()?;
                (b.group == 2 && b.binding >= 10).then_some((h, b.binding, v.ty))
            })
            .collect();
        assert_eq!(private.len(), 1);
        assert_eq!(private[0].1, 10);
        assert!(matches!(
            &module.types[private[0].2].inner,
            naga::TypeInner::Struct { span: 112, .. }
        ));
        for (i, ep) in module.entry_points.iter().enumerate() {
            assert_eq!(
                !info.get_entry_point(i)[private[0].0].is_empty(),
                ep.name == "fs_world_clip"
            );
        }
        assert_eq!(
            source
                .strip_suffix(CLIP_SHADER)
                .unwrap()
                .replacen(SELECTED_ENTRY, ENTRY, 1)
                .replacen(CLIPPED_BASE, BASE, 1),
            ordinary.as_ref()
        );
        assert!(
            source.find("var tex_em = textureSample(").unwrap()
                < source.find("if (!world_clip_keeps(p.world_pos))").unwrap()
        );
    }

    #[test]
    fn r98_world_clip_private_admission_witness() {
        assert!(limits_eligible(&Limits::default()));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 10,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_uniform_buffers_per_shader_stage: 3,
            ..Limits::default()
        }));
        let p = GpuWorldClipPlane {
            normal: Vec3::new(1.0 / 256.0, -0.0, 0.0),
            constant: -0.0,
        };
        assert!(valid_plane(p));
        assert!(!valid_plane(GpuWorldClipPlane {
            normal: Vec3::ZERO,
            constant: 0.0
        }));
        assert!(!valid_plane(GpuWorldClipPlane {
            normal: Vec3::new(1.0 / 512.0, 0.0, 0.0),
            constant: 0.0
        }));
        assert!(!valid_plane(GpuWorldClipPlane {
            normal: Vec3::X,
            constant: f32::NAN
        }));
        let planes = [p; 6];
        let q = |keep| {
            uniform(GpuDrawClipVolume {
                draw_index: 3,
                planes: &planes,
                keep,
            })
        };
        let all = q(GpuClipKeep::All);
        let any = q(GpuClipKeep::Any);
        assert_eq!(size_of::<[u32; 28]>(), 112);
        assert_eq!(
            &all[..4],
            &[
                p.normal.x.to_bits(),
                (-0.0_f32).to_bits(),
                0,
                (-0.0_f32).to_bits()
            ]
        );
        assert_eq!(&all[24..], &[6, 0, 0, 0]);
        assert_eq!(&any[24..], &[6, 1, 0, 0]);
        assert_eq!(
            checked_texture_budget(0, 2048, 2048),
            Some(MAX_TEXTURE_BYTES)
        );
        assert_eq!(checked_texture_budget(MAX_TEXTURE_BYTES, 1, 1), None);
        assert!(within_target_budget(2048, 2048));
        assert!(!within_target_budget(2049, 2048));
        assert!(positive_model(Mat4::from_scale(Vec3::new(2.0, 0.5, 1.0))));
        assert!(!positive_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0))));
        let w = |x, y| Witness {
            ndc: [x, y, 0.5, 1.0],
            ndc_error: [ERROR_FLOOR; 4],
        };
        assert!(triangle_certified(
            [w(-0.5, -0.5), w(0.5, -0.5), w(0.5, 0.5)],
            64,
            64
        ));
        assert!(!triangle_certified(
            [w(-0.5, -0.5), w(0.0, -0.5), w(0.5, -0.5)],
            64,
            64
        ));
    }
}
