//! CPU-side frame validation, Clustered Forward+ assignment, 4-cascade CSM setup,
//! instancing batching, splat EWA projection, and GPU buffer packing.
use std::{collections::HashMap, ops::Range, sync::Arc};

use bytemuck::{Pod, Zeroable};
use tria_geometry::{Aabb, Topology};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    ClipCaps, ClusterGrid, ColorSpace, CustomShaderSource, DirectionalLight, Draw, Fog, Frame,
    LightShadowView, LightingRig, Material, PostProcessConfig, RectAreaLight, ShadingModel,
    ShadowedLight, TextureTransform, ToneMapMode, is_solid,
};
use tria_shadows::{CsmConfig, compute_cascades_for_camera, extract_perspective_params};
use tria_splats::{GaussianSplat, SplatCloud};

use crate::instance_rows::{InstanceRows, Places, mat4_cols, pack_instances, stays};
use crate::{
    GpuError, Stats,
    gpu_types_v4::{GpuLightV4, ParticleCameraV4, PostUniformV4, SsaoUniformV4},
    gpu_types_v5::{
        CsmUniformV5, CustomFrameUniformV5, CustomParamsUniformV5, DrawRecordV5, GlobalsV5,
        IblUniformV5, LOCAL_SHADOW_VIEWS, PhysicalMaterialUniformV5, SplatViewportV5,
    },
    gpu_types_v6::{AdvancedPassUniformV6, FROXEL_GRID_X, FROXEL_GRID_Y, FROXEL_GRID_Z},
    ibl::ENV_MIP_COUNT,
    pbr_variants::Parts,
};

#[cfg(not(target_arch = "wasm32"))]
#[path = "point_shadow_faces.rs"]
mod point_shadow_faces;

pub(crate) const CLUSTER_TILES_X: u32 = 16;
pub(crate) const CLUSTER_TILES_Y: u32 = 9;
pub(crate) const CLUSTER_SLICES_Z: u32 = 16;

/// 5-slot texture identity key for PBR material bind-group caching (`0` = fallback).
pub(crate) type MaterialTexKey = [usize; 5];

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct BatchKey {
    pub mesh: usize,
    pub textures: MaterialTexKey,
    pub double_sided: bool,
    pub topology: Topology,
    /// Shadow passes draw the batch.
    pub casts: bool,
}

impl BatchKey {
    fn from_draw(draw: &Draw) -> Self {
        let m = &draw.material;
        let ptr = |opt: &Option<Arc<tria_render::Texture>>| {
            opt.as_ref().map_or(0, |t| Arc::as_ptr(t) as usize)
        };
        Self {
            mesh: Arc::as_ptr(&draw.mesh) as usize,
            textures: [
                ptr(&m.texture),
                ptr(&m.normal_texture),
                ptr(&m.metallic_roughness_texture),
                ptr(&m.occlusion_texture),
                ptr(emissive_slot(m)),
            ],
            double_sided: m.double_sided || upper3_det(draw.model) < 0.0,
            topology: draw.mesh.topology(),
            casts: draw.shadows.cast,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) enum OpaqueFaceCull {
    Ccw,
    Cw,
    Both,
}

enum OpaqueCullRuns {
    Legacy,
    Reflected,
    Mixed(Vec<(Range<u32>, OpaqueFaceCull)>),
}

pub(crate) struct Batch {
    // Preserve the original batch key/range for bindings and shadow draws.
    // Uniform color culling takes no allocation. Only a mixed old group
    // carries explicit contiguous color runs.
    color_cull: OpaqueCullRuns,
    pub key: BatchKey,
    pub range: Range<u32>,
    pub transparent: bool,
    /// Every row of this original opaque triangle group is untextured and
    /// unlit. This is not a grouping key and never splits/reorders a batch.
    pub untextured_unlit_opaque: bool,
    /// The same R44-proven group, with every packed record also proving no
    /// active skin, morph or expanded raw vertex stream. Never a grouping key.
    /// Raw lines and points: nothing deforms them, and no line has a MASK.
    pub static_unlit_opaque: bool,
    /// Parts of the lit shader that some draw of the batch needs.
    pub parts: Parts,
    /// The range counts vertices of [`Prepared::flat_vertices`], not instances of a mesh.
    pub flat: bool,
}

// Nonnegative packed cutoff zero is also used by explicit MASK(0).
// Eligibility must therefore consult the authored material before packing,
// and the exact packed flags which actually select the generic unlit branch.
fn untextured_opaque_unlit(draw: &Draw, key: BatchKey, mat: &PhysicalMaterialUniformV5) -> bool {
    key.topology == Topology::TriangleList
        && key.textures == [0; 5]
        && draw.material.alpha_cutoff.is_none()
        && !draw.material.transparent()
        && draw.material.effective_shading_model() == ShadingModel::Unlit
        && mat.base_color[3] == 1.0
        && mat.emissive_cutoff[3] == 0.0
        && mat.flags[0] & 1 != 0
        && mat.flags[0] & !(1 | 16 | 512) == 0
        && mat.flags[1..] == [0; 3]
}

impl Batch {
    pub(crate) fn color_runs(&self) -> impl Iterator<Item = (Range<u32>, OpaqueFaceCull)> + '_ {
        let uniform = match &self.color_cull {
            OpaqueCullRuns::Legacy => Some(if self.key.double_sided {
                OpaqueFaceCull::Both
            } else {
                OpaqueFaceCull::Ccw
            }),
            OpaqueCullRuns::Reflected => Some(OpaqueFaceCull::Cw),
            OpaqueCullRuns::Mixed(_) => None,
        };
        let mixed = match &self.color_cull {
            OpaqueCullRuns::Mixed(runs) => runs.as_slice(),
            _ => &[],
        };
        uniform
            .map(|cull| (self.range.clone(), cull))
            .into_iter()
            .chain(mixed.iter().cloned())
    }

    pub(crate) fn color_draw_count(&self) -> usize {
        match &self.color_cull {
            OpaqueCullRuns::Mixed(runs) => runs.len(),
            _ => 1,
        }
    }

    pub fn uses_raw_mask_lines(&self, records: &[DrawRecordV5]) -> bool {
        debug_assert_eq!(self.key.topology, Topology::LineList);
        records[self.range.start as usize].morph_meta[3] != 0
    }
}

/// Corner of a wide line, sized point or sprite with what its material adds.
#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct FlatVertexGpu {
    pub clip: [f32; 4],
    pub color: [f32; 4],
    pub emissive_cutoff: [f32; 4],
    pub uv: [f32; 2],
}

// Private flat-vertex-only codes. Authored MASK cutoffs are nonnegative;
// ordinary packed Opaque, BLEND and optical-only values remain 0, -1 and -2.
const FLAT_MASK_REJECT: f32 = -3.0;
const FLAT_MASK_PASS: f32 = -4.0;

/// A true constant MASK is a draw-uniform decision, not a floating-point
/// interpolation or texture-filtering decision at the fragment. Preserve
/// the exact flat expansion's tint-times-vertex, then decoded texture alpha
/// arithmetic. The packed fallback is unchanged for all unproven inputs.
fn flat_mask_cutoff(draw: &Draw, fallback: f32) -> f32 {
    let m = &draw.material;
    let Some(cutoff) = m.alpha_cutoff else {
        return fallback;
    };
    if !draw.mesh.has_constant_vertex_alpha() {
        return fallback;
    }
    let vertex_alpha = draw
        .mesh
        .colors()
        .and_then(|colors| colors.first())
        .map_or(1.0, |color| color[3]);
    if !vertex_alpha.is_finite() || vertex_alpha < 0.0 {
        return fallback;
    }
    let texture_alpha = match &m.texture {
        Some(texture) => {
            let Some(alpha) = texture.constant_alpha_byte() else {
                return fallback;
            };
            f32::from(alpha) / 255.0
        }
        None => 1.0,
    };
    let exact = (m.base_color[3] * vertex_alpha) * texture_alpha;
    if !exact.is_finite() || exact < 0.0 {
        return fallback;
    }
    if exact < cutoff {
        FLAT_MASK_REJECT
    } else {
        FLAT_MASK_PASS
    }
}

/// A transparent draw that waits for its place in the order.
struct Blended {
    sort_depth: f32,
    key: BatchKey,
    record: DrawRecordV5,
    material: PhysicalMaterialUniformV5,
    parts: Parts,
    /// Range in [`Prepared::flat_vertices`] when it is no mesh.
    flat: Option<Range<u32>>,
    #[cfg(not(target_arch = "wasm32"))]
    additive_ordinal: Option<usize>,
}

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct CustomInstance {
    pub model: [f32; 16],
    pub normal: [f32; 12],
}

pub(crate) struct CustomDrawItem {
    pub mesh_key: usize,
    pub base_tex_key: usize,
    pub shader: Arc<CustomShaderSource>,
    pub transparent: bool,
    pub double_sided: bool,
    pub instance_index: u32,
    pub params_index: u32,
}

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct SplatInstanceGpu {
    pub ndc_center_radius: [f32; 4],
    pub conic_opacity: [f32; 4],
    pub color: [f32; 4],
}

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct ParticleInstanceGpu {
    pub position_size: [f32; 4],
    pub color: [f32; 4],
}

pub(crate) struct ParticleBatchDraw {
    pub range: Range<u32>,
    pub additive: bool,
    pub texture_key: usize,
}

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct DebugLineVertexGpu {
    pub position: [f32; 3],
    pub color: [f32; 4],
}

pub(crate) struct DebugLineDraw {
    pub range: Range<u32>,
    pub depth_test: bool,
}

pub(crate) struct Prepared {
    pub globals: GlobalsV5,
    pub csm: CsmUniformV5,
    pub cascade_count: u32,
    /// Shadow maps of point and spot lights, in the array layers after the cascades.
    pub local_shadow_count: u32,
    pub shadow_res: u32,
    /// Native-only masks aligned with the original shadow batch iteration.
    /// A set bit proves that this batch cannot reach that point face.
    #[cfg(not(target_arch = "wasm32"))]
    pub point_shadow_skip_masks: Option<Vec<u8>>,
    pub ibl: IblUniformV5,
    pub custom_frame: CustomFrameUniformV5,
    pub post_uniform: PostUniformV4,
    pub ssao_uniform: SsaoUniformV4,
    pub advanced_uniform: AdvancedPassUniformV6,
    pub splat_viewport: SplatViewportV5,
    pub particle_camera_plain: ParticleCameraV4,
    pub particle_camera_textured: ParticleCameraV4,
    // PBR / Line / Point draws
    pub draw_records: Vec<DrawRecordV5>,
    /// Large instance sets, behind `draw_records` in the table on the GPU.
    pub instance_rows: Vec<InstanceRows>,
    /// What the table holds in all.
    pub places: Places,
    pub materials: Vec<PhysicalMaterialUniformV5>,
    pub batches: Vec<Batch>,
    pub line_batches: Vec<Batch>,
    pub point_batches: Vec<Batch>,
    /// Opaque wide lines, sized points and sprites. Blended ones are among [`Self::batches`].
    pub flat_batches: Vec<Batch>,
    pub flat_vertices: Vec<FlatVertexGpu>,
    /// Off-camera opaque instances drawn only by the shadow pass.
    pub caster_batches: Vec<Batch>,
    /// Selected instances once more, drawn only by the outline mask pass.
    pub selected_batches: Vec<Batch>,
    // Animation storage streams
    pub skin_matrices: Vec<[[f32; 4]; 4]>,
    pub morph_weights: Vec<f32>,
    // Clustered Forward+ light buffers
    pub lights: Vec<GpuLightV4>,
    pub cluster_cells: Vec<[u32; 2]>,
    // Mode 2 appends the stable clip X/Y/W rows to the physical cell stream.
    // The logical unjittered grid and its indices never change under jitter.
    pub cluster_query_rows: Option<[[f32; 4]; 3]>,
    pub cluster_indices: Vec<u32>,
    // Custom shader draws
    pub custom_instances: Vec<CustomInstance>,
    pub custom_params: Vec<CustomParamsUniformV5>,
    pub custom_draws: Vec<CustomDrawItem>,
    // Splats, particles, debug lines
    pub splat_instances: Vec<SplatInstanceGpu>,
    pub particle_instances: Vec<ParticleInstanceGpu>,
    pub particle_batches: Vec<ParticleBatchDraw>,
    pub debug_line_vertices: Vec<DebugLineVertexGpu>,
    pub debug_line_batches: Vec<DebugLineDraw>,
    pub stats: Stats,
}

/// Stable screen-query rows for an API-consistent jittered canonical
/// perspective. The represented VP is exactly the one used by ClusterGrid's
/// sphere assignment. Uncertain camera states must use the all-light route
/// rather than query a tile inconsistent with the rendered world position.
fn stable_cluster_query_rows(frame: &Frame, projection: Mat4) -> Option<[[f32; 4]; 3]> {
    let p = projection.elements;
    if frame.jitter_offset == [0.0; 2]
        || !projection.is_finite()
        || !frame.view.is_affine()
        || p[0] <= 0.0
        || p[5] <= 0.0
        || p[10] >= -1.0
        || p[14] >= 0.0
        || p[11] != -1.0
        || [1, 2, 3, 4, 6, 7, 12, 13, 15]
            .into_iter()
            .any(|i| p[i] != 0.0)
    {
        return None;
    }
    // The public matrices may have been edited directly after jitter was
    // applied. Only admit the exact separate-camera API relationship.
    let shift = Mat4::from_translation(Vec3::new(
        frame.jitter_offset[0],
        frame.jitter_offset[1],
        0.0,
    ));
    let jittered = shift.mul_mat4(projection);
    if jittered != frame.projection || jittered.mul_mat4(frame.view) != frame.view_projection {
        return None;
    }
    let stable = projection.mul_mat4(frame.view);
    if !stable.is_finite() {
        return None;
    }
    Some([0, 1, 3].map(|row| std::array::from_fn(|col| stable.elements[row + 4 * col])))
}

fn pack_draw_record(draw: &Draw, meta: [u32; 4], morph_meta: [u32; 4]) -> DrawRecordV5 {
    DrawRecordV5 {
        model: mat4_cols(draw.model),
        normal: mat4_cols(draw.normal),
        meta,
        morph_meta,
    }
}

pub(crate) fn upper3_det(m: Mat4) -> f32 {
    let e = m.elements;
    e[0] * (e[5] * e[10] - e[9] * e[6]) - e[4] * (e[1] * e[10] - e[9] * e[2])
        + e[8] * (e[1] * e[6] - e[5] * e[2])
}

fn uv_pair(t: TextureTransform) -> [f32; 4] {
    [t.offset[0], t.offset[1], t.scale[0], t.scale[1]]
}

/// Texture bound to the emissive slot. A matcap surface emits no light, so its picture uses it.
pub(crate) fn emissive_slot(m: &Material) -> &Option<Arc<tria_render::Texture>> {
    match m.effective_shading_model() {
        ShadingModel::Matcap => &m.matcap_texture,
        _ => &m.emissive_texture,
    }
}

// Test-only operation witness, never a release-path counter.
#[cfg(test)]
std::thread_local! {
    static R47_MATERIAL_WORK: std::cell::Cell<(usize, usize)> = const { std::cell::Cell::new((0, 0)) };
    static R47_DISABLE_OPAQUE_MEMO: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static R53_OPAQUE_STORAGE: std::cell::Cell<(usize, usize, usize)> = const { std::cell::Cell::new((0, 0, 0)) };
}

fn pack_material(m: &Material) -> PhysicalMaterialUniformV5 {
    #[cfg(test)]
    R47_MATERIAL_WORK.with(|work| {
        let (packs, intern) = work.get();
        work.set((packs + 1, intern));
    });
    let model = m.effective_shading_model();
    let toon_steps = match model {
        ShadingModel::Toon { steps } => u32::from(steps),
        _ => 0,
    };
    // A toon surface keeps the diffuse lobe alone, as in the CPU renderer.
    let lobes = if toon_steps > 0 { 0.0 } else { 1.0 };
    let has_sheen = toon_steps == 0 && m.sheen_color.iter().any(|c| *c > 0.0);
    let mut flags = 0u32;
    if m.is_unlit() {
        flags |= 1;
    }
    if matches!(m.effective_shading_model(), ShadingModel::Physical) {
        flags |= 2;
    }
    if m.normal_texture.is_some() {
        flags |= 4;
    }
    if has_sheen {
        flags |= 8;
    }
    if m.double_sided {
        flags |= 16;
    }
    flags |= match model {
        ShadingModel::Matcap if m.matcap_texture.is_some() => 32 | 256,
        ShadingModel::Matcap => 32,
        ShadingModel::Normal => 64,
        ShadingModel::Depth => 128,
        _ => 0,
    };
    // Private per-slot coordinate bits, independent of transforms and wrapping.
    if m.occlusion_texture
        .as_ref()
        .is_some_and(|tex| tex.uses_secondary_uv())
    {
        flags |= 1024;
    }
    if m.emissive_texture
        .as_ref()
        .is_some_and(|tex| tex.uses_secondary_uv())
    {
        flags |= 2048;
    }
    if m.metallic_roughness_texture
        .as_ref()
        .is_some_and(|tex| tex.uses_secondary_uv())
    {
        flags |= 4096;
    }
    if m.normal_texture
        .as_ref()
        .is_some_and(|tex| tex.uses_secondary_uv())
    {
        flags |= 8192;
    }
    // For explicit MASK only, use exact normalized decoded alpha wherever the
    // entire source and generated mips prove it. Compute the f32 on CPU so
    // shader UNORM division/reciprocal and texture filtering cannot round it
    // across a one-ULP cutoff. Compressed/fallback/varying alpha is unproven.
    let mask_texture_alpha = m
        .alpha_cutoff
        .and(m.texture.as_ref())
        .and_then(|texture| texture.constant_alpha_byte())
        .map(|alpha| f32::from(alpha) / 255.0);
    PhysicalMaterialUniformV5 {
        base_color: m.base_color,
        emissive_cutoff: [
            m.emissive[0] * m.emissive_strength,
            m.emissive[1] * m.emissive_strength,
            m.emissive[2] * m.emissive_strength,
            // Nonnegative values are cutoffs (0 for ordinary opaque),
            // -1 is alpha coverage blending, -2 is optical-only blending.
            // The latter must ignore vertex/texture alpha while preserving
            // the existing transmission approximation and sort order.
            m.alpha_cutoff.unwrap_or(if m.alpha_blended() {
                -1.0
            } else if m.transparent() {
                -2.0
            } else {
                0.0
            }),
        ],
        pbr_params: [
            m.metallic * lobes,
            m.roughness,
            m.normal_scale,
            m.occlusion_strength,
        ],
        clearcoat_ior_trans: [
            m.clearcoat * lobes,
            m.clearcoat_roughness,
            m.effective_ior(),
            m.transmission * lobes,
        ],
        sheen_color_rough: [
            m.sheen_color[0],
            m.sheen_color[1],
            m.sheen_color[2],
            m.sheen_roughness,
        ],
        iridescence_params: [
            m.iridescence * lobes,
            m.iridescence_ior,
            m.iridescence_thickness,
            m.specular * lobes,
        ],
        flags: [
            flags,
            toon_steps,
            u32::from(mask_texture_alpha.is_some()),
            kept_by_glass(m),
        ],
        uv_base: uv_pair(m.base_color_uv),
        uv_normal: uv_pair(m.normal_uv),
        uv_mr: uv_pair(m.metallic_roughness_uv),
        uv_ao: uv_pair(m.occlusion_uv),
        uv_emissive: uv_pair(m.emissive_uv),
        uv_rot0: [
            m.base_color_uv.rotation,
            m.normal_uv.rotation,
            m.metallic_roughness_uv.rotation,
            m.occlusion_uv.rotation,
        ],
        uv_rot1: [
            m.emissive_uv.rotation,
            m.specular_color[0],
            m.specular_color[1],
            m.specular_color[2],
        ],
        anisotropy: [
            m.anisotropy * lobes,
            m.anisotropy_rotation.cos(),
            m.anisotropy_rotation.sin(),
            // A material has a mask or is glass, never both.
            mask_texture_alpha.unwrap_or(m.thickness),
        ],
    }
}

/// The share of light that glass keeps on its way, as three roots in seven bits each.
/// WebGL2 reads the word as a number, which is exact up to 24 bits.
fn kept_by_glass(m: &tria_render::Material) -> u32 {
    if m.alpha_cutoff.is_some() || m.transmission == 0.0 {
        return 0;
    }
    let way = if m.attenuation_distance > 0.0 {
        m.thickness / m.attenuation_distance
    } else {
        0.0
    };
    m.attenuation_color.iter().rev().fold(0, |packed, color| {
        packed << 7 | (color.powf(way).sqrt() * 127.0).round() as u32
    })
}

// Private built-in color-only material proof. The numeric flag is exact in
// both full-tier u32 storage and the Tier1 f32 material transport.
const VARYING_NEAREST_MASK_ORDER: u32 = 1 << 14;
// Private built-in color-only authored rear tangent orientation proof. The
// existing integer/float material transports represent this bit exactly.
const AUTHORED_REAR_TANGENT: u32 = 1 << 15;

// The positive, rigid, separately represented unjittered camera scope
// matches ordinary CPU authored rear-normal-map admission. Do not guess
// facing from a combined-only, reflected, scaled or custom camera.
fn authored_rear_camera(frame: &Frame) -> bool {
    let projection = frame.unjittered_projection_matrix();
    if frame.jitter_offset != [0.0; 2]
        || !projection.is_finite()
        || !frame.view.is_affine()
        || projection != frame.projection
        || projection.mul_mat4(frame.view) != frame.view_projection
        || frame.view_projection != frame.unjittered_view_projection()
        || frame.view_projection.inverse().is_none()
    {
        return false;
    }
    let p = projection.elements;
    if p[0] <= 0.0 || p[5] <= 0.0 {
        return false;
    }
    let e = frame.view.elements;
    let right = Vec3::new(e[0], e[4], e[8]);
    let up = Vec3::new(e[1], e[5], e[9]);
    let back = Vec3::new(e[2], e[6], e[10]);
    const TOLERANCE: f32 = 1e-4;
    if [right, up, back]
        .into_iter()
        .any(|axis| (axis.length_squared() - 1.0).abs() > TOLERANCE)
        || right.dot(up).abs() > TOLERANCE
        || right.dot(back).abs() > TOLERANCE
        || up.dot(back).abs() > TOLERANCE
        || right.cross(up).dot(back) <= 0.0
    {
        return false;
    }
    let eye = frame
        .view
        .transform_vec4([frame.eye.x, frame.eye.y, frame.eye.z, 1.0]);
    if eye.iter().any(|v| !v.is_finite())
        || eye[..3].iter().any(|v| v.abs() > TOLERANCE)
        || eye[3] != 1.0
    {
        return false;
    }
    frame.orthographic_mesh_view_direction().is_some()
        || (p[10] < -1.0
            && p[14] < 0.0
            && p[11] == -1.0
            && p[15] == 0.0
            && [p[1], p[2], p[3], p[4], p[6], p[7], p[8], p[9], p[12], p[13]]
                .into_iter()
                .all(|v| v == 0.0))
}

// Guard the represented sign against cancellation in the promoted
// differences/products and sum. Ambiguous and degenerate axes keep
// their old interpretation.
fn robust_positive_orientation(terms: [f64; 6]) -> bool {
    let value: f64 = terms.iter().sum();
    let magnitude: f64 = terms.iter().map(|term| term.abs()).sum();
    value.is_finite() && magnitude.is_finite() && value > 32.0 * f64::EPSILON * magnitude
}

fn authored_rear_draw_candidate(draw: &Draw) -> bool {
    let m = &draw.material;
    if !m.normal_texture.as_ref().is_some_and(|texture| {
        texture.color_space() == ColorSpace::Linear && texture.compressed_data().is_none()
    }) || !m.double_sided
        || !matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Normal
        )
        || m.transparent()
        || m.alpha_cutoff.is_some()
        || m.transmission != 0.0
        || m.anisotropy != 0.0
        || m.normal_scale <= 0.0
        || !m.normal_scale.is_finite()
        || draw.mesh.topology() != Topology::TriangleList
        || draw.mesh.tangents().is_none()
        || draw.skin_index.is_some()
        || draw.mesh.joints().is_some()
        || draw.mesh.weights().is_some()
        || !draw.morph_weights.is_empty()
        || !draw.mesh.morph_targets().is_empty()
        || draw.selected
        || draw.shadows.cast
        || !draw.model.is_affine()
        || draw.model.inverse_transpose_affine() != Some(draw.normal)
    {
        return false;
    }
    let legacy = upper3_det(draw.model);
    if !legacy.is_finite() || legacy <= 0.0 {
        return false;
    }
    let e = draw.model.elements.map(f64::from);
    robust_positive_orientation([
        e[0] * e[5] * e[10],
        e[4] * e[9] * e[2],
        e[8] * e[1] * e[6],
        -e[8] * e[5] * e[2],
        -e[4] * e[1] * e[10],
        -e[0] * e[9] * e[6],
    ])
}

fn authored_rear_frame_admitted(frame: &Frame, default_shadow_size: u32) -> bool {
    frame.csm.is_none()
        && frame.lights.point_shadows.is_empty()
        && frame.lights.spot_shadows.is_empty()
        && (default_shadow_size == 0 || frame.shadow_bounds().is_none())
        && !frame.draws.iter().any(|draw| {
            (draw.layer_mask & frame.layer_mask) != 0
                && !draw.mesh.indices().is_empty()
                && !draw.material.fully_masked()
                && draw.material.transmission != 0.0
        })
        && authored_rear_camera(frame)
}

// Positive affine models with verified inverse-transpose preserve the
// object-space winding/normal alignment. Prove every triangle's outward
// authored corners and exact same signed hand without inferring a corner
// property from an interpolated fragment value. The mesh is immutable
// under its Arc while preparing this frame.
fn outward_authored_tangent_mesh(mesh: &tria_geometry::MeshData) -> bool {
    let Some(tangents) = mesh.tangents() else {
        return false;
    };
    let vertices = mesh.vertices();
    let xyz = |v: Vec3| [f64::from(v.x), f64::from(v.y), f64::from(v.z)];
    mesh.indices().as_chunks::<3>().0.iter().all(|indices| {
        let i = [
            indices[0] as usize,
            indices[1] as usize,
            indices[2] as usize,
        ];
        let hand = tangents[i[0]][3];
        if (hand != 1.0 && hand != -1.0) || i.iter().any(|&k| tangents[k][3] != hand) {
            return false;
        }
        let [p0, p1, p2] = i.map(|k| xyz(vertices[k].position));
        let a: [f64; 3] = std::array::from_fn(|j| p1[j] - p0[j]);
        let b: [f64; 3] = std::array::from_fn(|j| p2[j] - p0[j]);
        i.into_iter().all(|k| {
            let n = xyz(vertices[k].normal);
            robust_positive_orientation([
                a[1] * b[2] * n[0],
                a[2] * b[0] * n[1],
                a[0] * b[1] * n[2],
                -a[2] * b[1] * n[0],
                -a[0] * b[2] * n[1],
                -a[1] * b[0] * n[2],
            ])
        })
    })
}

fn varying_nearest_mask_order(draw: &Draw, constant_vertex_alpha: bool) -> bool {
    let material = &draw.material;
    material.alpha_cutoff.is_some()
        && constant_vertex_alpha
        && draw.mesh.colors().is_some()
        && draw.mesh.topology() == Topology::TriangleList
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.morph_weights.is_empty()
        && !material.transparent()
        && material.transmission == 0.0
        && matches!(
            material.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && material.texture.as_ref().is_some_and(|texture| {
            texture.filter() == tria_render::TextureFilter::Nearest
                && texture.mip_levels() == 1
                && texture.compressed_data().is_none()
                && texture.constant_alpha_byte().is_none()
        })
}

fn pack_draw_material(draw: &Draw) -> PhysicalMaterialUniformV5 {
    let mut mat = pack_material(&draw.material);
    if !draw.shadows.receive {
        mat.flags[0] |= 512;
    }
    mat
}

type MaterialBits = [u32; size_of::<PhysicalMaterialUniformV5>() / size_of::<u32>()];

/// The original canonical row table. Allocation identity never replaces the
/// exact packed words plus five ordered texture identities as the row key.
#[derive(Default)]
struct MaterialRows {
    rows: Vec<PhysicalMaterialUniformV5>,
    indices: HashMap<(MaterialBits, MaterialTexKey), u32>,
}

impl MaterialRows {
    fn intern(&mut self, mat: PhysicalMaterialUniformV5, textures: MaterialTexKey) -> u32 {
        // The primitive slice has the exact same packed words without
        // requiring Bytemuck's optional const-generic array Pod impl.
        // Some native targets (notably iOS) do not unify that feature.
        #[cfg(test)]
        R47_MATERIAL_WORK.with(|work| {
            let (packs, intern) = work.get();
            work.set((packs, intern + 1));
        });
        let bits: MaterialBits =
            bytemuck::cast_slice::<PhysicalMaterialUniformV5, u32>(std::slice::from_ref(&mat))
                .try_into()
                .expect("packed material record size");
        let key = (bits, textures);
        *self.indices.entry(key).or_insert_with(|| {
            let idx = self.rows.len() as u32;
            self.rows.push(mat);
            idx
        })
    }

    fn push_item(
        &mut self,
        draw_records: &mut Vec<DrawRecordV5>,
        mut rec: DrawRecordV5,
        mat: PhysicalMaterialUniformV5,
        textures: MaterialTexKey,
    ) {
        rec.meta[0] = self.intern(mat, textures);
        draw_records.push(rec);
    }
}

const OPAQUE_MEMO_SLOTS: usize = 16;
const OPAQUE_MEMO_PROBES: usize = 4;
const OPAQUE_MEMO_TRIAL: usize = 32;

/// This shortcut is only for the standard opaque triangle color path, where
/// receive-shadow is the sole per-draw material override. Raw, selected,
/// custom and caster records still use the canonical exact-key interner.
#[derive(Clone, Copy, Eq, PartialEq)]
struct OpaqueMaterialKey {
    source: *const Material,
    receive: bool,
    textures: MaterialTexKey,
}

impl OpaqueMaterialKey {
    fn bucket(self) -> usize {
        let p = self.source as usize;
        // Bounded indexing only; a collision is never equality.
        ((p >> 4) ^ (p >> 10) ^ (p >> 17) ^ usize::from(!self.receive)) & (OPAQUE_MEMO_SLOTS - 1)
    }
}

/// A bounded, frame-local shortcut for repeated immutable source material
/// allocations. It contains no strong references or cross-frame state.
struct OpaqueMaterialMemo {
    slots: [Option<(OpaqueMaterialKey, u32)>; OPAQUE_MEMO_SLOTS],
    enabled: bool,
    misses_before_reuse: usize,
    saw_reuse: bool,
}

impl OpaqueMaterialMemo {
    fn new(visible_draw_count: usize) -> Self {
        let enabled = visible_draw_count >= OPAQUE_MEMO_TRIAL;
        #[cfg(test)]
        let enabled = enabled && !R47_DISABLE_OPAQUE_MEMO.get();
        Self {
            slots: [None; OPAQUE_MEMO_SLOTS],
            enabled,
            misses_before_reuse: 0,
            saw_reuse: false,
        }
    }

    fn row(
        &mut self,
        draw: &Draw,
        textures: MaterialTexKey,
        rows: &mut MaterialRows,
        pack: impl FnOnce() -> PhysicalMaterialUniformV5,
    ) -> u32 {
        if !self.enabled {
            return rows.intern(pack(), textures);
        }

        let key = OpaqueMaterialKey {
            source: Arc::as_ptr(&draw.material),
            receive: draw.shadows.receive,
            textures,
        };
        let start = key.bucket();
        let mut vacant = None;
        for step in 0..OPAQUE_MEMO_PROBES {
            let slot = (start + step) & (OPAQUE_MEMO_SLOTS - 1);
            match self.slots[slot] {
                Some((candidate, idx)) if candidate == key => {
                    self.saw_reuse = true;
                    return idx;
                }
                Some(_) => {}
                None => {
                    vacant = Some(slot);
                    break;
                }
            }
        }
        let idx = rows.intern(pack(), textures);
        if let Some(slot) = vacant {
            self.slots[slot] = Some((key, idx));
        }
        if !self.saw_reuse {
            self.misses_before_reuse += 1;
            // A scene with only distinct sources should not keep paying even
            // the bounded probes. This is a performance heuristic only.
            if self.misses_before_reuse >= OPAQUE_MEMO_TRIAL {
                self.enabled = false;
            }
        }
        idx
    }
}

pub(crate) fn is_neutral_post(p: &PostProcessConfig) -> bool {
    !p.bloom_enabled
        && !p.ssao_enabled
        && (p.exposure - 1.0).abs() <= 1e-6
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && p.film_grain == 0.0
        && p.tone_map == ToneMapMode::Reinhard
        && !p.fxaa_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
}

impl Prepared {
    /// Whether there is more to draw than splats and particles, which fade out at their borders.
    pub fn has_edges(&self) -> bool {
        !(self.batches.is_empty()
            && self.line_batches.is_empty()
            && self.point_batches.is_empty()
            && self.flat_batches.is_empty()
            && self.custom_draws.is_empty()
            && self.debug_line_batches.is_empty())
    }

    pub fn new(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
    ) -> Result<Self, GpuError> {
        Self::new_with_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_baked(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        baked: Option<&mut crate::baked_lightmap::RecordMap<'_>>,
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            baked,
            None,
            None,
            None,
            None,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_perspective_transparency_depth(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        view_z: [f32; 4],
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
            Some(view_z),
            None,
            None,
            None,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_display_maps(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        display: &mut crate::display_capture::RecordMap<'_>,
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
            None,
            Some(display),
            None,
            None,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_opacity_masks(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        opacity: &mut crate::opacity_map::RecordMap<'_>,
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
            None,
            None,
            Some(opacity),
            None,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_depth_only(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        depth_only: &mut crate::depth_only::RecordMap,
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
            None,
            None,
            None,
            Some(depth_only),
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new_with_additive_blend(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        additive: &mut crate::additive_blend::RecordMap,
    ) -> Result<Self, GpuError> {
        Self::new_with_sort_and_baked(
            frame,
            default_shadow_size,
            width,
            height,
            output_is_srgb,
            full_tier,
            hdr_is_ldr,
            None,
            None,
            None,
            None,
            None,
            Some(additive),
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn new_with_sort_and_baked(
        frame: &Frame,
        default_shadow_size: u32,
        width: u32,
        height: u32,
        output_is_srgb: bool,
        full_tier: bool,
        hdr_is_ldr: bool,
        mut baked: Option<&mut crate::baked_lightmap::RecordMap<'_>>,
        perspective_view_z: Option<[f32; 4]>,
        mut display: Option<&mut crate::display_capture::RecordMap<'_>>,
        mut opacity: Option<&mut crate::opacity_map::RecordMap<'_>>,
        mut depth_only: Option<&mut crate::depth_only::RecordMap>,
        #[cfg(not(target_arch = "wasm32"))] mut additive: Option<
            &mut crate::additive_blend::RecordMap,
        >,
        #[cfg(target_arch = "wasm32")] _additive: Option<&mut crate::additive_blend::RecordMap>,
    ) -> Result<Self, GpuError> {
        frame.validate().map_err(GpuError::Frame)?;
        let sun = frame
            .sun
            .direction
            .try_normalize()
            .ok_or(GpuError::InvalidFrame("invalid sun direction"))?;

        u32::try_from(frame.draws.len())
            .map_err(|_| GpuError::InvalidFrame("instance count exceeds u32"))?;

        // Flatten skin palettes into one contiguous GPU storage array
        let mut skin_offsets = Vec::with_capacity(frame.skin_palettes.len());
        let mut skin_matrices: Vec<[[f32; 4]; 4]> = Vec::new();
        for pal in &frame.skin_palettes {
            let offset = skin_matrices.len() as u32;
            let count = pal.matrices.len() as u32;
            skin_offsets.push((offset, count));
            for &m in &pal.matrices {
                skin_matrices.push(mat4_cols(m));
            }
        }
        if skin_matrices.is_empty() {
            skin_matrices.push(mat4_cols(Mat4::IDENTITY));
        }

        let mut morph_weights = Vec::<f32>::new();

        // Opaque triangle batches keyed by BatchKey (supports instancing across distinct materials!)
        struct OpaqueItem<'a> {
            // Keep only traversal-dependent offsets and flags. The immutable
            // draw already owns its model and normal matrices; pack them when
            // this original group is flattened into final GPU records (or use
            // the selected draw's existing exact record).
            meta: [u32; 4],
            morph_meta: [u32; 4],
            draw: &'a Draw,
            // An outlined opaque draw already packed this exact record and
            // material for its later selection pass.
            selected: Option<usize>,
        }
        struct OpaqueGroup<'a> {
            key: BatchKey,
            items: Vec<OpaqueItem<'a>>,
        }
        #[cfg(not(target_arch = "wasm32"))]
        let mut point_shadow_proof = if baked.is_none()
            && display.is_none()
            && opacity.is_none()
            && depth_only.is_none()
            && perspective_view_z.is_none()
        {
            point_shadow_faces::FrameProof::new(frame, default_shadow_size)
        } else {
            None
        };
        let mut opaque_groups = Vec::<OpaqueGroup<'_>>::new();
        // The cut through a solid is drawn where its inside is.
        let shows_cuts = frame.clip_caps.is_some() && !frame.clip_planes.is_empty();
        let mut opaque_map = HashMap::<BatchKey, usize>::new();
        let mut blended = Vec::<Blended>::new();
        let mut flat_batches = Vec::<Batch>::new();
        let mut flat_vertices = Vec::<FlatVertexGpu>::new();
        let mut line_groups =
            Vec::<(BatchKey, Vec<(DrawRecordV5, PhysicalMaterialUniformV5)>)>::new();
        let mut line_map = HashMap::<BatchKey, usize>::new();
        let mut point_groups =
            Vec::<(BatchKey, Vec<(DrawRecordV5, PhysicalMaterialUniformV5)>)>::new();
        let mut point_map = HashMap::<BatchKey, usize>::new();

        type Casters = (
            BatchKey,
            Vec<(DrawRecordV5, PhysicalMaterialUniformV5)>,
            Parts,
        );
        let mut caster_groups = Vec::<Casters>::new();
        let mut caster_map = HashMap::<BatchKey, usize>::new();
        let mut selected = Vec::<(BatchKey, DrawRecordV5, PhysicalMaterialUniformV5)>::new();
        let outlined = |draw: &Draw| frame.post_process.outline_width > 0.0 && frame.outlines(draw);

        let mut custom_instances = Vec::<CustomInstance>::new();
        let mut custom_params = Vec::<CustomParamsUniformV5>::new();
        let mut custom_draws = Vec::<CustomDrawItem>::new();

        let mut stats = Stats::default();
        let parallel_view_z =
            perspective_view_z.or_else(|| frame.orthographic_transparency_sort_view_z());

        let visible = frame.draws.iter().map(|draw| (draw, false));
        let casters = frame.shadow_casters.iter().map(|draw| (draw, true));
        for (draw, caster_only) in visible.chain(casters) {
            if (draw.layer_mask & frame.layer_mask) == 0
                || draw.mesh.indices().is_empty()
                || draw.material.fully_masked()
            {
                continue;
            }
            let world = draw
                .mesh
                .bounds()
                .and_then(|b| b.transformed(draw.model))
                .ok_or(GpuError::InvalidFrame("invalid world bounds"))?;

            // Wide lines and sprites show their color whatever the shading model is.
            if draw.spread().is_none()
                && let ShadingModel::CustomShader(handle) = draw.material.effective_shading_model()
            {
                // Custom shaders have no depth-only variant, on or off camera.
                if caster_only {
                    continue;
                }
                let shader = frame
                    .custom_shaders
                    .get(&handle)
                    .ok_or(GpuError::InvalidFrame("missing custom shader source"))?
                    .clone();
                let mut normal12 = [0.0_f32; 12];
                normal12.copy_from_slice(&draw.normal.elements[..12]);
                let instance_index = custom_instances.len() as u32;
                custom_instances.push(CustomInstance {
                    model: draw.model.elements,
                    normal: normal12,
                });
                let p = shader.uniform_params;
                let params_index = custom_params.len() as u32;
                custom_params.push(CustomParamsUniformV5 {
                    params: [
                        [p[0], p[1], p[2], p[3]],
                        [p[4], p[5], p[6], p[7]],
                        [p[8], p[9], p[10], p[11]],
                        [p[12], p[13], p[14], p[15]],
                    ],
                });
                let base_tex_key = draw
                    .material
                    .texture
                    .as_ref()
                    .map_or(0, |t| Arc::as_ptr(t) as usize);
                custom_draws.push(CustomDrawItem {
                    mesh_key: Arc::as_ptr(&draw.mesh) as usize,
                    base_tex_key,
                    shader,
                    transparent: draw.material.transparent(),
                    double_sided: draw.material.double_sided || upper3_det(draw.model) < 0.0,
                    instance_index,
                    params_index,
                });
                if outlined(draw) {
                    let mut key = BatchKey::from_draw(draw);
                    key.textures = [base_tex_key, 0, 0, 0, 0];
                    let record = DrawRecordV5 {
                        model: mat4_cols(draw.model),
                        normal: mat4_cols(draw.normal),
                        ..DrawRecordV5::zeroed()
                    };
                    selected.push((key, record, pack_material(&draw.material)));
                }
                stats.instances += 1;
                stats.triangles += draw.mesh.triangle_count() as u64;
                continue;
            }

            // An independently cleared JOINTS_0 or WEIGHTS_0 stream leaves
            // this mesh in its rest skin pose on CPU (including bounds and
            // picking). Do not let GPU vertex defaults turn absent joint
            // indices into implicit references to palette joint zero. Keep
            // the shared palette available for other paired draws.
            let (skin_offset, skin_count) = draw
                .skin_index
                .filter(|_| draw.mesh.joints().is_some() && draw.mesh.weights().is_some())
                .and_then(|idx| skin_offsets.get(idx as usize).copied())
                .unwrap_or((0, 0));
            let morph_avail = draw.mesh.morph_targets().len();
            let active_morphs = draw.morph_weights.len().min(morph_avail);
            let morph_weight_offset = morph_weights.len() as u32;
            if active_morphs > 0 {
                morph_weights.extend_from_slice(&draw.morph_weights[..active_morphs]);
            }

            let meta = [0, skin_offset, skin_count, morph_weight_offset];
            let morph_meta = [
                active_morphs as u32,
                draw.mesh.vertices().len() as u32,
                u32::from(
                    draw.material.alpha_cutoff.is_some() && draw.mesh.has_constant_vertex_alpha(),
                ),
                0,
            ];
            let mut key = BatchKey::from_draw(draw);
            key.double_sided |= shows_cuts && is_solid(&draw.material);
            // TriangleList has no styled-flat expansion. Keep source
            // references in the ordinary opaque groups and pack their
            // material only when the unchanged group order is flattened.
            if !caster_only
                && key.topology == Topology::TriangleList
                && !draw.material.transparent()
            {
                let selected_index = outlined(draw).then(|| {
                    let index = selected.len();
                    selected.push((
                        key,
                        pack_draw_record(draw, meta, morph_meta),
                        pack_draw_material(draw),
                    ));
                    index
                });
                let g = opaque_map.entry(key).or_insert_with(|| {
                    opaque_groups.push(OpaqueGroup {
                        key,
                        items: Vec::new(),
                    });
                    opaque_groups.len() - 1
                });
                #[cfg(not(target_arch = "wasm32"))]
                if key.casts
                    && let Some(proof) = &mut point_shadow_proof
                {
                    proof.observe(*g, false, draw);
                }
                opaque_groups[*g].items.push(OpaqueItem {
                    meta,
                    morph_meta,
                    draw,
                    selected: selected_index,
                });
                stats.instances += 1;
                stats.triangles += draw.mesh.triangle_count() as u64;
                continue;
            }

            let rec = pack_draw_record(draw, meta, morph_meta);
            let mut mat_gpu = pack_draw_material(draw);
            let posed = skin_count != 0 || active_morphs != 0;
            let parts = Parts::of_draw(draw, &key, &mat_gpu, posed);
            if caster_only {
                if !draw.shadows.cast {
                    continue;
                }
                let g = caster_map.entry(key).or_insert_with(|| {
                    caster_groups.push((key, Vec::new(), Parts::default()));
                    caster_groups.len() - 1
                });
                #[cfg(not(target_arch = "wasm32"))]
                if let Some(proof) = &mut point_shadow_proof {
                    proof.observe(*g, true, draw);
                }
                let (_, items, needs) = &mut caster_groups[*g];
                items.push((rec, mat_gpu));
                *needs = needs.with(parts);
                continue;
            }
            if outlined(draw) {
                selected.push((key, rec, mat_gpu));
            }

            let sort_depth = if draw.material.transparent() {
                // Match the shared canonical Stage/Frame camera-depth key
                // with the same conservative posed or transformed rest center.
                // Legacy cameras and custom-mixed groups preserve their
                // original world-AABB center and eye-distance convention.
                let posed_center = frame.posed_transparency_center(draw);
                if let Some(view_z) = parallel_view_z {
                    Frame::orthographic_transparent_depth(draw, posed_center, view_z)
                } else {
                    let center = posed_center.unwrap_or_else(|| world.center());
                    (center - frame.eye).length()
                }
            } else {
                0.0
            };
            let size = [width, height];
            if let Some(flat) = frame.flat_triangles(draw, frame.view_projection, size) {
                let start = flat_vertices.len() as u32;
                // Do not skip a submitted draw or alter its statistics,
                // batch ordering, material-table row, RGB or vertex layout.
                let mut emissive_cutoff = mat_gpu.emissive_cutoff;
                emissive_cutoff[3] = flat_mask_cutoff(draw, emissive_cutoff[3]);
                flat_vertices.extend(flat.iter().map(|v| FlatVertexGpu {
                    clip: v.clip,
                    color: v.color,
                    emissive_cutoff,
                    uv: v.uv,
                }));
                let range = start
                    ..u32::try_from(flat_vertices.len())
                        .map_err(|_| GpuError::InvalidFrame("too many lines or points"))?;
                stats.instances += 1;
                stats.triangles += flat.len() as u64 / 3;
                if range.is_empty() {
                    continue;
                }
                if draw.material.transparent() {
                    blended.push(Blended {
                        sort_depth,
                        key,
                        record: rec,
                        parts,
                        material: mat_gpu,
                        flat: Some(range),
                        #[cfg(not(target_arch = "wasm32"))]
                        additive_ordinal: None,
                    });
                    continue;
                }
                match flat_batches.last_mut() {
                    Some(last)
                        if last.key.textures[0] == key.textures[0]
                            && last.range.end == range.start =>
                    {
                        last.range.end = range.end;
                    }
                    _ => flat_batches.push(Batch {
                        color_cull: OpaqueCullRuns::Legacy,
                        key,
                        range,
                        transparent: false,
                        untextured_unlit_opaque: false,
                        static_unlit_opaque: false,
                        parts: Parts::ALL,
                        flat: true,
                    }),
                }
                continue;
            }

            // Only the standard raw line/point path needs to distinguish
            // explicit MASK(0) from Opaque(0). Flat, custom, selected and
            // caster records keep their prior packed material bits.
            if draw.mesh.topology() != Topology::TriangleList {
                mat_gpu.flags[3] = u32::from(draw.material.alpha_cutoff.is_some());
            }
            match draw.mesh.topology() {
                Topology::TriangleList => {
                    debug_assert!(draw.material.transparent());
                    blended.push(Blended {
                        sort_depth,
                        key,
                        record: rec,
                        parts,
                        material: mat_gpu,
                        flat: None,
                        #[cfg(not(target_arch = "wasm32"))]
                        additive_ordinal: additive.as_deref().and_then(|map| map.ordinal(draw)),
                    });
                }
                Topology::LineList | Topology::PointList if draw.material.alpha_blended() => {
                    // Standard raw BLEND uses the same stable center order as
                    // transparent triangles and styled primitives. It never
                    // needs the MASK alternate vertex stream.
                    blended.push(Blended {
                        sort_depth,
                        key,
                        record: rec,
                        parts,
                        material: mat_gpu,
                        flat: None,
                        #[cfg(not(target_arch = "wasm32"))]
                        additive_ordinal: None,
                    });
                }
                Topology::LineList => {
                    let mut rec = rec;
                    if draw.material.alpha_cutoff.is_some()
                        && !draw.mesh.has_constant_vertex_alpha()
                    {
                        // This color record uses per-index copies with exact
                        // per-segment bounds. The selected/caster records have
                        // already been stored with their original marker.
                        rec.morph_meta[3] = 1;
                        mat_gpu.flags[3] = 2;
                    }
                    let g = line_map.entry(key).or_insert_with(|| {
                        line_groups.push((key, Vec::new()));
                        line_groups.len() - 1
                    });
                    line_groups[*g].1.push((rec, mat_gpu));
                }
                Topology::PointList => {
                    if draw.material.alpha_cutoff.is_some() {
                        // A point primitive has one vertex, so the flat value
                        // is exact even if the entire mesh has varying alpha.
                        mat_gpu.flags[3] = 3;
                    }
                    let g = point_map.entry(key).or_insert_with(|| {
                        point_groups.push((key, Vec::new()));
                        point_groups.len() - 1
                    });
                    point_groups[*g].1.push((rec, mat_gpu));
                }
            }

            stats.instances += 1;
            stats.triangles += draw.mesh.triangle_count() as u64;
        }
        if morph_weights.is_empty() {
            morph_weights.push(0.0);
        }

        // Keep every draw record and its existing order, but intern its material row.
        // The shader already reads the material index from rec.meta[0]. Key on all
        // packed bits (including receive-shadow/cutoff/UV flags) and the five ordered
        // texture binding identities. Different texture groups never alias here,
        // even when the numerical uniforms happen to match.
        let mut draw_records = Vec::with_capacity(stats.instances as usize + 1);
        let mut material_rows = MaterialRows::default();
        // First those in rows that stay on the GPU, which name them by a number. What else is in
        // view must not change it.
        for batch in frame.instance_batches.iter().filter(|b| b.is_still()) {
            let draw = &batch.draw;
            material_rows.intern(pack_draw_material(draw), BatchKey::from_draw(draw).textures);
        }
        let mut material_memo = OpaqueMaterialMemo::new(frame.draws.len());
        // Only a qualifying normal-mapped draw asks for either proof.
        // Reuse the mesh-only proof for each live Arc in this frame rather
        // than scanning its triangles for every transformed instance.
        let mut authored_rear_frame = None;
        let mut authored_rear_meshes = HashMap::<usize, bool>::new();
        let mut batches =
            Vec::with_capacity(opaque_groups.len() + frame.instance_batches.len() + blended.len());
        draw_records.reserve(
            frame
                .instance_batches
                .iter()
                .filter(|batch| !stays(batch))
                .map(|batch| batch.instances.len())
                .sum(),
        );

        #[cfg(test)]
        R53_OPAQUE_STORAGE.set((
            size_of::<OpaqueItem<'_>>(),
            opaque_groups.iter().map(|g| g.items.len()).sum(),
            opaque_groups.iter().map(|g| g.items.capacity()).sum(),
        ));

        for OpaqueGroup { key, items } in opaque_groups {
            let start = draw_records.len() as u32;
            let mut untextured_unlit_opaque = true;
            let mut static_pose = true;
            let mut parts = Parts::default();
            let mut color_runs = Vec::new();
            let mut run_start = start;
            let mut previous_cull = None;
            for OpaqueItem {
                meta,
                morph_meta,
                draw,
                selected: selected_index,
            } in items
            {
                let color_cull = if key.double_sided {
                    if draw.uses_reflected_static_color_culling()
                        && !(shows_cuts && is_solid(&draw.material))
                    {
                        OpaqueFaceCull::Cw
                    } else {
                        OpaqueFaceCull::Both
                    }
                } else {
                    OpaqueFaceCull::Ccw
                };
                if let Some(previous) = previous_cull
                    && previous != color_cull
                {
                    let end = draw_records.len() as u32;
                    color_runs.push((run_start..end, previous));
                    run_start = end;
                }
                previous_cull = Some(color_cull);
                let ordinary_color = baked.is_none() && selected_index.is_none();
                let mask_order =
                    ordinary_color && varying_nearest_mask_order(draw, morph_meta[2] != 0);
                let authored_rear = ordinary_color
                    && authored_rear_draw_candidate(draw)
                    && *authored_rear_frame.get_or_insert_with(|| {
                        authored_rear_frame_admitted(frame, default_shadow_size)
                    })
                    && *authored_rear_meshes
                        .entry(key.mesh)
                        .or_insert_with(|| outward_authored_tangent_mesh(&draw.mesh));
                let row = if mask_order || authored_rear {
                    // These are per-draw proofs, not material identity
                    // properties. The old memo key intentionally stays
                    // unchanged; proved records use the full packed words
                    // plus the same texture identities.
                    let mut mat = pack_draw_material(draw);
                    if mask_order {
                        mat.flags[0] |= VARYING_NEAREST_MASK_ORDER;
                    }
                    if authored_rear {
                        mat.flags[0] |= AUTHORED_REAR_TANGENT;
                    }
                    material_rows.intern(mat, key.textures)
                } else {
                    material_memo.row(draw, key.textures, &mut material_rows, || {
                        selected_index.map_or_else(|| pack_draw_material(draw), |i| selected[i].2)
                    })
                };
                // Use the canonical row's exact packed bits for R44/R46
                // pipeline eligibility; the authored MASK(0) check remains.
                untextured_unlit_opaque = untextured_unlit_opaque
                    && untextured_opaque_unlit(draw, key, &material_rows.rows[row as usize]);
                let posed = meta[2] != 0 || morph_meta[0] != 0 || morph_meta[3] != 0;
                static_pose = static_pose && !posed;
                parts = parts.with(Parts::of_draw(
                    draw,
                    &key,
                    &material_rows.rows[row as usize],
                    posed,
                ));
                let mut record = selected_index.map_or_else(
                    || pack_draw_record(draw, meta, morph_meta),
                    |i| selected[i].1,
                );
                record.meta[0] = row;
                if let Some(map) = baked.as_deref_mut() {
                    map.observe(draw, draw_records.len() as u32, key.textures);
                }
                if let Some(map) = display.as_deref_mut() {
                    map.observe(draw, draw_records.len() as u32);
                }
                if let Some(map) = opacity.as_deref_mut() {
                    map.observe(draw, draw_records.len() as u32, key.textures);
                }
                if let Some(map) = depth_only.as_deref_mut() {
                    map.observe(draw, draw_records.len() as u32);
                }
                draw_records.push(record);
            }
            let end = draw_records.len() as u32;
            let color_cull = if color_runs.is_empty() {
                if previous_cull == Some(OpaqueFaceCull::Cw) {
                    OpaqueCullRuns::Reflected
                } else {
                    OpaqueCullRuns::Legacy
                }
            } else {
                color_runs.push((run_start..end, previous_cull.unwrap()));
                OpaqueCullRuns::Mixed(color_runs)
            };
            batches.push(Batch {
                color_cull,
                key,
                range: start..end,
                transparent: false,
                untextured_unlit_opaque,
                static_unlit_opaque: untextured_unlit_opaque && static_pose,
                parts,
                flat: false,
            });
        }

        let mut instance_rows = Vec::new();
        // Batches that wait for the place of their rows.
        let mut unplaced = Vec::new();
        for batch in &frame.instance_batches {
            let (draw, set) = (&batch.draw, &batch.instances);
            // Still nodes in no layer of this frame may be in one of the next.
            let masked = draw.layer_mask & frame.layer_mask == 0;
            if masked && !batch.is_still()
                || draw.mesh.indices().is_empty()
                || draw.material.fully_masked()
                || set.is_empty()
            {
                continue;
            }
            let mut key = BatchKey::from_draw(draw);
            key.double_sided |= shows_cuts && is_solid(&draw.material);
            let row = material_rows.intern(pack_draw_material(draw), key.textures);
            if masked || batch.is_hidden() {
                // Only so that the rows of the others stay where they are.
                if stays(batch) {
                    unplaced.push(None);
                    instance_rows.push(InstanceRows::new(batch, row));
                }
                continue;
            }
            let mut parts = Parts::of_draw(draw, &key, &material_rows.rows[row as usize], false);
            if set.colors().is_some() {
                parts = parts.with(Parts::TINT);
            }
            let mut start = draw_records.len() as u32;
            if !stays(batch) {
                pack_instances(batch, row, &mut draw_records);
            } else {
                start = 0;
                unplaced.push(Some(batches.len()));
                instance_rows.push(InstanceRows::new(batch, row));
            }
            let end = start
                .checked_add(u32::try_from(set.len()).unwrap_or(u32::MAX))
                .ok_or(GpuError::InvalidFrame("instance count exceeds u32"))?;
            stats.instances += end - start;
            stats.triangles += draw.mesh.triangle_count() as u64 * u64::from(end - start);
            // The pipelines that the same draws have one by one, which know no color of a copy.
            // Nothing deforms a copy.
            let plain = set.colors().is_none()
                && untextured_opaque_unlit(draw, key, &material_rows.rows[row as usize]);
            batches.push(Batch {
                color_cull: OpaqueCullRuns::Legacy,
                key,
                range: start..end,
                transparent: false,
                untextured_unlit_opaque: plain,
                static_unlit_opaque: plain,
                parts,
                flat: false,
            });
        }

        let opaque_batch_count = batches.iter().filter(|b| b.key.casts).count() as u32;

        // Stable far-to-near using one metric for the entire blended lane.
        blended.sort_by(|a, b| b.sort_depth.total_cmp(&a.sort_depth));
        // Nothing deforms the vertices, and no line ends where the alpha of its vertices says so.
        let still = |rec: &DrawRecordV5, mat: &PhysicalMaterialUniformV5, points: bool| {
            frame.clip_planes.is_empty()
                && rec.meta[2] == 0
                && rec.morph_meta[0] == 0
                && rec.morph_meta[3] == 0
                && (points || mat.flags[3] == 0)
        };
        for item in blended {
            let flat = item.flat.is_some();
            let still = !flat
                && item.key.topology != Topology::TriangleList
                && still(
                    &item.record,
                    &item.material,
                    item.key.topology == Topology::PointList,
                );
            let range = item.flat.unwrap_or_else(|| {
                let start = draw_records.len() as u32;
                material_rows.push_item(
                    &mut draw_records,
                    item.record,
                    item.material,
                    item.key.textures,
                );
                start..start + 1
            });
            #[cfg(not(target_arch = "wasm32"))]
            if let (Some(map), Some(ordinal)) = (additive.as_deref_mut(), item.additive_ordinal) {
                map.observe(range.start, ordinal);
            }
            batches.push(Batch {
                color_cull: OpaqueCullRuns::Legacy,
                key: item.key,
                range,
                transparent: true,
                untextured_unlit_opaque: false,
                static_unlit_opaque: still,
                parts: item.parts,
                flat,
            });
        }

        let mut line_batches = Vec::with_capacity(line_groups.len());
        for (key, items) in line_groups {
            // Preserve the original group and instance order, including
            // strict equal-depth ties. Split only contiguous runs of the
            // two vertex-buffer modes; do not regroup expanded draws.
            let mut start = draw_records.len() as u32;
            let mut expanded = items.first().is_some_and(|(rec, _)| rec.morph_meta[3] != 0);
            let all_still = items.iter().all(|(rec, mat)| still(rec, mat, false));
            for (rec, mat) in items {
                let next_expanded = rec.morph_meta[3] != 0;
                if expanded != next_expanded {
                    let end = draw_records.len() as u32;
                    line_batches.push(Batch {
                        color_cull: OpaqueCullRuns::Legacy,
                        key,
                        range: start..end,
                        transparent: false,
                        untextured_unlit_opaque: false,
                        static_unlit_opaque: all_still,
                        parts: Parts::ALL,
                        flat: false,
                    });
                    start = end;
                    expanded = next_expanded;
                }
                material_rows.push_item(&mut draw_records, rec, mat, key.textures);
            }
            let end = draw_records.len() as u32;
            if start != end {
                line_batches.push(Batch {
                    color_cull: OpaqueCullRuns::Legacy,
                    key,
                    range: start..end,
                    transparent: false,
                    untextured_unlit_opaque: false,
                    static_unlit_opaque: all_still,
                    parts: Parts::ALL,
                    flat: false,
                });
            }
        }

        let mut point_batches = Vec::with_capacity(point_groups.len());
        for (key, items) in point_groups {
            let start = draw_records.len() as u32;
            let all_still = items.iter().all(|(rec, mat)| still(rec, mat, true));
            for (rec, mat) in items {
                material_rows.push_item(&mut draw_records, rec, mat, key.textures);
            }
            point_batches.push(Batch {
                color_cull: OpaqueCullRuns::Legacy,
                key,
                range: start..draw_records.len() as u32,
                transparent: false,
                untextured_unlit_opaque: false,
                static_unlit_opaque: all_still,
                parts: Parts::ALL,
                flat: false,
            });
        }

        let mut caster_batches = Vec::with_capacity(caster_groups.len());
        for (key, items, parts) in caster_groups {
            let start = draw_records.len() as u32;
            for (rec, mat) in items {
                material_rows.push_item(&mut draw_records, rec, mat, key.textures);
            }
            caster_batches.push(Batch {
                color_cull: OpaqueCullRuns::Legacy,
                key,
                range: start..draw_records.len() as u32,
                transparent: false,
                untextured_unlit_opaque: false,
                static_unlit_opaque: false,
                parts,
                flat: false,
            });
        }

        let selected_batches = selected
            .into_iter()
            .map(|(key, rec, mat)| {
                let start = draw_records.len() as u32;
                material_rows.push_item(&mut draw_records, rec, mat, key.textures);
                Batch {
                    color_cull: OpaqueCullRuns::Legacy,
                    key,
                    range: start..start + 1,
                    transparent: false,
                    untextured_unlit_opaque: false,
                    static_unlit_opaque: false,
                    parts: Parts::ALL,
                    flat: false,
                }
            })
            .collect::<Vec<_>>();

        if draw_records.is_empty() {
            draw_records.push(DrawRecordV5::zeroed());
            material_rows.rows.push(PhysicalMaterialUniformV5::zeroed());
        }
        let beside = frame.instance_batches.iter().map(|b| b.draws_beside());
        // Past this the room is worth more than rows that stay where they are.
        let beside = beside.max().unwrap_or(0).min(1 << 16);
        let used = draw_records.len().max(beside);
        let places = InstanceRows::place(&mut instance_rows, used)
            .ok_or(GpuError::InvalidFrame("instance count exceeds u32"))?;
        for (batch, rows) in unplaced.into_iter().zip(&instance_rows) {
            let Some(batch) = batch else { continue };
            batches[batch].range = rows.start..rows.start + rows.len();
        }

        // --- Pass 1: 4-Cascade CSM or single tight directional shadow ---
        let (mut csm, cascade_count, mut shadow_res) = build_csm(frame, sun, default_shadow_size)?;
        let local_views = local_shadow_views(frame, default_shadow_size, &mut shadow_res);
        let local_shadow_count = local_views.len() as u32;
        pack_local_shadows(&mut csm, &local_views, cascade_count, shadow_res);
        csm.local_params[2] = places.copies as f32;
        for (row, plane) in csm.clip_planes.iter_mut().zip(&frame.clip_planes) {
            let Vec3 { x, y, z } = plane.normal;
            *row = [x, y, z, plane.constant];
        }
        if shows_cuts && let Some(caps) = frame.clip_caps {
            csm.clip_cap = match caps {
                ClipCaps::Material => [0.0, 0.0, 0.0, 2.0],
                ClipCaps::Color([r, g, b]) => [r, g, b, 1.0],
            };
        }
        csm.clip_shadows[0] = f32::from(u8::from(frame.clip_shadows));
        stats.shadow_draws = if cascade_count + local_shadow_count > 0 {
            (opaque_batch_count + caster_batches.len() as u32)
                * (cascade_count + local_shadow_count)
        } else {
            0
        };
        #[cfg(not(target_arch = "wasm32"))]
        let point_shadow_skip_masks = point_shadow_proof
            .and_then(|proof| {
                proof.finish(
                    cascade_count,
                    &local_views,
                    &csm,
                    &batches,
                    &caster_batches,
                    stats.shadow_draws,
                )
            })
            .map(|(masks, retained)| {
                stats.shadow_draws = retained;
                masks
            });
        stats.color_draws = (batches.iter().map(Batch::color_draw_count).sum::<usize>()
            + line_batches.len()
            + point_batches.len()
            + flat_batches.len()
            + custom_draws.len()) as u32;

        // --- Pass 2: Clustered Forward+ Dynamic Lights ---
        let mut lights =
            Vec::with_capacity(frame.lights.points.len() + frame.lights.spots.len() + 1);
        for pt in &frame.lights.points {
            lights.push(GpuLightV4 {
                position_or_dir: [pt.position.x, pt.position.y, pt.position.z, 1.0],
                color_intensity: [pt.color[0], pt.color[1], pt.color[2], pt.intensity],
                spot_dir_range: [0.0, -1.0, 0.0, pt.range],
                spot_angles: [1.0, 0.0, 0.0, 0.0],
            });
        }
        for sp in &frame.lights.spots {
            let dir = sp.direction.try_normalize().unwrap_or(-Vec3::Y);
            let cos_outer = sp.outer_angle.cos();
            let cos_inner = sp.inner_angle.cos().max(cos_outer + 1e-4);
            lights.push(GpuLightV4 {
                position_or_dir: [sp.position.x, sp.position.y, sp.position.z, 2.0],
                color_intensity: [sp.color[0], sp.color[1], sp.color[2], sp.intensity],
                spot_dir_range: [dir.x, dir.y, dir.z, sp.range],
                spot_angles: [cos_inner, cos_outer, 0.0, 0.0],
            });
        }
        let total_dynamic_lights = lights.len() as u32;
        link_local_shadows(&mut lights, &local_views, frame.lights.points.len());
        lights.extend(frame.lights.rects.iter().map(pack_rect_light));
        lights.extend(frame.lights.directionals.iter().map(pack_directional_light));
        if lights.is_empty() {
            lights.push(GpuLightV4::zeroed());
        }

        let unjittered_proj = frame.unjittered_projection_matrix();
        let persp = extract_perspective_params(unjittered_proj);
        let active_jitter = frame.jitter_offset != [0.0; 2];
        let cluster_query_rows = if active_jitter && persp.is_some() && total_dynamic_lights > 0 {
            stable_cluster_query_rows(frame, unjittered_proj)
        } else {
            None
        };
        let (cluster_cells, cluster_indices, cluster_params, cluster_depth) =
            if let Some((_, _, near, far)) = persp
                && total_dynamic_lights > 0
                && (!active_jitter || cluster_query_rows.is_some())
            {
                let mut grid = ClusterGrid::new(
                    CLUSTER_TILES_X,
                    CLUSTER_TILES_Y,
                    CLUSTER_SLICES_Z,
                    near,
                    far,
                );
                grid.assign_lights(
                    frame.view,
                    unjittered_proj,
                    &frame.lights.points,
                    &frame.lights.spots,
                );
                let (cells, indices) = grid.pack_gpu_clusters();
                (
                    cells,
                    indices,
                    [
                        CLUSTER_TILES_X,
                        CLUSTER_TILES_Y,
                        CLUSTER_SLICES_Z,
                        if cluster_query_rows.is_some() { 2 } else { 1 },
                    ],
                    [near, far, width as f32, height as f32],
                )
            } else {
                (
                    vec![[0, 0]],
                    vec![0],
                    [1, 1, 1, 0],
                    [0.1, 100.0, width as f32, height as f32],
                )
            };

        // --- IBL / Hemisphere / Fog ---
        let default_rig = LightingRig::default();
        let ibl = build_ibl_uniform(frame, &default_rig);
        let allow_advanced = full_tier && !hdr_is_ldr;
        let effective_fog = if frame.post_process.volumetric_fog_enabled && !allow_advanced {
            match frame.lights.fog {
                Fog::None => Fog::Exp2 {
                    color: [0.55, 0.65, 0.78],
                    density: frame.post_process.volumetric_fog_density,
                },
                other => other,
            }
        } else {
            frame.lights.fog
        };
        let (fog_color, fog_mode, fog_near, fog_far, fog_density) = match effective_fog {
            Fog::None => ([0.0; 3], 0.0, 0.0, 1.0, 0.0),
            Fog::Linear { color, near, far } => (color, 1.0, near, far, 0.0),
            Fog::Exp { color, density } => (color, 2.0, 0.0, 1.0, density),
            Fog::Exp2 { color, density } => (color, 3.0, 0.0, 1.0, density),
        };
        let neutral_post = is_neutral_post(&frame.post_process);

        let globals = GlobalsV5 {
            view_proj: mat4_cols(frame.view_projection),
            view: mat4_cols(frame.view),
            eye_time: [frame.eye.x, frame.eye.y, frame.eye.z, frame.time],
            sun_dir: [
                sun.x,
                sun.y,
                sun.z,
                if frame.lights.sun.is_some() { 1.0 } else { 0.0 },
            ],
            sun_color: [
                frame.sun.color[0],
                frame.sun.color[1],
                frame.sun.color[2],
                if neutral_post || hdr_is_ldr { 1.0 } else { 0.0 },
            ],
            ambient: [
                frame.ambient[0],
                frame.ambient[1],
                frame.ambient[2],
                if frame.environment.is_some() {
                    1.0
                } else {
                    0.0
                },
            ],
            fog_color: [fog_color[0], fog_color[1], fog_color[2], fog_mode],
            fog_params: [fog_near, fog_far, fog_density, (ENV_MIP_COUNT - 1) as f32],
            cluster_params,
            cluster_depth,
            light_counts: [
                total_dynamic_lights,
                frame.lights.rects.len() as u32,
                frame.lights.directionals.len() as u32,
                u32::from(frame.orthographic_mesh_view_direction().is_some()),
            ],
        };

        // Custom shader locked ABI FrameUniforms (`sun_dir` = light propagation dir, i.e., `-sun`)
        let custom_frame = CustomFrameUniformV5 {
            view_proj: mat4_cols(frame.view_projection),
            camera_pos: frame.eye.to_array(),
            time: frame.time,
            sun_dir: [-sun.x, -sun.y, -sun.z],
            _pad0: 0.0,
            sun_color: frame.sun.color,
            _pad1: 0.0,
        };

        // Post-process & SSAO uniforms
        let pp = &frame.post_process;
        let bloom_active = pp.bloom_enabled && !hdr_is_ldr;
        let ssao_active = pp.ssao_enabled;
        let tone_map_mode = if neutral_post || hdr_is_ldr {
            3u32 // Linear passthrough (PBR already applied per-fragment Reinhard; unlit/clear stay exact!)
        } else {
            match pp.tone_map {
                ToneMapMode::Aces => 0,
                ToneMapMode::AgX => 1,
                ToneMapMode::Reinhard => 2,
                ToneMapMode::Linear => 3,
                ToneMapMode::Cineon => 4,
                ToneMapMode::Neutral => 5,
            }
        };
        let mut post_flags = 0u32;
        if !output_is_srgb && !pp.fxaa_enabled {
            post_flags |= 1; // Final pass encodes linear -> sRGB
        }
        if bloom_active {
            post_flags |= 2;
        }
        // Depth of field has the occlusion in its image already.
        if ssao_active && !pp.dof_enabled {
            post_flags |= 4;
        }
        if !selected_batches.is_empty() {
            post_flags |= 16;
        }
        let post_uniform = PostUniformV4 {
            exposure: pp.exposure,
            vignette: pp.vignette,
            chromatic_aberration: pp.chromatic_aberration,
            tone_map_mode,
            bloom_threshold: pp.bloom_threshold,
            bloom_intensity: pp.bloom_intensity,
            texel_x: 1.0 / width.max(1) as f32,
            texel_y: 1.0 / height.max(1) as f32,
            flags: post_flags,
            grain_seed: (frame.time * 24.0).floor() as i32 as u32,
            film_grain: pp.film_grain,
            _pad0: 0,
            outline_color: pp.outline_color,
            outline_hidden_color: pp.outline_hidden_color,
        };

        let ssao_uniform = SsaoUniformV4 {
            view_proj: mat4_cols(frame.view_projection),
            inv_view_proj: mat4_cols(frame.view_projection.inverse().unwrap_or(Mat4::IDENTITY)),
            params: [
                pp.ssao_radius,
                pp.ssao_bias,
                pp.ssao_intensity,
                pixels_per_unit(frame.view_projection, height),
            ],
            resolution: [
                width as f32,
                height as f32,
                1.0 / width.max(1) as f32,
                1.0 / height.max(1) as f32,
            ],
        };

        let unjittered_vp = frame.unjittered_view_projection();
        let inv_vp = unjittered_vp.inverse().unwrap_or(Mat4::IDENTITY);
        let inv_unjit_proj = unjittered_proj.inverse().unwrap_or(Mat4::IDENTITY);
        let prev_vp = if frame.prev_view_projection == Mat4::IDENTITY {
            unjittered_vp
        } else {
            frame.prev_view_projection
        };
        let (cam_near, cam_far) = persp.map_or((0.1, 100.0), |(_, _, n, f)| (n, f));
        let fog_tint = match frame.lights.fog {
            Fog::Linear { color, .. } | Fog::Exp { color, .. } | Fog::Exp2 { color, .. } => color,
            Fog::None => [0.55, 0.65, 0.78],
        };
        let advanced_uniform = AdvancedPassUniformV6 {
            inv_view_proj: mat4_cols(inv_vp),
            prev_view_proj: mat4_cols(prev_vp),
            projection: mat4_cols(unjittered_proj),
            inv_projection: mat4_cols(inv_unjit_proj),
            view: mat4_cols(frame.view),
            camera_pos_near: [frame.eye.x, frame.eye.y, frame.eye.z, cam_near],
            sun_dir_far: [sun.x, sun.y, sun.z, cam_far],
            sun_color_density: [
                frame.sun.color[0],
                frame.sun.color[1],
                frame.sun.color[2],
                pp.volumetric_fog_density,
            ],
            fog_color_aniso: [
                fog_tint[0],
                fog_tint[1],
                fog_tint[2],
                pp.volumetric_fog_anisotropy,
            ],
            screen_params: [
                width as f32,
                height as f32,
                1.0 / width.max(1) as f32,
                1.0 / height.max(1) as f32,
            ],
            pass_params: [
                pp.taa_blend,
                pp.ssr_intensity,
                pp.ssr_max_distance,
                // Reuse the validated standard orthographic camera flag;
                // unsupported or disabled SSR retains its zero-filled slot.
                if allow_advanced && pp.ssr_enabled && globals.light_counts[3] != 0 {
                    1.0
                } else {
                    0.0
                },
            ],
            froxel_dims: [FROXEL_GRID_X, FROXEL_GRID_Y, FROXEL_GRID_Z, 1],
            history_flags: [
                0,
                0,
                // Canonical orthographic froxels have parallel rays with
                // per-column origins, independent of SSR and temporal validity.
                u32::from(
                    allow_advanced && pp.volumetric_fog_enabled && globals.light_counts[3] != 0,
                ),
                0,
            ],
        };

        // --- Pass 5: 3D Gaussian Splatting (wire `tria-splats` for raw 3D projection + sort) ---
        let splat_instances = build_splats(frame, width, height, persp.is_some());
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r80_splat_sort_tests::prepared(&splat_instances);
        #[cfg(all(test, not(target_arch = "wasm32")))]
        r82_raw_splat_quaternion_tests::prepared(&splat_instances);
        let splat_viewport = SplatViewportV5 {
            resolution: [width as f32, height as f32],
            _pad0: [0.0, 0.0],
        };

        // --- Pass 6: Instanced Billboard Particles ---
        let ve = frame.view.elements;
        let has_view = frame.view != Mat4::IDENTITY;
        let cam_right = if has_view {
            Vec3::new(ve[0], ve[4], ve[8])
                .try_normalize()
                .unwrap_or(Vec3::X)
        } else {
            Vec3::X
        };
        let cam_up = if has_view {
            Vec3::new(ve[1], ve[5], ve[9])
                .try_normalize()
                .unwrap_or(Vec3::Y)
        } else {
            Vec3::Y
        };
        let particle_camera_plain = ParticleCameraV4 {
            view_proj: mat4_cols(frame.view_projection),
            camera_right: cam_right.to_array(),
            has_texture: 0,
            camera_up: cam_up.to_array(),
            _pad0: 0,
        };
        let particle_camera_textured = ParticleCameraV4 {
            has_texture: 1,
            ..particle_camera_plain
        };
        let mut particle_instances = Vec::new();
        let mut particle_batches = Vec::new();
        for batch in &frame.particle_batches {
            if batch.instances.is_empty() {
                continue;
            }
            let start = particle_instances.len() as u32;
            for p in &batch.instances {
                particle_instances.push(ParticleInstanceGpu {
                    position_size: p.position_size,
                    color: p.color,
                });
            }
            let end = particle_instances.len() as u32;
            particle_batches.push(ParticleBatchDraw {
                range: start..end,
                additive: batch.additive,
                texture_key: batch
                    .texture
                    .as_ref()
                    .map_or(0, |t| Arc::as_ptr(t) as usize),
            });
        }

        // --- Debug wireframe lines ---
        let mut debug_line_vertices = Vec::new();
        let mut debug_line_batches = Vec::new();
        for batch in &frame.debug_lines {
            if batch.vertices.len() < 2 {
                continue;
            }
            let start = debug_line_vertices.len() as u32;
            for v in &batch.vertices {
                debug_line_vertices.push(DebugLineVertexGpu {
                    position: v.position,
                    color: v.color,
                });
            }
            debug_line_batches.push(DebugLineDraw {
                range: start..debug_line_vertices.len() as u32,
                depth_test: batch.depth_test,
            });
        }

        Ok(Self {
            globals,
            csm,
            cascade_count,
            local_shadow_count,
            shadow_res,
            #[cfg(not(target_arch = "wasm32"))]
            point_shadow_skip_masks,
            ibl,
            custom_frame,
            post_uniform,
            ssao_uniform,
            advanced_uniform,
            splat_viewport,
            particle_camera_plain,
            particle_camera_textured,
            draw_records,
            instance_rows,
            places,
            materials: material_rows.rows,
            batches,
            line_batches,
            point_batches,
            flat_batches,
            flat_vertices,
            caster_batches,
            selected_batches,
            skin_matrices,
            morph_weights,
            lights,
            cluster_cells,
            cluster_query_rows,
            cluster_indices,
            custom_instances,
            custom_params,
            custom_draws,
            splat_instances,
            particle_instances,
            particle_batches,
            debug_line_vertices,
            debug_line_batches,
            stats,
        })
    }
}

impl Prepared {
    /// Shadow maps to draw.
    pub fn shadow_layers(&self) -> u32 {
        self.cascade_count + self.local_shadow_count
    }

    /// Value of `u_cascade.x` in the depth shader for one array layer.
    pub fn shadow_slot(&self, layer: u32) -> u32 {
        if layer < self.cascade_count {
            layer
        } else {
            4 + layer - self.cascade_count
        }
    }
}

/// Views of [`LightingRig::shadow_views`]. They share the array with the cascades and so
/// their resolution. Without cascades it is the default size, or 1024 when that is 0.
fn local_shadow_views(
    frame: &Frame,
    default_shadow_size: u32,
    shadow_res: &mut u32,
) -> Vec<LightShadowView> {
    let rig = &frame.lights;
    if rig.spot_shadows.is_empty() && rig.point_shadows.is_empty() {
        return Vec::new();
    }
    if frame.csm.is_none() && default_shadow_size == 0 {
        *shadow_res = 1024;
    }
    rig.shadow_views(*shadow_res)
}

fn pack_local_shadows(csm: &mut CsmUniformV5, views: &[LightShadowView], first: u32, res: u32) {
    for (i, view) in views.iter().take(LOCAL_SHADOW_VIEWS).enumerate() {
        csm.local_vp[i] = mat4_cols(view.view_projection);
        csm.local_info[i] = [view.texel, view.bias, 0.0, 0.0];
    }
    let [_, _, copies, softness] = csm.local_params;
    csm.local_params = [1.0 / res as f32, first as f32, copies, softness];
}

/// Stores the first view of each light, plus one, in `spot_angles.z`.
fn link_local_shadows(lights: &mut [GpuLightV4], views: &[LightShadowView], points: usize) {
    for (i, view) in views.iter().enumerate().rev() {
        let index = match view.light {
            ShadowedLight::Point(p) => p,
            ShadowedLight::Spot(s) => points + s,
        };
        lights[index].spot_angles[2] = (i + 1) as f32;
    }
}

fn pack_rect_light(rect: &RectAreaLight) -> GpuLightV4 {
    let [x, y] = rect.half_axes();
    let [r, g, b] = rect.color.map(|c| c * rect.intensity);
    let p = rect.position;
    GpuLightV4 {
        position_or_dir: [p.x, p.y, p.z, 3.0],
        color_intensity: [r, g, b, 1.0],
        spot_dir_range: [x.x, x.y, x.z, 0.0],
        spot_angles: [y.x, y.y, y.z, 0.0],
    }
}

fn pack_directional_light(light: &DirectionalLight) -> GpuLightV4 {
    let d = light.direction.try_normalize().unwrap_or(Vec3::Y);
    let [r, g, b] = light.radiance();
    GpuLightV4 {
        position_or_dir: [d.x, d.y, d.z, 0.0],
        color_intensity: [r, g, b, 1.0],
        spot_dir_range: [0.0; 4],
        spot_angles: [0.0; 4],
    }
}

fn build_csm(
    frame: &Frame,
    sun_to_light: Vec3,
    default_shadow_size: u32,
) -> Result<(CsmUniformV5, u32, u32), GpuError> {
    let mut light_vp = [mat4_cols(Mat4::IDENTITY); 4];
    let mut split_depths = [1e9_f32; 4];
    let mut texel_sizes = [0.01_f32; 4];

    if let Some(cfg) = frame.csm {
        let res = cfg.resolution.max(16);
        let count = cfg.cascade_count.clamp(1, 4);
        let unjittered_proj = frame.unjittered_projection_matrix();
        if extract_perspective_params(unjittered_proj).is_some() {
            let shadow_cfg = CsmConfig {
                cascade_count: count,
                lambda: cfg.lambda,
                resolution: res,
                max_distance: cfg.max_distance,
                depth_bias: cfg.depth_bias,
                normal_bias: cfg.normal_bias,
            };
            // `tria-shadows` expects light propagation direction (from sun toward surface = `-sun_to_light`).
            // Always pass unjittered projection so TAA camera jitter never shakes shadow cascades.
            let cascades =
                compute_cascades_for_camera(frame.view, unjittered_proj, -sun_to_light, shadow_cfg);
            let actual = cascades.len().min(4);
            for (i, c) in cascades.iter().take(4).enumerate() {
                light_vp[i] = mat4_cols(c.light_view_proj);
                split_depths[i] = c.split_far;
                texel_sizes[i] = c.texel_size;
            }
            return Ok((
                CsmUniformV5 {
                    light_vp,
                    split_depths,
                    bias_params: [
                        cfg.depth_bias,
                        cfg.normal_bias,
                        1.0 / res as f32,
                        actual as f32,
                    ],
                    texel_sizes,
                    local_params: [0.0, 0.0, 0.0, frame.sun_softness],
                    ..CsmUniformV5::zeroed()
                },
                actual as u32,
                res,
            ));
        } else if let Some(b) = frame.shadow_bounds() {
            // No camera split: this map fits casters, whose shadows continue
            // beyond its finite depth range along the directional light.
            split_depths[0] = -1.0;
            let m = shadow_projection(b, sun_to_light)?;
            light_vp[0] = mat4_cols(m);
            let radius = (b.half_extents().length() * 1.04).max(0.001);
            texel_sizes[0] = (radius * 2.0) / res as f32;
            return Ok((
                CsmUniformV5 {
                    light_vp,
                    split_depths,
                    bias_params: [cfg.depth_bias, cfg.normal_bias, 1.0 / res as f32, 1.0],
                    texel_sizes,
                    local_params: [0.0, 0.0, 0.0, frame.sun_softness],
                    ..CsmUniformV5::zeroed()
                },
                1,
                res,
            ));
        }
        return Ok((CsmUniformV5::zeroed(), 0, res));
    }

    // Legacy single directional shadow when `frame.csm` is None and `options.shadow_size > 0`
    if default_shadow_size > 0
        && let Some(b) = frame.shadow_bounds()
    {
        split_depths[0] = -1.0; // Legacy caster-fit map, no camera split.
        let m = shadow_projection(b, sun_to_light)?;
        light_vp[0] = mat4_cols(m);
        let radius = (b.half_extents().length() * 1.04).max(0.001);
        texel_sizes[0] = (radius * 2.0) / default_shadow_size as f32;
        return Ok((
            CsmUniformV5 {
                light_vp,
                split_depths,
                bias_params: [0.0, 0.0, 1.0 / default_shadow_size as f32, 1.0],
                texel_sizes,
                ..CsmUniformV5::zeroed()
            },
            1,
            default_shadow_size,
        ));
    }

    Ok((CsmUniformV5::zeroed(), 0, default_shadow_size.max(16)))
}

fn build_ibl_uniform(frame: &Frame, default_rig: &LightingRig) -> IblUniformV5 {
    let mut out = IblUniformV5::zeroed();
    if let Some(ibl) = &frame.environment {
        for (dst, src) in out.sh.iter_mut().zip(ibl.sh9.sh_coefficients.iter()) {
            *dst = [src[0], src[1], src[2], 0.0];
        }
        out.hemi_ground[3] = ibl.intensity;
        out.flags[0] = 1;
        return out;
    }
    if frame.lights.hemisphere != default_rig.hemisphere
        && let Some(hemi) = &frame.lights.hemisphere
    {
        out.hemi_sky = [
            hemi.sky_color[0],
            hemi.sky_color[1],
            hemi.sky_color[2],
            hemi.intensity,
        ];
        out.hemi_ground = [
            hemi.ground_color[0],
            hemi.ground_color[1],
            hemi.ground_color[2],
            0.0,
        ];
        out.flags[1] = 1;
    }
    if frame.lights.environment != default_rig.environment
        && let Some(env) = &frame.lights.environment
    {
        for (dst, src) in out.sh.iter_mut().zip(env.sh_coefficients.iter()) {
            *dst = [src[0], src[1], src[2], 0.0];
        }
        out.hemi_ground[3] = env.intensity;
        out.flags[2] = 1;
    }
    out
}

/// Height in pixels of one world unit seen side-on where clip W is 1.
fn pixels_per_unit(vp: Mat4, height: u32) -> f32 {
    let e = vp.elements;
    Vec3::new(e[1], e[5], e[9]).length() * 0.5 * height as f32
}

// The raw perspective projector already returns descending true view depth,
// with source order for ties. For one ordinary raw batch the stable combined
// sort would apply the same key without changing that sequence.
#[cfg(not(target_arch = "wasm32"))]
fn single_sorted_raw_splat_batch(frame: &Frame, is_persp: bool) -> bool {
    if !is_persp || frame.jitter_offset != [0.0; 2] {
        return false;
    }
    // Splats of a cloud beside the batch have to be sorted in between.
    if frame.splat_clouds.iter().any(|c| !c.splats.is_empty()) {
        return false;
    }
    let mut batches = frame.splat_batches.iter().filter(|b| !b.splats.is_empty());
    let Some(batch) = batches.next() else {
        return false;
    };
    if batch.projected || !batch.model.is_affine() || batches.next().is_some() {
        return false;
    }

    // Require the existing positive-rigid, coherent, unjittered camera
    // proof's ordinary symmetric perspective branch (not its ortho branch).
    let p = frame.projection.elements;
    p[11] == -1.0 && p[15] == 0.0 && authored_rear_camera(frame)
}

fn build_splats(frame: &Frame, width: u32, height: u32, is_persp: bool) -> Vec<SplatInstanceGpu> {
    #[cfg(not(target_arch = "wasm32"))]
    let direct_raw = single_sorted_raw_splat_batch(frame, is_persp);
    let mut combined: Vec<(f32, SplatInstanceGpu)> = Vec::new();
    let w = width.max(1) as f32;
    let h = height.max(1) as f32;
    let ortho_scales = if is_persp {
        None
    } else {
        frame.raw_splat_orthographic_scales()
    };

    for batch in &frame.splat_batches {
        if batch.splats.is_empty() {
            continue;
        }
        if batch.projected {
            for s in &batch.splats {
                if s.opacity < 0.004 {
                    continue;
                }
                let ndc_z = if is_persp && s.position[2] > 1e-4 {
                    let d = s.position[2];
                    ((-d * frame.projection.elements[10] + frame.projection.elements[14]) / d)
                        .clamp(0.0, 1.0)
                } else {
                    s.position[2].clamp(0.0, 1.0)
                };
                combined.push((
                    s.position[2],
                    SplatInstanceGpu {
                        ndc_center_radius: [
                            s.position[0],
                            s.position[1],
                            ndc_z,
                            s.radius_px.clamp(1.0, w.max(h)),
                        ],
                        conic_opacity: [
                            s.scale_or_conic[0],
                            s.scale_or_conic[1],
                            s.scale_or_conic[2],
                            s.opacity,
                        ],
                        color: [s.color[0], s.color[1], s.color[2], 1.0],
                    },
                ));
            }
        } else if is_persp {
            let mut raw = Vec::with_capacity(batch.splats.len());
            let mut world_positions = Vec::with_capacity(batch.splats.len());
            for s in &batch.splats {
                let local = Vec3::new(s.position[0], s.position[1], s.position[2]);
                let world = batch.model.transform_point(local).unwrap_or(local);
                world_positions.push(world);
                raw.push(GaussianSplat {
                    position: world,
                    scale: Vec3::new(
                        s.scale_or_conic[0].max(1e-4),
                        s.scale_or_conic[1].max(1e-4),
                        s.scale_or_conic[2].max(1e-4),
                    ),
                    // SplatRecord stores XYZW; tria_math::Quat::new takes WXYZ.
                    rotation: Quat::new(s.rotation[3], s.rotation[0], s.rotation[1], s.rotation[2]),
                    opacity: s.opacity,
                    color: [s.color[0], s.color[1], s.color[2]],
                });
            }
            let cloud = SplatCloud::from_splats(raw);
            let projected =
                cloud.project_and_sort(frame.view, frame.projection, width, height, 0.004);
            #[cfg(not(target_arch = "wasm32"))]
            if direct_raw {
                // No other nonempty batch can contribute. Collect the final
                // 48-byte records in the projector's already-stable order.
                // Keep the packed values identical to the legacy loop below.
                return projected
                    .into_iter()
                    .map(|ps| {
                        let world = world_positions
                            .get(ps.source_index)
                            .copied()
                            .unwrap_or(Vec3::ZERO);
                        let ndc_z = frame
                            .view_projection
                            .transform_point(world)
                            .map_or(0.5, |p| p.z.clamp(0.0, 1.0));
                        SplatInstanceGpu {
                            ndc_center_radius: [ps.ndc_pos[0], ps.ndc_pos[1], ndc_z, ps.radius_px],
                            conic_opacity: [ps.conic[0], ps.conic[1], ps.conic[2], ps.rgba[3]],
                            color: [ps.rgba[0], ps.rgba[1], ps.rgba[2], 1.0],
                        }
                    })
                    .collect();
            }
            for ps in projected {
                let world = world_positions
                    .get(ps.source_index)
                    .copied()
                    .unwrap_or(Vec3::ZERO);
                let ndc_z = frame
                    .view_projection
                    .transform_point(world)
                    .map_or(0.5, |p| p.z.clamp(0.0, 1.0));
                combined.push((
                    ps.ndc_pos[2],
                    SplatInstanceGpu {
                        ndc_center_radius: [ps.ndc_pos[0], ps.ndc_pos[1], ndc_z, ps.radius_px],
                        conic_opacity: [ps.conic[0], ps.conic[1], ps.conic[2], ps.rgba[3]],
                        color: [ps.rgba[0], ps.rgba[1], ps.rgba[2], 1.0],
                    },
                ));
            }
        } else {
            // Isotropic raw fallback. Canonical orthographic cameras scale
            // the existing viewport sigmas; legacy/unknown projections keep them.
            for s in &batch.splats {
                if s.opacity < 0.004 {
                    continue;
                }
                let local = Vec3::new(s.position[0], s.position[1], s.position[2]);
                let world = batch.model.transform_point(local).unwrap_or(local);
                let Some(ndc) = frame.view_projection.transform_point(world) else {
                    continue;
                };
                if ndc.x.abs() > 1.3 || ndc.y.abs() > 1.3 || !(0.0..=1.0).contains(&ndc.z) {
                    continue;
                }
                let max_s = s.scale_or_conic[0]
                    .max(s.scale_or_conic[1])
                    .max(s.scale_or_conic[2])
                    .max(1e-4);
                let (conic, radius) = ortho_scales
                    .and_then(|scales| {
                        Frame::raw_splat_orthographic_footprint(
                            scales,
                            [max_s * w * 0.5, max_s * h * 0.5],
                            w.max(h),
                        )
                    })
                    .unwrap_or_else(|| {
                        let vx = (max_s * w * 0.5).powi(2) + 0.3;
                        let vy = (max_s * h * 0.5).powi(2) + 0.3;
                        let det = (vx * vy).max(1e-6);
                        let radius = (3.0 * vx.max(vy).sqrt()).clamp(1.0, w.max(h));
                        ([vy / det, 0.0, vx / det], radius)
                    });
                combined.push((
                    ndc.z,
                    SplatInstanceGpu {
                        ndc_center_radius: [ndc.x, ndc.y, ndc.z, radius],
                        conic_opacity: [conic[0], conic[1], conic[2], s.opacity],
                        color: [s.color[0], s.color[1], s.color[2], 1.0],
                    },
                ));
            }
        }
    }

    if crate::splat_cloud::resident(frame).is_none() {
        for cloud in &frame.splat_clouds {
            let splats = cloud.project(frame.view_projection, frame.eye, [w, h]);
            combined.extend(splats.into_iter().map(|s| {
                let instance = SplatInstanceGpu {
                    ndc_center_radius: [s.ndc[0], s.ndc[1], s.ndc[2], s.radius_px],
                    conic_opacity: [s.conic[0], s.conic[1], s.conic[2], s.rgba[3]],
                    color: [s.rgba[0], s.rgba[1], s.rgba[2], 1.0],
                };
                (s.sort_depth, instance)
            }));
        }
    }

    // Back-to-front sort (largest depth first)
    #[cfg(all(test, not(target_arch = "wasm32")))]
    let r80_recording = r80_splat_sort_tests::recording();
    #[cfg(all(test, not(target_arch = "wasm32")))]
    let mut r80_comparisons = 0usize;
    combined.sort_by(|a, b| {
        #[cfg(all(test, not(target_arch = "wasm32")))]
        if r80_recording {
            r80_comparisons += 1;
        }
        b.0.total_cmp(&a.0)
    });
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if r80_recording {
        r80_splat_sort_tests::combined_sort(
            combined.len(),
            std::mem::size_of::<(f32, SplatInstanceGpu)>(),
            r80_comparisons,
        );
    }
    combined.into_iter().map(|(_, s)| s).collect()
}

fn shadow_projection(bounds: Aabb, sun: Vec3) -> Result<Mat4, GpuError> {
    let center = bounds.center();
    let radius = (bounds.half_extents().length() * 1.04).max(0.001);
    let up = if sun.y.abs() > 0.98 { Vec3::Z } else { Vec3::Y };
    let error = || GpuError::InvalidFrame("cannot fit the directional shadow camera");
    let view = Mat4::look_at_rh(center + sun * (2.0 * radius), center, up).ok_or_else(error)?;
    let projection = Mat4::orthographic_rh_zo(-radius, radius, -radius, radius, 0.0, 4.0 * radius)
        .ok_or_else(error)?;
    let matrix = projection.mul_mat4(view);
    matrix.is_finite().then_some(matrix).ok_or_else(error)
}

pub(crate) fn texture_wgpu_format(cs: ColorSpace) -> wgpu::TextureFormat {
    match cs {
        ColorSpace::Srgb => wgpu::TextureFormat::Rgba8UnormSrgb,
        ColorSpace::Linear => wgpu::TextureFormat::Rgba8Unorm,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn orthographic_preparation_keeps_custom_mixed_transparent_order() {
        use tria_geometry::MeshData;
        use tria_render::Store;
        use tria_scene::{Node, Scene};

        let mesh = Arc::new(MeshData::plane(0.25, 0.25).unwrap());
        let ordinary = Arc::new(Material {
            unlit: true,
            blend: true,
            ..Default::default()
        });
        let shader = CustomShaderSource::new("sort scope", "nonempty");
        let mut shaders = Store::default();
        let handle = shaders.insert(shader.clone());
        let custom = Arc::new(Material {
            blend: true,
            shading_model: ShadingModel::CustomShader(handle),
            ..Default::default()
        });
        let projection = Mat4::orthographic_rh_zo(-4.0, 4.0, -4.0, 4.0, 0.0, 4.0).unwrap();
        let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
        frame.custom_shaders.insert(handle, Arc::new(shader));
        let mut scene = Scene::new();
        for (pos, mat) in [
            (Vec3::new(0.0, 0.0, -2.25), ordinary.clone()),
            (Vec3::new(1.5, 0.0, -2.0), ordinary),
            (Vec3::new(0.0, 0.0, -1.0), custom),
        ] {
            frame.draws.push(
                Draw::new(
                    scene.add_root(Node::new("sort scope")).unwrap(),
                    mesh.clone(),
                    mat,
                    Mat4::from_translation(pos),
                )
                .unwrap(),
            );
        }
        // Deliberately unsorted input; custom material is not submitted to
        // the standard blended vector. Test native preparation, not custom
        // shader rendering or any custom/standard interleaving assertion.
        for full in [true, false] {
            let order = |prepared: &Prepared| {
                prepared
                    .batches
                    .iter()
                    .filter(|batch| batch.transparent)
                    .map(|batch| {
                        assert!(!batch.flat);
                        assert_eq!(batch.range.end - batch.range.start, 1);
                        prepared.draw_records[batch.range.start as usize].model[3][2]
                    })
                    .collect::<Vec<_>>()
            };
            assert_eq!(frame.orthographic_transparency_sort_view_z(), None);
            let mixed = Prepared::new(&frame, 0, 64, 64, true, full, false).unwrap();
            assert_eq!(mixed.custom_draws.len(), 1);
            assert_eq!(order(&mixed), [-2.0, -2.25]);

            frame.layer_mask = 1;
            frame.draws[2].layer_mask = 2;
            assert_eq!(
                frame.orthographic_transparency_sort_view_z(),
                Some([0.0, 0.0, 1.0, 0.0])
            );
            let ordinary = Prepared::new(&frame, 0, 64, 64, true, full, false).unwrap();
            assert!(ordinary.custom_draws.is_empty());
            assert_eq!(order(&ordinary), [-2.25, -2.0]);
            frame.layer_mask = u32::MAX;
            frame.draws[2].layer_mask = u32::MAX;
        }
    }

    #[test]
    fn shared_material_rows_are_exact_and_first_seen_for_every_draw_pass() {
        use tria_geometry::{MeshData, Vertex};
        use tria_render::{LineStyle, NodeShadows, Store, Texture};
        use tria_scene::{Node, Scene};
        let mut scene = Scene::new();
        let tri = Arc::new(MeshData::plane(0.25, 0.25).unwrap());
        let vertices = vec![
            Vertex {
                position: Vec3::ZERO,
                normal: Vec3::Z,
                uv: [0., 0.],
            },
            Vertex {
                position: Vec3::X * 0.2,
                normal: Vec3::Z,
                uv: [1., 0.],
            },
        ];
        let line = Arc::new(MeshData::from_lines(vertices.clone(), vec![0, 1]).unwrap());
        let point = Arc::new(MeshData::from_points(vertices, vec![0, 1]).unwrap());
        let a = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
        let b = Arc::new(Texture::new(1, 1, vec![128, 0, 255, 255]).unwrap());
        let ordinary = Material {
            unlit: true,
            texture: Some(a),
            ..Default::default()
        };
        let shared = Arc::new(ordinary.clone());
        let second_binding = Arc::new(Material {
            texture: Some(b),
            ..ordinary.clone()
        });
        let alpha = Arc::new(Material {
            alpha_cutoff: Some(0.4),
            ..ordinary.clone()
        });
        let transparent = Arc::new(Material {
            blend: true,
            base_color: [1., 0., 0., 0.5],
            ..ordinary.clone()
        });
        let styled = Arc::new(Material {
            base_color: [0., 1., 0., 1.],
            line: Some(LineStyle {
                width: 8.,
                ..Default::default()
            }),
            ..ordinary.clone()
        });
        // The custom color path never uses the standard material storage row;
        // a selected custom draw still has a standard outline mask record.
        let shader = CustomShaderSource::new("unit selected shader", "nonempty");
        let mut shaders = Store::default();
        let sh = shaders.insert(shader.clone());
        let custom = Arc::new(Material {
            shading_model: ShadingModel::CustomShader(sh),
            unlit: false,
            ..ordinary.clone()
        });
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        frame.custom_shaders.insert(sh, Arc::new(shader));
        let mut add = |mesh: &Arc<MeshData>, mat: &Arc<Material>, x: f32, z: f32| {
            let id = scene.add_root(Node::new("material row")).unwrap();
            Draw::new(
                id,
                mesh.clone(),
                mat.clone(),
                Mat4::from_translation(Vec3::new(x, 0., z)),
            )
            .unwrap()
        };
        // Repeated exact values, including independently allocated material Arcs.
        let first = add(&tri, &shared, -0.8, 0.4).with_selected(true);
        frame.draws.push(first);
        for i in 0..128 {
            frame.draws.push(add(
                &tri,
                &Arc::new(ordinary.clone()),
                -0.6 + 0.001 * i as f32,
                0.4,
            ));
        }
        frame
            .draws
            .push(add(&tri, &shared, -0.35, 0.4).with_shadows(NodeShadows {
                cast: true,
                receive: false,
            }));
        frame.draws.push(add(&tri, &second_binding, -0.15, 0.4));
        frame.draws.push(add(&tri, &alpha, 0.05, 0.4));
        frame.draws.push(add(&tri, &transparent, 0.2, 0.8));
        frame.draws.push(add(&tri, &transparent, 0.3, 0.1));
        frame.draws.push(add(&line, &shared, -0.4, 0.2));
        frame.draws.push(add(&point, &shared, -0.3, 0.2));
        frame.draws.push(add(&line, &styled, 0.4, 0.3));
        frame
            .draws
            .push(add(&tri, &custom, 0.55, 0.4).with_selected(true));
        frame.shadow_casters.push(add(&tri, &shared, 3., 0.4));

        for full_tier in [true, false] {
            let prepared = Prepared::new(&frame, 64, 64, 64, true, full_tier, false).unwrap();
            assert_eq!(prepared.materials.len(), 6);
            assert_eq!(prepared.selected_batches.len(), 2);
            assert_eq!(prepared.custom_draws.len(), 1);
            assert_eq!(prepared.flat_batches.len(), 1);
            assert_eq!(prepared.caster_batches.len(), 1);
            let mut expected = HashMap::<(Vec<u8>, MaterialTexKey), u32>::new();
            let mut draw_order = Vec::new();
            for batch in prepared
                .batches
                .iter()
                .chain(&prepared.line_batches)
                .chain(&prepared.point_batches)
                .chain(&prepared.caster_batches)
                .chain(&prepared.selected_batches)
            {
                if batch.flat {
                    continue;
                }
                for index in batch.range.clone() {
                    let rec = &prepared.draw_records[index as usize];
                    let source = frame
                        .draws
                        .iter()
                        .chain(&frame.shadow_casters)
                        .find(|draw| mat4_cols(draw.model) == rec.model)
                        .unwrap();
                    let mut mat = pack_material(&source.material);
                    let custom = matches!(
                        source.material.effective_shading_model(),
                        ShadingModel::CustomShader(_)
                    );
                    if !source.shadows.receive && !custom {
                        mat.flags[0] |= 512;
                    }
                    let mut textures = BatchKey::from_draw(source).textures;
                    if custom {
                        textures = [textures[0], 0, 0, 0, 0];
                    }
                    assert_eq!(textures, batch.key.textures);
                    let key = (bytemuck::bytes_of(&mat).to_vec(), textures);
                    let next = expected.len() as u32;
                    let wanted = *expected.entry(key).or_insert(next);
                    assert_eq!(rec.meta[0], wanted);
                    assert_eq!(
                        bytemuck::bytes_of(&prepared.materials[wanted as usize]),
                        bytemuck::bytes_of(&mat)
                    );
                    draw_order.push(index);
                }
            }
            assert_eq!(expected.len(), prepared.materials.len());
            assert_eq!(
                draw_order,
                (0..prepared.draw_records.len() as u32).collect::<Vec<_>>()
            );
            let sorted: Vec<_> = prepared
                .batches
                .iter()
                .filter(|batch| batch.transparent && !batch.flat)
                .map(|batch| prepared.draw_records[batch.range.start as usize].model[3][2])
                .collect();
            assert_eq!(sorted, [0.1, 0.8], "transparent ordering must not change");
        }
        // Keep an actual valid dummy material/draw when only flat/custom color paths exist.
        let empty = Prepared::new(
            &Frame::new(Mat4::IDENTITY, Vec3::Z),
            0,
            16,
            16,
            true,
            true,
            false,
        )
        .unwrap();
        assert_eq!(empty.materials.len(), 1);
        assert_eq!(empty.draw_records.len(), 1);
    }

    #[test]
    fn caster_fit_shadow_marker_preserves_the_map_and_not_camera_splits() {
        use std::sync::Arc;
        use tria_geometry::MeshData;
        use tria_render::CsmSettings;
        use tria_scene::{Node, Scene};

        let sun = Vec3::new(0.4, 0., -1.).try_normalize().unwrap();
        let mut f = Frame::new(Mat4::IDENTITY, -Vec3::Z * 2.);
        f.shadow_casters.push(
            Draw::new(
                Scene::new().add_root(Node::new("caster only")).unwrap(),
                Arc::new(MeshData::plane(0.34, 0.34).unwrap()),
                Arc::new(Material::default()),
                Mat4::from_translation(Vec3::Z * 0.1),
            )
            .unwrap(),
        );
        let expected = mat4_cols(shadow_projection(f.shadow_bounds().unwrap(), sun).unwrap());
        for csm in [
            None,
            Some(CsmSettings {
                resolution: 512,
                ..Default::default()
            }),
        ] {
            f.csm = csm;
            let (uniform, count, _) = build_csm(&f, sun, 512).unwrap();
            assert_eq!(count, 1);
            assert_eq!(uniform.split_depths[0], -1.0);
            assert_eq!(
                uniform.light_vp[0], expected,
                "preserve original depth/XY fit"
            );
        }
        let eye = -Vec3::Z * 2.;
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(1., 1., 0.1, 5.).unwrap();
        let mut camera = Frame::new_with_camera(view, projection, eye);
        camera.shadow_casters = f.shadow_casters;
        camera.csm = Some(CsmSettings {
            resolution: 512,
            cascade_count: 1,
            max_distance: 4.,
            ..Default::default()
        });
        let (uniform, count, _) = build_csm(&camera, sun, 512).unwrap();
        assert_eq!(count, 1);
        assert!(
            uniform.split_depths[0] > 0.0,
            "even one ordinary perspective cascade is bounded"
        );
    }

    #[test]
    fn orthographic_mesh_view_flag_preserves_global_eye_and_custom_frame() {
        let eye = Vec3::new(4.0, 3.0, 0.0);
        let view = Mat4::look_at_rh(eye, eye - Vec3::X, Vec3::Y).unwrap();
        let ortho = Mat4::orthographic_rh_zo(-1.0, 1.0, -4.0, -2.0, 0.0, 8.0).unwrap();
        let perspective = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 8.0).unwrap();
        for (mut frame, parallel) in [
            (Frame::new_with_camera(view, ortho, eye), 1u32),
            (Frame::new(ortho.mul_mat4(view), eye), 0),
            (Frame::new_with_camera(view, perspective, eye), 0),
        ] {
            frame.time = 1.25;
            for offset in [[0.0, 0.0], [0.02, -0.03], [0.0, 0.0]] {
                frame.apply_subpixel_jitter(offset).unwrap();
                let prepared = Prepared::new(&frame, 64, 64, 48, true, true, false).unwrap();
                assert_eq!(prepared.globals.light_counts, [0, 0, 0, parallel]);
                assert_eq!(prepared.globals.eye_time, [eye.x, eye.y, eye.z, 1.25]);
                assert_eq!(prepared.globals.view, mat4_cols(frame.view));
                assert_eq!(prepared.custom_frame.camera_pos, eye.to_array());
                assert_eq!(prepared.custom_frame.time, 1.25);
            }
        }
    }

    #[test]
    fn orthographic_ssr_view_flag_is_canonical_and_only_on_the_supported_pass() {
        let eye = Vec3::new(4.0, 3.0, 0.0);
        let view = Mat4::look_at_rh(eye, eye - Vec3::X, Vec3::Y).unwrap();
        let ortho = Mat4::orthographic_rh_zo(-1.0, 1.0, -4.0, -2.0, 0.0, 8.0).unwrap();
        let perspective = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 8.0).unwrap();
        for (mut frame, canonical) in [
            (Frame::new_with_camera(view, ortho, eye), true),
            (Frame::new(ortho.mul_mat4(view), eye), false),
            (Frame::new_with_camera(view, perspective, eye), false),
        ] {
            for (enabled, full, ldr) in [
                (false, true, false),
                (true, true, false),
                (true, false, false),
                (true, true, true),
            ] {
                frame.post_process.ssr_enabled = enabled;
                for jitter in [[0.0, 0.0], [0.02, -0.03], [0.0, 0.0]] {
                    frame.apply_subpixel_jitter(jitter).unwrap();
                    let prepared = Prepared::new(&frame, 64, 64, 48, true, full, ldr).unwrap();
                    let expected = if canonical && enabled && full && !ldr {
                        1.0
                    } else {
                        0.0
                    };
                    assert_eq!(
                        prepared.advanced_uniform.pass_params,
                        [
                            frame.post_process.taa_blend,
                            frame.post_process.ssr_intensity,
                            frame.post_process.ssr_max_distance,
                            expected,
                        ]
                    );
                    assert_eq!(prepared.globals.light_counts[3] != 0, canonical);
                    assert_eq!(prepared.custom_frame.camera_pos, eye.to_array());
                }
            }
        }
    }

    #[test]
    fn orthographic_froxel_view_flag_is_independent_and_only_on_the_supported_pass() {
        let eye = Vec3::new(4.0, 3.0, 0.0);
        let view = Mat4::look_at_rh(eye, eye - Vec3::X, Vec3::Y).unwrap();
        let ortho = Mat4::orthographic_rh_zo(-1.0, 1.0, -4.0, -2.0, 0.1, 100.0).unwrap();
        let perspective = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 100.0).unwrap();
        let scaled_view = view.mul_mat4(Mat4::from_scale(Vec3::new(2.0, 1.0, 1.0)));
        for (mut frame, canonical) in [
            (Frame::new_with_camera(view, ortho, eye), true),
            (Frame::new(ortho.mul_mat4(view), eye), false),
            (Frame::new_with_camera(view, perspective, eye), false),
            (Frame::new_with_camera(scaled_view, ortho, eye), false),
        ] {
            for (full, ldr) in [(true, false), (false, false), (true, true)] {
                for fog in [false, true] {
                    for ssr in [false, true] {
                        frame.post_process.volumetric_fog_enabled = fog;
                        frame.post_process.ssr_enabled = ssr;
                        let prepared = Prepared::new(&frame, 64, 64, 48, true, full, ldr).unwrap();
                        let advanced = canonical && full && !ldr;
                        assert_eq!(
                            prepared.advanced_uniform.history_flags,
                            [0, 0, u32::from(advanced && fog), 0]
                        );
                        assert_eq!(
                            prepared.advanced_uniform.pass_params[3],
                            if advanced && ssr { 1.0 } else { 0.0 }
                        );
                        assert_eq!(prepared.globals.light_counts[3] != 0, canonical);
                        assert_eq!(prepared.custom_frame.camera_pos, eye.to_array());
                    }
                }
            }
        }
    }

    #[test]
    fn absolute_jitter_keeps_gpu_shadow_and_cluster_camera_inputs_unjittered() {
        let projection = Mat4::perspective_rh_zo(1., 64. / 48., 0.1, 30.).unwrap();
        let view = Mat4::IDENTITY;
        let mesh = Arc::new(tria_geometry::MeshData::cuboid(0.8, 0.8, 0.8).unwrap());
        let m = Arc::new(Material::default());
        let node = tria_scene::Scene::new()
            .add_root(tria_scene::Node::new("shadow caster"))
            .unwrap();
        for separate in [false, true] {
            let mut f = if separate {
                Frame::new_with_camera(view, projection, Vec3::ZERO)
            } else {
                Frame::new(projection, Vec3::ZERO)
            };
            f.csm = Some(tria_render::CsmSettings {
                cascade_count: 4,
                resolution: 64,
                ..Default::default()
            });
            f.lights.points.push(tria_render::PointLight {
                position: Vec3::new(0., 0., -1.),
                color: [1.; 3],
                intensity: 2.,
                range: 8.,
            });
            f.draws.push(
                Draw::new(
                    node,
                    mesh.clone(),
                    m.clone(),
                    Mat4::from_translation(-Vec3::Z * 3.),
                )
                .unwrap(),
            );
            let prep = |frame: &Frame| Prepared::new(frame, 64, 64, 48, true, true, false).unwrap();
            let before = prep(&f);
            assert_eq!(before.cascade_count, if separate { 4 } else { 1 });
            assert_eq!(before.globals.cluster_params[3], u32::from(separate));
            let expected_proj = if separate { projection } else { Mat4::IDENTITY };
            assert_eq!(before.advanced_uniform.projection, mat4_cols(expected_proj));
            f.apply_subpixel_jitter([0.02, -0.03]).unwrap();
            let first = prep(&f);
            assert_ne!(first.globals.view_proj, before.globals.view_proj);
            assert_eq!(first.globals.view_proj, mat4_cols(f.view_projection));
            assert_eq!(first.cascade_count, before.cascade_count);
            assert_eq!(
                bytemuck::bytes_of(&first.csm),
                bytemuck::bytes_of(&before.csm)
            );
            assert_eq!(
                first.globals.cluster_params[..3],
                before.globals.cluster_params[..3]
            );
            assert_eq!(
                first.globals.cluster_params[3],
                if separate { 2 } else { 0 }
            );
            assert!(before.cluster_query_rows.is_none());
            let expected_rows = separate.then(|| {
                [0, 1, 3].map(|r| std::array::from_fn(|c| projection.elements[r + 4 * c]))
            });
            assert_eq!(first.cluster_query_rows, expected_rows);
            assert_eq!(first.cluster_cells, before.cluster_cells);
            assert_eq!(first.cluster_indices, before.cluster_indices);
            assert_eq!(
                first.advanced_uniform.inv_view_proj,
                before.advanced_uniform.inv_view_proj
            );
            assert_eq!(
                first.advanced_uniform.projection,
                before.advanced_uniform.projection
            );
            assert_eq!(
                first.advanced_uniform.inv_projection,
                before.advanced_uniform.inv_projection
            );
            assert_eq!(
                first.advanced_uniform.prev_view_proj,
                before.advanced_uniform.prev_view_proj
            );
            assert_eq!(
                first.advanced_uniform.camera_pos_near,
                before.advanced_uniform.camera_pos_near
            );
            assert_eq!(
                first.advanced_uniform.sun_dir_far,
                before.advanced_uniform.sun_dir_far
            );
            f.apply_subpixel_jitter([0.02, -0.03]).unwrap();
            assert_eq!(prep(&f).globals.view_proj, first.globals.view_proj);
            f.apply_subpixel_jitter([0., 0.]).unwrap();
            let restored = prep(&f);
            assert!(restored.cluster_query_rows.is_none());
            assert_eq!(restored.cluster_cells, before.cluster_cells);
            assert_eq!(restored.cluster_indices, before.cluster_indices);
            assert_eq!(
                bytemuck::bytes_of(&restored.globals),
                bytemuck::bytes_of(&before.globals)
            );
            assert_eq!(
                bytemuck::bytes_of(&restored.csm),
                bytemuck::bytes_of(&before.csm)
            );
            assert_eq!(
                bytemuck::bytes_of(&restored.advanced_uniform),
                bytemuck::bytes_of(&before.advanced_uniform)
            );
        }
    }

    #[test]
    fn r65_stable_cluster_query_admission_and_reset() {
        let mut projection = Mat4::perspective_rh_zo(1.0, 1.25, 0.1, 20.0).unwrap();
        // The canonical off-axis projection terms are retained in the stable rows.
        projection.elements[8] = 0.125;
        projection.elements[9] = -0.25;
        let view = Mat4::from_translation(Vec3::new(-0.5, 0.25, -1.0));
        let mut frame = Frame::new_with_camera(view, projection, Vec3::ZERO);
        frame.lights.points.push(tria_render::PointLight {
            position: Vec3::new(0.0, 0.0, -2.0),
            range: 0.75,
            intensity: 1.0,
            color: [1.0; 3],
        });
        let prep = |f: &Frame| Prepared::new(f, 64, 257, 257, true, true, false).unwrap();
        let before = prep(&frame);
        assert_eq!(before.globals.cluster_params[3], 1);
        assert!(before.cluster_query_rows.is_none());
        frame.apply_subpixel_jitter([0.003, -0.002]).unwrap();
        let jittered = prep(&frame);
        assert_eq!(jittered.globals.cluster_params[3], 2);
        let vp = projection.mul_mat4(view);
        assert_eq!(
            jittered.cluster_query_rows.unwrap(),
            [0, 1, 3].map(|r| std::array::from_fn(|c| vp.elements[r + 4 * c]))
        );
        assert_eq!(jittered.cluster_cells, before.cluster_cells);
        assert_eq!(jittered.cluster_indices, before.cluster_indices);

        // An edited public VP/projection cannot certify mode 2, even if the
        // finite frame is valid as an ordinary render. All lights are safer.
        let mut mismatched = frame.clone();
        mismatched.view_projection = Mat4::IDENTITY;
        let fallback = prep(&mismatched);
        assert_eq!(fallback.globals.cluster_params[3], 0);
        assert!(fallback.cluster_query_rows.is_none());

        let mut unusual = projection;
        unusual.elements[1] = 0.125;
        let mut custom = Frame::new_with_camera(view, unusual, Vec3::ZERO);
        custom.lights.points = frame.lights.points.clone();
        assert!(extract_perspective_params(unusual).is_some());
        custom.apply_subpixel_jitter([0.003, -0.002]).unwrap();
        let fallback = prep(&custom);
        assert_eq!(fallback.globals.cluster_params[3], 0);
        assert!(fallback.cluster_query_rows.is_none());

        frame.apply_subpixel_jitter([0.0; 2]).unwrap();
        let after = prep(&frame);
        assert_eq!(after.globals.cluster_params, before.globals.cluster_params);
        assert!(after.cluster_query_rows.is_none());
        assert_eq!(after.cluster_cells, before.cluster_cells);
        assert_eq!(after.cluster_indices, before.cluster_indices);
    }

    #[test]
    fn overhead_and_oblique_suns_cover_every_corner() {
        let bounds = Aabb::new(Vec3::new(-2.0, -3.0, -1.0), Vec3::new(7.0, 4.0, 2.0)).unwrap();
        for sun in [Vec3::Y, -Vec3::Y, Vec3::ONE.try_normalize().unwrap()] {
            let camera = shadow_projection(bounds, sun).unwrap();
            for x in [-2.0, 7.0] {
                for y in [-3.0, 4.0] {
                    for z in [-1.0, 2.0] {
                        let p = camera.transform_point(Vec3::new(x, y, z)).unwrap();
                        assert!(p.x.abs() <= 1.0 && p.y.abs() <= 1.0 && (0.0..=1.0).contains(&p.z));
                    }
                }
            }
        }
    }

    #[test]
    fn culling_does_not_move_the_shadow_map() {
        let mut stage = tria_render::Stage::default();
        let mesh = tria_geometry::MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(Material::default());
        for x in [0.0, 60.0] {
            let mut node = tria_scene::Node::new("box");
            node.transform_mut().set_translation(Vec3::X * x);
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, mesh, material).unwrap();
        }
        let view = Mat4::look_at_rh(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y).unwrap();
        let ortho = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.1, 20.0).unwrap();
        for csm in [Some(tria_render::CsmSettings::default()), None] {
            stage.csm = csm;
            let shadow = |cull| {
                let eye = Vec3::Z * 5.0;
                let frame = stage.extract_with_camera(view, ortho, eye, cull).unwrap();
                let data = Prepared::new(&frame, 256, 64, 64, true, true, false).unwrap();
                (frame.draws.len(), data.csm.light_vp[0])
            };
            let (culled, full) = (shadow(true), shadow(false));
            assert_eq!((culled.0, full.0), (1, 2));
            assert_eq!(culled.1, full.1);
        }
    }

    #[test]
    fn material_pack_uses_large_finite_ior_for_legacy_zero_only() {
        for (authored, effective) in [
            (0.0, 1.0e10),
            (-0.0, 1.0e10),
            (1.0, 1.0),
            (1.5, 1.5),
            (2.42, 2.42),
            (f32::MAX, f32::MAX),
        ] {
            let material = Material {
                ior: authored,
                ..Default::default()
            };
            assert_eq!(pack_material(&material).clearcoat_ior_trans[2], effective);
            assert_eq!(material.ior.to_bits(), authored.to_bits());
        }
    }

    #[test]
    fn coverage_pack_distinguishes_optical_only_from_alpha_blend() {
        for (transmission, blend, alpha, cutoff, packed, sorted) in [
            (0.0, false, 1.0, None, 0.0, false),
            (0.8, false, 1.0, None, -2.0, true),
            (0.0, true, 1.0, None, -1.0, true),
            (0.8, true, 1.0, None, -1.0, true),
            (0.8, false, 0.25, None, -1.0, true),
            (0.8, true, 0.25, Some(0.5), 0.5, false),
            (0.8, false, 1.0, Some(2.0), 2.0, false),
        ] {
            let material = Material {
                transmission,
                blend,
                base_color: [1., 1., 1., alpha],
                alpha_cutoff: cutoff,
                ..Default::default()
            };
            assert_eq!(material.transparent(), sorted);
            assert_eq!(pack_material(&material).emissive_cutoff[3], packed);
            assert_eq!(material.fully_masked(), cutoff == Some(2.0));
        }
    }

    #[test]
    fn flat_mask_proof_is_per_draw_and_preserves_shared_texture_batch_and_layout() {
        use tria_geometry::{MeshData, Vertex};
        use tria_render::{CompressedFormat, CompressedMip, LineStyle, Texture};
        use tria_scene::{Node, Scene};

        let vertex = |x| Vertex {
            position: Vec3::new(x, 0., 0.5),
            normal: Vec3::Z,
            uv: [0.; 2],
        };
        let mesh = MeshData::from_lines(vec![vertex(-0.1), vertex(0.1)], vec![0, 1]).unwrap();
        let mesh_with = |alpha: [f32; 2]| {
            let mut mesh = mesh.clone();
            mesh.set_colors(Some(alpha.map(|a| [1., 1., 1., a]).to_vec()))
                .unwrap();
            Arc::new(mesh)
        };
        let uniform = mesh_with([0.1; 2]);
        let varied = mesh_with([0.1, 0.2]);
        let negative = mesh_with([-0.1; 2]);
        let zero = mesh_with([0.; 2]);
        let texture = Arc::new(Texture::new(2, 1, vec![255, 64, 0, 17, 64, 255, 0, 17]).unwrap());
        let varied_tex =
            Arc::new(Texture::new(2, 1, vec![255, 64, 0, 17, 64, 255, 0, 18]).unwrap());
        let compressed = Arc::new(
            Texture::from_compressed(
                4,
                4,
                CompressedFormat::Bc7RgbaUnorm,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap(),
        );
        let effective = (0.1_f32 * 0.1) * (17.0_f32 / 255.0);
        let mat = Material {
            base_color: [1., 1., 1., 0.1],
            texture: Some(texture.clone()),
            line: Some(LineStyle {
                width: 5.,
                ..Default::default()
            }),
            ..Default::default()
        };
        let mut scene = Scene::new();
        let mut add = |mesh: Arc<MeshData>, material: Material, x: f32| {
            Draw::new(
                scene.add_root(Node::new("flat mask")).unwrap(),
                mesh,
                Arc::new(material),
                Mat4::from_translation(Vec3::new(x, 0., 0.)),
            )
            .unwrap()
        };
        let mask = |cutoff| Material {
            alpha_cutoff: Some(cutoff),
            ..mat.clone()
        };
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        for (i, (mesh, cutoff, expected)) in [
            (uniform.clone(), effective, FLAT_MASK_PASS),
            (uniform.clone(), effective.next_up(), FLAT_MASK_REJECT),
            (varied.clone(), effective, effective),
            (zero.clone(), 0., FLAT_MASK_PASS),
            (zero, 0.01, FLAT_MASK_REJECT),
        ]
        .into_iter()
        .enumerate()
        {
            let d = add(mesh, mask(cutoff), -0.8 + i as f32 * 0.4);
            assert_eq!(flat_mask_cutoff(&d, cutoff), expected);
            frame.draws.push(d);
        }
        for full in [true, false] {
            let prepared = Prepared::new(&frame, 64, 64, 64, true, full, false).unwrap();
            assert_eq!(prepared.flat_batches.len(), 1);
            assert_eq!(prepared.flat_batches[0].range, 0..30);
            assert_eq!(prepared.flat_vertices.len(), 30);
            assert_eq!(prepared.stats.instances, 5);
            assert_eq!(prepared.stats.triangles, 10);
            for (vertices, expected) in prepared.flat_vertices.as_chunks::<6>().0.iter().zip([
                FLAT_MASK_PASS,
                FLAT_MASK_REJECT,
                effective,
                FLAT_MASK_PASS,
                FLAT_MASK_REJECT,
            ]) {
                assert!(vertices.iter().all(|v| v.emissive_cutoff[3] == expected));
            }
        }
        // Unknown texels, compressed data, negative authored alpha, and non-MASK
        // packing stay on precisely their original shader path.
        for (mesh, material, fallback) in [
            (
                uniform.clone(),
                Material {
                    texture: Some(varied_tex),
                    ..mask(effective)
                },
                effective,
            ),
            (
                uniform.clone(),
                Material {
                    texture: Some(compressed),
                    ..mask(effective)
                },
                effective,
            ),
            (negative, mask(effective), effective),
            (uniform.clone(), mat.clone(), -1.),
            (
                uniform.clone(),
                Material {
                    base_color: [1.; 4],
                    ..mat.clone()
                },
                0.,
            ),
            (
                uniform.clone(),
                Material {
                    base_color: [1.; 4],
                    transmission: 0.5,
                    ..mat.clone()
                },
                -2.,
            ),
            (
                uniform.clone(),
                Material {
                    texture: None,
                    alpha_cutoff: Some(0.005),
                    ..mat.clone()
                },
                FLAT_MASK_PASS,
            ),
            (
                Arc::new(mesh),
                Material {
                    texture: None,
                    alpha_cutoff: Some(0.1),
                    ..mat
                },
                FLAT_MASK_PASS,
            ),
        ] {
            let packed = pack_material(&material).emissive_cutoff[3];
            let d = add(mesh, material, 0.);
            assert_eq!(flat_mask_cutoff(&d, packed), fallback);
        }
        assert_eq!(size_of::<FlatVertexGpu>(), 56);
    }

    #[test]
    fn explicit_zero_raw_mask_has_a_distinct_color_row_without_changing_triangle_rows() {
        use tria_geometry::{MeshData, Vertex};
        use tria_scene::{Node, Scene};
        let vertex = |x| Vertex {
            position: Vec3::new(x, 0., 0.5),
            normal: Vec3::Z,
            uv: [0.; 2],
        };
        let meshes = [
            Arc::new(MeshData::plane(1., 1.).unwrap()),
            Arc::new(MeshData::from_lines(vec![vertex(-0.5), vertex(0.5)], vec![0, 1]).unwrap()),
            Arc::new(MeshData::from_points(vec![vertex(0.)], vec![0]).unwrap()),
        ];
        let mut scene = Scene::new();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        for mesh in meshes {
            for alpha_cutoff in [None, Some(0.)] {
                let node = scene.add_root(Node::new("coverage")).unwrap();
                frame.draws.push(
                    Draw::new(
                        node,
                        mesh.clone(),
                        Arc::new(Material {
                            alpha_cutoff,
                            ..Default::default()
                        }),
                        Mat4::IDENTITY,
                    )
                    .unwrap(),
                );
            }
        }
        for full_tier in [true, false] {
            let prepared = Prepared::new(&frame, 64, 64, 64, true, full_tier, false).unwrap();
            let rows = |batches: &[Batch]| {
                let mut rows = batches
                    .iter()
                    .flat_map(|batch| batch.range.clone())
                    .map(|index| {
                        let record = &prepared.draw_records[index as usize];
                        let mat = &prepared.materials[record.meta[0] as usize];
                        assert_eq!(mat.emissive_cutoff[3], 0.);
                        (mat.flags[3], record.meta[0])
                    })
                    .collect::<Vec<_>>();
                rows.sort_unstable();
                rows
            };
            let tri = rows(&prepared.batches);
            let lines = rows(&prepared.line_batches);
            let points = rows(&prepared.point_batches);
            assert_eq!(tri.len(), 2);
            assert_eq!(tri[0].0, 0);
            assert_eq!(tri[0], tri[1]);
            for (raw, marker) in [(lines, 1), (points, 3)] {
                assert_eq!(raw.len(), 2);
                assert_eq!([raw[0].0, raw[1].0], [0, marker]);
                assert_ne!(raw[0].1, raw[1].1);
                assert_eq!(raw[0].1, tri[0].1);
            }
        }
    }

    #[test]
    fn raw_blend_joins_stable_transparent_order_without_mask_markers() {
        use tria_geometry::{MeshData, Vertex};
        use tria_render::LineStyle;
        use tria_scene::{Node, Scene};

        let vertex = |x| Vertex {
            position: Vec3::new(x, 0., 0.),
            normal: Vec3::Z,
            uv: [0.; 2],
        };
        let line = Arc::new(
            MeshData::from_lines(vec![vertex(-0.125), vertex(0.125)], vec![0, 1])
                .unwrap()
                .with_colors(vec![[1., 1., 1., 0.2], [1., 1., 1., 0.8]])
                .unwrap(),
        );
        let point = Arc::new(MeshData::from_points(vec![vertex(0.)], vec![0]).unwrap());
        let tri = Arc::new(MeshData::plane(0.25, 0.25).unwrap());
        let opaque = Arc::new(Material::default());
        let blend = Arc::new(Material {
            blend: true,
            base_color: [1., 1., 1., 0.5],
            ..Default::default()
        });
        let styled = Arc::new(Material {
            line: Some(LineStyle {
                width: 8.,
                ..Default::default()
            }),
            ..(*blend).clone()
        });
        let mask = Arc::new(Material {
            alpha_cutoff: Some(0.),
            ..Default::default()
        });
        let optical = Arc::new(Material {
            transmission: 0.5,
            ..Default::default()
        });

        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        let mut scene = Scene::new();
        let mut draw = |mesh: &Arc<MeshData>, mat: &Arc<Material>, z| {
            Draw::new(
                scene.add_root(Node::new("raw blend order")).unwrap(),
                mesh.clone(),
                mat.clone(),
                Mat4::from_translation(Vec3::Z * z),
            )
            .unwrap()
        };
        // Deliberately interleave different topologies. At z=.4 the three
        // equal distances keep their original input order.
        frame.draws.push(draw(&point, &blend, 0.8));
        frame
            .draws
            .push(draw(&line, &blend, 0.2).with_selected(true));
        frame
            .draws
            .push(draw(&tri, &blend, 0.4).with_selected(true));
        frame.draws.push(draw(&point, &blend, 0.4));
        frame.draws.push(draw(&line, &blend, 0.4));
        frame.draws.push(draw(&line, &styled, 0.5));
        frame.draws.push(draw(&line, &opaque, 0.1));
        frame.draws.push(draw(&line, &mask, 0.3));
        // Optical transmission alone is intentionally not raw alpha BLEND.
        frame.draws.push(draw(&line, &optical, 0.6));
        frame.draws.push(draw(&point, &opaque, 0.1));
        frame.draws.push(draw(&point, &mask, 0.3));

        for full_tier in [true, false] {
            let prepared = Prepared::new(&frame, 0, 64, 64, true, full_tier, false).unwrap();
            let mut sorted = Vec::new();
            for batch in prepared.batches.iter().filter(|b| b.transparent) {
                if batch.flat {
                    sorted.push((batch.key.topology, true, None));
                    continue;
                }
                assert_eq!(batch.range.end - batch.range.start, 1);
                let record = &prepared.draw_records[batch.range.start as usize];
                let material = &prepared.materials[record.meta[0] as usize];
                assert_eq!(record.morph_meta[3], 0);
                assert_eq!(material.flags[3], 0);
                assert_eq!(material.emissive_cutoff[3], -1.);
                sorted.push((batch.key.topology, false, Some(record.model[3][2])));
            }
            assert_eq!(
                sorted,
                [
                    (Topology::LineList, false, Some(0.2)),
                    (Topology::TriangleList, false, Some(0.4)),
                    (Topology::PointList, false, Some(0.4)),
                    (Topology::LineList, false, Some(0.4)),
                    (Topology::LineList, true, None),
                    (Topology::PointList, false, Some(0.8)),
                ]
            );
            let rows = |batches: &[Batch]| {
                batches
                    .iter()
                    .flat_map(|batch| {
                        assert!(!batch.transparent);
                        batch.range.clone()
                    })
                    .map(|index| {
                        let record = &prepared.draw_records[index as usize];
                        let material = &prepared.materials[record.meta[0] as usize];
                        (
                            record.model[3][2],
                            material.flags[3],
                            record.morph_meta[3],
                            material.emissive_cutoff[3],
                        )
                    })
                    .collect::<Vec<_>>()
            };
            assert_eq!(
                rows(&prepared.line_batches),
                [(0.1, 0, 0, 0.), (0.3, 2, 1, 0.), (0.6, 0, 0, -2.)]
            );
            assert_eq!(
                rows(&prepared.point_batches),
                [(0.1, 0, 0, 0.), (0.3, 3, 0, 0.)]
            );
            // Raw selected lines are not outlined; the ordinary selected
            // triangle retains its original record and blend material.
            assert_eq!(prepared.selected_batches.len(), 1);
            assert_eq!(rows(&prepared.selected_batches), [(0.4, 0, 0, -1.)]);
            assert!(prepared.caster_batches.is_empty());
            assert_eq!(prepared.stats.instances, 11);
        }
    }

    #[test]
    fn raw_mask_line_buffer_runs_preserve_original_group_order() {
        use tria_geometry::{MeshData, Vertex};
        use tria_scene::{Node, Scene};
        let vertex = |x| Vertex {
            position: Vec3::new(x, 0., 0.5),
            normal: Vec3::Z,
            uv: [0.; 2],
        };
        let mesh = Arc::new(
            MeshData::from_lines(vec![vertex(-0.5), vertex(0.5)], vec![0, 1])
                .unwrap()
                .with_colors(vec![[1., 1., 1., 0.2], [1., 1., 1., 0.8]])
                .unwrap(),
        );
        let mut scene = Scene::new();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        for (i, alpha_cutoff) in [None, Some(0.5), None, Some(0.7), Some(0.)]
            .into_iter()
            .enumerate()
        {
            let node = scene.add_root(Node::new("interleaved raw lines")).unwrap();
            frame.draws.push(
                Draw::new(
                    node,
                    mesh.clone(),
                    Arc::new(Material {
                        alpha_cutoff,
                        ..Default::default()
                    }),
                    Mat4::from_translation(Vec3::X * (i as f32 * 0.01)),
                )
                .unwrap(),
            );
        }
        for full_tier in [true, false] {
            let prepared = Prepared::new(&frame, 64, 64, 64, true, full_tier, false).unwrap();
            assert_eq!(prepared.line_batches.len(), 4);
            let runs = prepared
                .line_batches
                .iter()
                .map(|batch| {
                    (
                        batch.range.clone(),
                        batch.uses_raw_mask_lines(&prepared.draw_records),
                    )
                })
                .collect::<Vec<_>>();
            assert_eq!(
                runs,
                vec![(0..1, false), (1..2, true), (2..3, false), (3..5, true)]
            );
            for (i, row) in prepared.draw_records.iter().enumerate() {
                assert_eq!(row.model, mat4_cols(frame.draws[i].model));
                assert_eq!(
                    row.morph_meta[3],
                    u32::from(frame.draws[i].material.alpha_cutoff.is_some())
                );
                assert_eq!(
                    prepared.materials[row.meta[0] as usize].flags[3],
                    2 * row.morph_meta[3]
                );
            }
        }
    }

    #[test]
    fn explicit_mask_uses_only_proven_constant_decoded_texture_alpha() {
        use tria_render::{CompressedFormat, CompressedMip, Texture};
        let uniform = Arc::new(Texture::new(2, 1, vec![255, 0, 0, 128, 0, 255, 0, 128]).unwrap());
        let varying = Arc::new(Texture::new(2, 1, vec![255, 0, 0, 127, 0, 255, 0, 128]).unwrap());
        let compressed = Arc::new(
            Texture::from_compressed(
                4,
                4,
                CompressedFormat::Bc7RgbaUnorm,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap(),
        );
        let expected = 128.0_f32 / 255.0;
        let equal = pack_material(&Material {
            alpha_cutoff: Some(expected),
            texture: Some(uniform.clone()),
            ..Default::default()
        });
        assert_eq!(equal.flags[2], 1);
        assert_eq!(equal.anisotropy[3].to_bits(), expected.to_bits());
        for mat in [
            Material {
                texture: Some(uniform.clone()),
                blend: true,
                ..Default::default()
            },
            Material {
                texture: Some(uniform),
                ..Default::default()
            },
            Material {
                alpha_cutoff: Some(expected),
                texture: Some(varying),
                ..Default::default()
            },
            Material {
                alpha_cutoff: Some(expected),
                texture: Some(compressed),
                ..Default::default()
            },
            Material {
                alpha_cutoff: Some(expected),
                ..Default::default()
            },
        ] {
            let packed = pack_material(&mat);
            assert_eq!(packed.flags[2], 0);
            assert_eq!(packed.anisotropy[3].to_bits(), 0.0_f32.to_bits());
        }
    }

    #[test]
    fn fully_masked_draws_make_no_gpu_records_even_for_shadows_or_selection() {
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        frame.post_process.outline_width = 2.0;
        let node = tria_scene::Scene::new()
            .add_root(tria_scene::Node::new("peer"))
            .unwrap();
        let mesh = std::sync::Arc::new(tria_geometry::MeshData::plane(1.2, 1.2).unwrap());
        let peer = Draw::new(
            node,
            mesh,
            std::sync::Arc::new(Material::default()),
            Mat4::from_translation(Vec3::Z * 0.7),
        )
        .unwrap();
        frame.draws.push(peer.clone());
        let prepare = |frame: &Frame| Prepared::new(frame, 64, 32, 32, true, true, false).unwrap();
        let baseline = prepare(&frame);
        assert_eq!(baseline.stats.instances, 1);
        for cutoff in [1.0_f32.next_up(), 2.0] {
            let mut masked = frame.clone();
            let mut hidden = peer.clone().with_selected(true);
            hidden.material = std::sync::Arc::new(Material {
                alpha_cutoff: Some(cutoff),
                ..Default::default()
            });
            hidden
                .set_model(Mat4::from_translation(Vec3::Z * 0.2))
                .unwrap();
            masked.draws.push(hidden.clone());
            masked.shadow_casters.push(hidden);
            let prepared = prepare(&masked);
            assert_eq!(prepared.stats.instances, baseline.stats.instances);
            assert_eq!(prepared.stats.triangles, baseline.stats.triangles);
            assert_eq!(prepared.draw_records.len(), baseline.draw_records.len());
            assert_eq!(prepared.materials.len(), baseline.materials.len());
            assert_eq!(prepared.csm.light_vp, baseline.csm.light_vp);
            assert!(prepared.caster_batches.is_empty());
            assert!(prepared.selected_batches.is_empty());
        }
    }

    #[test]
    fn constant_mask_flag_belongs_to_draw_not_shared_material() {
        use tria_geometry::MeshData;
        use tria_scene::{Node, Scene};
        let mut scene = Scene::new();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        let mask = Arc::new(Material {
            alpha_cutoff: Some(0.5),
            ..Default::default()
        });
        let ordinary = Arc::new(Material::default());
        let plain = MeshData::plane(1., 1.).unwrap();
        let count = plain.vertices().len();
        let mut uniform = plain.clone();
        uniform
            .set_colors(Some(vec![[1., 0., 0., 0.5]; count]))
            .unwrap();
        let mut varying = uniform.clone();
        let mut colors = varying.colors().unwrap().to_vec();
        colors[0][3] = 0.5_f32.next_up();
        varying.set_colors(Some(colors)).unwrap();
        for (i, (mesh, material)) in [
            (plain, mask.clone()),
            (uniform.clone(), mask.clone()),
            (varying, mask),
            (uniform, ordinary),
        ]
        .into_iter()
        .enumerate()
        {
            frame.draws.push(
                Draw::new(
                    scene.add_root(Node::new("mask flag")).unwrap(),
                    Arc::new(mesh),
                    material,
                    Mat4::from_translation(Vec3::new(i as f32, 0., 0.5)),
                )
                .unwrap(),
            );
        }
        let data = Prepared::new(&frame, 64, 32, 32, true, true, false).unwrap();
        assert_eq!(data.draw_records.len(), 4);
        let mut mask_index = None;
        for row in &data.draw_records {
            let i = row.model[3][0] as usize;
            assert_eq!(row.morph_meta, [0, count as u32, u32::from(i < 2), 0]);
            if i < 3 {
                assert_eq!(
                    row.meta[0],
                    *mask_index.get_or_insert(row.meta[0]),
                    "shared material rows must not encode per-mesh alpha proof"
                );
            }
        }
    }

    #[test]
    fn custom_and_splat_vertex_records_match_expected_sizes() {
        assert_eq!(size_of::<CustomInstance>(), 112);
        assert_eq!(size_of::<SplatInstanceGpu>(), 48);
        assert_eq!(size_of::<ParticleInstanceGpu>(), 32);
        assert_eq!(size_of::<DebugLineVertexGpu>(), 28);
        assert_eq!(size_of::<FlatVertexGpu>(), 56);
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r47_material_memo_tests.rs"]
mod r47_material_memo_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r80_splat_sort_tests.rs"]
mod r80_splat_sort_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r82_raw_splat_quaternion_tests.rs"]
mod r82_raw_splat_quaternion_tests;
