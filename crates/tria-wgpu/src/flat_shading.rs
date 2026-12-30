//! Explicit native indexed geometric face normals on selected static draws.
//! No new shader binding, mesh, material payload, or ordinary route change.
use std::{
    collections::{HashMap, HashSet},
    ops::Range,
    sync::Arc,
};

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Fog, Frame, ShadingModel, TextureFilter, ToneMapMode};
use wgpu::{Adapter, Device, Limits};

use crate::{
    GpuError, baked_lightmap,
    cache::GpuVertex,
    clearcoat_factors, lighting_yaw, opacity_map,
    pipeline::{DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, HDR_FORMAT, Pipelines},
    scene::{OpaqueFaceCull, Prepared},
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Explicit flat shading on one original Frame draw, before filtering and batching.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct GpuDrawFlatShading {
    /// Original ordinal in Frame::draws.
    pub draw_index: usize,
}

/// Denial of explicit native indexed flat shading or an ordinary GPU error.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuFlatShadingError {
    /// Nonempty requests require native Full tier.
    UnsupportedTier,
    /// Unsupported device, samples or bounded unjittered orthographic frame.
    UnsupportedProfile,
    /// Request, original geometry occurrence, decoded source or target budget.
    ResourceBudget,
    /// Absent, filtered or empty original draw.
    InvalidDraw(usize),
    /// More than one request for the same original draw.
    DuplicateDraw(usize),
    /// Unsupported static material, topology, model, chart or texture.
    UnsupportedSurface(usize),
    /// Invalid original vertex, including unreferenced vertices.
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

impl std::fmt::Display for GpuFlatShadingError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native flat shading requires the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native flat shading profile"),
            Self::ResourceBudget => f.write_str("native flat shading resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered flat shading draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate flat shading draw {i}"),
            Self::UnsupportedSurface(i) => write!(f, "unsupported flat shading surface {i}"),
            Self::InvalidVertex {
                draw_index,
                vertex_index,
            } => write!(
                f,
                "invalid flat shading vertex {vertex_index} in draw {draw_index}"
            ),
            Self::InvalidTriangle {
                draw_index,
                triangle_index,
            } => write!(
                f,
                "invalid flat shading triangle {triangle_index} in draw {draw_index}"
            ),
            Self::Gpu(e) => write!(f, "native flat shading: {e}"),
        }
    }
}

impl std::error::Error for GpuFlatShadingError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuFlatShadingError {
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
    // Existing Full layout, not an enlarged per-material or per-draw layout.
    l.max_bind_groups >= 4
        && l.max_bindings_per_bind_group >= 10
        && l.max_sampled_textures_per_shader_stage >= 8
        && l.max_samplers_per_shader_stage >= 7
        && l.max_uniform_buffers_per_shader_stage >= 3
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
        && frame.orthographic_mesh_view_direction().is_some()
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
            ShadingModel::Standard | ShadingModel::Normal | ShadingModel::Unlit
        )
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Normal | ShadingModel::Unlit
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
    view: [f64; 4],
    view_error: [f64; 4],
    clip: [f64; 4],
    clip_error: [f64; 4],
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
    // All admitted transforms are affine, so the homogeneous coordinate
    // is exactly one (including in the represented f32 expression).
    world_error[3] = 0.0;
    let (view, view_error) = widened(frame.view, world, world_error);
    let (clip, clip_error) = widened(frame.view_projection, world, world_error);
    let v32 = frame.view.transform_vec4(w32);
    let c32 = frame.view_projection.transform_vec4(w32);
    if !(bounded_witness(view, view_error, MAX_COORD)
        && bounded_witness(clip, clip_error, MAX_COORD)
        && v32.into_iter().chain(c32).all(bounded)
        && view[3] == 1.0
        && clip[3] == 1.0
        && v32[3] == 1.0
        && c32[3] == 1.0
        && -view[2] > view_error[2] + 1.0e-6
        && v32[2] < -1.0e-6
        && clip[2] > clip_error[2]
        && clip[2] + clip_error[2] < 1.0
        && c32[2] > 0.0
        && c32[2] < 1.0
        && (0..2).all(|i| clip[i].abs() + clip_error[i] < 1.0 && c32[i].abs() < 1.0))
    {
        return None;
    }
    Some(Witness {
        view,
        view_error,
        clip,
        clip_error,
    })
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
    // The right-handed rigid view is independently certified; reject near
    // edge-on faces and all uncertain signed projected areas. This is an
    // arithmetic precondition, not an arbitrary GPU precision guarantee.
    let (n, ne) = cross_witness(
        edge(a.view, a.view_error, b.view, b.view_error),
        edge(a.view, a.view_error, c.view, c.view_error),
    );
    let upper = (n.iter().map(|v| v * v).sum::<f64>()).sqrt() + ne.iter().sum::<f64>();
    if !(upper.is_finite() && n[2].abs() > ne[2] + upper / 8.0 + ERROR_FLOOR) {
        return false;
    }
    let (projected, pe) = cross_witness(
        edge(a.clip, a.clip_error, b.clip, b.clip_error),
        edge(a.clip, a.clip_error, c.clip, c.clip_error),
    );
    // At least one square pixel of doubled projected area, beyond the
    // propagated represented arithmetic error. W=1 throughout this profile.
    let min_area = 4.0 / (f64::from(width) * f64::from(height));
    projected[2].abs() > pe[2] + min_area
}

fn geometry(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
    width: u32,
    height: u32,
) -> Result<(), GpuFlatShadingError> {
    use GpuFlatShadingError as E;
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

pub(crate) fn admit(
    frame: &Frame,
    requests: &[GpuDrawFlatShading],
    device: &Device,
    width: u32,
    height: u32,
) -> Result<opacity_map::RecordMap<'static>, GpuFlatShadingError> {
    use GpuFlatShadingError as E;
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
        if !matches!(
            draw.material.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Normal
        ) {
            return Err(E::UnsupportedSurface(index));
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
    Ok(opacity_map::RecordMap::for_flat_shading(
        requests.iter().map(|q| q.draw_index).collect(),
        by_draw,
    ))
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let entry = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)";
    let normal = "var n = safe_unit(select(fallback_n, p.world_normal, dot(p.world_normal, p.world_normal) > 1e-12));";
    for seam in [entry, normal] {
        assert_eq!(
            source.matches(seam).count(),
            1,
            "flat shading shader seam changed"
        );
    }
    source = source.replacen(
        entry,
        "fn fs_flat_shading(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        1,
    );
    // Existing derivative orientation and camera-facing correction; no
    // authored interpolation, mesh duplication, or normal-map lobe change.
    source.replacen(normal, "var n = safe_unit(fallback_n);", 1)
}

/// Original selected packed spans; no frame-local resource bind group.
pub(crate) struct Selection(Vec<(u32, usize)>);

impl Selection {
    pub(crate) fn new(indices: impl Iterator<Item = u32>) -> Self {
        Self(indices.map(|i| (i, 0)).collect())
    }

    pub(crate) fn runs(&self, range: Range<u32>) -> Option<baked_lightmap::DrawRuns> {
        baked_lightmap::runs(&self.0, range)
    }

    pub(crate) fn extra_color_draws(&self, data: &Prepared) -> Result<u32, GpuError> {
        data.batches
            .iter()
            .take_while(|b| !b.transparent)
            .flat_map(|b| b.color_runs())
            .filter_map(|(range, _)| self.runs(range))
            .try_fold(0_u32, |total, runs| {
                let additional = u32::try_from(runs.len() - 1).map_err(|_| {
                    GpuError::InvalidFrame("flat shading color draw count overflow")
                })?;
                total.checked_add(additional).ok_or(GpuError::InvalidFrame(
                    "flat shading color draw count overflow",
                ))
            })
    }
}

/// The ordinary Full pipeline layout, vertex, depth, sample count, texture
/// bindings and render target; only a separate selected fragment entry.
pub(crate) struct Pipeline([wgpu::RenderPipeline; 3]);

impl Pipeline {
    pub(crate) fn new(device: &Device, pipe: &Pipelines) -> Self {
        let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria native flat shading layout"),
            bind_group_layouts: &[
                &pipe.pbr_global_layout,
                &pipe.pbr_draw_layout,
                &pipe.material_layout,
                &pipe.morph_layout,
            ],
            push_constant_ranges: &[],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria native flat shading shader"),
            source: wgpu::ShaderSource::Wgsl(compose().into()),
        });
        let vertex_buffers = [
            wgpu::VertexBufferLayout {
                array_stride: size_of::<GpuVertex>() as u64,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &GPU_VERTEX_ATTRS,
            },
            wgpu::VertexBufferLayout {
                array_stride: size_of::<u32>() as u64,
                step_mode: wgpu::VertexStepMode::Instance,
                attributes: &DRAW_ID_ATTRS,
            },
        ];
        let pipelines = [
            OpaqueFaceCull::Ccw,
            OpaqueFaceCull::Cw,
            OpaqueFaceCull::Both,
        ]
        .map(|cull| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("Tria native opaque flat shading"),
                layout: Some(&layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_main"),
                    compilation_options: Default::default(),
                    buffers: &vertex_buffers,
                },
                primitive: wgpu::PrimitiveState {
                    topology: wgpu::PrimitiveTopology::TriangleList,
                    front_face: if cull == OpaqueFaceCull::Cw {
                        wgpu::FrontFace::Cw
                    } else {
                        wgpu::FrontFace::Ccw
                    },
                    cull_mode: (cull != OpaqueFaceCull::Both).then_some(wgpu::Face::Back),
                    ..Default::default()
                },
                depth_stencil: Some(wgpu::DepthStencilState {
                    format: DEPTH_FORMAT,
                    depth_write_enabled: true,
                    depth_compare: wgpu::CompareFunction::Less,
                    stencil: Default::default(),
                    bias: Default::default(),
                }),
                multisample: wgpu::MultisampleState {
                    count: pipe.samples,
                    ..Default::default()
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some("fs_flat_shading"),
                    compilation_options: Default::default(),
                    targets: &[Some(wgpu::ColorTargetState {
                        format: HDR_FORMAT,
                        blend: None,
                        write_mask: wgpu::ColorWrites::ALL,
                    })],
                }),
                multiview: None,
                cache: None,
            })
        });
        Self(pipelines)
    }

    pub(crate) fn pipeline(&self, cull: OpaqueFaceCull) -> &wgpu::RenderPipeline {
        &self.0[match cull {
            OpaqueFaceCull::Ccw => 0,
            OpaqueFaceCull::Cw => 1,
            OpaqueFaceCull::Both => 2,
        }]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r97_flat_shading_private_shader_binding_selection() {
        let ordinary = compose_pbr_wgsl(RenderTier::WebGpuFull);
        let source = compose();
        let old_module = naga::front::wgsl::parse_str(&ordinary).unwrap();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let validate = |m| {
            naga::valid::Validator::new(
                naga::valid::ValidationFlags::all(),
                naga::valid::Capabilities::all(),
            )
            .validate(m)
            .unwrap()
        };
        let old_info = validate(&old_module);
        let info = validate(&module);
        let binding_sets = |m: &naga::Module, i: &naga::valid::ModuleInfo, name: &str| {
            let index = m
                .entry_points
                .iter()
                .position(|ep| ep.name == name)
                .unwrap();
            m.global_variables
                .iter()
                .filter_map(|(handle, v)| {
                    let b = v.binding.as_ref()?;
                    (!i.get_entry_point(index)[handle].is_empty()).then_some((b.group, b.binding))
                })
                .collect::<HashSet<_>>()
        };
        assert_eq!(
            binding_sets(&old_module, &old_info, "fs_main"),
            binding_sets(&module, &info, "fs_flat_shading")
        );
        assert_eq!(
            binding_sets(&old_module, &old_info, "vs_main"),
            binding_sets(&module, &info, "vs_main")
        );
        assert_eq!(
            module.global_variables.len(),
            old_module.global_variables.len()
        );
        assert_eq!(source.matches("var n = safe_unit(fallback_n);").count(), 1);
        assert_eq!(
            source.replacen("fn fs_flat_shading(p: VertexOut, @builtin(front_facing) front_facing: bool)",
                "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)", 1)
                .replacen("var n = safe_unit(fallback_n);",
                    "var n = safe_unit(select(fallback_n, p.world_normal, dot(p.world_normal, p.world_normal) > 1e-12));", 1),
            ordinary.as_ref()
        );
        let selection = Selection::new([1, 3, 4].into_iter());
        assert_eq!(
            selection.runs(0..6).unwrap(),
            vec![
                (0..1, None),
                (1..2, Some(0)),
                (2..3, None),
                (3..5, Some(0)),
                (5..6, None)
            ]
        );
        assert_eq!(selection.runs(3..5).unwrap(), vec![(3..5, Some(0))]);
        assert!(selection.runs(5..8).is_none());
    }

    #[test]
    fn r97_flat_shading_private_admission_witness() {
        assert!(limits_eligible(&Limits::default()));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 9,
            ..Limits::default()
        }));
        assert!(!limits_eligible(&Limits {
            max_samplers_per_shader_stage: 6,
            ..Limits::default()
        }));
        assert!(within_target_budget(2048, 2048));
        assert!(!within_target_budget(2049, 2048));
        assert!(!within_target_budget(0, 64));
        assert!(positive_model(Mat4::from_scale(Vec3::new(2.0, 0.5, 1.0))));
        assert!(!positive_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0))));
        assert!(!positive_model(Mat4::from_cols([
            1.0,
            1.0,
            0.0,
            0.0,
            1.0,
            1.0 + 1.0 / 1_048_576.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
        ])));
        let vertex = |x, y, z| Witness {
            view: [x, y, z, 1.0],
            view_error: [ERROR_FLOOR; 4],
            clip: [x, y, 0.5, 1.0],
            clip_error: [ERROR_FLOOR; 4],
        };
        let a = vertex(-0.5, -0.5, -2.0);
        let b = vertex(0.0, -0.5, -2.5);
        let c = vertex(0.0, 0.5, -3.125);
        assert!(triangle_certified([a, b, c], 64, 64));
        assert!(triangle_certified([a, c, b], 65, 33));
        assert!(!triangle_certified([a, a, c], 64, 64));
        assert!(!triangle_certified([a, b, vertex(0.5, -0.5, -3.0)], 64, 64));
        assert!(!triangle_certified(
            [a, b, vertex(0.0, -0.49999, -2.5)],
            64,
            64
        ));
        let ideal_derivative_min = 4.0_f64 / (2048.0 * 2048.0 * 4.0 * 4.0);
        assert!(ideal_derivative_min * ideal_derivative_min > 1.0e-20);
        assert_eq!(
            checked_texture_budget(0, 2048, 2048),
            Some(MAX_TEXTURE_BYTES)
        );
        assert_eq!(checked_texture_budget(MAX_TEXTURE_BYTES, 1, 1), None);
        assert_eq!(checked_texture_budget(u64::MAX, 1, 1), None);
    }
}
