// Private native Full-tier extension. No ordinary shader or record layout change.
struct BakedLightmapUniform {
    offset_scale: vec4<f32>,
    rotation_intensity_chart: vec4<f32>,
};
@group(2) @binding(10) var t_baked_lightmap: texture_2d<f32>;
@group(2) @binding(11) var s_baked_lightmap: sampler;
@group(2) @binding(12) var<uniform> u_baked_lightmap: BakedLightmapUniform;

fn baked_diffuse(linear: vec3<f32>, charts: vec4<f32>, albedo: vec3<f32>, metallic: f32, ao: f32) -> vec3<f32> {
    if (metallic == 1.0 || ao == 0.0 || u_baked_lightmap.rotation_intensity_chart.z == 0.0) {
        return linear;
    }
    let r = u_baked_lightmap.rotation_intensity_chart;
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * u_baked_lightmap.offset_scale.zw;
    let coord = vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y)
        + u_baked_lightmap.offset_scale.xy;
    // The host bounds authored chart arithmetic. Exceptional represented
    // interpolation must still not submit a nonfinite sample.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return linear;
    }
    let sample_rgb = textureSampleLevel(t_baked_lightmap, s_baked_lightmap, coord, 0.0).rgb;
    let sum = linear + sample_rgb * r.z * albedo * (1.0 - metallic) * ao;
    if (all(abs(sum) <= vec3<f32>(3.402823e38))) {
        return sum;
    }
    return linear;
}
