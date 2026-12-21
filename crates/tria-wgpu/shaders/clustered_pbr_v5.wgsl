// Tria.rs v0.5.0 EON Rough Diffuse + Sheen + Iridescence Physical PBR WGSL Shader

struct PhysCamera {
    view_proj: mat4x4<f32>,
    camera_pos: vec3<f32>,
    _pad0: f32,
    sun_dir: vec3<f32>,
    _pad1: f32,
    sun_color: vec3<f32>,
    _pad2: f32,
};

struct PhysMaterial {
    base_color: vec4<f32>,
    sheen_color: vec3<f32>,
    sheen: f32,
    metallic: f32,
    roughness: f32,
    ior: f32,
    iridescence: f32,
};

@group(0) @binding(0) var<uniform> u_cam: PhysCamera;
@group(0) @binding(1) var<uniform> u_mat: PhysMaterial;

struct VsIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
};

struct VsOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
};

@vertex
fn vs_main(v: VsIn) -> VsOut {
    var out: VsOut;
    out.world_pos = v.position;
    out.world_normal = normalize(v.normal);
    out.clip_pos = u_cam.view_proj * vec4<f32>(v.position, 1.0);
    return out;
}

fn eon_diffuse(albedo: vec3<f32>, roughness: f32, n: vec3<f32>, l: vec3<f32>, v: vec3<f32>) -> vec3<f32> {
    let n_dot_l = max(dot(n, l), 0.0);
    let n_dot_v = max(dot(n, v), 1e-4);
    let s = dot(l, v) - n_dot_l * n_dot_v;
    let t = select(1.0, max(max(n_dot_l, n_dot_v), 1e-4), s > 0.0);
    let af = 1.0 / (1.0 + 0.287793 * roughness);
    let ss = af * (1.0 + roughness * (s / t)) / 3.14159265;
    let ms = (1.0 - af) * 0.35 / 3.14159265;
    return albedo * (vec3<f32>(ss) + albedo * ms);
}

@fragment
fn fs_main(in: VsOut) -> @location(0) vec4<f32> {
    let n = normalize(in.world_normal);
    let v = normalize(u_cam.camera_pos - in.world_pos);
    let l = normalize(-u_cam.sun_dir);
    let h = normalize(l + v);

    let n_dot_l = max(dot(n, l), 0.0);
    let n_dot_v = max(dot(n, v), 1e-4);
    let n_dot_h = max(dot(n, h), 0.0);
    let v_dot_h = max(dot(v, h), 0.0);

    let r = clamp(u_mat.roughness, 0.04, 1.0);
    let m = clamp(u_mat.metallic, 0.0, 1.0);
    let base = u_mat.base_color.rgb;
    let f0_d = pow((u_mat.ior - 1.0) / (u_mat.ior + 1.0), 2.0);
    let f0 = mix(vec3<f32>(f0_d), base, m);
    let f_schlick = f0 + (vec3<f32>(1.0) - f0) * pow(1.0 - v_dot_h, 5.0);

    let a2 = r * r * r * r;
    let denom = n_dot_h * n_dot_h * (a2 - 1.0) + 1.0;
    let d_ggx = a2 / max(3.14159265 * denom * denom, 1e-5);
    let spec = (d_ggx * f_schlick) / max(4.0 * n_dot_v * n_dot_l, 1e-4);

    let diff = eon_diffuse(base, r, n, l, v) * (1.0 - m);
    let sheen = u_mat.sheen_color * u_mat.sheen * pow(1.0 - n_dot_v, 3.0) * 0.35;
    let opd = 2.0 * u_mat.ior * 380.0 * v_dot_h;
    let irid = vec3<f32>(
        0.5 + 0.5 * cos(opd * 0.0098),
        0.5 + 0.5 * cos(opd * 0.0114),
        0.5 + 0.5 * cos(opd * 0.0135)
    );
    let spec_irid = mix(spec, spec * irid * 1.5, clamp(u_mat.iridescence, 0.0, 1.0));
    let lit = (diff + spec_irid + sheen) * u_cam.sun_color * n_dot_l + base * 0.1;
    return vec4<f32>(lit, u_mat.base_color.a);
}
