// Tria.rs v0.5.0 Cascaded Shadow Map (4-Cascade PCF) WGSL Shader

struct CsmUniform {
    light_vp: array<mat4x4<f32>, 4>,
    split_depths: vec4<f32>,
    bias_params: vec4<f32>, // x = depth_bias, y = normal_bias, z = texel_size
};

@group(0) @binding(0) var<uniform> u_csm: CsmUniform;
@group(0) @binding(1) var t_shadow: texture_depth_2d_array;
@group(0) @binding(2) var s_shadow: sampler_comparison;

struct ShadowIn {
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) view_depth: f32,
};

fn select_cascade(view_depth: f32) -> i32 {
    if (view_depth < u_csm.split_depths.x) { return 0; }
    if (view_depth < u_csm.split_depths.y) { return 1; }
    if (view_depth < u_csm.split_depths.z) { return 2; }
    return 3;
}

@fragment
fn fs_csm_visibility(in: ShadowIn) -> @location(0) vec4<f32> {
    let cascade = select_cascade(in.view_depth);
    let biased_pos = in.world_pos + normalize(in.world_normal) * u_csm.bias_params.y;
    let clip = u_csm.light_vp[cascade] * vec4<f32>(biased_pos, 1.0);
    let ndc = clip.xyz / max(clip.w, 1e-5);
    let uv = vec2<f32>(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5);
    let cmp_depth = clamp(ndc.z - u_csm.bias_params.x, 0.0, 1.0);
    let texel = max(u_csm.bias_params.z, 0.0005);

    var vis: f32 = 0.0;
    for (var oy: i32 = -1; oy <= 1; oy = oy + 1) {
        for (var ox: i32 = -1; ox <= 1; ox = ox + 1) {
            let offset = vec2<f32>(f32(ox), f32(oy)) * texel;
            vis = vis + textureSampleCompare(t_shadow, s_shadow, uv + offset, cascade, cmp_depth);
        }
    }
    let shadow_factor = vis / 9.0;
    return vec4<f32>(shadow_factor, shadow_factor, shadow_factor, 1.0);
}
