// Wide lines, sized points and sprites. `Frame::flat_triangles` has done all the geometry, so that
// the CPU renderer draws the same triangles.

@group(0) @binding(0) var t_base_color: texture_2d<f32>;
@group(0) @binding(1) var s_base_color: sampler;

struct FlatIn {
    @location(0) clip_pos: vec4<f32>,
    @location(1) color: vec4<f32>,
    @location(2) emissive_cutoff: vec4<f32>, // rgb, w = alpha cutoff, negative for none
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

@fragment
fn fs_flat(p: FlatOut) -> @location(0) vec4<f32> {
    let color = p.color * textureSample(t_base_color, s_base_color, p.uv);
    let cutoff = p.emissive_cutoff.w;
    if (cutoff >= 0.0 && color.a < cutoff) {
        discard;
    }
    return vec4<f32>(color.rgb + p.emissive_cutoff.rgb, select(color.a, 1.0, cutoff >= 0.0));
}
