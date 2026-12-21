// MSAA resolve and alpha compositing have already happened in linear light.
// Encode output for unorm swapchains explicitly, including the clear color.
@group(0) @binding(0) var linear_color: texture_2d<f32>;

@vertex fn full_screen(@builtin(vertex_index) id: u32) -> @builtin(position) vec4f {
    let xy = vec2f(f32(id & 1u), f32(id >> 1u)) * 4.0 - vec2f(1.0);
    return vec4f(xy, 0.0, 1.0);
}

@fragment fn present(@builtin(position) p: vec4f) -> @location(0) vec4f {
    let c = textureLoad(linear_color, vec2i(p.xy), 0);
    let high = 1.055 * pow(max(c.rgb, vec3f(0.0)), vec3f(1.0 / 2.4)) - vec3f(0.055);
    let srgb = select(12.92 * c.rgb, high, c.rgb > vec3f(0.0031308));
    return vec4f(srgb, c.a);
}
