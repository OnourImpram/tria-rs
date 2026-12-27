//! Single-source WGSL shader composition for Tier 0 (full WebGPU SSBO) and
//! Tier 1 (WebGL2 / GLES 3.00 `Rgba32Float` 2D-wrapped `textureLoad` data textures).
//!
//! Both tiers share the exact same canonical BRDF, CSM, IBL, skinning, morphing,
//! and post-processing shader bodies from `shaders/*.wgsl` with zero duplicated math.
use std::borrow::Cow;

use crate::{
    gpu_types_v4::POST_V4_WGSL,
    gpu_types_v5::{CLUSTERED_PBR_V5_WGSL, CSM_SHADOW_V5_WGSL},
};

/// Maximum texel width of 2D-wrapped `Rgba32Float` data textures on Tier 1 (`WebGl2Downlevel`).
/// Guaranteed within WebGL2's minimum `MAX_TEXTURE_SIZE = 2048` limit.
pub(crate) const DATA_TEX_WIDTH: u32 = 2048;

/// Hardware capability tier selected for a graphics adapter.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub enum RenderTier {
    /// Full WebGPU / Vulkan / DX12 / Metal tier with read-only storage buffers (SSBOs),
    /// Clustered Forward+, depth-load SSAO, and optional 4x MSAA.
    WebGpuFull,
    /// WebGL2 / GLES 3.00 downlevel tier (`max_storage_buffers_per_shader_stage == 0`),
    /// backed by 2D-wrapped `Rgba32Float` `textureLoad` data textures (`<= 12` fragment
    /// textures, `<= 5` vertex textures, `<= 3` UBOs/stage, `0` storage buffers).
    WebGl2Downlevel,
}

const BINDINGS_BEGIN: &str = "// === TRIA_BINDINGS_BEGIN ===";
const BINDINGS_END: &str = "// === TRIA_BINDINGS_END ===";
const MSAA_BINDINGS_BEGIN: &str = "// === TRIA_MSAA_BINDINGS_BEGIN ===";
const MSAA_BINDINGS_END: &str = "// === TRIA_MSAA_BINDINGS_END ===";
const MSAA_BEGIN: &str = "// === TRIA_MSAA_BEGIN ===";
const MSAA_END: &str = "// === TRIA_MSAA_END ===";

const TIER1_COMMON_HELPERS: &str = r#"
fn tria_texel_coord(idx: u32) -> vec2<i32> {
    return vec2<i32>(i32(idx & 2047u), i32(idx >> 11u));
}

fn tria_lane_f32(v: vec4<f32>, lane: u32) -> f32 {
    if (lane == 0u) {
        return v.x;
    }
    if (lane == 1u) {
        return v.y;
    }
    if (lane == 2u) {
        return v.z;
    }
    return v.w;
}
"#;

const TIER1_PBR_BINDINGS: &str = r#"
@group(0) @binding(0) var<uniform> u_globals: Globals;
@group(0) @binding(1) var<uniform> u_csm: CsmUniform;
@group(0) @binding(2) var t_shadow: texture_depth_2d_array;
@group(0) @binding(3) var s_shadow: sampler_comparison;
@group(0) @binding(4) var<uniform> u_ibl: IblUniform;
@group(0) @binding(5) var t_env: texture_cube<f32>;
@group(0) @binding(6) var t_brdf_lut: texture_2d<f32>;
@group(0) @binding(7) var s_ibl: sampler;
@group(0) @binding(8) var t_lights: texture_2d<f32>;
@group(0) @binding(9) var t_cluster_cells: texture_2d<f32>;
@group(0) @binding(10) var t_cluster_indices: texture_2d<f32>;

@group(1) @binding(0) var t_draw_records: texture_2d<f32>;
@group(1) @binding(1) var t_materials: texture_2d<f32>;
@group(1) @binding(2) var t_skin_matrices: texture_2d<f32>;
@group(1) @binding(3) var t_morph_weights: texture_2d<f32>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;
@group(2) @binding(2) var t_normal: texture_2d<f32>;
@group(2) @binding(3) var s_normal: sampler;
@group(2) @binding(4) var t_mr: texture_2d<f32>;
@group(2) @binding(5) var s_mr: sampler;
@group(2) @binding(6) var t_occlusion: texture_2d<f32>;
@group(2) @binding(7) var s_occlusion: sampler;
@group(2) @binding(8) var t_emissive: texture_2d<f32>;
@group(2) @binding(9) var s_emissive: sampler;

@group(3) @binding(0) var t_morph_deltas: texture_2d<f32>;

fn fetch_draw_record(idx: u32) -> DrawRecord {
    let b = idx * 10u;
    let m0 = textureLoad(t_draw_records, tria_texel_coord(b + 0u), 0);
    let m1 = textureLoad(t_draw_records, tria_texel_coord(b + 1u), 0);
    let m2 = textureLoad(t_draw_records, tria_texel_coord(b + 2u), 0);
    let m3 = textureLoad(t_draw_records, tria_texel_coord(b + 3u), 0);
    let n0 = textureLoad(t_draw_records, tria_texel_coord(b + 4u), 0);
    let n1 = textureLoad(t_draw_records, tria_texel_coord(b + 5u), 0);
    let n2 = textureLoad(t_draw_records, tria_texel_coord(b + 6u), 0);
    let n3 = textureLoad(t_draw_records, tria_texel_coord(b + 7u), 0);
    let info = textureLoad(t_draw_records, tria_texel_coord(b + 8u), 0);
    let morph = textureLoad(t_draw_records, tria_texel_coord(b + 9u), 0);
    return DrawRecord(
        mat4x4<f32>(m0, m1, m2, m3),
        mat4x4<f32>(n0, n1, n2, n3),
        vec4<u32>(info + vec4<f32>(0.5)),
        vec4<u32>(morph + vec4<f32>(0.5)),
    );
}

fn fetch_static_draw_record(idx: u32) -> StaticDrawRecord {
    let b = idx * 10u;
    let m0 = textureLoad(t_draw_records, tria_texel_coord(b + 0u), 0);
    let m1 = textureLoad(t_draw_records, tria_texel_coord(b + 1u), 0);
    let m2 = textureLoad(t_draw_records, tria_texel_coord(b + 2u), 0);
    let m3 = textureLoad(t_draw_records, tria_texel_coord(b + 3u), 0);
    let info = textureLoad(t_draw_records, tria_texel_coord(b + 8u), 0);
    return StaticDrawRecord(mat4x4<f32>(m0, m1, m2, m3), u32(info.x + 0.5));
}

fn fetch_material_base_color(idx: u32) -> vec4<f32> {
    return textureLoad(t_materials, tria_texel_coord(idx * 15u), 0);
}

fn fetch_primitive_material(idx: u32) -> PrimitiveMaterial {
    let b = idx * 15u;
    return PrimitiveMaterial(
        textureLoad(t_materials, tria_texel_coord(b), 0),
        textureLoad(t_materials, tria_texel_coord(b + 1u), 0),
        u32(textureLoad(t_materials, tria_texel_coord(b + 6u), 0).w + 0.5),
    );
}

fn fetch_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    let base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    let emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    let pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    let clearcoat_ior_trans = textureLoad(t_materials, tria_texel_coord(b + 3u), 0);
    let sheen_color_rough = textureLoad(t_materials, tria_texel_coord(b + 4u), 0);
    let iridescence_params = textureLoad(t_materials, tria_texel_coord(b + 5u), 0);
    let flags_f = textureLoad(t_materials, tria_texel_coord(b + 6u), 0);
    let uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0);
    let uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0);
    let uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
    let uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    let uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
    let uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    let uv_rot1 = textureLoad(t_materials, tria_texel_coord(b + 13u), 0);
    let anisotropy = textureLoad(t_materials, tria_texel_coord(b + 14u), 0);
    return PhysicalMaterial(
        base_color,
        emissive_cutoff,
        pbr_params,
        clearcoat_ior_trans,
        sheen_color_rough,
        iridescence_params,
        vec4<u32>(flags_f + vec4<f32>(0.5)),
        uv_base,
        uv_normal,
        uv_mr,
        uv_ao,
        uv_emissive,
        uv_rot0,
        uv_rot1,
        anisotropy,
    );
}

fn fetch_plain_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    var m = plain_material();
    m.base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    m.emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    m.pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    m.flags = vec4<u32>(textureLoad(t_materials, tria_texel_coord(b + 6u), 0) + vec4<f32>(0.5));
    if (tria_base_map) { m.uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0); }
    if (tria_normal_map) { m.uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0); }
    if (tria_surface_maps) {
        m.uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
        m.uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    }
    if (tria_emissive_map) {
        m.uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
        m.uv_rot1.x = textureLoad(t_materials, tria_texel_coord(b + 13u), 0).x;
    }
    if (tria_base_map || tria_normal_map || tria_surface_maps) {
        m.uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    }
    if (tria_mask) { m.anisotropy.w = textureLoad(t_materials, tria_texel_coord(b + 14u), 0).w; }
    return m;
}

fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> {
    let b = idx * 4u;
    return mat4x4<f32>(
        textureLoad(t_skin_matrices, tria_texel_coord(b + 0u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 1u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 2u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_morph_weight(idx: u32) -> f32 {
    let texel = textureLoad(t_morph_weights, tria_texel_coord(idx >> 2u), 0);
    return tria_lane_f32(texel, idx & 3u);
}

fn fetch_morph_delta(idx: u32) -> vec4<f32> {
    return textureLoad(t_morph_deltas, tria_texel_coord(idx), 0);
}

fn fetch_light(idx: u32) -> GpuLight {
    let b = idx * 4u;
    return GpuLight(
        textureLoad(t_lights, tria_texel_coord(b + 0u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 1u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 2u), 0),
        textureLoad(t_lights, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_cluster_cell(idx: u32) -> vec2<u32> {
    let texel = textureLoad(t_cluster_cells, tria_texel_coord(idx >> 1u), 0);
    if ((idx & 1u) == 0u) {
        return vec2<u32>(texel.xy + vec2<f32>(0.5));
    }
    return vec2<u32>(texel.zw + vec2<f32>(0.5));
}

fn fetch_cluster_query_row(cells: u32, row: u32) -> vec4<f32> {
    // Two packed integer cells per texel; the three trailing stable clip
    // rows are raw f32 data and must not pass through integer conversion.
    return textureLoad(t_cluster_cells, tria_texel_coord(((cells + 1u) >> 1u) + row), 0);
}

fn fetch_cluster_index(idx: u32) -> u32 {
    let texel = textureLoad(t_cluster_indices, tria_texel_coord(idx >> 2u), 0);
    return u32(tria_lane_f32(texel, idx & 3u) + 0.5);
}
"#;

const TIER1_CSM_BINDINGS: &str = r#"
@group(0) @binding(0) var<uniform> u_csm: CsmUniform;
@group(0) @binding(1) var<uniform> u_cascade: vec4<u32>;
@group(0) @binding(2) var t_draw_records: texture_2d<f32>;
@group(0) @binding(3) var t_materials: texture_2d<f32>;
@group(0) @binding(4) var t_skin_matrices: texture_2d<f32>;
@group(0) @binding(5) var t_morph_weights: texture_2d<f32>;

@group(1) @binding(0) var t_morph_deltas: texture_2d<f32>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;

fn fetch_draw_record(idx: u32) -> DrawRecord {
    let b = idx * 10u;
    let m0 = textureLoad(t_draw_records, tria_texel_coord(b + 0u), 0);
    let m1 = textureLoad(t_draw_records, tria_texel_coord(b + 1u), 0);
    let m2 = textureLoad(t_draw_records, tria_texel_coord(b + 2u), 0);
    let m3 = textureLoad(t_draw_records, tria_texel_coord(b + 3u), 0);
    let n0 = textureLoad(t_draw_records, tria_texel_coord(b + 4u), 0);
    let n1 = textureLoad(t_draw_records, tria_texel_coord(b + 5u), 0);
    let n2 = textureLoad(t_draw_records, tria_texel_coord(b + 6u), 0);
    let n3 = textureLoad(t_draw_records, tria_texel_coord(b + 7u), 0);
    let info = textureLoad(t_draw_records, tria_texel_coord(b + 8u), 0);
    let morph = textureLoad(t_draw_records, tria_texel_coord(b + 9u), 0);
    return DrawRecord(
        mat4x4<f32>(m0, m1, m2, m3),
        mat4x4<f32>(n0, n1, n2, n3),
        vec4<u32>(info + vec4<f32>(0.5)),
        vec4<u32>(morph + vec4<f32>(0.5)),
    );
}

fn fetch_material(idx: u32) -> PhysicalMaterial {
    let b = idx * 15u;
    let base_color = textureLoad(t_materials, tria_texel_coord(b + 0u), 0);
    let emissive_cutoff = textureLoad(t_materials, tria_texel_coord(b + 1u), 0);
    let pbr_params = textureLoad(t_materials, tria_texel_coord(b + 2u), 0);
    let clearcoat_ior_trans = textureLoad(t_materials, tria_texel_coord(b + 3u), 0);
    let sheen_color_rough = textureLoad(t_materials, tria_texel_coord(b + 4u), 0);
    let iridescence_params = textureLoad(t_materials, tria_texel_coord(b + 5u), 0);
    let flags_f = textureLoad(t_materials, tria_texel_coord(b + 6u), 0);
    let uv_base = textureLoad(t_materials, tria_texel_coord(b + 7u), 0);
    let uv_normal = textureLoad(t_materials, tria_texel_coord(b + 8u), 0);
    let uv_mr = textureLoad(t_materials, tria_texel_coord(b + 9u), 0);
    let uv_ao = textureLoad(t_materials, tria_texel_coord(b + 10u), 0);
    let uv_emissive = textureLoad(t_materials, tria_texel_coord(b + 11u), 0);
    let uv_rot0 = textureLoad(t_materials, tria_texel_coord(b + 12u), 0);
    let uv_rot1 = textureLoad(t_materials, tria_texel_coord(b + 13u), 0);
    let anisotropy = textureLoad(t_materials, tria_texel_coord(b + 14u), 0);
    return PhysicalMaterial(
        base_color,
        emissive_cutoff,
        pbr_params,
        clearcoat_ior_trans,
        sheen_color_rough,
        iridescence_params,
        vec4<u32>(flags_f + vec4<f32>(0.5)),
        uv_base,
        uv_normal,
        uv_mr,
        uv_ao,
        uv_emissive,
        uv_rot0,
        uv_rot1,
        anisotropy,
    );
}

fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> {
    let b = idx * 4u;
    return mat4x4<f32>(
        textureLoad(t_skin_matrices, tria_texel_coord(b + 0u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 1u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 2u), 0),
        textureLoad(t_skin_matrices, tria_texel_coord(b + 3u), 0),
    );
}

fn fetch_morph_weight(idx: u32) -> f32 {
    let texel = textureLoad(t_morph_weights, tria_texel_coord(idx >> 2u), 0);
    return tria_lane_f32(texel, idx & 3u);
}

fn fetch_morph_delta(idx: u32) -> vec4<f32> {
    return textureLoad(t_morph_deltas, tria_texel_coord(idx), 0);
}
"#;

fn replace_marker_block(src: &str, begin: &str, end: &str, replacement: &str) -> String {
    let start = src
        .find(begin)
        .expect("missing shader composer begin marker");
    let end_idx = src.find(end).expect("missing shader composer end marker") + end.len();
    assert!(start < end_idx, "invalid shader composer marker order");
    let mut out = String::with_capacity(src.len() + replacement.len());
    out.push_str(&src[..start]);
    out.push_str(replacement);
    out.push_str(&src[end_idx..]);
    out
}

/// Compose the unified Clustered Forward+ PBR WGSL module for the active [`RenderTier`].
#[must_use]
pub fn compose_pbr_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(CLUSTERED_PBR_V5_WGSL),
        RenderTier::WebGl2Downlevel => {
            let block = format!("{TIER1_COMMON_HELPERS}\n{TIER1_PBR_BINDINGS}");
            Cow::Owned(replace_marker_block(
                CLUSTERED_PBR_V5_WGSL,
                BINDINGS_BEGIN,
                BINDINGS_END,
                &block,
            ))
        }
    }
}

/// Compose the 4-cascade CSM depth WGSL module for the active [`RenderTier`].
#[must_use]
pub fn compose_csm_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(CSM_SHADOW_V5_WGSL),
        RenderTier::WebGl2Downlevel => {
            let block = format!("{TIER1_COMMON_HELPERS}\n{TIER1_CSM_BINDINGS}");
            Cow::Owned(replace_marker_block(
                CSM_SHADOW_V5_WGSL,
                BINDINGS_BEGIN,
                BINDINGS_END,
                &block,
            ))
        }
    }
}

/// Compose the HDR post-processing WGSL module for the active [`RenderTier`].
///
/// [`RenderTier::WebGl2Downlevel`] leaves out only the ambient occlusion entry point that
/// reads a multisampled depth texture, which GLSL ES 3.00 does not have.
#[must_use]
pub fn compose_post_wgsl(tier: RenderTier) -> Cow<'static, str> {
    match tier {
        RenderTier::WebGpuFull => Cow::Borrowed(POST_V4_WGSL),
        RenderTier::WebGl2Downlevel => {
            let without_bindings =
                replace_marker_block(POST_V4_WGSL, MSAA_BINDINGS_BEGIN, MSAA_BINDINGS_END, "");
            Cow::Owned(replace_marker_block(
                &without_bindings,
                MSAA_BEGIN,
                MSAA_END,
                "",
            ))
        }
    }
}
