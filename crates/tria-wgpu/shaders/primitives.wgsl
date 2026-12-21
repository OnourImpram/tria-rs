// Tria.rs v1.0.0 Built-in Custom Shader Vertex Stage + World-Space Debug Lines WGSL Shader

struct FrameUniforms {
    view_proj: mat4x4<f32>,
    camera_pos: vec3<f32>,
    time: f32,
    sun_dir: vec3<f32>,
    _pad0: f32,
    sun_color: vec3<f32>,
    _pad1: f32,
};

@group(0) @binding(0) var<uniform> u_frame: FrameUniforms;

struct CustomVertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(3) model_0: vec4<f32>,
    @location(4) model_1: vec4<f32>,
    @location(5) model_2: vec4<f32>,
    @location(6) model_3: vec4<f32>,
    @location(7) normal_0: vec4<f32>,
    @location(8) normal_1: vec4<f32>,
    @location(9) normal_2: vec4<f32>,
};

struct CustomVertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

@vertex
fn vs_custom(v: CustomVertexIn) -> CustomVertexOut {
    let model = mat4x4<f32>(v.model_0, v.model_1, v.model_2, v.model_3);
    let normal_mat = mat3x3<f32>(v.normal_0.xyz, v.normal_1.xyz, v.normal_2.xyz);
    let world = model * vec4<f32>(v.position, 1.0);
    var out: CustomVertexOut;
    out.clip_pos = u_frame.view_proj * world;
    out.world_pos = world.xyz;
    out.world_normal = normal_mat * v.normal;
    out.uv = v.uv;
    return out;
}

struct DebugLineIn {
    @location(0) position: vec3<f32>,
    @location(1) color: vec4<f32>,
};

struct DebugLineOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) color: vec4<f32>,
};

@vertex
fn vs_debug_line(v: DebugLineIn) -> DebugLineOut {
    var out: DebugLineOut;
    out.clip_pos = u_frame.view_proj * vec4<f32>(v.position, 1.0);
    out.color = v.color;
    return out;
}

@fragment
fn fs_debug_line(in: DebugLineOut) -> @location(0) vec4<f32> {
    return in.color;
}
