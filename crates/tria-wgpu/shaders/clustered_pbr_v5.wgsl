// Tria.rs v1.0.0 Unified Clustered Forward+ Physical PBR + EON + Clearcoat + Charlie Sheen +
// Thin-Film Iridescence + IOR/Transmission + 4-CSM PCF + Split-Sum IBL + GPU Skinning/Morphs WGSL

const PI: f32 = 3.14159265359;
const TAU: f32 = 6.28318530718;

// What the draws of one pipeline can need. All of it by default. A pipeline made with `false`
// compiles the lighter shader without that work, and may only get draws that never ask for it:
// the picture is the same (see src/pbr_variants.rs).
override tria_lit: bool = true;         // a material that light reaches
override tria_unlit: bool = true;       // an unlit material
override tria_base_map: bool = true;
override tria_normal_map: bool = true;
override tria_surface_maps: bool = true; // metallic-roughness or occlusion
override tria_emissive_map: bool = true;
override tria_mask: bool = true;        // alpha that can end a fragment
override tria_layers: bool = true;      // any model or lobe beyond metallic-roughness
override tria_pose: bool = true;        // morph targets, skin or raw mask lines
override tria_environment: bool = true; // image based light
override tria_shadows: bool = true;     // shadow of the sun
override tria_lights: bool = true;      // point, spot, rect and further directional lights
override tria_tint: bool = true;        // a color for each copy of a mesh
override tria_sun: bool = true;         // the primary directional light
override tria_hemisphere: bool = true;  // a light from the sky and the ground
override tria_probe: bool = true;       // spherical harmonics without an environment map
override tria_fog: bool = true;
override tria_parallel: bool = true;    // a camera with parallel rays
override tria_cascades: bool = true;    // more than one shadow map of the sun
override tria_soft: bool = true;        // shadows of the sun with a soft edge
override tria_cut: bool = true;         // planes that cut meshes open
override tria_caps: bool = true;        // cuts through solids that are filled
// Off in a shader whose switches nobody sets: these want a pipeline of their own.
override tria_glass: bool = false;      // glass that shows the picture behind it
override tria_add: bool = false;        // adds its light to the picture
override tria_multiply: bool = false;   // filters the picture

struct Globals {
    view_proj: mat4x4<f32>,
    view: mat4x4<f32>,
    eye_time: vec4<f32>,
    sun_dir: vec4<f32>,       // xyz = dir toward sun, w = sun active (1/0)
    sun_color: vec4<f32>,     // rgb = sun radiance, w = inline_reinhard (1/0)
    ambient: vec4<f32>,       // rgb = flat ambient, w = ibl active (1/0)
    fog_color: vec4<f32>,     // rgb = fog color, w = mode (0=none,1=lin,2=exp,3=exp2)
    fog_params: vec4<f32>,    // near, far, density, max_env_mip
    cluster_params: vec4<u32>,// tiles_x, tiles_y, slices_z, cluster_mode (0=all, 1=screen, 2=stable)
    cluster_depth: vec4<f32>, // near, far, viewport_w, viewport_h
    light_counts: vec4<u32>,  // total_dynamic_lights, rect_lights, directional_lights, orthographic_mesh_view
};

struct CsmUniform {
    light_vp: array<mat4x4<f32>, 4>,
    split_depths: vec4<f32>,
    bias_params: vec4<f32>,   // depth_bias, normal_bias, rcp_res, cascade_count
    texel_sizes: vec4<f32>,   // world texel sizes per cascade
    // Point and spot light shadows. Spots use one view, points six.
    local_vp: array<mat4x4<f32>, 16>,
    local_info: array<vec4<f32>, 16>, // texel size at distance 1, bias, 0, 0
    local_params: vec4<f32>,          // rcp_res, first layer, first copy, width of the sun at distance 1
    clip_planes: array<vec4<f32>, 6>, // normal, constant. Zeros cut nothing
    clip_cap: vec4<f32>,              // color, 1 for it, 2 for the material's, 0 for no caps
    clip_shadows: vec4<f32>,          // 1 if the planes cut shadows, 0, 0, 0
};

struct IblUniform {
    sh: array<vec4<f32>, 9>,
    hemi_sky: vec4<f32>,      // rgb, w = hemi intensity
    hemi_ground: vec4<f32>,   // rgb, w = ibl intensity
    flags: vec4<u32>,         // use_ibl, use_hemi, use_extra_sh, 0
};

struct GpuLight {
    position_or_dir: vec4<f32>, // xyz, w = kind (0=directional: unit vector to the light, 1=point, 2=spot, 3=rect)
    color_intensity: vec4<f32>, // rgb, w = intensity
    spot_dir_range: vec4<f32>,  // xyz = spot dir, w = range (rect: half axis x)
    spot_angles: vec4<f32>,     // x = cos_inner, y = cos_outer, z = first shadow view + 1 (rect: half axis y)
};

struct DrawRecord {
    model: mat4x4<f32>,
    normal: mat4x4<f32>,   // last column: 0 0 0 1, or the color of a copy and 2
    draw_info: vec4<u32>,  // material_index, skin_offset, skin_count, morph_weight_offset
    morph_meta: vec4<u32>, // morph_target_count, vertex_count, constant_mask_vertex_alpha, raw_mask_line_bounds
};

struct PhysicalMaterial {
    base_color: vec4<f32>,
    emissive_cutoff: vec4<f32>,
    pbr_params: vec4<f32>,
    clearcoat_ior_trans: vec4<f32>,
    sheen_color_rough: vec4<f32>,
    iridescence_params: vec4<f32>, // iridescence, ior, thickness, specular
    // x: bit0=unlit, bit1=physical_eon, bit2=has_normal_map, bit3=has_sheen, bit4=double_sided,
    // bit5=matcap, bit6=normal view, bit7=depth view, bit8=has_matcap_texture,
    // bit9=receives no shadows. y: toon bands, z: constant decoded MASK texture alpha proof
    flags: vec4<u32>,
    uv_base: vec4<f32>,
    uv_normal: vec4<f32>,
    uv_mr: vec4<f32>,
    uv_ao: vec4<f32>,
    uv_emissive: vec4<f32>,
    uv_rot0: vec4<f32>,
    uv_rot1: vec4<f32>, // emissive uv rotation, specular_color rgb
    anisotropy: vec4<f32>, // strength, cos and sin of the rotation, exact mask texture alpha
};

// The rows of a material without layers: `Material::default()` packed by src/scene.rs.
fn plain_material() -> PhysicalMaterial {
    let same_uv = vec4<f32>(0.0, 0.0, 1.0, 1.0);
    return PhysicalMaterial(
        vec4<f32>(1.0), vec4<f32>(0.0), vec4<f32>(0.0), vec4<f32>(0.0, 0.0, 1.5, 0.0),
        vec4<f32>(0.0), vec4<f32>(0.0, 0.0, 0.0, 1.0), vec4<u32>(0u),
        same_uv, same_uv, same_uv, same_uv, same_uv,
        vec4<f32>(0.0), vec4<f32>(0.0, 1.0, 1.0, 1.0), vec4<f32>(0.0, 1.0, 0.0, 0.0),
    );
}

struct StaticDrawRecord {
    model: mat4x4<f32>,
    mat_index: u32,
};

// What raw lines and points read of a material.
struct PrimitiveMaterial {
    base_color: vec4<f32>,
    emissive_cutoff: vec4<f32>,
    mask: u32,
};

// === TRIA_BINDINGS_BEGIN ===
@group(0) @binding(0) var<uniform> u_globals: Globals;
@group(0) @binding(1) var<uniform> u_csm: CsmUniform;
@group(0) @binding(2) var t_shadow: texture_depth_2d_array;
@group(0) @binding(3) var s_shadow: sampler_comparison;
@group(0) @binding(4) var<uniform> u_ibl: IblUniform;
@group(0) @binding(5) var t_env: texture_cube<f32>;
// Pipelines with `tria_glass` find the scene behind the glass here, in levels of half the size
// each. WebGL2 through wgpu has sixteen textures for a pipeline, and all of them are taken.
@group(0) @binding(6) var t_brdf_lut: texture_2d<f32>;
@group(0) @binding(7) var s_ibl: sampler;
@group(0) @binding(8) var<storage, read> lights: array<GpuLight>;
@group(0) @binding(9) var<storage, read> cluster_cells: array<vec2<u32>>;
@group(0) @binding(10) var<storage, read> cluster_indices: array<u32>;

@group(1) @binding(0) var<storage, read> draw_records: array<vec4<u32>>;
@group(1) @binding(1) var<storage, read> materials: array<PhysicalMaterial>;
@group(1) @binding(2) var<storage, read> skin_matrices: array<mat4x4<f32>>;
@group(1) @binding(3) var<storage, read> morph_weights: array<f32>;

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

@group(3) @binding(0) var<storage, read> morph_deltas: array<vec4<f32>>;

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
fn fetch_static_draw_record(idx: u32) -> StaticDrawRecord {
    let copies = first_copy();
    if (idx >= copies) {
        let head = copy_head(copies, idx);
        return StaticDrawRecord(copy_model(head, copies, idx), u32(head.z) >> 1u);
    }
    let b = idx * 10u;
    return StaticDrawRecord(
        mat4x4<f32>(draw_vector(b), draw_vector(b + 1u), draw_vector(b + 2u), draw_vector(b + 3u)),
        draw_records[b + 8u].x,
    );
}
fn fetch_material(idx: u32) -> PhysicalMaterial { return materials[idx]; }
fn fetch_material_base_color(idx: u32) -> vec4<f32> { return materials[idx].base_color; }
fn fetch_primitive_material(idx: u32) -> PrimitiveMaterial {
    return PrimitiveMaterial(materials[idx].base_color, materials[idx].emissive_cutoff, materials[idx].flags.w);
}
fn fetch_plain_material(idx: u32) -> PhysicalMaterial {
    var m = plain_material();
    m.base_color = materials[idx].base_color;
    m.emissive_cutoff = materials[idx].emissive_cutoff;
    m.pbr_params = materials[idx].pbr_params;
    m.flags = materials[idx].flags;
    if (tria_base_map) { m.uv_base = materials[idx].uv_base; }
    if (tria_normal_map) { m.uv_normal = materials[idx].uv_normal; }
    if (tria_surface_maps) {
        m.uv_mr = materials[idx].uv_mr;
        m.uv_ao = materials[idx].uv_ao;
    }
    if (tria_emissive_map) {
        m.uv_emissive = materials[idx].uv_emissive;
        m.uv_rot1.x = materials[idx].uv_rot1.x;
    }
    if (tria_base_map || tria_normal_map || tria_surface_maps) { m.uv_rot0 = materials[idx].uv_rot0; }
    if (tria_mask) { m.anisotropy.w = materials[idx].anisotropy.w; }
    return m;
}
fn fetch_skin_matrix(idx: u32) -> mat4x4<f32> { return skin_matrices[idx]; }
fn fetch_morph_weight(idx: u32) -> f32 { return morph_weights[idx]; }
fn fetch_morph_delta(idx: u32) -> vec4<f32> { return morph_deltas[idx]; }
fn fetch_light(idx: u32) -> GpuLight { return lights[idx]; }
fn fetch_cluster_cell(idx: u32) -> vec2<u32> { return cluster_cells[idx]; }
fn fetch_cluster_query_row(cells: u32, row: u32) -> vec4<f32> {
    let b = cells + row * 2u;
    return vec4<f32>(bitcast<vec2<f32>>(cluster_cells[b]), bitcast<vec2<f32>>(cluster_cells[b + 1u]));
}
fn fetch_cluster_index(idx: u32) -> u32 { return cluster_indices[idx]; }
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

fn widest(v: vec4<f32>) -> f32 { return max(max(abs(v.x), abs(v.y)), abs(v.z)); }

// The inverse transpose of the matrix, and zero for a copy that is scaled to nothing.
fn copy_record(copies: u32, idx: u32) -> DrawRecord {
    let head = copy_head(copies, idx);
    let model = copy_model(head, copies, idx);
    // Each axis by its own size, so that no product is lost where they differ by a lot. By a power
    // of two, so that a matrix that is nearly flat keeps every bit it has.
    let size = bitcast<vec3<f32>>(bitcast<vec3<u32>>(vec3<f32>(widest(model[0]), widest(model[1]), widest(model[2]))) & vec3<u32>(0x7f800000u));
    var normal = mat3x3<f32>();
    if (min(min(size.x, size.y), size.z) > 0.0) {
        let x = model[0].xyz / size.x;
        let y = model[1].xyz / size.y;
        let z = model[2].xyz / size.z;
        let yz = cross(y, z);
        // Copies whose axes are close to one plane, where little of the volume is left in these
        // numbers, never come here.
        let volume = dot(x, yz);
        if (volume != 0.0) {
            normal = mat3x3<f32>(yz / volume / size.x, cross(z, x) / volume / size.y, cross(x, y) / volume / size.z);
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

struct VertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) world_tangent: vec4<f32>,
    @location(3) uv: vec4<f32>, // primary XY, complementary ZW
    @location(4) vertex_color: vec4<f32>,
    @location(5) view_depth: f32,
    @location(6) @interpolate(flat) mat_index: u32,
    // Authored vertex alpha and exact constant proof, or the exact
    // per-segment alpha extrema of a marked raw MASK line. The center
    // vertex color remains independent. Glass has no mask, and its first number is how many
    // times larger than its mesh a piece is.
    @location(7) @interpolate(flat) mask_vertex_alpha: vec2<f32>,
    // Private built-in interstage value, not a vertex/draw/material
    // buffer field. Keep source interpolation for static tangent axes.
    @location(8) @interpolate(perspective, center) static_source_tangent: vec3<f32>,
};

fn safe_unit(v: vec3<f32>) -> vec3<f32> {
    return v * inverseSqrt(max(dot(v, v), 1e-20));
}

// A separately represented standard orthographic camera has parallel
// world rays. The host validates its finite right-handed camera basis
// before setting the private flag. Cross the view X/Y rows (not projection
// scale or eye-relative position), matching the CPU's world direction.
fn mesh_view_direction(to_cam: vec3<f32>) -> vec3<f32> {
    if (tria_parallel && u_globals.light_counts.w != 0u) {
        let m = u_globals.view;
        let right = vec3<f32>(m[0].x, m[1].x, m[2].x);
        let up = vec3<f32>(m[0].y, m[1].y, m[2].y);
        return safe_unit(cross(right, up));
    }
    return safe_unit(to_cam);
}

fn apply_uv_xform(uv: vec2<f32>, off_scale: vec4<f32>, rot: f32) -> vec2<f32> {
    let s = sin(rot);
    let c = cos(rot);
    let sx = uv.x * off_scale.z;
    let sy = uv.y * off_scale.w;
    return vec2<f32>(sx * c - sy * s + off_scale.x, sx * s + sy * c + off_scale.y);
}

// Same represented affine linear-block test and cofactor inverse transpose
// as the CPU renderer. Keep the old weighted forward vector for similarities
// (including reflected similarities) and degenerate/unsafe inputs; no layout change.
fn skin_affine_source(m: mat4x4<f32>) -> bool {
    return m[0].w == 0.0 && m[1].w == 0.0 && m[2].w == 0.0 && m[3].w == 1.0;
}

fn skin_inverse_transpose(m: mat3x3<f32>, normal: vec3<f32>, legacy: vec3<f32>) -> vec3<f32> {
    let magnitude = max(max(abs(m[0]), abs(m[1])), abs(m[2]));
    let scale = max(max(magnitude.x, magnitude.y), magnitude.z);
    if (!(scale > 0.0 && bitcast<u32>(scale) < 0x7f800000u)) {
        return legacy;
    }
    let a = m[0] / scale;
    let b = m[1] / scale;
    let c = m[2] / scale;
    let aa = dot(a, a);
    let bb = dot(b, b);
    let cc = dot(c, c);
    let relative = 32.0 * 1.1920928955078125e-7;
    let tolerance = relative * max(max(aa, bb), cc);
    if (abs(aa - bb) <= tolerance && abs(aa - cc) <= tolerance && abs(bb - cc) <= tolerance
        && abs(dot(a, b)) <= tolerance && abs(dot(a, c)) <= tolerance && abs(dot(b, c)) <= tolerance) {
        return legacy;
    }
    let cofactor_a = cross(b, c);
    let cofactor_b = cross(c, a);
    let cofactor_c = cross(a, b);
    let det = dot(a, cofactor_a);
    let volume = sqrt(aa * bb * cc);
    // Either orientation uses the same threshold; division retains the sign.
    if (!(volume > 0.0 && abs(det) > relative * volume)) {
        return legacy;
    }
    let candidate = ((cofactor_a * normal.x + cofactor_b * normal.y + cofactor_c * normal.z) / det) / scale;
    let squared = dot(candidate, candidate);
    if (squared >= 1e-20 && bitcast<u32>(squared) < 0x7f800000u) {
        return candidate;
    }
    return legacy;
}

// Match the CPU handedness predicate on the represented affine blend.
// No per-joint sign vote: opposing source orientations can blend to either
// orientation. Singular/unsafe blocks keep the old hand.
fn skin_reverses_orientation(m: mat3x3<f32>) -> bool {
    let ma = abs(m[0]);
    let mb = abs(m[1]);
    let mc = abs(m[2]);
    let inf_bits = vec3<u32>(0x7f800000u);
    if (any(bitcast<vec3<u32>>(ma) >= inf_bits) || any(bitcast<vec3<u32>>(mb) >= inf_bits)
        || any(bitcast<vec3<u32>>(mc) >= inf_bits)) {
        return false;
    }
    let magnitude = max(max(ma, mb), mc);
    let scale = max(max(magnitude.x, magnitude.y), magnitude.z);
    if (!(scale > 0.0)) {
        return false;
    }
    let a = m[0] / scale;
    let b = m[1] / scale;
    let c = m[2] / scale;
    let volume = sqrt(dot(a, a) * dot(b, b) * dot(c, c));
    let relative = 32.0 * 1.1920928955078125e-7;
    return volume > 0.0 && dot(a, cross(b, c)) < -relative * volume;
}

@vertex
fn vs_main(@builtin(vertex_index) vid: u32, v: VertexIn) -> VertexOut {
    let rec = fetch_draw_record(v.draw_id);
    var source_vid = vid;
    if (tria_pose && rec.morph_meta.w != 0u) {
        // The unindexed raw MASK line buffer uses two exact 16-bit halves,
        // rather than converting a full u32 vertex ID to f32.
        source_vid = u32(v.uv1.x) | (u32(v.uv1.y) << 16u);
    }
    var pos = v.position;
    var norm = v.normal;
    var tang = v.tangent;

    // GPU morph target blending (zero CPU re-upload per frame)
    let morph_count = select(0u, rec.morph_meta.x, tria_pose);
    let vert_count = rec.morph_meta.y;
    let mw_offset = rec.draw_info.w;
    if (tria_pose) { for (var t: u32 = 0u; t < morph_count; t = t + 1u) {
        let w = fetch_morph_weight(mw_offset + t);
        // Culling includes every nonzero weight; the delta scale is unbounded.
        if (w != 0.0) {
            let idx = (t * vert_count + source_vid) * 3u;
            pos = pos + fetch_morph_delta(idx).xyz * w;
            norm = norm + fetch_morph_delta(idx + 1u).xyz * w;
            tang = vec4<f32>(tang.xyz + fetch_morph_delta(idx + 2u).xyz * w, tang.w);
        }
    } }

    // GPU linear blend skeletal skinning
    let skin_offset = rec.draw_info.y;
    let skin_count = rec.draw_info.z;
    if (tria_pose && skin_count > 0u) {
        let w = v.weights;
        let w_sum = w.x + w.y + w.z + w.w;
        if (w_sum > 1e-5) {
            let nw = w / w_sum;
            let max_j = skin_count - 1u;
            let m0 = fetch_skin_matrix(skin_offset + min(v.joints.x, max_j));
            let m1 = fetch_skin_matrix(skin_offset + min(v.joints.y, max_j));
            let m2 = fetch_skin_matrix(skin_offset + min(v.joints.z, max_j));
            let m3 = fetch_skin_matrix(skin_offset + min(v.joints.w, max_j));
            let p_skin = (m0 * vec4<f32>(pos, 1.0)) * nw.x
                + (m1 * vec4<f32>(pos, 1.0)) * nw.y
                + (m2 * vec4<f32>(pos, 1.0)) * nw.z
                + (m3 * vec4<f32>(pos, 1.0)) * nw.w;
            pos = p_skin.xyz;
            let n_skin = (m0 * vec4<f32>(norm, 0.0)).xyz * nw.x
                + (m1 * vec4<f32>(norm, 0.0)).xyz * nw.y
                + (m2 * vec4<f32>(norm, 0.0)).xyz * nw.z
                + (m3 * vec4<f32>(norm, 0.0)).xyz * nw.w;
            var skin_reflected = false;
            // Check source affine rows, ignoring zero-weight slots.
            // Rounded normalized weights may not add to exactly one.
            if ((nw.x == 0.0 || skin_affine_source(m0)) && (nw.y == 0.0 || skin_affine_source(m1))
                && (nw.z == 0.0 || skin_affine_source(m2)) && (nw.w == 0.0 || skin_affine_source(m3))) {
                let linear_blend = mat3x3<f32>(
                    m0[0].xyz * nw.x + m1[0].xyz * nw.y + m2[0].xyz * nw.z + m3[0].xyz * nw.w,
                    m0[1].xyz * nw.x + m1[1].xyz * nw.y + m2[1].xyz * nw.z + m3[1].xyz * nw.w,
                    m0[2].xyz * nw.x + m1[2].xyz * nw.y + m2[2].xyz * nw.z + m3[2].xyz * nw.w
                );
                norm = skin_inverse_transpose(linear_blend, norm, n_skin);
                if (tang.w != 0.0 && dot(tang.xyz, tang.xyz) > 0.25) {
                    skin_reflected = skin_reverses_orientation(linear_blend);
                }
            } else {
                norm = n_skin;
            }
            if (dot(tang.xyz, tang.xyz) > 0.25) {
                let t_skin = (m0 * vec4<f32>(tang.xyz, 0.0)).xyz * nw.x
                    + (m1 * vec4<f32>(tang.xyz, 0.0)).xyz * nw.y
                    + (m2 * vec4<f32>(tang.xyz, 0.0)).xyz * nw.z
                    + (m3 * vec4<f32>(tang.xyz, 0.0)).xyz * nw.w;
                if (skin_reflected) {
                    let squared = dot(t_skin, t_skin);
                    if (squared >= 1e-20 && bitcast<u32>(squared) < 0x7f800000u) {
                        tang.w = -tang.w;
                    }
                }
                tang = vec4<f32>(t_skin, tang.w);
            }
        }
    }

    let world = rec.model * vec4<f32>(pos, 1.0);
    let view_pos = u_globals.view * world;
    let normal_mat = mat3x3<f32>(rec.normal[0].xyz, rec.normal[1].xyz, rec.normal[2].xyz);
    let model3 = mat3x3<f32>(rec.model[0].xyz, rec.model[1].xyz, rec.model[2].xyz);
    // Model reflection changes the handedness of authored tangent frames.
    // Compose model reflection with the already evaluated skin hand.
    // Preserve zero/missing hands and the existing tangent XYZ deformation.
    var tangent_w = tang.w;
    if (tangent_w != 0.0 && determinant(model3) < 0.0) {
        tangent_w = -tangent_w;
    }

    var out: VertexOut;
    out.clip_pos = u_globals.view_proj * world;
    out.world_pos = world.xyz;
    out.world_normal = normal_mat * norm;
    out.world_tangent = vec4<f32>(model3 * tang.xyz, tangent_w);
    out.static_source_tangent = vec3<f32>(0.0);
    if (skin_count == 0u && morph_count == 0u) {
        out.static_source_tangent = v.tangent.xyz;
    }
    out.uv = vec4<f32>(v.uv, v.uv1);
    out.vertex_color = v.color;
    // Marked records carry the color of one copy where the normal matrix has an unused column.
    if (tria_tint && rec.normal[3].w > 1.5) {
        out.vertex_color = vec4<f32>(v.color.rgb * rec.normal[3].rgb, v.color.a);
    }
    out.view_depth = max(-view_pos.z, 0.0);
    out.mat_index = rec.draw_info.x;
    out.mask_vertex_alpha = vec2<f32>(v.color.a, f32(rec.morph_meta.z));
    if (rec.morph_meta.w != 0u) {
        // Both endpoints of every expanded line occurrence carry the same
        // exact authored alpha bounds in the raw-unused UV0 attribute.
        out.mask_vertex_alpha = v.uv;
    }
    if (tria_glass) {
        let sides = length(model3[0]) + length(model3[1]) + length(model3[2]);
        out.mask_vertex_alpha = vec2<f32>(sides / 3.0, 0.0);
    }
    return out;
}

// Even places in a circle, each a golden angle further.
fn disk(i: u32, count: f32) -> vec2<f32> {
    let angle = f32(i) * 2.399963;
    return sqrt((f32(i) + 0.5) / count) * vec2<f32>(cos(angle), sin(angle));
}

// Where to look for what casts the shadow, and the distance from which on it counts there. Closer
// together in the middle, where thin things nearby are. What stands further out only hides a part of
// the sun from a distance on, taken a little wider than the sun so that no edge begins with a step.
fn search(i: u32, reach: f32, half_width: f32) -> vec3<f32> {
    let out = (f32(i) + 0.5) / 32.0;
    let near = reach * out * out;
    return vec3<f32>(disk(i, 32.0) / sqrt(out) * 1.15 * half_width * near, near);
}

// The share of a sun with a width that is seen past what casts the shadow.
//
// The map can only be asked whether something is nearer to the sun than a depth, because WebGL2 has
// no texture left to read the depth itself. So the distance to the caster is halved in, five times
// at each place that has one. The places start at different distances, so the steps of one fall
// between those of the others. The edge is then as wide as the sun looks from there.
fn soft_shadow(cascade: i32, uv: vec2<f32>, depth: f32, lit_depth: f32, n: vec3<f32>) -> f32 {
    let vp = u_csm.light_vp[cascade];
    let step_uv = u_csm.bias_params.z;
    let along = vec3<f32>(vp[0].z, vp[1].z, vp[2].z);
    let depth_per_unit = length(along);
    let half_width = 0.5 * u_csm.local_params.w * step_uv / u_csm.texel_sizes[cascade];
    // Away from the middle the surface itself is nearer to the sun by its slope, and hides nothing
    // there. Where it is further away, what lies below this place does not hide the sun from it.
    let right = vec3<f32>(vp[0].x, vp[1].x, vp[2].x);
    let up = vec3<f32>(vp[0].y, vp[1].y, vp[2].y);
    let facing = dot(n, along) / dot(along, along);
    let slope = vec2<f32>(-2.0 * dot(n, right) / dot(right, right), 2.0 * dot(n, up) / dot(up, up))
        / min(facing, -0.05 / depth_per_unit);
    let widest = 0.125; // of the map
    let reach = min(depth / depth_per_unit, widest / half_width);
    var hidden: array<f32, 32>;
    var found = 0.0;
    for (var i = 0u; i < 32u; i = i + 1u) {
        let look = search(i, reach, half_width);
        let here = lit_depth + min(dot(slope, look.xy), 0.0);
        hidden[i] = 1.0 - textureSampleCompareLevel(t_shadow, s_shadow, uv + look.xy, cascade, here - look.z * depth_per_unit);
        found = found + hidden[i];
    }
    // Most of a picture is all in the light or all in the shadow.
    if (found == 0.0) {
        return 1.0;
    }
    if (found == 32.0) {
        return 0.0;
    }
    var away = 0.0;
    for (var i = 0u; i < 32u; i = i + 1u) {
        if (hidden[i] > 0.0) {
            let look = search(i, reach, half_width);
            let here = lit_depth + min(dot(slope, look.xy), 0.0);
            var near = look.z;
            var far = reach;
            for (var k = 0u; k < 5u; k = k + 1u) {
                let middle = 0.5 * (near + far);
                if (textureSampleCompareLevel(t_shadow, s_shadow, uv + look.xy, cascade, here - middle * depth_per_unit) < 0.5) {
                    near = middle;
                } else {
                    far = middle;
                }
            }
            away = away + hidden[i] * 0.5 * (near + far);
        }
    }
    let radius = clamp(half_width * away / found, 1.5 * step_uv, widest);
    var lit = 0.0;
    for (var i = 0u; i < 32u; i = i + 1u) {
        let at = disk(i, 32.0) * radius;
        lit = lit + textureSampleCompareLevel(t_shadow, s_shadow, uv + at, cascade, lit_depth + min(dot(slope, at), 0.0));
    }
    return lit / 32.0;
}

fn sample_csm_cascade(cascade_idx: i32, world_pos: vec3<f32>, n: vec3<f32>, n_dot_l: f32) -> f32 {
    let cascade_count = u_csm.bias_params.w;
    let step_uv = u_csm.bias_params.z;
    if (cascade_count < 0.5 || step_uv <= 0.0) {
        return 1.0;
    }
    var world_sample = world_pos;
    var bias = step_uv * (0.22 + 0.95 * (1.0 - n_dot_l));
    if (cascade_count > 1.5 || u_csm.bias_params.y > 0.0) {
        let texel_world = u_csm.texel_sizes[cascade_idx];
        world_sample = world_pos + n * (u_csm.bias_params.y * max(1.0 - n_dot_l, 0.25));
        bias = u_csm.bias_params.x + (1.0 - n_dot_l) * min(texel_world * 0.05, 0.004);
    }
    let clip = u_csm.light_vp[cascade_idx] * vec4<f32>(world_sample, 1.0);
    let p = clip.xyz / max(abs(clip.w), 1e-6);
    let uv = vec2<f32>(0.5 + p.x * 0.5, 0.5 - p.y * 0.5);
    // Negative first split explicitly marks a single caster-fit fallback,
    // rather than a bounded perspective camera cascade.
    let caster_fit = cascade_count == 1.0 && u_csm.split_depths.x < 0.0;
    if (p.z < 0.0 || (p.z > 1.0 && !caster_fit) || any(uv < vec2<f32>(0.0)) || any(uv > vec2<f32>(1.0))) {
        return 1.0;
    }
    // A downstream receiver is behind all stored casters. Comparing at
    // depth 1 with LessEqual leaves clear depth 1 lit, without inflating
    // the fitted map or admitting receivers beyond a real camera cascade.
    let cmp_depth = select(clamp(p.z - bias, 0.0, 1.0), 1.0, p.z > 1.0);
    if (tria_soft && u_csm.local_params.w > 0.0) {
        return soft_shadow(cascade_idx, uv, min(p.z, 1.0), cmp_depth, n);
    }
    // The mean of 3 by 3 filtered samples a texel apart. Each axis weighs four texels with
    // 1 - f, 1, 1 and f, which two filtered samples between them give as well.
    let texel = uv / step_uv - 0.5;
    let f = fract(texel);
    let near = (floor(texel) - 0.5 + 1.0 / (2.0 - f)) * step_uv;
    let far = (floor(texel) + 1.5 + f / (1.0 + f)) * step_uv;
    let lit = vec4<f32>(
        textureSampleCompareLevel(t_shadow, s_shadow, near, cascade_idx, cmp_depth),
        textureSampleCompareLevel(t_shadow, s_shadow, vec2<f32>(far.x, near.y), cascade_idx, cmp_depth),
        textureSampleCompareLevel(t_shadow, s_shadow, vec2<f32>(near.x, far.y), cascade_idx, cmp_depth),
        textureSampleCompareLevel(t_shadow, s_shadow, far, cascade_idx, cmp_depth),
    );
    let x = vec2<f32>(2.0 - f.x, 1.0 + f.x);
    return dot(lit, vec4<f32>(x * (2.0 - f.y), x * (1.0 + f.y))) / 9.0;
}

fn csm_visibility(world_pos: vec3<f32>, n: vec3<f32>, view_depth: f32, n_dot_l: f32) -> f32 {
    let count_f = u_csm.bias_params.w;
    if (count_f < 0.5) {
        return 1.0;
    }
    if (!tria_cascades) {
        return sample_csm_cascade(0, world_pos, n, n_dot_l);
    }
    let max_c = i32(count_f) - 1;
    var c: i32 = max_c;
    if (max_c >= 1 && view_depth <= u_csm.split_depths.x) {
        c = 0;
    } else if (max_c >= 2 && view_depth <= u_csm.split_depths.y) {
        c = 1;
    } else if (max_c >= 3 && view_depth <= u_csm.split_depths.z) {
        c = 2;
    }
    let v0 = sample_csm_cascade(c, world_pos, n, n_dot_l);
    if (c < max_c) {
        var split_far = u_csm.split_depths.x;
        if (c == 1) { split_far = u_csm.split_depths.y; }
        else if (c == 2) { split_far = u_csm.split_depths.z; }
        let blend_zone = max(split_far * 0.1, 0.05);
        if (view_depth > split_far - blend_zone) {
            let t = clamp((view_depth - (split_far - blend_zone)) / blend_zone, 0.0, 1.0);
            let v1 = sample_csm_cascade(c + 1, world_pos, n, n_dot_l);
            return mix(v0, v1, t);
        }
    }
    return v0;
}

fn evaluate_sh9(n: vec3<f32>) -> vec3<f32> {
    let x = n.x;
    let y = n.y;
    let z = n.z;
    var irr = u_ibl.sh[0].xyz * 0.282095;
    irr = irr + u_ibl.sh[1].xyz * (0.488603 * y);
    irr = irr + u_ibl.sh[2].xyz * (0.488603 * z);
    irr = irr + u_ibl.sh[3].xyz * (0.488603 * x);
    irr = irr + u_ibl.sh[4].xyz * (1.092548 * x * y);
    irr = irr + u_ibl.sh[5].xyz * (1.092548 * y * z);
    irr = irr + u_ibl.sh[6].xyz * (0.315392 * (3.0 * z * z - 1.0));
    irr = irr + u_ibl.sh[7].xyz * (1.092548 * x * z);
    irr = irr + u_ibl.sh[8].xyz * (0.546274 * (x * x - y * y));
    return max(irr, vec3<f32>(0.0));
}

fn eon_diffuse(albedo: vec3<f32>, roughness: f32, n: vec3<f32>, l: vec3<f32>, v: vec3<f32>) -> vec3<f32> {
    let nl = max(dot(n, l), 0.0);
    let nv = max(dot(n, v), 1e-4);
    let s = dot(l, v) - nl * nv;
    let t = select(1.0, max(max(nl, nv), 1e-4), s > 0.0);
    let af = 1.0 / (1.0 + 0.287793 * roughness);
    let ss = af * (1.0 + roughness * (s / t)) / PI;
    let ms = (1.0 - af) * 0.35 / PI;
    return albedo * (vec3<f32>(ss) + albedo * ms);
}

fn geometry_schlick(cosine: f32, k: f32) -> f32 {
    return cosine / max(cosine * (1.0 - k) + k, 1e-5);
}

fn srgb_to_linear(c: vec3<f32>) -> vec3<f32> {
    let curve = pow((max(c, vec3<f32>(0.0)) + 0.055) / 1.055, vec3<f32>(2.4));
    return select(curve, c / 12.92, c <= vec3<f32>(0.04045));
}

// World-space right, up and backward axis of the camera. The depth row of a view projection
// points along the view, and removing its share also removes a shift of the image center.
fn camera_axes() -> mat3x3<f32> {
    let m = u_globals.view_proj;
    let back = safe_unit(-vec3<f32>(m[0].z, m[1].z, m[2].z));
    let row_x = vec3<f32>(m[0].x, m[1].x, m[2].x);
    let row_y = vec3<f32>(m[0].y, m[1].y, m[2].y);
    let right = safe_unit(row_x - back * dot(back, row_x));
    let up = safe_unit(row_y - back * dot(back, row_y));
    return mat3x3<f32>(right, up, back);
}

// Color of the matcap, normal and depth models, which no light reaches.
fn view_shading(mat: PhysicalMaterial, base: vec3<f32>, depth: f32, n: vec3<f32>, v: vec3<f32>) -> vec3<f32> {
    if ((mat.flags.x & 128u) != 0u) {
        return srgb_to_linear(vec3<f32>(1.0 - depth));
    }
    let axes = camera_axes();
    if ((mat.flags.x & 64u) != 0u) {
        return srgb_to_linear((n * axes) * 0.5 + 0.5);
    }
    // Axes that face the eye, so the picture does not shear away from the image center.
    let right = safe_unit(cross(axes[1], v));
    let top = cross(v, right);
    let uv = vec2<f32>(0.5 + 0.5 * dot(right, n), 0.5 - 0.5 * dot(top, n));
    if ((mat.flags.x & 256u) == 0u) {
        return base * mix(0.8, 0.2, uv.y);
    }
    // Stay on the texel centers, or a repeating texture bleeds in from the other side.
    let edge = 0.5 / vec2<f32>(textureDimensions(t_emissive));
    return base * textureSampleLevel(t_emissive, s_emissive, clamp(uv, edge, 1.0 - edge), 0.0).rgb;
}

// Head-on reflectance of the dielectric part, KHR_materials_specular on top of KHR_materials_ior.
fn dielectric_f0(mat: PhysicalMaterial, ior: f32) -> vec3<f32> {
    let f0 = pow((ior - 1.0) / (ior + 1.0), 2.0);
    return min(vec3<f32>(f0) * mat.uv_rot1.yzw, vec3<f32>(1.0)) * mat.iridescence_params.w;
}

// Reflectance at a grazing angle: `specular` for a dielectric, 1 for a metal.
fn grazing_reflectance(mat: PhysicalMaterial, metallic: f32) -> f32 {
    return 1.0 - (1.0 - metallic) * (1.0 - mat.iridescence_params.w);
}

// Axes of a surface: growing U and falling V (up in a normal map), from the mesh tangent or
// else from the texture coordinates of the triangle.
fn surface_tangents(
    n: vec3<f32>,
    tangent: vec4<f32>,
    static_source_tangent: vec3<f32>,
    dp1: vec3<f32>,
    dp2: vec3<f32>,
    duv1: vec2<f32>,
    duv2: vec2<f32>,
    reverse_authored_x: bool,
) -> mat2x3<f32> {
    if (dot(tangent.xyz, tangent.xyz) > 0.25) {
        let t_vec = safe_unit(tangent.xyz - n * dot(n, tangent.xyz));
        let sign_w = select(1.0, -1.0, tangent.w < 0.0);
        if (reverse_authored_x) {
            let t_sq = dot(t_vec, t_vec);
            if (t_sq > 0.5 && bitcast<u32>(t_sq) < 0x7f800000u) {
                // N was already reversed. Its original cross with T
                // supplies the reversed B; flip T alone for this map.
                return mat2x3<f32>(-t_vec, cross(n, t_vec) * sign_w);
            }
        }
        return mat2x3<f32>(t_vec, cross(n, t_vec) * sign_w);
    }
    // Retain the old world threshold for high axes and all deformed
    // draws. A static low axis can still carry a meaningful local
    // interpolated direction. Do not promote cancelling source axes or
    // a degenerate orthogonalized vector below safe_unit's existing floor.
    let source_sq = dot(static_source_tangent, static_source_tangent);
    if (source_sq > 0.25 && bitcast<u32>(source_sq) < 0x7f800000u) {
        let orthogonal = tangent.xyz - n * dot(n, tangent.xyz);
        let orthogonal_sq = dot(orthogonal, orthogonal);
        if (orthogonal_sq >= 1e-20 && bitcast<u32>(orthogonal_sq) < 0x7f800000u) {
            let t_vec = safe_unit(orthogonal);
            let sign_w = select(1.0, -1.0, tangent.w < 0.0);
            if (reverse_authored_x) {
                let t_sq = dot(t_vec, t_vec);
                if (t_sq > 0.5 && bitcast<u32>(t_sq) < 0x7f800000u) {
                    return mat2x3<f32>(-t_vec, cross(n, t_vec) * sign_w);
                }
            }
            return mat2x3<f32>(t_vec, cross(n, t_vec) * sign_w);
        }
    }
    let dp2perp = cross(dp2, n);
    let dp1perp = cross(n, dp1);
    let t_raw = dp2perp * duv1.x + dp1perp * duv2.x;
    let b_raw = dp2perp * duv1.y + dp1perp * duv2.y;
    // Screen Y runs down on some backends and up on others, which turns both axes
    // around. The second axis points to falling V, which is up in a normal map.
    let facing = select(-1.0, 1.0, dot(n, cross(dp1, dp2)) >= 0.0);
    // One factor for both axes. The limit only stops a division by zero: seen from close by,
    // these products of two small steps are tiny.
    let inv_max = facing * inverseSqrt(max(max(dot(t_raw, t_raw), dot(b_raw, b_raw)), 1e-30));
    return mat2x3<f32>(t_raw * inv_max, -b_raw * inv_max);
}

// Stretched reflection lobe of KHR_materials_anisotropy, set once per fragment: unit directions
// of the stretch and across it, and the squared roughness in both. Zero roughness means off.
var<private> aniso_along: vec3<f32>;
var<private> aniso_across: vec3<f32>;
var<private> aniso_alpha: vec2<f32>;

// Distribution times visibility. The Fresnel factor is left to the caller.
fn anisotropic_lobe(nl: f32, nv: f32, nh: f32, l: vec3<f32>, v: vec3<f32>, h: vec3<f32>) -> f32 {
    let at = aniso_alpha.x;
    let ab = aniso_alpha.y;
    let a2 = at * ab;
    let f = vec3<f32>(ab * dot(aniso_along, h), at * dot(aniso_across, h), a2 * nh);
    let w = a2 / dot(f, f);
    let distribution = a2 * w * w / PI;
    let mask_v = length(vec3<f32>(at * dot(aniso_along, v), ab * dot(aniso_across, v), nv));
    let mask_l = length(vec3<f32>(at * dot(aniso_along, l), ab * dot(aniso_across, l), nl));
    return distribution * 0.5 / (nl * mask_v + nv * mask_l);
}

fn eval_direct_brdf(
    mat: PhysicalMaterial,
    albedo: vec3<f32>,
    metallic: f32,
    roughness: f32,
    f0: vec3<f32>,
    n: vec3<f32>,
    v: vec3<f32>,
    l: vec3<f32>,
    radiance: vec3<f32>,
) -> vec3<f32> {
    let nl = saturate(dot(n, l));
    if (nl <= 0.0) {
        return vec3<f32>(0.0);
    }
    let nv = max(dot(n, v), 0.0001);
    let h = safe_unit(v + l);
    let nh = saturate(dot(n, h));
    let vh = saturate(dot(v, h));

    let a2 = roughness * roughness * roughness * roughness;
    let denom = nh * nh * (a2 - 1.0) + 1.0;
    let d = a2 / max(PI * denom * denom, 1e-6);
    let k = (roughness + 1.0) * (roughness + 1.0) * 0.125;
    let g = geometry_schlick(nl, k) * geometry_schlick(nv, k);
    let f_pow = pow(1.0 - vh, 5.0);
    var f = f0 + (vec3<f32>(grazing_reflectance(mat, metallic)) - f0) * f_pow;

    let irid = clamp(mat.iridescence_params.x, 0.0, 1.0);
    if (tria_layers && irid > 0.0) {
        let opd = 2.0 * max(mat.iridescence_params.y, 1.0) * mat.iridescence_params.z * vh;
        let irid_rgb = vec3<f32>(
            0.5 + 0.5 * cos(opd * 0.0098),
            0.5 + 0.5 * cos(opd * 0.0114),
            0.5 + 0.5 * cos(opd * 0.0135),
        );
        f = mix(f, irid_rgb, irid);
    }

    var spec = (d * g * f) / max(4.0 * nl * nv, 0.0001);
    if (tria_layers && aniso_alpha.x > 0.0) {
        spec = f * anisotropic_lobe(nl, nv, nh, l, v, h);
    }
    let transmission = clamp(mat.clearcoat_ior_trans.w, 0.0, 1.0);
    let use_eon = tria_layers && (mat.flags.x & 2u) != 0u;
    var diff: vec3<f32>;
    if (use_eon) {
        diff = eon_diffuse(albedo, roughness, n, l, v) * (1.0 - metallic) * (1.0 - transmission);
    } else {
        diff = (vec3<f32>(1.0) - f) * (1.0 - metallic) * (1.0 - transmission) * albedo / PI;
    }

    var sheen = vec3<f32>(0.0);
    if (tria_layers && (mat.flags.x & 8u) != 0u) {
        let sheen_inv_r = 1.0 / clamp(mat.sheen_color_rough.w, 0.04, 1.0);
        let sin2h = max(1.0 - nh * nh, 1e-4);
        let d_sheen = (2.0 + sheen_inv_r) * pow(sin2h, sheen_inv_r * 0.5) / TAU;
        sheen = mat.sheen_color_rough.xyz * d_sheen * 0.25;
    }

    let cc = clamp(mat.clearcoat_ior_trans.x, 0.0, 1.0);
    var cc_spec = vec3<f32>(0.0);
    var coat_atten = 1.0;
    if (tria_layers && cc > 0.0) {
        let cr = clamp(mat.clearcoat_ior_trans.y, 0.045, 1.0);
        let ca2 = cr * cr * cr * cr;
        let cd = nh * nh * (ca2 - 1.0) + 1.0;
        let d_cc = ca2 / max(PI * cd * cd, 1e-5);
        let f_cc = 0.04 + 0.96 * f_pow;
        cc_spec = vec3<f32>(cc * d_cc * f_cc * 0.25);
        coat_atten = 1.0 - cc * f_cc;
    }

    var received = nl;
    if (tria_layers && mat.flags.y > 0u) {
        let steps = f32(mat.flags.y);
        received = floor(nl * steps + 0.5) / steps;
    }
    return ((diff + spec + sheen) * coat_atten + cc_spec) * radiance * received;
}

// Mode 2 uses the same represented unjittered VP as cluster assignment.
// The world position is also the input to punctual attenuation. Establish a
// single safe stable XY tile: no division at uncertain W, no conversion of
// nonfinite/outside positions, and no arbitrary clamp across an exposed
// frustum edge. Roundoff-ambiguous tile boundaries use all punctual lights.
fn stable_cluster_tile(
    world_pos: vec3<f32>, tiles: vec2<u32>, cells: u32, near: f32,
) -> vec3<u32> {
    let row_x = fetch_cluster_query_row(cells, 0u);
    let row_y = fetch_cluster_query_row(cells, 1u);
    let row_w = fetch_cluster_query_row(cells, 2u);
    let p = vec4<f32>(world_pos, 1.0);
    let a = abs(p);
    let clip = vec3<f32>(dot(row_x, p), dot(row_y, p), dot(row_w, p));
    let magnitude = vec3<f32>(
        dot(abs(row_x), a), dot(abs(row_y), a), dot(abs(row_w), a)
    );
    // 64*f32::EPSILON covers the four represented products, their sums,
    // the bound's own rounding, and conservative device arithmetic. Reserve
    // 32*f32::MIN_POSITIVE for underflow/flush-to-zero, as in the host
    // sphere bound. Ordered tests reject NaN and overflow.
    let eps = 0.00000762939453125;
    let err = magnitude * eps + vec3<f32>(3.76158192e-37);
    let w_lower = clip.z - err.z;
    if (!(all(magnitude <= vec3<f32>(3.4e38))
        && all(abs(clip) <= vec3<f32>(3.4e38))
        && w_lower > max(near * 0.25, 1e-6)
        && all(abs(clip.xy) < vec2<f32>(clip.z)))) {
        return vec3<u32>(0u);
    }

    let ndc = clip.xy / clip.z;
    // Error in ratio X/W from bounded errors in both represented rows;
    // include division and viewport/tile arithmetic allowance. A tile
    // is safe only if the whole uncertainty interval lies inside it.
    let ndc_error = (err.xy + abs(ndc) * err.z) / w_lower
        + eps * (vec2<f32>(1.0) + abs(ndc));
    let unit = vec2<f32>(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5);
    let margin = ndc_error * 0.5;
    let lo = unit - margin;
    let hi = unit + margin;
    if (!(all(lo > vec2<f32>(0.0)) && all(hi < vec2<f32>(1.0)))) {
        return vec3<u32>(0u);
    }
    let count = vec2<f32>(tiles);
    let lower_tile = floor(lo * count);
    let upper_tile = floor(hi * count);
    if (!all(lower_tile == upper_tile)) {
        return vec3<u32>(0u);
    }
    let tile = vec2<u32>(lower_tile);
    if (!all(tile < tiles)) {
        return vec3<u32>(0u);
    }
    return vec3<u32>(tile, 1u);
}

fn eval_punctual_light(
    light: GpuLight,
    world_pos: vec3<f32>,
    mat: PhysicalMaterial,
    albedo: vec3<f32>,
    metallic: f32,
    roughness: f32,
    f0: vec3<f32>,
    n: vec3<f32>,
    v: vec3<f32>,
) -> vec3<f32> {
    let to_light = light.position_or_dir.xyz - world_pos;
    let dist = length(to_light);
    if (dist <= 1e-5) {
        return vec3<f32>(0.0);
    }
    let l_dir = to_light / dist;
    let authored_range = light.spot_dir_range.w;
    var range = max(authored_range, 1e-3);
    // The CPU attenuation and froxel assignment use the authored finite
    // radius. The old floor could illuminate beyond it, or give nonpositive
    // lights a radius on the all-light route. Preserve the old arithmetic
    // for ordinary radii and the previous handling of nonfinite values.
    if (authored_range < 1e-3 && (bitcast<u32>(authored_range) & 0x7fffffffu) < 0x7f800000u) {
        if (authored_range <= 0.0) {
            return vec3<f32>(0.0);
        }
        range = authored_range;
    }
    let ratio = clamp(dist / range, 0.0, 1.0);
    let win = max(1.0 - ratio * ratio * ratio * ratio, 0.0);
    var atten = light.color_intensity.w * (win * win) / (dist * dist + 1.0);
    if (light.position_or_dir.w > 1.5) {
        let spot_dir = safe_unit(light.spot_dir_range.xyz);
        let cos_t = dot(-l_dir, spot_dir);
        let ang = clamp(
            (cos_t - light.spot_angles.y) / max(light.spot_angles.x - light.spot_angles.y, 1e-4),
            0.0,
            1.0,
        );
        atten = atten * ang * ang;
    }
    if (light.spot_angles.z > 0.5 && atten > 1e-6 && (mat.flags.x & 512u) == 0u) {
        atten = atten * local_shadow(light, world_pos, n, l_dir, dist);
    }
    if (atten <= 1e-6) {
        // A small scalar intensity alone does not bound authored HDR RGB
        // radiance. Admit the finite positive unshadowed contribution when
        // its represented radiance exceeds the existing cutoff. Leave the
        // linked-shadow path, zero/negative attenuation, nonfinite values
        // and ordinary above-cutoff arithmetic unchanged.
        let rgb = light.color_intensity.rgb;
        if (!(light.spot_angles.z <= 0.5 && atten > 0.0
            && all(rgb >= vec3<f32>(0.0))
            && all((bitcast<vec3<u32>>(rgb) & vec3<u32>(0x7fffffffu)) < vec3<u32>(0x7f800000u))
            && any(rgb * atten > vec3<f32>(1e-6)))) {
            return vec3<f32>(0.0);
        }
    }
    return eval_direct_brdf(mat, albedo, metallic, roughness, f0, n, v, l_dir, light.color_intensity.rgb * atten);
}

fn apply_fog(color: vec3<f32>, cam_dist: f32) -> vec3<f32> {
    let mode = u_globals.fog_color.w;
    if (!tria_fog || mode < 0.5) {
        return color;
    }
    var factor = 0.0;
    if (mode < 1.5) {
        let denom = max(u_globals.fog_params.y - u_globals.fog_params.x, 1e-5);
        factor = clamp((cam_dist - u_globals.fog_params.x) / denom, 0.0, 1.0);
    } else if (mode < 2.5) {
        factor = clamp(1.0 - exp(-max(u_globals.fog_params.z, 0.0) * cam_dist), 0.0, 1.0);
    } else {
        let dd = max(u_globals.fog_params.z, 0.0) * cam_dist;
        factor = clamp(1.0 - exp(-(dd * dd)), 0.0, 1.0);
    }
    // What is behind has the fog already: light that is added fades to none, a filter to clear.
    var lost = u_globals.fog_color.rgb;
    if (tria_add) { lost = vec3<f32>(0.0); }
    if (tria_multiply) { lost = vec3<f32>(1.0); }
    return mix(color, lost, factor);
}

// What the blend state of the pipeline wants.
fn blended(color: vec3<f32>, alpha: f32) -> vec4<f32> {
    if (tria_multiply) { return vec4<f32>(color * alpha, alpha); }
    return vec4<f32>(color, alpha);
}

// Zero UV gradients have no texture footprint. Explicit level-zero
// sampling avoids undefined anisotropic footprints while retaining the
// original implicit mipmapped sampling for all nonconstant UVs. Evaluate
// both derivatives in uniform control flow before any discard.
fn constant_uv(uv: vec2<f32>) -> bool {
    let dx = dpdx(uv);
    let dy = dpdy(uv);
    return all(dx == vec2<f32>(0.0)) && all(dy == vec2<f32>(0.0));
}

// Scale of the reflectance at normal incidence, and what is added at grazing angles.
fn split_sum(nv: f32, roughness: f32) -> vec2<f32> {
    if (tria_glass) {
        // The table has made room for the picture behind. These are fitted to its integrals: at
        // most 0.022 off for the second number and 0.055 for the sum, 0.002 and 0.014 on average.
        let x = sqrt(nv);
        let y = roughness;
        let p = vec4<f32>(1.0, x, x * x, x * x * x);
        let grazing = exp2(dot(p, vec4<f32>(
            0.038 + y * (-2.975 + y * (-8.235 + y * 8.058)),
            -0.026 + y * (6.456 - y * 14.527),
            -4.274 + y * 10.799,
            -9.418)));
        let all = exp2(dot(p, vec4<f32>(
            -0.006 + y * (-0.902 + y * (2.046 - y * 0.788)),
            0.024 + y * (0.536 - y * 3.394),
            0.057 + y * 0.941,
            -0.094)));
        return vec2<f32>(max(all - grazing, 0.0), grazing);
    }
    return textureSampleLevel(t_brdf_lut, s_ibl, vec2<f32>(nv, roughness), 0.0).rg;
}

// One level of the picture behind, with cubic weights: four reads between texels give the sixteen
// texels around, and no squares show where a level is stretched over many pixels.
fn behind_level(uv: vec2<f32>, level: f32) -> vec4<f32> {
    let size = vec2<f32>(textureDimensions(t_brdf_lut, i32(level)));
    let at = uv * size - vec2<f32>(0.5);
    let f = fract(at);
    let g = vec2<f32>(1.0) - f;
    let w0 = g * g * g / 6.0;
    let w1 = vec2<f32>(2.0 / 3.0) - 0.5 * f * f * (vec2<f32>(2.0) - f);
    let w3 = f * f * f / 6.0;
    let near = w0 + w1;
    let far = vec2<f32>(1.0) - near;
    let first = (floor(at) - vec2<f32>(0.5) + w1 / near) / size;
    let last = (floor(at) + vec2<f32>(1.5) + w3 / far) / size;
    return (textureSampleLevel(t_brdf_lut, s_ibl, first, level) * near.x
            + textureSampleLevel(t_brdf_lut, s_ibl, vec2<f32>(last.x, first.y), level) * far.x) * near.y
        + (textureSampleLevel(t_brdf_lut, s_ibl, vec2<f32>(first.x, last.y), level) * near.x
            + textureSampleLevel(t_brdf_lut, s_ibl, last, level) * far.x) * far.y;
}

// The scene behind a piece of glass: bent on the way through its thickness, colored by what the
// glass swallows, and blurred by a rough surface. `lit` is what the surface sends back itself.
fn through_glass(
    mat: PhysicalMaterial, lit: vec3<f32>, albedo: vec3<f32>, coverage: f32, share: f32,
    roughness: f32, ior: f32, f0: vec3<f32>, f90: f32, n: vec3<f32>, v: vec3<f32>,
    pos: vec3<f32>, scale: f32,
) -> vec4<f32> {
    let way = refract(-v, n, 1.0 / ior) * mat.anisotropy.w * scale;
    let clip = u_globals.view_proj * vec4<f32>(pos + way, 1.0);
    let uv = clamp(vec2<f32>(clip.x, -clip.y) / max(clip.w, 1e-6) * 0.5 + vec2<f32>(0.5), vec2<f32>(0.0), vec2<f32>(1.0));
    // A rough surface spreads the light over a share of the picture's height, and the more so
    // the more it bends it.
    let size = vec2<f32>(textureDimensions(t_brdf_lut, 0));
    let alpha = roughness * roughness;
    let spread = size.y * 0.15 * alpha * clamp(ior * 2.0 - 2.0, 0.0, 1.0);
    var behind: vec4<f32>;
    if (roughness <= 0.045 || spread <= 0.5) {
        behind = textureSampleLevel(t_brdf_lut, s_ibl, uv, 0.0);
    } else {
        let last = max(floor(log2(min(size.x, size.y)) + 0.0001) - 2.0, 0.0);
        let level = min(log2(1.0 + spread), last);
        let whole = floor(level);
        behind = behind_level(uv, whole);
        if (level > whole) {
            behind = mix(behind, behind_level(uv, whole + 1.0), level - whole);
        }
    }
    let nv = clamp(dot(n, v), 0.0, 1.0);
    let mirrored = clamp(f0 + (vec3<f32>(f90) - f0) * pow(1.0 - nv, 5.0), vec3<f32>(0.0), vec3<f32>(1.0));
    let packed = mat.flags.w;
    let kept = vec3<f32>(vec3<u32>(packed, packed >> 7u, packed >> 14u) & vec3<u32>(127u)) / 127.0;
    // Squared because the bits hold roots, and the longer the way, the darker.
    let color = albedo * (vec3<f32>(1.0) - mirrored) * pow(kept * kept, vec3<f32>(scale)) * share;
    let seen = lit + behind.rgb * color;
    if (behind.a >= 1.0) {
        return vec4<f32>(seen, coverage);
    }
    // The page is behind. It can be dimmed but not colored, so the glass lays a film of its own
    // color over it.
    let film = (1.0 - behind.a) * (1.0 - dot(color, vec3<f32>(1.0 / 3.0)));
    let a = clamp(max(mix(1.0, behind.a, share) + film, max(lit.r, max(lit.g, lit.b))), 0.001, 1.0);
    return vec4<f32>((seen + color * film) / a, coverage * a);
}

// Whether a plane has cut this point from its mesh.
fn cut_away(point: vec3<f32>) -> bool {
    for (var i = 0u; i < 6u; i = i + 1u) {
        let plane = u_csm.clip_planes[i];
        if (dot(plane.xyz, point) + plane.w < 0.0) { return true; }
    }
    return false;
}

// Where the way to the eye leaves a solid through a cut: the direction out of it there, and how far
// that is. Zeros on the outside of the solid, and a negative number on the inside where no plane has
// cut it open on the way.
fn cut_through(point: vec3<f32>, normal: vec3<f32>, facet: vec3<f32>) -> vec4<f32> {
    let to_cam = u_globals.eye_time.xyz - point;
    let v = mesh_view_direction(to_cam);
    if (dot(normal, facet) * dot(v, facet) >= 0.0) {
        return vec4<f32>(0.0);
    }
    var nearest = length(to_cam);
    if (tria_parallel && u_globals.light_counts.w != 0u) {
        nearest = 1e30;
    }
    var out = vec4<f32>(0.0, 0.0, 0.0, -1.0);
    for (var i = 0u; i < 6u; i = i + 1u) {
        let plane = u_csm.clip_planes[i];
        let fall = dot(plane.xyz, v);
        if (fall < 0.0) {
            let way = (dot(plane.xyz, point) + plane.w) / -fall;
            if (way < nearest) {
                nearest = way;
                out = vec4<f32>(-safe_unit(plane.xyz), max(way, 1e-6));
            }
        }
    }
    return out;
}

@fragment
fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool) -> @location(0) vec4<f32> {
    var mat: PhysicalMaterial;
    if (tria_layers) {
        mat = fetch_material(p.mat_index);
    } else {
        mat = fetch_plain_material(p.mat_index);
    }

    // Evaluate derivatives & texture samples BEFORE any non-uniform discard
    var dp1 = vec3<f32>(0.0);
    var dp2 = vec3<f32>(0.0);
    if (tria_lit || tria_caps) {
        dp1 = dpdx(p.world_pos);
        dp2 = dpdy(p.world_pos);
    }
    let fallback_n = cross(dp2, dp1);

    // A missing map is white, and the normal map is then never read.
    var tex_base = vec4<f32>(1.0);
    var tex_norm = vec4<f32>(1.0);
    var tex_mr = vec4<f32>(1.0);
    var tex_ao = vec4<f32>(1.0);
    var tex_em = vec4<f32>(1.0);
    var duv1 = vec2<f32>(0.0);
    var duv2 = vec2<f32>(0.0);
    // Each material slot has an independent UV transform; for example a
    // zero normal-map scale must not disable the base-map mip filtering.
    if (tria_base_map) {
        let uv_base = apply_uv_xform(p.uv.xy, mat.uv_base, mat.uv_rot0.x);
        tex_base = textureSample(t_base_color, s_base_color, uv_base);
        if (constant_uv(uv_base)) {
            tex_base = textureSampleLevel(t_base_color, s_base_color, uv_base, 0.0);
        }
    }
    if (tria_normal_map || tria_layers) {
        // Both the normal sample and its derivative tangent frame use this domain.
        let norm_coord = select(p.uv.xy, p.uv.zw, (mat.flags.x & 8192u) != 0u);
        let uv_norm = apply_uv_xform(norm_coord, mat.uv_normal, mat.uv_rot0.y);
        duv1 = dpdx(uv_norm);
        duv2 = dpdy(uv_norm);
        tex_norm = textureSample(t_normal, s_normal, uv_norm);
        if (constant_uv(uv_norm)) {
            tex_norm = textureSampleLevel(t_normal, s_normal, uv_norm, 0.0);
        }
    }
    if (tria_surface_maps) {
        let mr_coord = select(p.uv.xy, p.uv.zw, (mat.flags.x & 4096u) != 0u);
        let uv_mr = apply_uv_xform(mr_coord, mat.uv_mr, mat.uv_rot0.z);
        let ao_coord = select(p.uv.xy, p.uv.zw, (mat.flags.x & 1024u) != 0u);
        let uv_ao = apply_uv_xform(ao_coord, mat.uv_ao, mat.uv_rot0.w);
        tex_mr = textureSample(t_mr, s_mr, uv_mr);
        tex_ao = textureSample(t_occlusion, s_occlusion, uv_ao);
        if (constant_uv(uv_mr)) {
            tex_mr = textureSampleLevel(t_mr, s_mr, uv_mr, 0.0);
        }
        if (constant_uv(uv_ao)) {
            tex_ao = textureSampleLevel(t_occlusion, s_occlusion, uv_ao, 0.0);
        }
    }
    if (tria_emissive_map) {
        let em_coord = select(p.uv.xy, p.uv.zw, (mat.flags.x & 2048u) != 0u);
        let uv_em = apply_uv_xform(em_coord, mat.uv_emissive, mat.uv_rot1.x);
        tex_em = textureSample(t_emissive, s_emissive, uv_em);
        if (constant_uv(uv_em)) {
            tex_em = textureSampleLevel(t_emissive, s_emissive, uv_em, 0.0);
        }
    }

    if (tria_cut && cut_away(p.world_pos)) {
        discard;
    }
    var base = tex_base * mat.base_color * p.vertex_color;
    let cutoff = mat.emissive_cutoff.w;
    // Glass keeps its depth, and what is not there at all must hide nothing.
    if (tria_glass && base.a <= 0.0) {
        discard;
    }
    if (tria_mask && cutoff >= 0.0) {
        var mask_alpha = base.a;
        // Both perspective interpolation and normalized hardware texture
        // filtering can perturb a mathematically uniform alpha by one ULP.
        // Substitute only proven constants, never the sampled RGB or varying
        // alpha, and keep the original strict comparison.
        if (mat.flags.z != 0u) {
            let vertex_alpha = select(p.vertex_color.a, p.mask_vertex_alpha.x, p.mask_vertex_alpha.y != 0.0);
            // Match canonical CPU MASK multiplication order: factor × vertex,
            // then the texture alpha. Reassociation can change a cutoff ULP.
            mask_alpha = (mat.base_color.a * vertex_alpha) * mat.anisotropy.w;
        } else if (p.mask_vertex_alpha.y != 0.0) {
            if ((mat.flags.x & 16384u) != 0u) {
                // Proved ordinary nearest decoded varying alpha: canonical
                // CPU factor × authored vertex, then the actual texture sample.
                mask_alpha = (mat.base_color.a * p.mask_vertex_alpha.x) * tex_base.a;
            } else {
                mask_alpha = tex_base.a * mat.base_color.a * p.mask_vertex_alpha.x;
            }
        }
        if (mask_alpha < cutoff) {
            discard;
        }
    }
    // A negative packed cutoff selects blending: -1 uses coverage
    // alpha, -2 approximates optical transmission with full coverage.
    let final_alpha = select(base.a, 1.0, cutoff != -1.0);

    var at = vec3<f32>(0.0);
    if (tria_lit || tria_caps) { at = p.world_pos; }
    var view_depth = 0.0;
    if (tria_shadows || tria_lights) { view_depth = p.view_depth; }
    var cut = vec4<f32>(0.0);
    // A material that is opaque and single sided is that of a solid.
    if (tria_caps && cutoff == 0.0 && (mat.flags.x & 16u) == 0u) {
        cut = cut_through(at, p.world_normal, fallback_n);
        if (cut.w < 0.0) {
            discard;
        }
        if (cut.w > 0.0) {
            let way = cut.w * mesh_view_direction(u_globals.eye_time.xyz - at);
            if (tria_parallel && u_globals.light_counts.w != 0u) {
                view_depth = view_depth - cut.w;
            } else {
                view_depth = view_depth * (1.0 - cut.w / length(u_globals.eye_time.xyz - at));
            }
            at = at + way;
            base = vec4<f32>(select(mat.base_color.rgb, u_csm.clip_cap.rgb, u_csm.clip_cap.w < 1.5), 1.0);
            // No texture and no light of its own.
            tex_mr = vec4<f32>(1.0);
            tex_ao = vec4<f32>(1.0);
            mat.emissive_cutoff = vec4<f32>(0.0);
            mat.pbr_params.z = 0.0;
            mat.anisotropy.x = 0.0;
        }
    }

    // Unlit fast path bypasses lighting, fog, and tone mapping
    if (!tria_lit || (tria_unlit && (mat.flags.x & 1u) != 0u)) {
        return blended(base.rgb, final_alpha);
    }

    let to_cam = u_globals.eye_time.xyz - at;
    let cam_dist = length(to_cam);
    let v = mesh_view_direction(to_cam);
    var n = safe_unit(select(fallback_n, p.world_normal, dot(p.world_normal, p.world_normal) > 1e-12));
    // Seen from behind when the normal and the side of the triangle that shows disagree. The
    // normal alone cannot tell: at the rim of a round shape it points away from the eye.
    var reverse_authored_x = false;
    if (dot(n, fallback_n) * dot(v, fallback_n) < 0.0) {
        if (tria_normal_map && !front_facing && (mat.flags.x & 32768u) != 0u) {
            let normal_side = dot(n, fallback_n);
            let view_side = dot(v, fallback_n);
            // The actual rear face and old normal-reversal decision
            // must both hold. Do not extend the correction to uncertain
            // geometry, missing/interpolation-degenerate authored data.
            let hand = abs(p.world_tangent.w);
            let authored_normal_sq = dot(p.world_normal, p.world_normal);
            reverse_authored_x =
                authored_normal_sq > 1e-12 && bitcast<u32>(authored_normal_sq) < 0x7f800000u
                && (bitcast<u32>(normal_side) & 0x7fffffffu) < 0x7f800000u
                && (bitcast<u32>(view_side) & 0x7fffffffu) < 0x7f800000u
                && hand > 0.5 && bitcast<u32>(hand) < 0x7f800000u;
        }
        n = -n;
    }
    if (tria_caps && cut.w > 0.0) {
        n = cut.xyz;
    }

    // Tangent-space normal map (vertex tangent or derivative cotangent frame fallback)
    if (tria_normal_map && (mat.flags.x & 4u) != 0u && mat.pbr_params.z != 0.0) {
        let map_n = vec3<f32>(
            (tex_norm.x * 2.0 - 1.0) * mat.pbr_params.z,
            (tex_norm.y * 2.0 - 1.0) * mat.pbr_params.z,
            tex_norm.z * 2.0 - 1.0,
        );
        let axes = surface_tangents(n, p.world_tangent, p.static_source_tangent, dp1, dp2, duv1, duv2, reverse_authored_x);
        n = safe_unit(axes * map_n.xy + n * map_n.z);
    }

    if (tria_layers && (mat.flags.x & 224u) != 0u) {
        return blended(view_shading(mat, base.rgb, p.clip_pos.z, n, v), final_alpha);
    }

    let albedo = base.rgb;
    let metallic = clamp(mat.pbr_params.x * tex_mr.b, 0.0, 1.0);
    let roughness = clamp(mat.pbr_params.y * tex_mr.g, 0.045, 1.0);
    let ao = mix(1.0, tex_ao.r, clamp(mat.pbr_params.w, 0.0, 1.0));
    let emissive = mat.emissive_cutoff.xyz * tex_em.rgb;

    let ior = max(mat.clearcoat_ior_trans.z, 1.0);
    let f0 = mix(dielectric_f0(mat, ior), albedo, metallic);
    let f90 = grazing_reflectance(mat, metallic);
    let transmission = clamp(mat.clearcoat_ior_trans.w, 0.0, 1.0);
    let nv = max(dot(n, v), 0.0001);

    // Normal that mirrors the environment, bent towards the eye across a stretched highlight.
    var mirror_n = n;
    let stretch = mat.anisotropy.x;
    if (tria_layers && stretch > 0.0) {
        let axes = surface_tangents(n, p.world_tangent, p.static_source_tangent, dp1, dp2, duv1, duv2, false);
        let turn = mat.anisotropy.yz;
        aniso_along = safe_unit(safe_unit(axes[0]) * turn.x + safe_unit(axes[1]) * turn.y);
        aniso_across = cross(n, aniso_along);
        let alpha = roughness * roughness;
        aniso_alpha = vec2<f32>(mix(alpha, 1.0, stretch * stretch), alpha);
        let bent = cross(cross(aniso_across, v), aniso_across);
        mirror_n = safe_unit(mix(bent, n, pow(1.0 - stretch * (1.0 - roughness), 4.0)));
    }

    var linear = emissive;

    // Ambient / Split-Sum IBL (SH9 diffuse irradiance + 6-face GGX specular cubemap)
    if (tria_environment && u_ibl.flags.x != 0u) {
        let ibl_intensity = u_ibl.hemi_ground.w;
        let irr = evaluate_sh9(n) * ibl_intensity;
        let refl = reflect(-v, n);
        let mip = roughness * u_globals.fog_params.w;
        let prefiltered = textureSampleLevel(t_env, s_ibl, reflect(-v, mirror_n), mip).rgb * ibl_intensity;
        let brdf = split_sum(nv, roughness);
        let f_rough = f0 + (max(vec3<f32>(f90 * (1.0 - roughness)), f0) - f0) * pow(1.0 - nv, 5.0);
        let kd = (vec3<f32>(1.0) - f_rough) * (1.0 - metallic) * (1.0 - transmission);
        let spec_ibl = prefiltered * (f_rough * brdf.x + vec3<f32>(f90 * brdf.y));
        var cc_ibl = vec3<f32>(0.0);
        let cc = clamp(mat.clearcoat_ior_trans.x, 0.0, 1.0);
        if (tria_layers && cc > 0.0) {
            let cr = clamp(mat.clearcoat_ior_trans.y, 0.045, 1.0);
            let cc_env = textureSampleLevel(t_env, s_ibl, refl, cr * u_globals.fog_params.w).rgb * ibl_intensity;
            let cc_brdf = split_sum(nv, cr);
            let f_cc = 0.04 + 0.96 * pow(1.0 - nv, 5.0);
            cc_ibl = cc_env * (cc * (f_cc * cc_brdf.x + cc_brdf.y));
        }
        var trans_ibl = vec3<f32>(0.0);
        if (tria_layers && transmission > 0.0) {
            let refr = refract(-v, n, 1.0 / ior);
            let refr_dir = select(refl, refr, dot(refr, refr) > 1e-4);
            let refr_env = textureSampleLevel(t_env, s_ibl, refr_dir, roughness * u_globals.fog_params.w).rgb * ibl_intensity;
            trans_ibl = refr_env * albedo * transmission * (1.0 - metallic);
        }
        if (tria_glass && transmission > 0.0 && mat.emissive_cutoff.w < 0.0) {
            trans_ibl = vec3<f32>(0.0); // The scene is seen in its place.
        }
        linear = linear + (kd * irr * albedo + spec_ibl + cc_ibl + trans_ibl) * ao;
    } else {
        linear = linear + u_globals.ambient.rgb * albedo * ao;
        if (tria_hemisphere && u_ibl.flags.y != 0u) {
            let sky_t = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
            let hemi = mix(u_ibl.hemi_ground.rgb, u_ibl.hemi_sky.rgb, sky_t) * u_ibl.hemi_sky.w;
            linear = linear + hemi * albedo * (1.0 - metallic * 0.5) * ao;
        }
        if (tria_probe && u_ibl.flags.z != 0u) {
            let irr = evaluate_sh9(n) * u_ibl.hemi_ground.w;
            linear = linear + irr * albedo * (1.0 - metallic * 0.5) * ao;
        }
    }

    if (tria_glass && transmission > 0.0 && mat.emissive_cutoff.w < 0.0 && u_ibl.flags.x == 0u) {
        // Light from all sides is scattered back only by what does not go through.
        linear = emissive + (linear - emissive) * (1.0 - transmission);
    }

    // Primary directional sun + 4-cascade CSM shadow visibility
    if (tria_sun && u_globals.sun_dir.w > 0.5) {
        let sun_l = u_globals.sun_dir.xyz;
        let nl = saturate(dot(n, sun_l));
        var vis = 1.0;
        if (tria_shadows && nl > 0.0 && (mat.flags.x & 512u) == 0u) {
            vis = csm_visibility(at, n, view_depth, nl);
        }
        if (vis > 0.0) {
            linear = linear + eval_direct_brdf(mat, albedo, metallic, roughness, f0, n, v, sun_l, u_globals.sun_color.rgb * vis);
        }
    }

    // Clustered Forward+ dynamic point & spot lights (128+ lights)
    let total_lights = u_globals.light_counts.x;
    if (tria_lights && total_lights > 0u) {
        var clustered = u_globals.cluster_params.w != 0u;
        if (clustered) {
            let tiles_x = u_globals.cluster_params.x;
            let tiles_y = u_globals.cluster_params.y;
            let slices_z = u_globals.cluster_params.z;
            let near = u_globals.cluster_depth.x;
            let far = u_globals.cluster_depth.y;
            var tile = vec2<u32>(0u);
            if (u_globals.cluster_params.w == 2u) {
                let cells = tiles_x * tiles_y * slices_z;
                let stable = stable_cluster_tile(at, vec2<u32>(tiles_x, tiles_y), cells, near);
                tile = stable.xy;
                clustered = stable.z != 0u;
            } else {
                // Preserve the existing non-jittered fragment-screen arithmetic.
                let vp_w = max(u_globals.cluster_depth.z, 1.0);
                let vp_h = max(u_globals.cluster_depth.w, 1.0);
                let tx = min(u32((p.clip_pos.x / vp_w) * f32(tiles_x)), tiles_x - 1u);
                let ty = min(u32((p.clip_pos.y / vp_h) * f32(tiles_y)), tiles_y - 1u);
                tile = vec2<u32>(tx, ty);
            }
            if (clustered) {
                let d_clamped = clamp(view_depth, near, far);
                let log_ratio = max(log(far / near), 1e-5);
                let tz = min(u32(floor((log(d_clamped / near) / log_ratio) * f32(slices_z))), slices_z - 1u);
                let c_idx = (tz * tiles_y + tile.y) * tiles_x + tile.x;
                let cell = fetch_cluster_cell(c_idx);
                for (var i: u32 = 0u; i < cell.y; i = i + 1u) {
                    let li = fetch_cluster_index(cell.x + i);
                    if (li < total_lights) {
                        linear = linear + eval_punctual_light(fetch_light(li), at, mat, albedo, metallic, roughness, f0, n, v);
                    }
                }
            }
        }
        if (!clustered) {
            for (var li: u32 = 0u; li < total_lights; li = li + 1u) {
                linear = linear + eval_punctual_light(fetch_light(li), at, mat, albedo, metallic, roughness, f0, n, v);
            }
        }
    }

    // Rectangular area lights follow the point and spot lights in the buffer
    if (tria_lights) { for (var ri: u32 = 0u; ri < u_globals.light_counts.y; ri = ri + 1u) {
        linear = linear + eval_rect_light(fetch_light(total_lights + ri), at, mat, albedo, metallic, roughness, f0, n, v);
    } }

    // Directional lights without shadows come last in the buffer
    let first_directional = total_lights + u_globals.light_counts.y;
    if (tria_lights) { for (var di: u32 = 0u; di < u_globals.light_counts.z; di = di + 1u) {
        let light = fetch_light(first_directional + di);
        linear = linear + eval_direct_brdf(mat, albedo, metallic, roughness, f0, n, v, light.position_or_dir.xyz, light.color_intensity.rgb);
    } }

    // Atmospheric fog
    linear = apply_fog(linear, cam_dist);

    if (tria_glass && transmission > 0.0 && mat.emissive_cutoff.w < 0.0) {
        // The picture behind has the fog in front of the glass already.
        linear = max(linear - apply_fog(vec3<f32>(0.0), cam_dist) * transmission * (1.0 - metallic), vec3<f32>(0.0));
    }

    // In neutral default post-process mode, apply per-fragment Reinhard before alpha blending
    // so unlit surfaces and clear colors stay exact while lit PBR matches reference parity.
    // A filter is a share of the light behind it, not light.
    if (u_globals.sun_color.w > 0.5 && !tria_multiply) {
        linear = linear / (vec3<f32>(1.0) + max(linear, vec3<f32>(0.0)));
    }

    if (tria_glass && transmission > 0.0 && mat.emissive_cutoff.w < 0.0) {
        return through_glass(mat, linear, albedo, final_alpha, transmission * (1.0 - metallic),
            roughness, ior, f0, f90, n, v, at, p.mask_vertex_alpha.x);
    }

    // True alpha coverage can be exactly zero; optical attenuation must
    // not create a surface where coverage says there is none.
    let out_alpha = select(final_alpha, clamp(final_alpha * (1.0 - transmission * 0.85), 0.0, 1.0), transmission > 0.0 && cutoff < 0.0);
    if (tria_multiply) { return blended(linear, out_alpha); }
    return vec4<f32>(linear, out_alpha);
}

// Only the host-proven original all-untextured opaque unlit batch uses
// this entry point. The fallback base texture is exactly white. Keep the
// generic Opaque(0) discard for finite signed vertex alpha (validated mesh
// colors need not be in [0,1]), and the same final alpha of one. Reuse the
// original vertex stage and its interpolation; no lighting or map access.
@fragment
fn fs_unlit_opaque_untextured(
    @location(4) vertex_color: vec4<f32>,
    @location(6) @interpolate(flat) mat_index: u32,
) -> @location(0) vec4<f32> {
    let base = fetch_material_base_color(mat_index) * vertex_color;
    if (base.a < 0.0) {
        discard;
    }
    return vec4<f32>(base.rgb, 1.0);
}

// Static triangle batches have no active skin/morph/raw expansion; the
// original vertex layout is unchanged, but this entry only consumes the
// position, center color and exact per-instance record index.
struct StaticUnlitVertexIn {
    @location(0) position: vec3<f32>,
    @location(4) color: vec4<f32>,
    @location(8) draw_id: u32,
};

struct StaticUnlitVertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(4) @interpolate(perspective, center) vertex_color: vec4<f32>,
    @location(6) @interpolate(flat) material_tint: vec4<f32>,
};

@vertex
fn vs_unlit_opaque_untextured_static(v: StaticUnlitVertexIn) -> StaticUnlitVertexOut {
    let rec = fetch_static_draw_record(v.draw_id);
    // Keep separate model and VP products, in exactly the original order.
    let world = rec.model * vec4<f32>(v.position, 1.0);
    var out: StaticUnlitVertexOut;
    out.clip_pos = u_globals.view_proj * world;
    out.vertex_color = v.color;
    out.material_tint = fetch_material_base_color(rec.mat_index);
    return out;
}

// All vertices of an instance fetch the same tint. Flat interpolation
// transports it without modifying the original center vertex-color varying.
@fragment
fn fs_unlit_opaque_untextured_static(
    @location(4) @interpolate(perspective, center) vertex_color: vec4<f32>,
    @location(6) @interpolate(flat) material_tint: vec4<f32>,
) -> @location(0) vec4<f32> {
    let base = material_tint * vertex_color;
    if (base.a < 0.0) {
        discard;
    }
    return vec4<f32>(base.rgb, 1.0);
}

// Marks the pixels of a selected object for its outline.
@fragment
fn fs_selection(p: VertexOut) -> @location(0) vec4<f32> {
    let mat = fetch_material(p.mat_index);
    let uv = apply_uv_xform(p.uv.xy, mat.uv_base, mat.uv_rot0.x);
    var tex_a = textureSample(t_base_color, s_base_color, uv).a;
    if (constant_uv(uv)) {
        tex_a = textureSampleLevel(t_base_color, s_base_color, uv, 0.0).a;
    }
    var alpha = tex_a * mat.base_color.a * p.vertex_color.a;
    if (mat.flags.z != 0u) {
        let vertex_alpha = select(p.vertex_color.a, p.mask_vertex_alpha.x, p.mask_vertex_alpha.y != 0.0);
        alpha = (mat.base_color.a * vertex_alpha) * mat.anisotropy.w;
    }
    if (alpha < mat.emissive_cutoff.w || (tria_cut && cut_away(p.world_pos))) {
        discard;
    }
    return vec4<f32>(1.0);
}

// Fragment entry point for LineList and PointList mesh draws (reusing full GPU morph/skin vertex path)
@fragment
fn fs_primitive(p: VertexOut) -> @location(0) vec4<f32> {
    if (tria_cut && cut_away(p.world_pos)) {
        discard;
    }
    let mat = fetch_material(p.mat_index);
    let col = mat.base_color * p.vertex_color;
    // Raw primitives do not sample a texture. The MASK marker separates
    // cutoff zero from Opaque, and identifies the exact per-primitive
    // range for varying line masks or the authored singleton point alpha.
    if (mat.flags.w != 0u) {
        var vertex_alpha = p.vertex_color.a;
        if (mat.flags.w == 2u) {
            // Native line interpolation can extrapolate even at a covered
            // MSAA sample. Clamp only MASK alpha to the two actual endpoints,
            // not the mesh-wide range or the existing center RGBA.
            vertex_alpha = clamp(vertex_alpha, p.mask_vertex_alpha.x, p.mask_vertex_alpha.y);
        } else if (mat.flags.w == 3u || p.mask_vertex_alpha.y != 0.0) {
            vertex_alpha = p.mask_vertex_alpha.x;
        }
        if (mat.base_color.a * vertex_alpha < mat.emissive_cutoff.w) {
            discard;
        }
    }
    // Lines and points do not model optical transmission.
    return blended(col.rgb + mat.emissive_cutoff.xyz, select(col.a, 1.0, mat.emissive_cutoff.w != -1.0));
}

// Points, and lines without a MASK, that no plane cuts and no skin or morph target moves. Everything that
// `fs_primitive` computes for them is linear in the vertex color, so it is done once a vertex.
struct StaticPrimitiveOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) @interpolate(perspective, center) color: vec4<f32>,
};

@vertex
fn vs_primitive_static(v: StaticUnlitVertexIn) -> StaticPrimitiveOut {
    let rec = fetch_static_draw_record(v.draw_id);
    let mat = fetch_primitive_material(rec.mat_index);
    let world = rec.model * vec4<f32>(v.position, 1.0);
    let color = mat.base_color * v.color;
    var out: StaticPrimitiveOut;
    out.clip_pos = u_globals.view_proj * world;
    out.color = vec4<f32>(color.rgb + mat.emissive_cutoff.xyz, select(color.a, 1.0, mat.emissive_cutoff.w != -1.0));
    // A masked point has one alpha. Outside of the clip volume it leaves no fragment.
    if (mat.mask != 0u && color.a < mat.emissive_cutoff.w) { out.clip_pos = vec4<f32>(0.0, 0.0, 2.0, 1.0); }
    return out;
}

@fragment
fn fs_primitive_static(p: StaticPrimitiveOut) -> @location(0) vec4<f32> {
    return blended(p.color.rgb, p.color.a);
}
