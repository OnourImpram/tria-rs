// Tria.rs v0.4.0 Post-Processing WGSL Shader (ACES / AgX Tone Mapping + Vignette + Chromatic Aberration)

struct PostUniform {
    exposure: f32,
    vignette: f32,
    chromatic_aberration: f32,
    tone_map_mode: u32, // 0 = ACES, 1 = AgX, 2 = Reinhard
};

@group(0) @binding(0) var<uniform> u_post: PostUniform;
@group(0) @binding(1) var t_color: texture_2d<f32>;
@group(0) @binding(2) var s_linear: sampler;

struct FsIn {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_fullscreen(@builtin(vertex_index) idx: u32) -> FsIn {
    var positions = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -3.0),
        vec2<f32>(-1.0, 1.0),
        vec2<f32>(3.0, 1.0)
    );
    let p = positions[idx];
    var out: FsIn;
    out.pos = vec4<f32>(p, 0.0, 1.0);
    out.uv = vec2<f32>(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
    return out;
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
        vec3<f32>(0.079224, 0.079166, 0.879143)
    );
    let v = max(m * x, vec3<f32>(1e-6));
    let logged = clamp((log2(v) + 12.47393) / 16.5, vec3<f32>(0.0), vec3<f32>(1.0));
    let t = logged * logged * (vec3<f32>(3.0) - 2.0 * logged);
    return clamp(t, vec3<f32>(0.0), vec3<f32>(1.0));
}

@fragment
fn fs_main(in: FsIn) -> @location(0) vec4<f32> {
    let center = in.uv - vec2<f32>(0.5, 0.5);
    let ca = center * u_post.chromatic_aberration * 0.012;
    let r = textureSample(t_color, s_linear, in.uv + ca).r;
    let g = textureSample(t_color, s_linear, in.uv).g;
    let b = textureSample(t_color, s_linear, in.uv - ca).b;
    var col = vec3<f32>(r, g, b) * max(u_post.exposure, 0.0);

    if (u_post.tone_map_mode == 1u) {
        col = tonemap_agx(col);
    } else if (u_post.tone_map_mode == 2u) {
        col = col / (col + vec3<f32>(1.0));
    } else {
        col = tonemap_aces(col);
    }

    let dist_sq = dot(center, center);
    let vig = 1.0 - clamp(dist_sq * u_post.vignette * 1.8, 0.0, 0.85);
    col = col * vig;

    return vec4<f32>(col, 1.0);
}
