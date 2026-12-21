// Tria.rs v0.4.0 Instanced Billboard Particle WGSL Shader

struct ParticleCamera {
    view_proj: mat4x4<f32>,
    camera_right: vec3<f32>,
    _pad0: f32,
    camera_up: vec3<f32>,
    _pad1: f32,
};

@group(0) @binding(0) var<uniform> u_cam: ParticleCamera;

struct InstanceIn {
    @location(0) corner: vec2<f32>,
    @location(1) world_pos_size: vec4<f32>,
    @location(2) color: vec4<f32>,
};

struct ParticleOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) local_uv: vec2<f32>,
    @location(1) color: vec4<f32>,
};

@vertex
fn vs_main(inp: InstanceIn) -> ParticleOut {
    let size = inp.world_pos_size.w;
    let world = inp.world_pos_size.xyz
        + u_cam.camera_right * (inp.corner.x * size)
        + u_cam.camera_up * (inp.corner.y * size);
    var out: ParticleOut;
    out.clip_pos = u_cam.view_proj * vec4<f32>(world, 1.0);
    out.local_uv = inp.corner * 0.5 + vec2<f32>(0.5, 0.5);
    out.color = inp.color;
    return out;
}

@fragment
fn fs_main(in: ParticleOut) -> @location(0) vec4<f32> {
    let d = in.local_uv - vec2<f32>(0.5, 0.5);
    let r2 = dot(d, d) * 4.0;
    let falloff = clamp(1.0 - r2, 0.0, 1.0);
    let alpha = falloff * falloff * in.color.a;
    return vec4<f32>(in.color.rgb * alpha, alpha);
}
