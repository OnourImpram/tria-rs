// Tria.rs v1.0.0 Full HDR Post-Processing WGSL Shader:
// Screen-Space Depth SSAO (1x & 4x MSAA) + Bloom Downsample/Upsample Mip Pyramid +
// Exposure + ACES/AgX/Reinhard/Linear Tone Map + Chromatic Aberration + Vignette + FXAA + sRGB

struct PostUniform {
    exposure: f32,
    vignette: f32,
    chromatic_aberration: f32,
    tone_map_mode: u32, // 0 = ACES, 1 = AgX, 2 = Reinhard, 3 = Linear/Passthrough
    bloom_threshold: f32,
    bloom_intensity: f32,
    texel_x: f32,
    texel_y: f32,
    flags: u32,         // bit0=encode_srgb, bit1=apply_bloom, bit2=apply_ssao, bit3=bloom_first_mip
    _pad0: u32,
    _pad1: u32,
    _pad2: u32,
};

struct SsaoUniform {
    projection: mat4x4<f32>,
    inv_projection: mat4x4<f32>,
    params: vec4<f32>,     // radius, bias, intensity, 0
    resolution: vec4<f32>, // src_w, src_h, inv_w, inv_h
};

@group(0) @binding(0) var<uniform> u_post: PostUniform;
@group(0) @binding(1) var t_color: texture_2d<f32>;
@group(0) @binding(2) var t_bloom: texture_2d<f32>;
@group(0) @binding(3) var t_ao: texture_2d<f32>;
@group(0) @binding(4) var s_linear: sampler;

// === TRIA_SSAO_BINDINGS_BEGIN ===
@group(1) @binding(0) var<uniform> u_ssao: SsaoUniform;
@group(1) @binding(1) var t_depth_1x: texture_depth_2d;
@group(1) @binding(2) var t_depth_ms: texture_depth_multisampled_2d;
// === TRIA_SSAO_BINDINGS_END ===

struct FsIn {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_fullscreen(@builtin(vertex_index) idx: u32) -> FsIn {
    var positions = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -3.0),
        vec2<f32>(-1.0, 1.0),
        vec2<f32>(3.0, 1.0),
    );
    let p = positions[idx];
    var out: FsIn;
    out.pos = vec4<f32>(p, 0.0, 1.0);
    out.uv = vec2<f32>(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
    return out;
}

fn luma_rgb(c: vec3<f32>) -> f32 {
    return dot(c, vec3<f32>(0.2126, 0.7152, 0.0722));
}

fn linear_to_srgb(c: vec3<f32>) -> vec3<f32> {
    let clamped = max(c, vec3<f32>(0.0));
    let high = 1.055 * pow(clamped, vec3<f32>(1.0 / 2.4)) - vec3<f32>(0.055);
    return select(12.92 * clamped, high, clamped > vec3<f32>(0.0031308));
}

fn tonemap_aces(x: vec3<f32>) -> vec3<f32> {
    let a = 2.51;
    let b = 0.03;
    let c = 2.43;
    let d = 0.59;
    let e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), vec3<f32>(0.0), vec3<f32>(1.0));
}

fn tonemap_agx(x: vec3<f32>) -> vec3<f32> {
    let m = mat3x3<f32>(
        vec3<f32>(0.842479, 0.042328, 0.042376),
        vec3<f32>(0.078434, 0.878469, 0.078434),
        vec3<f32>(0.079224, 0.079166, 0.879143),
    );
    let v = max(m * x, vec3<f32>(1e-6));
    let logged = clamp((log2(v) + 12.47393) / 16.5, vec3<f32>(0.0), vec3<f32>(1.0));
    let t = logged * logged * (vec3<f32>(3.0) - 2.0 * logged);
    return clamp(t, vec3<f32>(0.0), vec3<f32>(1.0));
}

// --- Bloom Downsample (soft-knee threshold on mip 0 + 13-tap Karis-weighted filter) ---
fn prefilter_bright(c: vec3<f32>, threshold: f32) -> vec3<f32> {
    let lum = luma_rgb(max(c, vec3<f32>(0.0)));
    let knee = threshold * 0.25 + 1e-4;
    let soft = clamp(lum - threshold + knee, 0.0, 2.0 * knee);
    let contrib = max(lum - threshold, (soft * soft) / (4.0 * knee));
    return max(c, vec3<f32>(0.0)) * (contrib / max(lum, 1e-5));
}

@fragment
fn fs_bloom_downsample(in: FsIn) -> @location(0) vec4<f32> {
    let d = vec2<f32>(u_post.texel_x, u_post.texel_y);
    let c0 = textureSample(t_color, s_linear, in.uv).rgb;
    let c1 = textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, -d.y)).rgb;
    let c2 = textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, -d.y)).rgb;
    let c3 = textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, d.y)).rgb;
    let c4 = textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, d.y)).rgb;
    let c5 = textureSample(t_color, s_linear, in.uv + vec2<f32>(-2.0 * d.x, 0.0)).rgb;
    let c6 = textureSample(t_color, s_linear, in.uv + vec2<f32>(2.0 * d.x, 0.0)).rgb;
    let c7 = textureSample(t_color, s_linear, in.uv + vec2<f32>(0.0, -2.0 * d.y)).rgb;
    let c8 = textureSample(t_color, s_linear, in.uv + vec2<f32>(0.0, 2.0 * d.y)).rgb;

    var avg = c0 * 0.25 + (c1 + c2 + c3 + c4) * 0.125 + (c5 + c6 + c7 + c8) * 0.0625;
    if ((u_post.flags & 8u) != 0u) {
        avg = prefilter_bright(avg, u_post.bloom_threshold);
    }
    return vec4<f32>(max(avg, vec3<f32>(0.0)), 1.0);
}

// --- Bloom Tent Upsample (blended additively onto destination mip) ---
@fragment
fn fs_bloom_upsample(in: FsIn) -> @location(0) vec4<f32> {
    let d = vec2<f32>(u_post.texel_x, u_post.texel_y);
    var sum = textureSample(t_color, s_linear, in.uv).rgb * 4.0;
    sum = sum + (textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, 0.0)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, 0.0)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(0.0, -d.y)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(0.0, d.y)).rgb) * 2.0;
    sum = sum + textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, -d.y)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, -d.y)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, d.y)).rgb
        + textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, d.y)).rgb;
    return vec4<f32>(sum / 16.0, 1.0);
}

// === TRIA_SSAO_DEPTH_BEGIN ===
// --- Screen-Space Depth SSAO (1x and 4x MSAA) ---
fn view_pos_from_depth(uv: vec2<f32>, depth: f32) -> vec3<f32> {
    let ndc = vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, depth, 1.0);
    let v = u_ssao.inv_projection * ndc;
    return v.xyz / max(abs(v.w), 1e-6) * sign(v.w + 1e-12);
}

fn ssao_sample_kernel(i: u32) -> vec2<f32> {
    let angle = f32(i) * 2.3999632; // Golden angle
    let r = sqrt((f32(i) + 0.5) / 12.0);
    return vec2<f32>(cos(angle) * r, sin(angle) * r);
}

@fragment
fn fs_ssao(in: FsIn) -> @location(0) vec4<f32> {
    let src_dim = vec2<i32>(i32(u_ssao.resolution.x), i32(u_ssao.resolution.y));
    let coord = clamp(vec2<i32>(in.uv * u_ssao.resolution.xy), vec2<i32>(0), src_dim - vec2<i32>(1));
    let d0 = textureLoad(t_depth_1x, coord, 0);
    if (d0 >= 0.9999) {
        return vec4<f32>(1.0, 1.0, 1.0, 1.0);
    }
    let p0 = view_pos_from_depth(in.uv, d0);
    let radius_px = clamp(u_ssao.params.x * 16.0, 2.0, 24.0);
    let rot = fract(sin(dot(in.pos.xy, vec2<f32>(12.9898, 78.233))) * 43758.5453) * 6.2831853;
    let cs = cos(rot);
    let sn = sin(rot);
    var occ = 0.0;
    for (var i: u32 = 0u; i < 12u; i = i + 1u) {
        let k = ssao_sample_kernel(i);
        let rk = vec2<f32>(k.x * cs - k.y * sn, k.x * sn + k.y * cs) * radius_px;
        let sc = clamp(coord + vec2<i32>(rk), vec2<i32>(0), src_dim - vec2<i32>(1));
        let ds = textureLoad(t_depth_1x, sc, 0);
        let ps = view_pos_from_depth((vec2<f32>(sc) + vec2<f32>(0.5)) * u_ssao.resolution.zw, ds);
        let diff_z = ps.z - p0.z; // View space -Z is forward, closer surface has larger z
        let dist = length(ps - p0);
        let range_check = smoothstep(u_ssao.params.x * 2.0, 0.0, dist);
        if (diff_z > u_ssao.params.y && dist < u_ssao.params.x * 2.0) {
            occ = occ + range_check;
        }
    }
    let ao = clamp(1.0 - (occ / 12.0) * u_ssao.params.z, 0.15, 1.0);
    return vec4<f32>(ao, ao, ao, 1.0);
}

@fragment
fn fs_ssao_msaa(in: FsIn) -> @location(0) vec4<f32> {
    let src_dim = vec2<i32>(i32(u_ssao.resolution.x), i32(u_ssao.resolution.y));
    let coord = clamp(vec2<i32>(in.uv * u_ssao.resolution.xy), vec2<i32>(0), src_dim - vec2<i32>(1));
    let d0 = textureLoad(t_depth_ms, coord, 0);
    if (d0 >= 0.9999) {
        return vec4<f32>(1.0, 1.0, 1.0, 1.0);
    }
    let p0 = view_pos_from_depth(in.uv, d0);
    let radius_px = clamp(u_ssao.params.x * 16.0, 2.0, 24.0);
    let rot = fract(sin(dot(in.pos.xy, vec2<f32>(12.9898, 78.233))) * 43758.5453) * 6.2831853;
    let cs = cos(rot);
    let sn = sin(rot);
    var occ = 0.0;
    for (var i: u32 = 0u; i < 12u; i = i + 1u) {
        let k = ssao_sample_kernel(i);
        let rk = vec2<f32>(k.x * cs - k.y * sn, k.x * sn + k.y * cs) * radius_px;
        let sc = clamp(coord + vec2<i32>(rk), vec2<i32>(0), src_dim - vec2<i32>(1));
        let ds = textureLoad(t_depth_ms, sc, 0);
        let ps = view_pos_from_depth((vec2<f32>(sc) + vec2<f32>(0.5)) * u_ssao.resolution.zw, ds);
        let diff_z = ps.z - p0.z;
        let dist = length(ps - p0);
        let range_check = smoothstep(u_ssao.params.x * 2.0, 0.0, dist);
        if (diff_z > u_ssao.params.y && dist < u_ssao.params.x * 2.0) {
            occ = occ + range_check;
        }
    }
    let ao = clamp(1.0 - (occ / 12.0) * u_ssao.params.z, 0.15, 1.0);
    return vec4<f32>(ao, ao, ao, 1.0);
}
// === TRIA_SSAO_DEPTH_END ===

@fragment
fn fs_ssao_blur(in: FsIn) -> @location(0) vec4<f32> {
    let d = vec2<f32>(u_post.texel_x, u_post.texel_y);
    var sum = 0.0;
    for (var y: i32 = -1; y <= 1; y = y + 1) {
        for (var x: i32 = -1; x <= 1; x = x + 1) {
            sum = sum + textureSample(t_color, s_linear, in.uv + vec2<f32>(f32(x), f32(y)) * d).r;
        }
    }
    let ao = sum / 9.0;
    return vec4<f32>(ao, ao, ao, 1.0);
}

// --- Main HDR Post-Process Composite ---
@fragment
fn fs_main(in: FsIn) -> @location(0) vec4<f32> {
    let center = in.uv - vec2<f32>(0.5, 0.5);
    let ca = center * u_post.chromatic_aberration * 0.012;
    let base_sample = textureSample(t_color, s_linear, in.uv);
    let r = textureSample(t_color, s_linear, in.uv + ca).r;
    let g = base_sample.g;
    let b = textureSample(t_color, s_linear, in.uv - ca).b;
    let bloom = textureSample(t_bloom, s_linear, in.uv).rgb;
    let ao = textureSample(t_ao, s_linear, in.uv).r;

    var col = vec3<f32>(r, g, b);
    if ((u_post.flags & 4u) != 0u) {
        col = col * ao;
    }
    if ((u_post.flags & 2u) != 0u) {
        col = col + bloom * max(u_post.bloom_intensity, 0.0);
    }
    col = col * max(u_post.exposure, 0.0);

    if (u_post.tone_map_mode == 0u) {
        col = tonemap_aces(col);
    } else if (u_post.tone_map_mode == 1u) {
        col = tonemap_agx(col);
    } else if (u_post.tone_map_mode == 2u) {
        col = col / (col + vec3<f32>(1.0));
    } else {
        col = clamp(col, vec3<f32>(0.0), vec3<f32>(1.0));
    }

    let dist_sq = dot(center, center);
    let vig = 1.0 - clamp(dist_sq * u_post.vignette * 1.8, 0.0, 0.85);
    col = col * vig;

    if ((u_post.flags & 1u) != 0u) {
        col = linear_to_srgb(col);
    }
    return vec4<f32>(col, base_sample.a);
}

// --- FXAA 3.11-style Perceptual Luma Edge Smoothing ---
@fragment
fn fs_fxaa(in: FsIn) -> @location(0) vec4<f32> {
    let d = vec2<f32>(u_post.texel_x, u_post.texel_y);
    let c_m = textureSample(t_color, s_linear, in.uv);
    let c_nw = textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, -d.y)).rgb;
    let c_ne = textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, -d.y)).rgb;
    let c_sw = textureSample(t_color, s_linear, in.uv + vec2<f32>(-d.x, d.y)).rgb;
    let c_se = textureSample(t_color, s_linear, in.uv + vec2<f32>(d.x, d.y)).rgb;

    let l_m = sqrt(max(luma_rgb(c_m.rgb), 0.0));
    let l_nw = sqrt(max(luma_rgb(c_nw), 0.0));
    let l_ne = sqrt(max(luma_rgb(c_ne), 0.0));
    let l_sw = sqrt(max(luma_rgb(c_sw), 0.0));
    let l_se = sqrt(max(luma_rgb(c_se), 0.0));

    let l_min = min(l_m, min(min(l_nw, l_ne), min(l_sw, l_se)));
    let l_max = max(l_m, max(max(l_nw, l_ne), max(l_sw, l_se)));
    let l_range = l_max - l_min;

    var dir = vec2<f32>(
        -((l_nw + l_ne) - (l_sw + l_se)),
        ((l_nw + l_sw) - (l_ne + l_se)),
    );
    let dir_reduce = max((l_nw + l_ne + l_sw + l_se) * 0.03125, 1.0 / 128.0);
    let rcp_dir = 1.0 / (min(abs(dir.x), abs(dir.y)) + dir_reduce);
    dir = clamp(dir * rcp_dir, vec2<f32>(-8.0), vec2<f32>(8.0)) * d;

    let rgb_a = 0.5 * (
        textureSample(t_color, s_linear, in.uv + dir * (1.0 / 3.0 - 0.5)).rgb
        + textureSample(t_color, s_linear, in.uv + dir * (2.0 / 3.0 - 0.5)).rgb
    );
    let rgb_b = rgb_a * 0.5 + 0.25 * (
        textureSample(t_color, s_linear, in.uv + dir * -0.5).rgb
        + textureSample(t_color, s_linear, in.uv + dir * 0.5).rgb
    );
    let l_b = sqrt(max(luma_rgb(rgb_b), 0.0));
    let smoothed = select(rgb_b, rgb_a, l_b < l_min || l_b > l_max);
    var out_rgb = select(c_m.rgb, smoothed, l_range > max(0.0312, l_max * 0.125));
    if ((u_post.flags & 1u) != 0u) {
        out_rgb = linear_to_srgb(out_rgb);
    }
    return vec4<f32>(out_rgb, c_m.a);
}
