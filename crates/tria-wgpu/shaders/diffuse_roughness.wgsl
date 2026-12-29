// Private native Full direct diffuse roughness. Ordinary shader bytes,
// material packing and GGX roughness remain outside this composition.
struct DiffuseRoughnessUniform {
    offset_scale: vec4<f32>,
    rotation_scalar_chart: vec4<f32>,
};
@group(2) @binding(10) var t_diffuse_roughness: texture_2d<f32>;
@group(2) @binding(11) var s_diffuse_roughness: sampler;
@group(2) @binding(12) var<uniform> u_diffuse_roughness: DiffuseRoughnessUniform;

// Initialized per explicitly selected fragment before its direct lights.
var<private> independent_diffuse_value: f32;

fn independent_diffuse_roughness(charts: vec4<f32>) -> f32 {
    let r = u_diffuse_roughness.rotation_scalar_chart;
    if (r.w == 0.0) {
        return r.z;
    }
    let uv = select(charts.xy, charts.zw, r.w == 2.0);
    let scaled = uv * u_diffuse_roughness.offset_scale.zw;
    let coord = vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y)
        + u_diffuse_roughness.offset_scale.xy;
    // Conservative admitted chart headroom; never sample exceptional coordinates.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return r.z;
    }
    return r.z * textureSampleLevel(t_diffuse_roughness, s_diffuse_roughness, coord, 0.0).r;
}

fn independent_eon_directional(mu: f32, a: f32, r: f32) -> f32 {
    let x = 1.0 - mu;
    let poly = x * (0.0571085289 + x * (0.491881867 + x * (-0.332181442 + x * 0.0714429953)));
    return a * (1.0 + r * poly);
}

// Directional and average compensation for the explicitly selected
// rough-diffuse lobe; existing Fresnel and metallic share are applied by
// the original direct evaluator, separately from GGX reflection.
fn independent_direct_eon(albedo: vec3<f32>, r: f32, n: vec3<f32>, l: vec3<f32>, v: vec3<f32>) -> vec3<f32> {
    let epsilon = 1e-7;
    if (r <= epsilon) {
        return albedo / PI;
    }
    let nl = saturate(dot(n, l));
    let nv = saturate(dot(n, v));
    let s = clamp(dot(l, v), -1.0, 1.0) - nl * nv;
    let q = select(s, s / max(max(nl, nv), epsilon), s > 0.0);
    let a = 1.0 / (1.0 + (0.5 - 2.0 / (3.0 * PI)) * r);
    let average = a * (1.0 + (2.0 / 3.0 - 28.0 / (15.0 * PI)) * r);
    let directional_share = max(1.0 - independent_eon_directional(nv, a, r), epsilon)
        * max(1.0 - independent_eon_directional(nl, a, r), epsilon)
        / max(1.0 - average, epsilon);
    let single = albedo * a * (1.0 + r * q) / PI;
    let multi = albedo * albedo * average
        / max(vec3<f32>(1.0) - albedo * (1.0 - average), vec3<f32>(epsilon))
        * directional_share / PI;
    return single + multi;
}
