// Native selected view-depth fog. No ordinary WGSL entry or packed ABI is changed.
struct ViewDepthFogUniform {
    color_mode: vec4<f32>,
    falloff: vec4<f32>,
};
@group(2) @binding(10) var<uniform> u_view_depth_fog: ViewDepthFogUniform;

fn fog_srgb_encode(c: vec3<f32>) -> vec3<f32> {
    let x = max(c, vec3<f32>(0.0));
    let high = 1.055 * pow(x, vec3<f32>(1.0 / 2.4)) - vec3<f32>(0.055);
    return select(12.92 * x, high, x > vec3<f32>(0.0031308));
}

fn fog_srgb_decode(c: vec3<f32>) -> vec3<f32> {
    let x = max(c, vec3<f32>(0.0));
    let high = pow((x + vec3<f32>(0.055)) / 1.055, vec3<f32>(2.4));
    return select(x / 12.92, high, x > vec3<f32>(0.04045));
}

// The unchanged static vertex entry computes positive view depth before
// projection; its default perspective interpolation is at fragment center.
// Admission certifies every represented vertex strictly inside depth bounds.
// The ordinary final attachment remains responsible for actual color encoding.
fn independent_view_depth_fog(color: vec3<f32>, depth: f32) -> vec3<f32> {
    if (!(depth > 0.0 && depth <= 65536.0)) {
        return color;
    }
    let u = u_view_depth_fog;
    var factor = 0.0;
    if (u.color_mode.w == 1.0) {
        factor = smoothstep(u.falloff.x, u.falloff.y, depth);
    } else {
        let d = u.falloff.z * depth;
        factor = 1.0 - exp(-(d * d));
    }
    // Preserve exact linear endpoints, including both signed zero densities.
    if (!(factor > 0.0)) { return color; }
    if (factor >= 1.0) { return u.color_mode.rgb; }
    // Extended positive HDR is not clamped before the encoded-domain blend.
    return fog_srgb_decode(mix(fog_srgb_encode(color), fog_srgb_encode(u.color_mode.rgb), factor));
}
