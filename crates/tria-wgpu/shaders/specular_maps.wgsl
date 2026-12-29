// Private native Full specular maps. No ordinary shader or material ABI change.
struct SpecularMapsUniform {
    intensity_offset_scale: vec4<f32>,
    intensity_rotation_chart: vec4<f32>,
    color_offset_scale: vec4<f32>,
    color_rotation_chart: vec4<f32>,
};
@group(2) @binding(10) var t_specular_intensity: texture_2d<f32>;
@group(2) @binding(11) var s_specular_intensity: sampler;
@group(2) @binding(12) var t_specular_color: texture_2d<f32>;
@group(2) @binding(13) var s_specular_color: sampler;
@group(2) @binding(14) var<uniform> u_specular_maps: SpecularMapsUniform;

fn independent_specular_uv(charts: vec4<f32>, os: vec4<f32>, r: vec4<f32>) -> vec2<f32> {
    let uv = select(charts.xy, charts.zw, r.w != 0.0);
    let scaled = uv * os.zw;
    return vec2<f32>(scaled.x * r.y - scaled.y * r.x, scaled.x * r.x + scaled.y * r.y) + os.xy;
}

fn independent_specular_intensity(charts: vec4<f32>) -> f32 {
    let r = u_specular_maps.intensity_rotation_chart;
    if (r.z == 0.0) {
        return 1.0;
    }
    let coord = independent_specular_uv(charts, u_specular_maps.intensity_offset_scale, r);
    // Admission bounds the represented orthographic chart with headroom.
    // Do not sample an exceptional interpolated coordinate.
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return 1.0;
    }
    return textureSampleLevel(t_specular_intensity, s_specular_intensity, coord, 0.0).a;
}

fn independent_specular_color(charts: vec4<f32>) -> vec3<f32> {
    let r = u_specular_maps.color_rotation_chart;
    if (r.z == 0.0) {
        return vec3<f32>(1.0);
    }
    let coord = independent_specular_uv(charts, u_specular_maps.color_offset_scale, r);
    if (!all(abs(coord) <= vec2<f32>(65536.0))) {
        return vec3<f32>(1.0);
    }
    return textureSampleLevel(t_specular_color, s_specular_color, coord, 0.0).rgb;
}
