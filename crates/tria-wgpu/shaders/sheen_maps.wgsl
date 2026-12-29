// Private native Full sheen maps. No ordinary shader or material ABI change.
struct SheenMapsUniform {
    roughness_offset_scale: vec4<f32>,
    roughness_rotation_chart: vec4<f32>,
    color_offset_scale: vec4<f32>,
    color_rotation_chart: vec4<f32>,
};
@group(2) @binding(10) var t_sheen_roughness: texture_2d<f32>;
@group(2) @binding(11) var s_sheen_roughness: sampler;
@group(2) @binding(12) var t_sheen_color: texture_2d<f32>;
@group(2) @binding(13) var s_sheen_color: sampler;
@group(2) @binding(14) var<uniform> u_sheen_maps: SheenMapsUniform;

fn independent_sheen_uv(charts: vec4<f32>, os: vec4<f32>, r: vec4<f32>) -> vec2<f32> {
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * os.zw;
    return vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y) + os.xy;
}

fn independent_sheen_roughness(charts: vec4<f32>) -> f32 {
    let r = u_sheen_maps.roughness_rotation_chart;
    if (r.z == 0.0) {
        return 1.0;
    }
    let coord = independent_sheen_uv(charts, u_sheen_maps.roughness_offset_scale, r);
    // Admission bounds the represented orthographic chart with headroom.
    // Do not sample an exceptional interpolated coordinate.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return 1.0;
    }
    return textureSampleLevel(t_sheen_roughness, s_sheen_roughness, coord, 0.0).a;
}

fn independent_sheen_color(charts: vec4<f32>) -> vec3<f32> {
    let r = u_sheen_maps.color_rotation_chart;
    if (r.z == 0.0) {
        return vec3<f32>(1.0);
    }
    let coord = independent_sheen_uv(charts, u_sheen_maps.color_offset_scale, r);
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return vec3<f32>(1.0);
    }
    return textureSampleLevel(t_sheen_color, s_sheen_color, coord, 0.0).rgb;
}
