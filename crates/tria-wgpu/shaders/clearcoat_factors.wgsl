// Private native Full packed factor binding. Ordinary shader bytes stay literal.
struct ClearcoatFactorsUniform {
    offset_scale: vec4<f32>,
    rotation_chart: vec4<f32>,
};
@group(2) @binding(10) var t_clearcoat_factors: texture_2d<f32>;
@group(2) @binding(11) var s_clearcoat_factors: sampler;
@group(2) @binding(12) var<uniform> u_clearcoat_factors: ClearcoatFactorsUniform;

fn independent_clearcoat_factors(charts: vec4<f32>) -> vec2<f32> {
    let r = u_clearcoat_factors.rotation_chart;
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * u_clearcoat_factors.offset_scale.zw;
    let coord = vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y)
        + u_clearcoat_factors.offset_scale.xy;
    // Admission bounds the represented orthographic chart with headroom.
    // Never feed exceptional device interpolation to the sampler.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return vec2<f32>(1.0);
    }
    return textureSampleLevel(t_clearcoat_factors, s_clearcoat_factors, coord, 0.0).rg;
}
