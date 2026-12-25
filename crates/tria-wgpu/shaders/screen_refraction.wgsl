// Opt-in only. Both input images are whole immutable opaque-scene copies.
@group(2) @binding(10) var t_screen_opaque_color: texture_2d<f32>;
@group(2) @binding(11) var t_screen_opaque_depth: texture_depth_2d;
@group(2) @binding(12) var<uniform> u_screen_refraction: vec4<f32>;

fn screen_finite(v: vec4<f32>) -> bool {
    return all((bitcast<vec4<u32>>(v) & vec4<u32>(0x7f800000u)) != vec4<u32>(0x7f800000u));
}

fn screen_color(pixel: vec2<i32>) -> vec4<f32> {
    let color = textureLoad(t_screen_opaque_color, pixel, 0);
    if (!screen_finite(color) || color.a != 1.0) {
        return vec4<f32>(0.0);
    }
    return color;
}

// Same bounded screen-space Snell exit as the CPU reference. Alpha is a
// validity sentinel, never authored coverage. An unknown exit keeps the
// immutable straight sample; an unknown surface/sample keeps old shading.
fn screen_behind(pixel: vec3<f32>, pos: vec3<f32>, n: vec3<f32>, v: vec3<f32>, ior: f32) -> vec4<f32> {
    let dims = vec2<f32>(textureDimensions(t_screen_opaque_color));
    if (!screen_finite(vec4<f32>(pixel, 0.0)) ||
        any(pixel.xy < vec2<f32>(0.0)) || any(pixel.xy >= dims)) {
        return vec4<f32>(0.0);
    }
    let straight = screen_color(vec2<i32>(floor(pixel.xy)));
    let c = dot(n, v);
    if (straight.a != 1.0 || !screen_finite(vec4<f32>(pos, c)) || c <= 0.0) {
        return vec4<f32>(0.0);
    }
    let len = u_screen_refraction.x;
    if (len == 0.0 || ior == 1.0) {
        return straight;
    }
    let cosine = min(c, 1.0);
    let eta = 1.0 / ior;
    let radicand = 1.0 - eta * eta * (1.0 - cosine * cosine);
    if (!screen_finite(vec4<f32>(radicand)) || radicand < 0.0) {
        return straight;
    }
    let ray = n * (eta * cosine - sqrt(radicand)) - v * eta;
    let exit = pos + ray * len;
    let clip = u_globals.view_proj * vec4<f32>(exit, 1.0);
    if (!screen_finite(clip) || clip.w <= 0.0) {
        return straight;
    }
    let ndc = clip.xyz / clip.w;
    if (!screen_finite(vec4<f32>(ndc, 0.0)) ||
        any(abs(ndc.xy) > vec2<f32>(1.0)) ||
        ndc.z < pixel.z || ndc.z > 1.0) {
        return straight;
    }
    let xy = (vec2<f32>(ndc.x, -ndc.y) * 0.5 + vec2<f32>(0.5)) * dims;
    if (any(xy < vec2<f32>(0.0)) || any(xy >= dims)) {
        return straight;
    }
    let dst = vec2<i32>(floor(xy));
    if (textureLoad(t_screen_opaque_depth, dst, 0) >= ndc.z) {
        let candidate = screen_color(dst);
        if (candidate.a == 1.0) {
            return candidate;
        }
    }
    return straight;
}
