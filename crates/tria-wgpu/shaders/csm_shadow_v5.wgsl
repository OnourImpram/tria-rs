// Tria.rs v1.0.0 4-Cascade CSM Depth + GPU Morphs + GPU Skinning + Alpha-Cutout WGSL Shader

struct CsmUniform {
    light_vp: array<mat4x4<f32>, 4>,
    split_depths: vec4<f32>,
    bias_params: vec4<f32>,
    texel_sizes: vec4<f32>,
    // Point and spot light shadows. Spots use one view, points six.
    local_vp: array<mat4x4<f32>, 16>,
    local_info: array<vec4<f32>, 16>, // texel size at distance 1, bias, 0, 0
    local_params: vec4<f32>,          // rcp_res, first layer, 0, 0
};

struct DrawRecord {
    model: mat4x4<f32>,
    normal: mat4x4<f32>,
    draw_info: vec4<u32>,  // material_index, skin_offset, skin_count, morph_weight_offset
    morph_meta: vec4<u32>, // morph_target_count, vertex_count, constant_mask_vertex_alpha, 0
};

struct PhysicalMaterial {
    base_color: vec4<f32>,
    emissive_cutoff: vec4<f32>,
    pbr_params: vec4<f32>,
    clearcoat_ior_trans: vec4<f32>,
    sheen_color_rough: vec4<f32>,
    iridescence_params: vec4<f32>,
    flags: vec4<u32>, // z: constant decoded MASK texture alpha proof
    uv_base: vec4<f32>,
    uv_normal: vec4<f32>,
    uv_mr: vec4<f32>,
    uv_ao: vec4<f32>,
    uv_emissive: vec4<f32>,
    uv_rot0: vec4<f32>,
    uv_rot1: vec4<f32>,
    anisotropy: vec4<f32>, // w: exact mask texture alpha
};

// === TRIA_BINDINGS_BEGIN ===
@group(0) @binding(0) var<uniform> u_csm: CsmUniform;
@group(0) @binding(1) var<uniform> u_cascade: vec4<u32>;
@group(0) @binding(2) var<storage, read> draw_records: array<DrawRecord>;
@group(0) @binding(3) var<storage, read> materials: array<PhysicalMaterial>;
@group(0) @binding(4) var<storage, read> skin_matrices: array<mat4x4<f32>>;
@group(0) @binding(5) var<storage, read> morph_weights: array<f32>;

@group(1) @binding(0) var<storage, read> morph_deltas: array<vec4<f32>>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;

fn fetch_draw_record(idx: u32) -> DrawRecord { return draw_records[idx]; }
fn fetch_material(idx: u32) -> PhysicalMaterial { return materials[idx]; }
fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> { return skin_matrices[idx]; }
fn fetch_morph_weight(idx: u32) -> f32 { return morph_weights[idx]; }
fn fetch_morph_delta(idx: u32) -> vec4<f32> { return morph_deltas[idx]; }
// === TRIA_BINDINGS_END ===

struct VertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(3) tangent: vec4<f32>,
    @location(4) color: vec4<f32>,
    @location(5) joints: vec4<u32>,
    @location(6) weights: vec4<f32>,
    @location(7) uv1: vec2<f32>,
    @location(8) draw_id: u32,
};

struct ShadowOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) alpha_mul: f32,
    @location(2) @interpolate(flat) alpha_cutoff: f32,
    // Component x is the exact decoded texture alpha if proved. Component y
    // is the exact complete alpha when vertex alpha is also constant. A
    // negative component leaves the original sampled/interpolated path.
    @location(3) @interpolate(flat) mask_alpha: vec2<f32>,
};

fn apply_uv_xform(uv: vec2<f32>, off_scale: vec4<f32>, rot: f32) -> vec2<f32> {
    let s = sin(rot);
    let c = cos(rot);
    let sx = uv.x * off_scale.z;
    let sy = uv.y * off_scale.w;
    return vec2<f32>(sx * c - sy * s + off_scale.x, sx * s + sy * c + off_scale.y);
}

@vertex
fn vs_csm_depth(@builtin(vertex_index) vid: u32, v: VertexIn) -> ShadowOut {
    let rec = fetch_draw_record(v.draw_id);
    let mat = fetch_material(rec.draw_info.x);
    var pos = v.position;

    let morph_count = rec.morph_meta.x;
    let vert_count = rec.morph_meta.y;
    let mw_offset = rec.draw_info.w;
    for (var t: u32 = 0u; t < morph_count; t = t + 1u) {
        let w = fetch_morph_weight(mw_offset + t);
        // Culling includes every nonzero weight; the delta scale is unbounded.
        if (w != 0.0) {
            let idx = (t * vert_count + vid) * 3u;
            pos = pos + fetch_morph_delta(idx).xyz * w;
        }
    }

    let skin_offset = rec.draw_info.y;
    let skin_count = rec.draw_info.z;
    if (skin_count > 0u) {
        let w = v.weights;
        let w_sum = w.x + w.y + w.z + w.w;
        if (w_sum > 1e-5) {
            let nw = w / w_sum;
            let max_j = skin_count - 1u;
            let m0 = fetch_skin_matrix(skin_offset + min(v.joints.x, max_j));
            let m1 = fetch_skin_matrix(skin_offset + min(v.joints.y, max_j));
            let m2 = fetch_skin_matrix(skin_offset + min(v.joints.z, max_j));
            let m3 = fetch_skin_matrix(skin_offset + min(v.joints.w, max_j));
            let skinned = (m0 * vec4<f32>(pos, 1.0)) * nw.x
                + (m1 * vec4<f32>(pos, 1.0)) * nw.y
                + (m2 * vec4<f32>(pos, 1.0)) * nw.z
                + (m3 * vec4<f32>(pos, 1.0)) * nw.w;
            pos = skinned.xyz;
        }
    }

    let world_pos = rec.model * vec4<f32>(pos, 1.0);
    let cascade_idx = min(u_cascade.x, 3u);
    var out: ShadowOut;
    if (u_cascade.x < 4u) {
        out.clip_pos = u_csm.light_vp[cascade_idx] * world_pos;
    } else {
        out.clip_pos = u_csm.local_vp[min(u_cascade.x - 4u, 15u)] * world_pos;
    }
    out.uv = apply_uv_xform(v.uv, mat.uv_base, mat.uv_rot0.x);
    out.alpha_mul = mat.base_color.a * v.color.a;
    out.alpha_cutoff = mat.emissive_cutoff.w;
    let tex_alpha = select(-1.0, mat.anisotropy.w, mat.flags.z != 0u);
    out.mask_alpha = vec2<f32>(
        tex_alpha,
        select(-1.0, (mat.base_color.a * v.color.a) * tex_alpha, tex_alpha >= 0.0 && rec.morph_meta.z != 0u),
    );
    return out;
}

@fragment
fn fs_csm_depth(p: ShadowOut) {
    let dx = dpdx(p.uv);
    let dy = dpdy(p.uv);
    var tex_a = textureSample(t_base_color, s_base_color, p.uv).a;
    if all(dx == vec2<f32>(0.0)) && all(dy == vec2<f32>(0.0)) {
        tex_a = textureSampleLevel(t_base_color, s_base_color, p.uv, 0.0).a;
    }
    var alpha = tex_a * p.alpha_mul;
    if (p.mask_alpha.x >= 0.0) {
        alpha = select(p.mask_alpha.x * p.alpha_mul, p.mask_alpha.y, p.mask_alpha.y >= 0.0);
    }
    if (p.alpha_cutoff >= 0.0 && alpha < p.alpha_cutoff) {
        discard;
    }
}
