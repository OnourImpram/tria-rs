// Tria forward renderer. All colors except texture storage and final output
// are linear. Direction points from a surface towards the sun.
struct Globals {
    view_projection: mat4x4f,
    sun_projection: mat4x4f,
    eye: vec4f,
    sun: vec4f,
    radiance: vec4f,
    ambient: vec4f,
    settings: vec4f, // reciprocal shadow resolution and three reserved floats
}

@group(0) @binding(0) var<uniform> globals: Globals;
@group(1) @binding(0) var base_map: texture_2d<f32>;
@group(1) @binding(1) var base_sampler: sampler;
@group(2) @binding(0) var depth_map: texture_depth_2d;
@group(2) @binding(1) var depth_sampler: sampler_comparison;

struct VertexIn {
    @location(0) position: vec3f,
    @location(1) normal: vec3f,
    @location(2) uv: vec2f,
    @location(3) c0: vec4f,
    @location(4) c1: vec4f,
    @location(5) c2: vec4f,
    @location(6) c3: vec4f,
    @location(7) n0: vec4f,
    @location(8) n1: vec4f,
    @location(9) n2: vec4f,
    @location(10) base: vec4f,
    @location(11) params: vec4f, // metallic, roughness, unlit, alpha cutoff
    @location(12) emission: vec4f,
}

struct VertexOut {
    @builtin(position) clip: vec4f,
    @location(0) world: vec3f,
    @location(1) normal: vec3f,
    @location(2) uv: vec2f,
    @location(3) @interpolate(flat) base: vec4f,
    @location(4) @interpolate(flat) params: vec4f,
    @location(5) @interpolate(flat) emission: vec3f,
}

fn world_position(v: VertexIn) -> vec4f {
    return mat4x4f(v.c0, v.c1, v.c2, v.c3) * vec4f(v.position, 1.0);
}

@vertex fn vs_color(v: VertexIn) -> VertexOut {
    let p = world_position(v);
    var out: VertexOut;
    out.clip = globals.view_projection * p;
    out.world = p.xyz;
    out.normal = mat3x3f(v.n0.xyz, v.n1.xyz, v.n2.xyz) * v.normal;
    out.uv = v.uv;
    out.base = v.base;
    out.params = v.params;
    out.emission = v.emission.xyz;
    return out;
}

struct ShadowOut {
    @builtin(position) clip: vec4f,
    @location(0) uv: vec2f,
    @location(1) @interpolate(flat) alpha: vec2f,
}

@vertex fn vs_shadow(v: VertexIn) -> ShadowOut {
    var out: ShadowOut;
    out.clip = globals.sun_projection * world_position(v);
    out.uv = v.uv;
    out.alpha = vec2f(v.base.a, v.params.w);
    return out;
}

@fragment fn fs_shadow(p: ShadowOut) {
    if textureSample(base_map, base_sampler, p.uv).a * p.alpha.x < p.alpha.y {
        discard;
    }
}

// Fixed nine-tap percentage-closer filtering in shadow texels.
fn visibility(world: vec3f, n_dot_l: f32) -> f32 {
    let step_uv = globals.settings.x;
    if step_uv <= 0.0 { return 1.0; }
    let q = globals.sun_projection * vec4f(world, 1.0);
    let p = q.xyz / q.w;
    let uv = vec2f(0.5 + p.x * 0.5, 0.5 - p.y * 0.5);
    if p.z < 0.0 || p.z > 1.0 || any(uv < vec2f(0.0)) || any(uv > vec2f(1.0)) {
        return 1.0;
    }
    let bias = step_uv * (0.22 + 0.95 * (1.0 - n_dot_l));
    var total = 0.0;
    for (var y = -1; y <= 1; y += 1) {
        for (var x = -1; x <= 1; x += 1) {
            let delta = vec2f(f32(x), f32(y)) * step_uv;
            total += textureSampleCompareLevel(depth_map, depth_sampler, uv + delta, p.z - bias);
        }
    }
    return total / 9.0;
}

fn safe_unit(v: vec3f) -> vec3f {
    return v * inverseSqrt(max(dot(v, v), 1e-20));
}

fn geometry_schlick(cosine: f32, k: f32) -> f32 {
    return cosine / (cosine * (1.0 - k) + k);
}

// Cook–Torrance direct lighting with GGX, Schlick Fresnel and Smith masking.
fn shade(p: VertexOut, albedo: vec3f, fallback: vec3f) -> vec3f {
    let metallic = p.params.x;
    let roughness = max(p.params.y, 0.045);
    let v = safe_unit(globals.eye.xyz - p.world);
    let l = globals.sun.xyz;
    let h = safe_unit(v + l);
    var n = safe_unit(select(fallback, p.normal, dot(p.normal, p.normal) > 1e-12));
    if dot(n, v) < 0.0 { n = -n; }
    let nl = saturate(dot(n, l));
    let nv = max(dot(n, v), 0.0001);
    let nh = saturate(dot(n, h));
    let vh = saturate(dot(v, h));
    let f0 = mix(vec3f(0.04), albedo, metallic);
    let f = f0 + (vec3f(1.0) - f0) * pow(1.0 - vh, 5.0);
    let a2 = roughness * roughness * roughness * roughness;
    let denominator = nh * nh * (a2 - 1.0) + 1.0;
    let d = a2 / (3.14159265 * denominator * denominator);
    let k = (roughness + 1.0) * (roughness + 1.0) / 8.0;
    let g = geometry_schlick(nl, k) * geometry_schlick(nv, k);
    let specular = (d * g * f) / max(4.0 * nl * nv, 0.0001);
    let diffuse = (vec3f(1.0) - f) * (1.0 - metallic) * albedo / 3.14159265;
    let incoming = globals.radiance.rgb * (nl * visibility(p.world, nl));
    let linear = (diffuse + specular) * incoming + globals.ambient.rgb * albedo + p.emission;
    return linear / (vec3f(1.0) + linear);
}

@fragment fn fs_color(p: VertexOut) -> @location(0) vec4f {
    // Derivatives are evaluated before any non-uniform discard.
    let fallback = cross(dpdy(p.world), dpdx(p.world));
    let base = textureSample(base_map, base_sampler, p.uv) * p.base;
    if base.a < p.params.w { discard; }
    var rgb = base.rgb;
    if p.params.z < 0.5 { rgb = shade(p, base.rgb, fallback); }
    return vec4f(rgb, select(base.a, 1.0, p.params.w >= 0.0));
}
