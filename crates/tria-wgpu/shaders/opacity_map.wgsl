// Private native Full-tier independent green coverage; ordinary WGSL is unchanged.
struct OpacityMaskUniform {
    offset_scale: vec4<f32>,
    rotation_chart: vec4<f32>,
};
@group(2) @binding(10) var t_opacity_mask: texture_2d<f32>;
@group(2) @binding(11) var s_opacity_mask: sampler;
@group(2) @binding(12) var<uniform> u_opacity_mask: OpacityMaskUniform;

fn independent_opacity_green(charts: vec4<f32>) -> f32 {
    let r = u_opacity_mask.rotation_chart;
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * u_opacity_mask.offset_scale.zw;
    let coord = vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y)
        + u_opacity_mask.offset_scale.xy;
    // Even exceptional interpolation must not sample a nonfinite coordinate.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return -1.0;
    }
    return textureSampleLevel(t_opacity_mask, s_opacity_mask, coord, 0.0).g;
}
