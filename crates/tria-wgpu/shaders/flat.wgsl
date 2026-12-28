// Wide lines, sized points and sprites. `Frame::flat_triangles` has done all the geometry, so that
// the CPU renderer draws the same triangles.

@group(0) @binding(0) var t_base_color: texture_2d<f32>;
@group(0) @binding(1) var s_base_color: sampler;

struct FlatIn {
    @location(0) clip_pos: vec4<f32>,
    @location(1) color: vec4<f32>,
    @location(2) emissive_cutoff: vec4<f32>, // rgb, w = cutoff (>= 0), blend (-1), optical-only (-2), proven MASK reject (-3) / pass (-4)
    @location(3) uv: vec2<f32>,
};

struct FlatOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) color: vec4<f32>,
    @location(1) uv: vec2<f32>,
    @location(2) @interpolate(flat) emissive_cutoff: vec4<f32>,
};

@vertex
fn vs_flat(v: FlatIn) -> FlatOut {
    return FlatOut(v.clip_pos, v.color, v.uv, v.emissive_cutoff);
}

fn flat_color(p: FlatOut) -> vec4<f32> {
    // A constant UV has no texture footprint. Passing a pair of zero
    // gradients into anisotropic implicit-level sampling can return NaN on
    // software Vulkan (even for the white fallback). Sample the base level
    // instead; preserve ordinary mipmapped sampling everywhere else.
    let dx = dpdx(p.uv);
    let dy = dpdy(p.uv);
    // Keep the implicit sample in uniform control flow for WebGL2 and
    // preserve the original filtering of ordinary nonconstant UVs.
    var texel = textureSample(t_base_color, s_base_color, p.uv);
    if all(dx == vec2<f32>(0.0)) && all(dy == vec2<f32>(0.0)) {
        texel = textureSampleLevel(t_base_color, s_base_color, p.uv, 0.0);
    }
    let color = p.color * texel;
    let cutoff = p.emissive_cutoff.w;
    // The host preclassifies only explicit MASKs with provably constant
    // tint × vertex × decoded texture alpha. A known reject discards even
    // if interpolation/filtering rounded the alpha up; a known pass (-4)
    // bypasses the varying comparison. All sampling and RGB stay unchanged.
    if (cutoff == -3.0 || (cutoff >= 0.0 && color.a < cutoff)) {
        discard;
    }
    // Styled lines and points do not model optical transmission.
    return vec4<f32>(color.rgb + p.emissive_cutoff.rgb, select(color.a, 1.0, cutoff != -1.0));
}

@fragment
fn fs_flat(p: FlatOut) -> @location(0) vec4<f32> { return flat_color(p); }

// For a blend state that filters the picture and wants the color multiplied by its opacity.
@fragment
fn fs_flat_multiply(p: FlatOut) -> @location(0) vec4<f32> {
    let color = flat_color(p);
    return vec4<f32>(color.rgb * color.a, color.a);
}
