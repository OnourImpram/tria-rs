// Private native Full anisotropy map, distinct from ordinary scalar source.
struct AnisotropyMapUniform {
    offset_scale: vec4<f32>,
    rotation_chart: vec4<f32>,
};
@group(2) @binding(10) var t_anisotropy_map: texture_2d<f32>;
@group(2) @binding(11) var s_anisotropy_map: sampler;
@group(2) @binding(12) var<uniform> u_anisotropy_map: AnisotropyMapUniform;

fn independent_anisotropy_sample(charts: vec4<f32>) -> vec3<f32> {
    let r = u_anisotropy_map.rotation_chart;
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * u_anisotropy_map.offset_scale.zw;
    let coord = vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y)
        + u_anisotropy_map.offset_scale.xy;
    // Unexpected represented arithmetic must not reach the sampler.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return vec3<f32>(0.0);
    }
    return textureSampleLevel(t_anisotropy_map, s_anisotropy_map, coord, 0.0).rgb;
}

// The ordinary direct BRDF reads its existing private anisotropy axes/alpha.
// This selected entry never substitutes derivative axes, or scalar stretch,
// for a represented failure of its admitted authored tangent frame.
fn independent_anisotropy_setup(
    charts: vec4<f32>,
    world_normal: vec3<f32>,
    world_tangent: vec4<f32>,
    authored: vec3<f32>,
    n: vec3<f32>,
    v: vec3<f32>,
    roughness: f32,
) -> vec3<f32> {
    aniso_alpha = vec2<f32>(0.0);
    let texel = independent_anisotropy_sample(charts);
    let stretch = authored.x * texel.b;
    if (!(stretch > 0.0)) {
        return n;
    }
    let n_sq = dot(world_normal, world_normal);
    let t_sq = dot(world_tangent.xyz, world_tangent.xyz);
    let hand = abs(world_tangent.w);
    if (!(n_sq > 1e-12 && bitcast<u32>(n_sq) < 0x7f800000u
        && t_sq > 0.25 && bitcast<u32>(t_sq) < 0x7f800000u
        && hand > 0.5 && bitcast<u32>(hand) < 0x7f800000u)) {
        return n;
    }
    let orthogonal = world_tangent.xyz - n * dot(n, world_tangent.xyz);
    let orthogonal_sq = dot(orthogonal, orthogonal);
    if (!(orthogonal_sq > 1e-12 && bitcast<u32>(orthogonal_sq) < 0x7f800000u)) {
        return n;
    }
    let t = safe_unit(orthogonal);
    let b = safe_unit(cross(n, t) * select(1.0, -1.0, world_tangent.w < 0.0));
    // Reconstruct the odd signed RG8 lattice, including central 127/128.
    // No source alpha contribution, no huge-angle scalar addition.
    let d = normalize(2.0 * round(texel.rg * 255.0) - vec2<f32>(255.0));
    let r = authored.yz;
    let turn = vec2<f32>(r.x * d.x - r.y * d.y, r.y * d.x + r.x * d.y);
    let along_raw = safe_unit(t) * turn.x + b * turn.y;
    let raw_sq = dot(along_raw, along_raw);
    if (!(raw_sq > 1e-12 && bitcast<u32>(raw_sq) < 0x7f800000u)) {
        return n;
    }
    aniso_along = safe_unit(along_raw);
    aniso_across = cross(n, aniso_along);
    let alpha = roughness * roughness;
    aniso_alpha = vec2<f32>(mix(alpha, 1.0, stretch * stretch), alpha);
    let bent = cross(cross(aniso_across, v), aniso_across);
    return safe_unit(mix(bent, n, pow(1.0 - stretch * (1.0 - roughness), 4.0)));
}
