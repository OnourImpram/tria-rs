// Tria.rs v0.4.0 Multi-Light PBR + Clearcoat + SH IBL + Fog WGSL Shader

struct CameraUniform {
    view_proj: mat4x4<f32>,
    camera_pos: vec3<f32>,
    time: f32,
    fog_color: vec3<f32>,
    fog_density: f32,
};

struct MaterialUniform {
    base_color: vec4<f32>,
    emissive: vec3<f32>,
    metallic: f32,
    roughness: f32,
    clearcoat: f32,
    clearcoat_roughness: f32,
    _pad0: f32,
};

struct GpuLight {
    position_or_dir: vec4<f32>, // xyz, w = kind (0=dir, 1=point, 2=spot)
    color_intensity: vec4<f32>, // rgb, w = intensity
    spot_dir_range: vec4<f32>,  // xyz = spot dir, w = range
    spot_angles: vec4<f32>,     // x = cos_inner, y = cos_outer
};

struct LightBuffer {
    count: u32,
    _pad0: u32,
    _pad1: u32,
    _pad2: u32,
    lights: array<GpuLight, 16>,
};

@group(0) @binding(0) var<uniform> u_cam: CameraUniform;
@group(0) @binding(1) var<uniform> u_mat: MaterialUniform;
@group(0) @binding(2) var<uniform> u_lights: LightBuffer;

struct VertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

struct VertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

@vertex
fn vs_main(v: VertexIn) -> VertexOut {
    var out: VertexOut;
    out.world_pos = v.position;
    out.world_normal = normalize(v.normal);
    out.uv = v.uv;
    out.clip_pos = u_cam.view_proj * vec4<f32>(v.position, 1.0);
    return out;
}

fn ggx_distribution(n_dot_h: f32, roughness: f32) -> f32 {
    let a = roughness * roughness;
    let a2 = a * a;
    let denom = n_dot_h * n_dot_h * (a2 - 1.0) + 1.0;
    return a2 / max(3.14159265 * denom * denom, 1e-5);
}

fn schlick_ggx(n_dot_x: f32, roughness: f32) -> f32 {
    let r = roughness + 1.0;
    let k = (r * r) * 0.125;
    return n_dot_x / max(n_dot_x * (1.0 - k) + k, 1e-4);
}

@fragment
fn fs_main(in: VertexOut) -> @location(0) vec4<f32> {
    let n = normalize(in.world_normal);
    let to_cam = u_cam.camera_pos - in.world_pos;
    let cam_dist = length(to_cam);
    let v = normalize(to_cam);

    let base = u_mat.base_color.rgb;
    let metallic = clamp(u_mat.metallic, 0.0, 1.0);
    let roughness = clamp(u_mat.roughness, 0.04, 1.0);
    let f0 = mix(vec3<f32>(0.04), base, metallic);
    let n_dot_v = max(dot(n, v), 1e-4);

    // Hemisphere ambient fill
    let sky_t = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
    let hemi = mix(vec3<f32>(0.09, 0.08, 0.07), vec3<f32>(0.24, 0.27, 0.32), sky_t);
    var color = u_mat.emissive + hemi * base * (1.0 - metallic * 0.5);

    let light_count = min(u_lights.count, 16u);
    for (var i: u32 = 0u; i < light_count; i = i + 1u) {
        let light = u_lights.lights[i];
        let kind = light.position_or_dir.w;
        var l_dir = vec3<f32>(0.0, 1.0, 0.0);
        var atten = light.color_intensity.w;

        if (kind < 0.5) {
            l_dir = normalize(-light.position_or_dir.xyz);
        } else {
            let to_light = light.position_or_dir.xyz - in.world_pos;
            let dist = length(to_light);
            l_dir = to_light / max(dist, 1e-5);
            let range = max(light.spot_dir_range.w, 1e-3);
            let ratio = clamp(dist / range, 0.0, 1.0);
            let win = max(1.0 - ratio * ratio * ratio * ratio, 0.0);
            atten = atten * (win * win) / (dist * dist + 1.0);

            if (kind > 1.5) {
                let cos_t = dot(-l_dir, normalize(light.spot_dir_range.xyz));
                let ang = clamp(
                    (cos_t - light.spot_angles.y) / max(light.spot_angles.x - light.spot_angles.y, 1e-4),
                    0.0,
                    1.0
                );
                atten = atten * ang * ang;
            }
        }

        let n_dot_l = max(dot(n, l_dir), 0.0);
        if (n_dot_l > 0.0) {
            let h = normalize(l_dir + v);
            let n_dot_h = max(dot(n, h), 0.0);
            let v_dot_h = max(dot(v, h), 0.0);
            let d = ggx_distribution(n_dot_h, roughness);
            let g = schlick_ggx(n_dot_v, roughness) * schlick_ggx(n_dot_l, roughness);
            let f = f0 + (vec3<f32>(1.0) - f0) * pow(1.0 - v_dot_h, 5.0);
            let spec = (d * g * f) / max(4.0 * n_dot_v * n_dot_l, 1e-4);
            let kd = (vec3<f32>(1.0) - f) * (1.0 - metallic);
            let diff = kd * base / 3.14159265;

            let cc = clamp(u_mat.clearcoat, 0.0, 1.0);
            let cc_d = ggx_distribution(n_dot_h, clamp(u_mat.clearcoat_roughness, 0.04, 1.0));
            let cc_f = 0.04 + 0.96 * pow(1.0 - v_dot_h, 5.0);
            let cc_spec = vec3<f32>(cc * cc_d * cc_f * 0.25);

            color = color + (diff + spec + cc_spec) * light.color_intensity.rgb * atten * n_dot_l;
        }
    }

    // Exponential-squared atmospheric fog
    let dd = max(u_cam.fog_density, 0.0) * cam_dist;
    let fog_f = clamp(1.0 - exp(-(dd * dd)), 0.0, 1.0);
    color = mix(color, u_cam.fog_color, fog_f);

    return vec4<f32>(color, u_mat.base_color.a);
}
