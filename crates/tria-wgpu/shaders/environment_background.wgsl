// Independent linear HDR panorama. No lighting, blending or depth writes.
struct BackgroundUniform {
    right: vec4<f32>,
    up: vec4<f32>,
    back: vec4<f32>,
    extent: vec4<f32>,
}
@group(0) @binding(0) var<uniform> u: BackgroundUniform;
@group(0) @binding(1) var panorama: texture_2d<f32>;
@group(0) @binding(2) var linear_wrap: sampler;

@vertex
fn vs_environment_background(@builtin(vertex_index) index: u32) -> @builtin(position) vec4<f32> {
    let points = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -1.0),
        vec2<f32>(3.0, -1.0),
        vec2<f32>(-1.0, 3.0));
    return vec4<f32>(points[index], 0.0, 1.0);
}

@fragment
fn fs_environment_background(@builtin(position) pos: vec4<f32>) -> @location(0) vec4<f32> {
    let nx = 2.0 * pos.x / u.extent.x - 1.0;
    let ny = 1.0 - 2.0 * pos.y / u.extent.y;
    let d = normalize(u.right.xyz * (nx * u.right.w) +
        u.up.xyz * (ny * u.up.w) - u.back.xyz);
    let pi = 3.141592653589793;
    // Longitude is arbitrary at the exact pole. Match CPU's zero convention
    // without calling atan2(0,0), whose GPU result may be indeterminate.
    var longitude = 0.0;
    if d.x != 0.0 || d.z != 0.0 {
        longitude = fract(atan2(d.z, d.x) / (2.0 * pi));
    }
    let latitude = acos(clamp(d.y, -1.0, 1.0)) / pi;
    let radiance = textureSampleLevel(panorama, linear_wrap, vec2<f32>(longitude, latitude), 0.0).rgb;
    return vec4<f32>(radiance * u.back.w, 1.0);
}
