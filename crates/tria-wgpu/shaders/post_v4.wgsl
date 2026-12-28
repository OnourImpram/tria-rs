// Tria.rs v1.0.0 Full HDR Post-Processing WGSL Shader:
// Ambient occlusion (1x & 4x MSAA) + Bloom Downsample/Upsample Mip Pyramid +
// Exposure + ACES/AgX/Reinhard/Linear Tone Map + Chromatic Aberration + Vignette + FXAA + sRGB

struct PostUniform {
    exposure: f32,
    vignette: f32,
    chromatic_aberration: f32,
    tone_map_mode: u32, // 0 = ACES, 1 = AgX, 2 = Reinhard, 3 = Linear/Passthrough, 4 = Cineon, 5 = Neutral
    bloom_threshold: f32,
    bloom_intensity: f32,
    texel_x: f32,
    texel_y: f32,
    flags: u32,         // bit0=encode_srgb, bit1=apply_bloom, bit2=apply_ssao, bit3=bloom_first_mip
                        // bit5=the page behind the canvas is seen where the alpha is below one
    grain_seed: u32,
    film_grain: f32,
    _pad0: u32,
    outline_color: vec4<f32>,
    outline_hidden_color: vec4<f32>,
};

struct SsaoUniform {
    view_proj: mat4x4<f32>,
    inv_view_proj: mat4x4<f32>,
    params: vec4<f32>,     // radius, bias, intensity, pixels per world unit at w = 1
    resolution: vec4<f32>, // src_w, src_h, inv_w, inv_h
};

@group(0) @binding(0) var<uniform> u_post: PostUniform;
@group(0) @binding(1) var t_color: texture_2d<f32>;
@group(0) @binding(2) var t_bloom: texture_2d<f32>;
@group(0) @binding(3) var t_ao: texture_2d<f32>;
@group(0) @binding(4) var s_linear: sampler;
// Share of a pixel under a visible outline in red, under a hidden one in green.
@group(0) @binding(5) var t_outline: texture_2d<f32>;

@group(1) @binding(0) var<uniform> u_ssao: SsaoUniform;
// Read as plain numbers, because WebGL2 cannot load texels from a depth texture type.
@group(1) @binding(1) var t_depth_1x: texture_2d<f32>;
// === TRIA_MSAA_BINDINGS_BEGIN ===
@group(1) @binding(2) var t_depth_ms: texture_depth_multisampled_2d;
// === TRIA_MSAA_BINDINGS_END ===

struct FsIn {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

// The framebuffer of a WebGL canvas counts its rows from the bottom.
override upside_down: bool = false;

// Where the fragment is in the picture, whichever way up the target is.
fn pixel_of(in: FsIn) -> vec2<f32> {
    if (upside_down) {
        return vec2<f32>(in.pos.x, 1.0 / u_post.texel_y - in.pos.y);
    }
    return in.pos.xy;
}

// The pixel of the picture under this fragment. A linear sampler gives the same only if its driver
// rounds the weights of the neighbours to nothing, and a very bright neighbour shows if it does not.
fn own_pixel(uv: vec2<f32>) -> vec4<f32> {
    return textureLoad(t_color, vec2<i32>(uv * vec2<f32>(textureDimensions(t_color))), 0);
}

@vertex
fn vs_fullscreen(@builtin(vertex_index) idx: u32) -> FsIn {
    var positions = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -3.0),
        vec2<f32>(-1.0, 1.0),
        vec2<f32>(3.0, 1.0),
    );
    let p = positions[idx];
    var out: FsIn;
    out.pos = vec4<f32>(p.x, select(p.y, -p.y, upside_down), 0.0, 1.0);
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

// Same transform and linear-light output contract as tria_math::Color::agx_tonemap.
fn tonemap_agx(x: vec3<f32>) -> vec3<f32> {
    // Columns of AgX inset * linear-sRGB-to-Rec.2020, composed once offline.
    let input = mat3x3<f32>(
        vec3<f32>(0.54481208, 0.14041935, 0.08881714),
        vec3<f32>(0.37379744, 0.75410778, 0.17885976),
        vec3<f32>(0.08138096, 0.10539675, 0.73231543),
    );
    let outset = mat3x3<f32>(
        vec3<f32>(1.1271006, -0.14132977, -0.14132977),
        vec3<f32>(-0.11060664, 1.1578237, -0.11060664),
        vec3<f32>(-0.01649394, -0.01649394, 1.2519364),
    );
    let to_srgb = mat3x3<f32>(
        vec3<f32>(1.6605, -0.1246, -0.0182),
        vec3<f32>(-0.5876, 1.1329, -0.1006),
        vec3<f32>(-0.0728, -0.0083, 1.1187),
    );
    let log_axes = log2(max(input * x, vec3<f32>(1e-10)));
    let t = clamp((log_axes + 12.47393) / (4.026069 + 12.47393), vec3<f32>(0.0), vec3<f32>(1.0));
    let t2 = t * t;
    let t4 = t2 * t2;
    let fitted = 15.5 * t4 * t2 - 40.14 * t4 * t + 31.96 * t4 - 6.868 * t2 * t
        + 0.4298 * t2 + 0.1191 * t - 0.00232;
    let linear = pow(max(outset * fitted, vec3<f32>(0.0)), vec3<f32>(2.2));
    return clamp(to_srgb * linear, vec3<f32>(0.0), vec3<f32>(1.0));
}

// Film print curve of Hejl and Burgess-Dawson, returned as linear light.
fn tonemap_cineon(c: vec3<f32>) -> vec3<f32> {
    let x = max(c - vec3<f32>(0.004), vec3<f32>(0.0));
    return pow((x * (6.2 * x + 0.5)) / (x * (6.2 * x + 1.7) + 0.06), vec3<f32>(2.2));
}

// Khronos PBR Neutral: keeps base colors as authored and compresses highlights only.
fn tonemap_neutral(c: vec3<f32>) -> vec3<f32> {
    let start = 0.8 - 0.04;
    var rgb = max(c, vec3<f32>(0.0));
    let low = min(rgb.r, min(rgb.g, rgb.b));
    rgb = rgb - select(0.04, low - 6.25 * low * low, low < 0.08);
    let peak = max(rgb.r, max(rgb.g, rgb.b));
    if (peak < start) {
        return rgb;
    }
    let room = 1.0 - start;
    let new_peak = 1.0 - room * room / (peak + room - start);
    let white = 1.0 - 1.0 / (0.15 * (peak - new_peak) + 1.0);
    return mix(rgb * new_peak / peak, vec3<f32>(new_peak), white);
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

// --- Ambient occlusion from depth (McGuire, Mara and Luebke 2012, "Scalable Ambient
// Obscurance"). `compute_ssao` in tria-render/src/raster.rs is the same code. ---
const SSAO_TAPS: i32 = 16;

fn ssao_point(at: vec2<i32>, depth: f32) -> vec3<f32> {
    let uv = (vec2<f32>(at) + vec2<f32>(0.5)) * u_ssao.resolution.zw;
    let h = u_ssao.inv_view_proj * vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, depth, 1.0);
    return h.xyz / h.w;
}

fn ssao_neighbor(i: i32) -> vec2<i32> {
    if (i == 0) { return vec2<i32>(1, 0); }
    if (i == 1) { return vec2<i32>(-1, 0); }
    if (i == 2) { return vec2<i32>(0, -1); }
    return vec2<i32>(0, 1);
}

// Steps to the nearer neighbor on each axis, so that edges keep the normal of their surface.
fn ssao_normal(right: vec3<f32>, left: vec3<f32>, up: vec3<f32>, down: vec3<f32>) -> vec3<f32> {
    let dx = select(-left, right, (dot(right, right) < dot(left, left) && dot(right, right) > 0.0) || dot(left, left) == 0.0);
    let dy = select(-down, up, (dot(up, up) < dot(down, down) && dot(up, up) > 0.0) || dot(down, down) == 0.0);
    let n = cross(dx, dy);
    return n * inverseSqrt(max(dot(n, n), 1e-30));
}

// Radius on the image in pixels.
fn ssao_spread(p: vec3<f32>) -> f32 {
    let w = (u_ssao.view_proj * vec4<f32>(p, 1.0)).w;
    return clamp(u_ssao.params.x * u_ssao.params.w / max(w, 1e-4), 2.0, 128.0);
}

fn ssao_turn(at: vec2<f32>) -> f32 {
    let i = floor(at);
    return fract(52.982918 * fract(0.06711056 * i.x + 0.00583715 * i.y)) * 6.2831853;
}

fn ssao_offset(i: i32, turn: f32, spread: f32) -> vec2<i32> {
    let r = sqrt((f32(i) + 0.5) / f32(SSAO_TAPS)) * spread;
    let angle = f32(i) * 2.3999632 + turn;
    return vec2<i32>(round(vec2<f32>(cos(angle), sin(angle)) * r));
}

fn ssao_occlusion(v: vec3<f32>, n: vec3<f32>) -> f32 {
    let vv = dot(v, v);
    let near = max(1.0 - vv / (u_ssao.params.x * u_ssao.params.x), 0.0);
    return near * near * max(dot(v, n) - u_ssao.params.y, 0.0) / sqrt(vv + 1e-6);
}

fn ssao_visibility(sum: f32) -> f32 {
    return clamp(1.0 - 5.0 * u_ssao.params.z * sum / f32(SSAO_TAPS), 0.0, 1.0);
}

@fragment
fn fs_ssao(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(u_ssao.resolution.xy);
    let last = dim - vec2<i32>(1);
    let at = clamp(vec2<i32>(in.uv * u_ssao.resolution.xy), vec2<i32>(0), last);
    let d = textureLoad(t_depth_1x, at, 0).r;
    if (d >= 0.99999) {
        return vec4<f32>(1.0);
    }
    let p = ssao_point(at, d);
    var side: array<vec3<f32>, 4>;
    for (var i: i32 = 0; i < 4; i = i + 1) {
        let q = clamp(at + ssao_neighbor(i), vec2<i32>(0), last);
        side[i] = ssao_point(q, textureLoad(t_depth_1x, q, 0).r) - p;
    }
    let n = ssao_normal(side[0], side[1], side[2], side[3]);
    let spread = ssao_spread(p);
    let turn = ssao_turn(in.pos.xy);
    var sum = 0.0;
    for (var i: i32 = 0; i < SSAO_TAPS; i = i + 1) {
        let q = clamp(at + ssao_offset(i, turn, spread), vec2<i32>(0), last);
        // Clear depth represents no surface, so it cannot occlude this point.
        let sample_depth = textureLoad(t_depth_1x, q, 0).r;
        if (sample_depth >= 0.99999) {
            continue;
        }
        sum = sum + ssao_occlusion(ssao_point(q, sample_depth) - p, n);
    }
    return vec4<f32>(vec3<f32>(ssao_visibility(sum)), 1.0);
}

// === TRIA_MSAA_BEGIN ===
@fragment
fn fs_ssao_msaa(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(u_ssao.resolution.xy);
    let last = dim - vec2<i32>(1);
    let at = clamp(vec2<i32>(in.uv * u_ssao.resolution.xy), vec2<i32>(0), last);
    let d = textureLoad(t_depth_ms, at, 0);
    if (d >= 0.99999) {
        return vec4<f32>(1.0);
    }
    let p = ssao_point(at, d);
    var side: array<vec3<f32>, 4>;
    for (var i: i32 = 0; i < 4; i = i + 1) {
        let q = clamp(at + ssao_neighbor(i), vec2<i32>(0), last);
        side[i] = ssao_point(q, textureLoad(t_depth_ms, q, 0)) - p;
    }
    let n = ssao_normal(side[0], side[1], side[2], side[3]);
    let spread = ssao_spread(p);
    let turn = ssao_turn(in.pos.xy);
    var sum = 0.0;
    for (var i: i32 = 0; i < SSAO_TAPS; i = i + 1) {
        let q = clamp(at + ssao_offset(i, turn, spread), vec2<i32>(0), last);
        // Clear depth represents no surface, so it cannot occlude this point.
        let sample_depth = textureLoad(t_depth_ms, q, 0);
        if (sample_depth >= 0.99999) {
            continue;
        }
        sum = sum + ssao_occlusion(ssao_point(q, sample_depth) - p, n);
    }
    return vec4<f32>(vec3<f32>(ssao_visibility(sum)), 1.0);
}
// === TRIA_MSAA_END ===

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

fn scramble(v: u32) -> u32 {
    let state = v * 747796405u + 2891336453u;
    let word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}

// `film_grain` in tria-render/src/post.rs is the same code.
fn film_grain(color: vec3<f32>, at: vec2<u32>) -> vec3<f32> {
    let bits = scramble(at.x + scramble(at.y + scramble(u_post.grain_seed)));
    let noise = f32(bits >> 8u) / 16777216.0 - 0.5;
    let v = max(sqrt(max(color, vec3<f32>(0.0))) + noise * u_post.film_grain * 0.25, vec3<f32>(0.0));
    return v * v;
}

// Exposure, tone map, vignette and grain.
fn graded(color: vec3<f32>, from_middle: vec2<f32>, at: vec2<u32>) -> vec3<f32> {
    var col = color;
    col = col * max(u_post.exposure, 0.0);

    if (u_post.tone_map_mode == 0u) {
        col = tonemap_aces(col);
    } else if (u_post.tone_map_mode == 1u) {
        col = tonemap_agx(col);
    } else if (u_post.tone_map_mode == 2u) {
        col = col / (col + vec3<f32>(1.0));
    } else if (u_post.tone_map_mode == 4u) {
        col = tonemap_cineon(col);
    } else if (u_post.tone_map_mode == 5u) {
        col = tonemap_neutral(col);
    } else {
        col = clamp(col, vec3<f32>(0.0), vec3<f32>(1.0));
    }

    let dist_sq = dot(from_middle, from_middle);
    let vig = 1.0 - clamp(dist_sq * u_post.vignette * 1.8, 0.0, 0.85);
    col = col * vig;

    if (u_post.film_grain > 0.0) {
        col = film_grain(col, at);
    }
    return col;
}

// A canvas mixes its colors with those of the page as they are encoded. What covers a part of a
// pixel is encoded as it would be alone, and a glow that covers nothing is added to the page.
fn over_the_page(col: vec3<f32>, alpha: f32) -> vec3<f32> {
    let covered = min(col, vec3<f32>(alpha));
    return linear_to_srgb(covered / max(alpha, 1.0e-6)) * alpha + linear_to_srgb(col - covered);
}

// --- Main HDR Post-Process Composite ---
@fragment
fn fs_main(in: FsIn) -> @location(0) vec4<f32> {
    let center = in.uv - vec2<f32>(0.5, 0.5);
    let base_sample = own_pixel(in.uv);
    var col = base_sample.rgb;
    var glow = vec3<f32>(0.0);
    if (u_post.chromatic_aberration != 0.0) {
        let ca = center * u_post.chromatic_aberration * 0.012;
        col.r = textureSample(t_color, s_linear, in.uv + ca).r;
        col.b = textureSample(t_color, s_linear, in.uv - ca).b;
    }
    if ((u_post.flags & 4u) != 0u) {
        col = col * textureSample(t_ao, s_linear, in.uv).r;
    }
    if ((u_post.flags & 2u) != 0u) {
        glow = textureSample(t_bloom, s_linear, in.uv).rgb * max(u_post.bloom_intensity, 0.0);
        col = col + glow;
    }
    let at = vec2<u32>(pixel_of(in));
    let see_through = (u_post.flags & 32u) != 0u && base_sample.a < 1.0;
    if (see_through) {
        // The glow lies beside what covers the pixel and on top of it.
        var body = vec3<f32>(0.0);
        if (base_sample.a > 0.0) {
            body = graded((col - glow) / base_sample.a + glow, center, at) * base_sample.a;
        } else {
            glow = col;
        }
        // No grain on the bare page.
        if (any(glow > vec3<f32>(0.0))) {
            glow = graded(glow, center, at);
        }
        col = body + glow * (1.0 - base_sample.a);
    } else {
        col = graded(col, center, at);
    }
    var alpha = base_sample.a;
    if ((u_post.flags & 16u) != 0u) {
        let cover = textureLoad(t_outline, vec2<i32>(pixel_of(in)), 0).rg
            * vec2<f32>(u_post.outline_color.a, u_post.outline_hidden_color.a);
        col = mix(col, u_post.outline_color.rgb, cover.x);
        col = mix(col, u_post.outline_hidden_color.rgb, cover.y);
        alpha = alpha + (1.0 - alpha) * (cover.x + cover.y);
    }

    if ((u_post.flags & 1u) != 0u) {
        if (see_through) {
            col = over_the_page(col, alpha);
        } else {
            col = linear_to_srgb(col);
        }
    }
    return vec4<f32>(col, alpha);
}

// Host-proven final-target linear composite with exact unit exposure,
// no active or authored post effects, and no shadow/outline/FXAA graph.
// The original neutral path already applies any lit Reinhard in the scene.
// Keep the same filter, clamp, transfer function and sampled alpha.
@fragment
fn fs_post_linear_plain(in: FsIn) -> @location(0) vec4<f32> {
    let base = own_pixel(in.uv);
    return vec4<f32>(clamp(base.rgb, vec3<f32>(0.0), vec3<f32>(1.0)), base.a);
}

@fragment
fn fs_post_linear_plain_encode(in: FsIn) -> @location(0) vec4<f32> {
    let base = own_pixel(in.uv);
    let col = clamp(base.rgb, vec3<f32>(0.0), vec3<f32>(1.0));
    return vec4<f32>(linear_to_srgb(col), base.a);
}

// --- FXAA 3.11-style Perceptual Luma Edge Smoothing ---
// `fxaa` in tria-render/src/post.rs is the same code.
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

    let near = 0.5 * (
        textureSample(t_color, s_linear, in.uv + dir * (1.0 / 3.0 - 0.5))
        + textureSample(t_color, s_linear, in.uv + dir * (2.0 / 3.0 - 0.5))
    );
    let far = near * 0.5 + 0.25 * (
        textureSample(t_color, s_linear, in.uv + dir * -0.5)
        + textureSample(t_color, s_linear, in.uv + dir * 0.5)
    );
    let l_b = sqrt(max(luma_rgb(far.rgb), 0.0));
    let smoothed = select(far, near, l_b < l_min || l_b > l_max);
    let out = select(c_m, smoothed, l_range > max(0.0312, l_max * 0.125));
    var out_rgb = out.rgb;
    // Seen through, the cover of a pixel is smoothed with its color.
    let alpha = select(c_m.a, out.a, (u_post.flags & 32u) != 0u);
    if ((u_post.flags & 1u) != 0u) {
        if ((u_post.flags & 32u) != 0u && alpha < 1.0) {
            out_rgb = over_the_page(out_rgb, alpha);
        } else {
            out_rgb = linear_to_srgb(out_rgb);
        }
    }
    return vec4<f32>(out_rgb, alpha);
}
