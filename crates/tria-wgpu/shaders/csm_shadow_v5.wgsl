// Tria.rs v1.0.0 4-Cascade CSM Depth + GPU Morphs + GPU Skinning + Alpha-Cutout WGSL Shader

struct CsmUniform {
    light_vp: array<mat4x4<f32>, 4>,
    split_depths: vec4<f32>,
    bias_params: vec4<f32>,
    texel_sizes: vec4<f32>,
    // Point and spot light shadows. Spots use one view, points six.
    local_vp: array<mat4x4<f32>, 16>,
    local_info: array<vec4<f32>, 16>, // texel size at distance 1, bias, 0, 0
    local_params: vec4<f32>,          // rcp_res, first layer, first copy, 0
    clip_planes: array<vec4<f32>, 6>, // normal, constant. Zeros cut nothing
    clip_cap: vec4<f32>,
    clip_shadows: vec4<f32>,          // 1 if the planes cut shadows, 0, 0, 0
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
@group(0) @binding(2) var<storage, read> draw_records: array<vec4<u32>>;
@group(0) @binding(3) var<storage, read> materials: array<PhysicalMaterial>;
@group(0) @binding(4) var<storage, read> skin_matrices: array<mat4x4<f32>>;
@group(0) @binding(5) var<storage, read> morph_weights: array<f32>;

@group(1) @binding(0) var<storage, read> morph_deltas: array<vec4<f32>>;

@group(2) @binding(0) var t_base_color: texture_2d<f32>;
@group(2) @binding(1) var s_base_color: sampler;

fn draw_vector(at: u32) -> vec4<f32> { return bitcast<vec4<f32>>(draw_records[at]); }
fn fetch_draw_record(idx: u32) -> DrawRecord {
    let copies = first_copy();
    if (idx >= copies) {
        return copy_record(copies, idx);
    }
    let b = idx * 10u;
    return DrawRecord(
        mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u)),
        mat4x4<f32>(draw_vector(b + 4u), draw_vector(b + 5u), draw_vector(b + 6u), draw_vector(b + 7u)),
        draw_records[b + 8u],
        draw_records[b + 9u],
    );
}
fn fetch_material(idx: u32) -> PhysicalMaterial { return materials[idx]; }
fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> { return skin_matrices[idx]; }
fn fetch_morph_weight(idx: u32) -> f32 { return morph_weights[idx]; }
fn fetch_morph_delta(idx: u32) -> vec4<f32> { return morph_deltas[idx]; }
// === TRIA_BINDINGS_END ===

// Draws have ten vectors each. Behind them, from the number in `u_csm.local_params.z` on, are
// copies of a mesh. Each 64 of them have a head: where their matrices begin, three rows for each,
// and where their colors do, both over 64, and one whole number with the material and the mask bit.
fn first_copy() -> u32 { return u32(u_csm.local_params.z); }

fn copy_head(copies: u32, idx: u32) -> vec4<f32> {
    return draw_vector(copies * 10u + ((idx - copies) >> 6u));
}

fn copy_model(head: vec4<f32>, copies: u32, idx: u32) -> mat4x4<f32> {
    let b = (u32(head.x) << 6u) + ((idx - copies) & 63u) * 3u;
    return transpose(mat4x4<f32>(
        draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), vec4<f32>(0.0, 0.0, 0.0, 1.0),
    ));
}

// Ends in 2, and in 1 for copies without colors.
fn copy_tint(head: vec4<f32>, copies: u32, idx: u32) -> vec4<f32> {
    if (head.y == 0.0) { return vec4<f32>(0.0, 0.0, 0.0, 1.0); }
    return vec4<f32>(draw_vector((u32(head.y) << 6u) + ((idx - copies) & 63u)).xyz, 2.0);
}

// The inverse transpose of the matrix, and zero for a copy that is scaled to nothing.
fn copy_record(copies: u32, idx: u32) -> DrawRecord {
    let head = copy_head(copies, idx);
    let model = copy_model(head, copies, idx);
    let widest = max(max(abs(model[0].xyz), abs(model[1].xyz)), abs(model[2].xyz));
    let size = max(max(widest.x, widest.y), widest.z);
    var normal = mat3x3<f32>();
    if (size > 0.0) {
        let x = model[0].xyz / size;
        let y = model[1].xyz / size;
        let z = model[2].xyz / size;
        let yz = cross(y, z);
        let volume = dot(x, yz) * size;
        if (volume != 0.0) {
            normal = mat3x3<f32>(yz / volume, cross(z, x) / volume, cross(x, y) / volume);
        }
    }
    let packed = u32(head.z);
    return DrawRecord(
        model,
        mat4x4<f32>(
            vec4<f32>(normal[0], 0.0), vec4<f32>(normal[1], 0.0), vec4<f32>(normal[2], 0.0),
            copy_tint(head, copies, idx),
        ),
        vec4<u32>(packed >> 1u, 0u, 0u, 0u),
        vec4<u32>(0u, 0u, packed & 1u, 0u),
    );
}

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
    // How far the planes that cut shadows leave this place on the side that is kept.
    @location(4) kept0: vec3<f32>,
    @location(5) kept1: vec3<f32>,
};

fn kept(i: u32, point: vec4<f32>) -> f32 {
    return dot(u_csm.clip_planes[i], point) * u_csm.clip_shadows.x;
}

fn apply_uv_xform(uv: vec2<f32>, off_scale: vec4<f32>, rot: f32) -> vec2<f32> {
    let s = sin(rot);
    let c = cos(rot);
    let sx = uv.x * off_scale.z;
    let sy = uv.y * off_scale.w;
    return vec2<f32>(sx * c - sy * s + off_scale.x, sx * s + sy * c + off_scale.y);
}

fn seen_by_light(world_pos: vec4<f32>) -> vec4<f32> {
    if (u_cascade.x < 4u) {
        return u_csm.light_vp[min(u_cascade.x, 3u)] * world_pos;
    }
    return u_csm.local_vp[min(u_cascade.x - 4u, 15u)] * world_pos;
}

// For meshes without holes, morph targets and skins: only their place counts. Without a fragment
// shader, which could end a fragment, the graphics card knows the depth before it shades.
@vertex
fn vs_csm_plain(@location(0) position: vec3<f32>, @location(8) draw_id: u32) -> @builtin(position) vec4<f32> {
    let copies = first_copy();
    var model: mat4x4<f32>;
    if (draw_id >= copies) {
        model = copy_model(copy_head(copies, draw_id), copies, draw_id);
    } else {
        let b = draw_id * 10u;
        model = mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u));
    }
    return seen_by_light(model * vec4<f32>(position, 1.0));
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
    var out: ShadowOut;
    out.clip_pos = seen_by_light(world_pos);
    out.uv = apply_uv_xform(v.uv, mat.uv_base, mat.uv_rot0.x);
    out.alpha_mul = mat.base_color.a * v.color.a;
    out.alpha_cutoff = mat.emissive_cutoff.w;
    let point = vec4<f32>(world_pos.xyz, 1.0);
    out.kept0 = vec3<f32>(kept(0u, point), kept(1u, point), kept(2u, point));
    out.kept1 = vec3<f32>(kept(3u, point), kept(4u, point), kept(5u, point));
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
    if (any(min(p.kept0, p.kept1) < vec3<f32>(0.0))) {
        discard;
    }
    var alpha = tex_a * p.alpha_mul;
    if (p.mask_alpha.x >= 0.0) {
        alpha = select(p.mask_alpha.x * p.alpha_mul, p.mask_alpha.y, p.mask_alpha.y >= 0.0);
    }
    if (p.alpha_cutoff >= 0.0 && alpha < p.alpha_cutoff) {
        discard;
    }
}
