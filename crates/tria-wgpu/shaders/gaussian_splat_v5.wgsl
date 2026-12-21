// Tria.rs v1.0.0 3D Gaussian Splatting EWA Instanced Quad WGSL Shader (Depth-Tested)

struct SplatViewport {
    resolution: vec2<f32>,
    _pad0: vec2<f32>,
};

@group(0) @binding(0) var<uniform> u_vp: SplatViewport;

struct SplatVertexIn {
    @location(0) quad_corner: vec2<f32>,       // [-1, 1]
    @location(1) ndc_center_radius: vec4<f32>, // xy = ndc, z = ndc_depth [0..1], w = radius_px
    @location(2) conic_opacity: vec4<f32>,     // xyz = conic (a, b, c), w = opacity
    @location(3) color: vec4<f32>,             // rgb + padding
};

struct SplatOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) delta_px: vec2<f32>,
    @location(1) conic: vec3<f32>,
    @location(2) rgba: vec4<f32>,
};

@vertex
fn vs_splat(v: SplatVertexIn) -> SplatOut {
    let delta_px = v.quad_corner * v.ndc_center_radius.w;
    let ndc_offset = (delta_px / max(u_vp.resolution, vec2<f32>(1.0))) * 2.0;
    var out: SplatOut;
    out.clip_pos = vec4<f32>(
        v.ndc_center_radius.xy + ndc_offset,
        clamp(v.ndc_center_radius.z, 0.0, 1.0),
        1.0,
    );
    out.delta_px = delta_px;
    out.conic = v.conic_opacity.xyz;
    out.rgba = vec4<f32>(v.color.rgb, v.conic_opacity.w);
    return out;
}

@fragment
fn fs_splat(in: SplatOut) -> @location(0) vec4<f32> {
    let d = in.delta_px;
    let power = -0.5 * (in.conic.x * d.x * d.x + 2.0 * in.conic.y * d.x * d.y + in.conic.z * d.y * d.y);
    if (power > 0.0) {
        discard;
    }
    let alpha = min(0.99, in.rgba.a * exp(power));
    if (alpha < 0.004) {
        discard;
    }
    return vec4<f32>(in.rgba.rgb * alpha, alpha);
}
