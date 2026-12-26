// Tria.rs Wave B.3 Tier 0 Advanced GPU Passes:
// 1. Multi-mip R32Float Hi-Z Depth Pyramid (`fs_hiz_copy_1x`, `fs_hiz_copy_4x`, `fs_hiz_downsample`)
// 2. Hierarchical Screen-Space Reflections (`fs_ssr`)
// 3. 3D Volumetric Froxel Fog with Temporal Reprojection (`cs_froxel_scatter`, `fs_froxel_apply`)
// 4. Velocity Reprojection (`fs_velocity_1x`, `fs_velocity_4x`) + YCoCg Variance-Clipped TAA (`fs_taa_resolve`)

const PI: f32 = 3.14159265359;

struct AdvancedPassUniform {
    inv_view_proj: mat4x4<f32>,
    prev_view_proj: mat4x4<f32>,
    projection: mat4x4<f32>,
    inv_projection: mat4x4<f32>,
    view: mat4x4<f32>,
    camera_pos_near: vec4<f32>,   // xyz = eye, w = near
    sun_dir_far: vec4<f32>,       // xyz = dir toward sun, w = far
    sun_color_density: vec4<f32>, // rgb = sun radiance, w = volumetric density
    fog_color_aniso: vec4<f32>,   // rgb = scatter albedo, w = HG anisotropy g
    screen_params: vec4<f32>,     // w, h, inv_w, inv_h
    pass_params: vec4<f32>,       // taa_blend, ssr_intensity, ssr_max_distance, ssr_parallel_view
    froxel_dims: vec4<u32>,       // fx, fy, fz, hiz_mip_count
    history_flags: vec4<u32>,     // x = taa_valid, y = froxel_valid, z = froxel_parallel_view, w = 0
};

struct FsIn {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_fullscreen(@builtin(vertex_index) idx: u32) -> FsIn {
    var positions = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -3.0),
        vec2<f32>(-1.0, 1.0),
        vec2<f32>(3.0, 1.0),
    );
    let p = positions[idx];
    var out: FsIn;
    out.pos = vec4<f32>(p, 0.0, 1.0);
    out.uv = vec2<f32>(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
    return out;
}

@group(0) @binding(0) var<uniform> u_adv: AdvancedPassUniform;
@group(0) @binding(1) var s_linear: sampler;

// --- Depth copy / velocity bindings (1x vs 4x MSAA) ---
@group(1) @binding(0) var t_depth_1x: texture_depth_2d;

@group(1) @binding(1) var t_depth_ms: texture_depth_multisampled_2d;

// --- Hi-Z downsample binding (unfilterable R32Float previous mip) ---
@group(1) @binding(2) var t_hiz_src: texture_2d<f32>;

// --- SSR / TAA / Volumetric apply bindings ---
@group(1) @binding(3) var t_color_curr: texture_2d<f32>;
@group(1) @binding(4) var t_color_hist: texture_2d<f32>;
@group(1) @binding(5) var t_velocity: texture_2d<f32>;
@group(1) @binding(6) var t_froxel_3d: texture_3d<f32>;

// --- Volumetric 3D froxel compute output ---
@group(1) @binding(7) var t_froxel_out: texture_storage_3d<rgba16float, write>;

fn view_pos_from_depth(uv: vec2<f32>, depth: f32) -> vec3<f32> {
    let ndc = vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, depth, 1.0);
    let v = u_adv.inv_projection * ndc;
    return v.xyz / max(abs(v.w), 1e-6) * sign(v.w + 1e-12);
}

fn world_pos_from_depth(uv: vec2<f32>, depth: f32) -> vec3<f32> {
    let ndc = vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, depth, 1.0);
    let w = u_adv.inv_view_proj * ndc;
    return w.xyz / max(abs(w.w), 1e-6) * sign(w.w + 1e-12);
}

// Ordinary motion is clamped to [-1,1] in both components. The exact
// Rg16Float value 2 therefore represents a previous clip that cannot
// contribute history, without changing the velocity attachment or layout.
fn previous_taa_depth_clip_valid(clip: vec4<f32>) -> bool {
    let exponents = bitcast<vec2<u32>>(clip.zw) & vec2<u32>(0x7f800000u);
    return all(exponents != vec2<u32>(0x7f800000u)) &&
        clip.w > 0.0 && clip.z >= 0.0 && clip.z <= clip.w;
}

fn compute_velocity_uv(uv: vec2<f32>, depth: f32) -> vec2<f32> {
    if (depth >= 0.99999) {
        let world_far = world_pos_from_depth(uv, 0.9999);
        let prev_clip = u_adv.prev_view_proj * vec4<f32>(world_far, 1.0);
        if (!previous_taa_depth_clip_valid(prev_clip)) {
            return vec2<f32>(2.0);
        }
        let prev_ndc = prev_clip.xy / max(abs(prev_clip.w), 1e-5);
        let prev_uv = vec2<f32>(prev_ndc.x * 0.5 + 0.5, 0.5 - prev_ndc.y * 0.5);
        return clamp(uv - prev_uv, vec2<f32>(-1.0), vec2<f32>(1.0));
    }
    let world_p = world_pos_from_depth(uv, depth);
    let prev_clip = u_adv.prev_view_proj * vec4<f32>(world_p, 1.0);
    if (!previous_taa_depth_clip_valid(prev_clip)) {
        return vec2<f32>(2.0);
    }
    let prev_ndc = prev_clip.xy / max(abs(prev_clip.w), 1e-5);
    let prev_uv = vec2<f32>(prev_ndc.x * 0.5 + 0.5, 0.5 - prev_ndc.y * 0.5);
    return clamp(uv - prev_uv, vec2<f32>(-1.0), vec2<f32>(1.0));
}

// === 1. Hi-Z Depth Pyramid ===
@fragment
fn fs_hiz_copy_1x(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(i32(u_adv.screen_params.x), i32(u_adv.screen_params.y));
    let coord = clamp(vec2<i32>(in.pos.xy), vec2<i32>(0), dim - vec2<i32>(1));
    let d = textureLoad(t_depth_1x, coord, 0);
    return vec4<f32>(d, 0.0, 0.0, 1.0);
}

@fragment
fn fs_hiz_copy_4x(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(i32(u_adv.screen_params.x), i32(u_adv.screen_params.y));
    let coord = clamp(vec2<i32>(in.pos.xy), vec2<i32>(0), dim - vec2<i32>(1));
    let d0 = textureLoad(t_depth_ms, coord, 0);
    let d1 = textureLoad(t_depth_ms, coord, 1);
    let d2 = textureLoad(t_depth_ms, coord, 2);
    let d3 = textureLoad(t_depth_ms, coord, 3);
    let d = min(min(d0, d1), min(d2, d3));
    return vec4<f32>(d, 0.0, 0.0, 1.0);
}

@fragment
fn fs_hiz_downsample(in: FsIn) -> @location(0) vec4<f32> {
    let src_dim = vec2<i32>(textureDimensions(t_hiz_src, 0));
    let base = vec2<i32>(in.pos.xy) * 2;
    let c00 = clamp(base, vec2<i32>(0), src_dim - vec2<i32>(1));
    let c10 = clamp(base + vec2<i32>(1, 0), vec2<i32>(0), src_dim - vec2<i32>(1));
    let c01 = clamp(base + vec2<i32>(0, 1), vec2<i32>(0), src_dim - vec2<i32>(1));
    let c11 = clamp(base + vec2<i32>(1, 1), vec2<i32>(0), src_dim - vec2<i32>(1));
    let d00 = textureLoad(t_hiz_src, c00, 0).r;
    let d10 = textureLoad(t_hiz_src, c10, 0).r;
    let d01 = textureLoad(t_hiz_src, c01, 0).r;
    let d11 = textureLoad(t_hiz_src, c11, 0).r;
    var d = min(min(d00, d10), min(d01, d11));

    // The next mip is floor-half (minimum one). With normalized UV lookup,
    // an odd extent S = 2D + 1 overlaps source cells [2i, 2i + 3) in every
    // destination bin i. Include that third cell on each odd axis; the
    // original four samples remain sufficient for even or unit extents.
    let upper = src_dim - vec2<i32>(1);
    let extra_x = src_dim.x > 1 && src_dim.x % 2 == 1;
    let extra_y = src_dim.y > 1 && src_dim.y % 2 == 1;
    if (extra_x) {
        let c20 = clamp(base + vec2<i32>(2, 0), vec2<i32>(0), upper);
        let c21 = clamp(base + vec2<i32>(2, 1), vec2<i32>(0), upper);
        d = min(d, min(textureLoad(t_hiz_src, c20, 0).r, textureLoad(t_hiz_src, c21, 0).r));
    }
    if (extra_y) {
        let c02 = clamp(base + vec2<i32>(0, 2), vec2<i32>(0), upper);
        let c12 = clamp(base + vec2<i32>(1, 2), vec2<i32>(0), upper);
        d = min(d, min(textureLoad(t_hiz_src, c02, 0).r, textureLoad(t_hiz_src, c12, 0).r));
        if (extra_x) {
            let c22 = clamp(base + vec2<i32>(2, 2), vec2<i32>(0), upper);
            d = min(d, textureLoad(t_hiz_src, c22, 0).r);
        }
    }
    return vec4<f32>(d, 0.0, 0.0, 1.0);
}

// === 2. Rg16Float Motion Velocity Pass ===
@fragment
fn fs_velocity_1x(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(i32(u_adv.screen_params.x), i32(u_adv.screen_params.y));
    let coord = clamp(vec2<i32>(in.pos.xy), vec2<i32>(0), dim - vec2<i32>(1));
    let d = textureLoad(t_depth_1x, coord, 0);
    let vel = compute_velocity_uv(in.uv, d);
    return vec4<f32>(vel, 0.0, 1.0);
}

@fragment
fn fs_velocity_4x(in: FsIn) -> @location(0) vec4<f32> {
    let dim = vec2<i32>(i32(u_adv.screen_params.x), i32(u_adv.screen_params.y));
    let coord = clamp(vec2<i32>(in.pos.xy), vec2<i32>(0), dim - vec2<i32>(1));
    let d = textureLoad(t_depth_ms, coord, 0);
    let vel = compute_velocity_uv(in.uv, d);
    return vec4<f32>(vel, 0.0, 1.0);
}

// === 3. Hi-Z Screen-Space Reflections (SSR) ===
fn fetch_hiz_depth(uv: vec2<f32>, mip: i32) -> f32 {
    let dim = vec2<i32>(textureDimensions(t_hiz_src, mip));
    let coord = clamp(vec2<i32>(uv * vec2<f32>(dim)), vec2<i32>(0), dim - vec2<i32>(1));
    return textureLoad(t_hiz_src, coord, mip).r;
}

@fragment
fn fs_ssr(in: FsIn) -> @location(0) vec4<f32> {
    let base_col = textureSampleLevel(t_color_curr, s_linear, in.uv, 0.0);
    let d0 = fetch_hiz_depth(in.uv, 0);
    if (d0 >= 0.9999) {
        return base_col;
    }

    let texel = u_adv.screen_params.zw;
    let p0 = view_pos_from_depth(in.uv, d0);
    let pr = view_pos_from_depth(in.uv + vec2<f32>(texel.x, 0.0), fetch_hiz_depth(in.uv + vec2<f32>(texel.x, 0.0), 0));
    let pl = view_pos_from_depth(in.uv - vec2<f32>(texel.x, 0.0), fetch_hiz_depth(in.uv - vec2<f32>(texel.x, 0.0), 0));
    let pd = view_pos_from_depth(in.uv + vec2<f32>(0.0, texel.y), fetch_hiz_depth(in.uv + vec2<f32>(0.0, texel.y), 0));
    let pu = view_pos_from_depth(in.uv - vec2<f32>(0.0, texel.y), fetch_hiz_depth(in.uv - vec2<f32>(0.0, texel.y), 0));

    let dx = select(p0 - pl, pr - p0, abs(pr.z - p0.z) < abs(p0.z - pl.z));
    let dy = select(p0 - pu, pd - p0, abs(pd.z - p0.z) < abs(p0.z - pu.z));
    let raw_n = cross(dy, dx);
    let n_len_sq = dot(raw_n, raw_n);
    if (n_len_sq < 1e-12) {
        return base_col;
    }
    var view_n = raw_n * inverseSqrt(n_len_sq);
    // Canonical orthographic camera rays are parallel in view space. For
    // perspective or unknown camera matrices retain the eye-relative ray.
    var view_v = vec3<f32>(0.0, 0.0, 1.0);
    if (u_adv.pass_params.w == 0.0) {
        view_v = normalize(-p0);
    }
    if (dot(view_n, view_v) < 0.0) {
        view_n = -view_n;
    }
    let refl_dir = reflect(-view_v, view_n);
    // Avoid marching straight back into the camera near plane
    if (refl_dir.z > 0.85) {
        return base_col;
    }

    // The validated positive distance is a ceiling, not a minimum reach.
    let max_dist = u_adv.pass_params.z;
    let step_len = max_dist / 24.0;
    // A represented zero step cannot produce a positive ray march.
    if (step_len <= 0.0) {
        return base_col;
    }
    var hit_uv = vec2<f32>(-1.0);
    var prev_pos = p0 + view_n * 0.03;
    let max_mip = i32(max(u_adv.froxel_dims.w, 1u)) - 1;

    for (var i: i32 = 1; i <= 24; i = i + 1) {
        // The last rounded f32 step must not exceed the authored ceiling.
        let march_distance = min(f32(i) * step_len, max_dist);
        let march_pos = p0 + view_n * 0.03 + refl_dir * march_distance;
        if (march_pos.z >= -u_adv.camera_pos_near.w) {
            break;
        }
        let clip = u_adv.projection * vec4<f32>(march_pos, 1.0);
        if (clip.w <= 1e-4) {
            break;
        }
        let ndc = clip.xyz / clip.w;
        let uv = vec2<f32>(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5);
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0 || ndc.z <= 0.0 || ndc.z >= 1.0) {
            break;
        }
        // Coarse Hi-Z test before fine depth test
        let coarse_d = fetch_hiz_depth(uv, min(1, max_mip));
        if (ndc.z + 0.0005 < coarse_d) {
            prev_pos = march_pos;
            continue;
        }
        let fine_d = fetch_hiz_depth(uv, 0);
        let depth_diff = ndc.z - fine_d;
        if (depth_diff > 0.0 && depth_diff < 0.035 && fine_d < 0.9995) {
            // 4-step binary refinement between prev_pos and march_pos
            var lo = prev_pos;
            var hi = march_pos;
            for (var b: i32 = 0; b < 4; b = b + 1) {
                let mid = (lo + hi) * 0.5;
                let mc = u_adv.projection * vec4<f32>(mid, 1.0);
                let mn = mc.xyz / max(mc.w, 1e-5);
                let muv = vec2<f32>(mn.x * 0.5 + 0.5, 0.5 - mn.y * 0.5);
                let md = fetch_hiz_depth(muv, 0);
                if (mn.z >= md) {
                    hi = mid;
                    hit_uv = muv;
                } else {
                    lo = mid;
                }
            }
            if (hit_uv.x < 0.0) {
                hit_uv = uv;
            }
            break;
        }
        prev_pos = march_pos;
    }

    if (hit_uv.x >= 0.0) {
        let refl_col = textureSampleLevel(t_color_curr, s_linear, hit_uv, 0.0).rgb;
        let edge = min(min(hit_uv.x, 1.0 - hit_uv.x), min(hit_uv.y, 1.0 - hit_uv.y));
        let edge_fade = smoothstep(0.0, 0.12, edge);
        let fresnel = 0.06 + 0.94 * pow(1.0 - max(dot(view_n, view_v), 0.0), 4.0);
        let weight = clamp(fresnel * edge_fade * u_adv.pass_params.y, 0.0, 0.85);
        return vec4<f32>(mix(base_col.rgb, refl_col, weight), base_col.a);
    }
    return base_col;
}

// === 4. 3D Volumetric Froxel Fog (Compute Scattering + Temporal Reprojection + Apply) ===
fn hg_phase(cos_theta: f32, g: f32) -> f32 {
    let g2 = g * g;
    let denom = max(1.0 + g2 - 2.0 * g * cos_theta, 1e-4);
    return (1.0 - g2) / (4.0 * PI * pow(denom, 1.5));
}

@compute @workgroup_size(4, 4, 1)
fn cs_froxel_scatter(@builtin(global_invocation_id) gid: vec3<u32>) {
    let fx = u_adv.froxel_dims.x;
    let fy = u_adv.froxel_dims.y;
    let fz = u_adv.froxel_dims.z;
    if (gid.x >= fx || gid.y >= fy) {
        return;
    }

    let near = max(u_adv.camera_pos_near.w, 0.05);
    let far = max(u_adv.sun_dir_far.w, near + 1.0);
    let log_ratio = log(far / near);
    let uv = (vec2<f32>(f32(gid.x), f32(gid.y)) + vec2<f32>(0.5)) / vec2<f32>(f32(fx), f32(fy));

    // Canonical orthographic rays are parallel, with a distinct origin for
    // each froxel column. Move the unprojected near-plane point back to
    // axial view depth zero so the existing logarithmic z_mid is measured
    // from the same plane as fs_froxel_apply's axial view depth.
    var ray_origin: vec3<f32>;
    var ray_dir: vec3<f32>;
    if (u_adv.history_flags.z != 0u) {
        let right = vec3<f32>(u_adv.view[0].x, u_adv.view[1].x, u_adv.view[2].x);
        let up = vec3<f32>(u_adv.view[0].y, u_adv.view[1].y, u_adv.view[2].y);
        ray_dir = -normalize(cross(right, up));
        let near_world = world_pos_from_depth(uv, 0.0);
        let near_view = view_pos_from_depth(uv, 0.0);
        ray_origin = near_world + ray_dir * near_view.z;
    } else {
        // Retain the previous eye-relative ray for perspective and
        // noncanonical or unknown camera matrices.
        let ray_far_world = world_pos_from_depth(uv, 0.999);
        let eye = u_adv.camera_pos_near.xyz;
        ray_dir = normalize(ray_far_world - eye);
        ray_origin = eye;
    }
    let cos_theta = dot(ray_dir, normalize(u_adv.sun_dir_far.xyz));
    let phase = hg_phase(cos_theta, u_adv.fog_color_aniso.w);
    let base_density = max(u_adv.sun_color_density.w, 0.0);
    let sun_scatter = u_adv.sun_color_density.rgb * phase * 0.65;
    let ambient_scatter = u_adv.fog_color_aniso.rgb * 0.35;

    var accum_scatter = vec3<f32>(0.0);
    var accum_trans = 1.0;

    for (var z: u32 = 0u; z < fz; z = z + 1u) {
        let z0 = near * exp((f32(z) / f32(fz)) * log_ratio);
        let z1 = near * exp((f32(z + 1u) / f32(fz)) * log_ratio);
        let slice_len = max(z1 - z0, 1e-3);
        let z_mid = 0.5 * (z0 + z1);
        let world_p = ray_origin + ray_dir * z_mid;

        // Subtle exponential height falloff anchored near ground plane
        let height_atten = exp(-max(world_p.y, 0.0) * 0.12);
        let sigma_t = base_density * height_atten;
        let step_trans = exp(-sigma_t * slice_len);
        let slice_scatter = (sun_scatter + ambient_scatter) * (1.0 - step_trans);

        accum_scatter = accum_scatter + accum_trans * slice_scatter;
        accum_trans = accum_trans * step_trans;

        var out_val = vec4<f32>(accum_scatter, accum_trans);
        // Temporal reprojection blend with persistent 3D froxel history
        if (u_adv.history_flags.y != 0u) {
            let prev_clip = u_adv.prev_view_proj * vec4<f32>(world_p, 1.0);
            if (prev_clip.w > 1e-4) {
                let prev_ndc = prev_clip.xy / prev_clip.w;
                let prev_uv = vec2<f32>(prev_ndc.x * 0.5 + 0.5, 0.5 - prev_ndc.y * 0.5);
                let prev_z_norm = clamp(log(max(z_mid, near) / near) / max(log_ratio, 1e-5), 0.0, 1.0);
                if (prev_uv.x >= 0.0 && prev_uv.x <= 1.0 && prev_uv.y >= 0.0 && prev_uv.y <= 1.0) {
                    let prev_val = textureSampleLevel(t_froxel_3d, s_linear, vec3<f32>(prev_uv, prev_z_norm), 0.0);
                    out_val = mix(out_val, prev_val, 0.72);
                }
            }
        }
        textureStore(t_froxel_out, vec3<i32>(i32(gid.x), i32(gid.y), i32(z)), out_val);
    }
}

@fragment
fn fs_froxel_apply(in: FsIn) -> @location(0) vec4<f32> {
    let base_col = textureSampleLevel(t_color_curr, s_linear, in.uv, 0.0);
    let d = fetch_hiz_depth(in.uv, 0);
    let near = max(u_adv.camera_pos_near.w, 0.05);
    let far = max(u_adv.sun_dir_far.w, near + 1.0);
    let view_p = view_pos_from_depth(in.uv, min(d, 0.9995));
    let dist = clamp(-view_p.z, near, far);
    let slice_w = clamp(log(dist / near) / max(log(far / near), 1e-5), 0.0, 1.0);
    let froxel = textureSampleLevel(t_froxel_3d, s_linear, vec3<f32>(in.uv, slice_w), 0.0);
    let lit = base_col.rgb * clamp(froxel.a, 0.0, 1.0) + max(froxel.rgb, vec3<f32>(0.0));
    return vec4<f32>(lit, base_col.a);
}

// === 5. Temporal Anti-Aliasing (YCoCg 3x3 Variance Clipping + Persistent Ping-Pong) ===
fn rgb_to_ycocg(c: vec3<f32>) -> vec3<f32> {
    let co = c.r - c.b;
    let tmp = c.b + co * 0.5;
    let cg = c.g - tmp;
    let y = tmp + cg * 0.5;
    return vec3<f32>(y, co, cg);
}

fn ycocg_to_rgb(c: vec3<f32>) -> vec3<f32> {
    let tmp = c.x - c.z * 0.5;
    let g = c.z + tmp;
    let b = tmp - c.y * 0.5;
    let r = b + c.y;
    return max(vec3<f32>(r, g, b), vec3<f32>(0.0));
}

@fragment
fn fs_taa_resolve(in: FsIn) -> @location(0) vec4<f32> {
    let curr = textureSampleLevel(t_color_curr, s_linear, in.uv, 0.0);
    if (u_adv.history_flags.x == 0u) {
        return curr;
    }

    // Velocity and resolve use the same physical extent. Check the actual
    // current texel before the unchanged filtered motion calculation so an
    // invalid sentinel cannot become plausible history through interpolation.
    let vel_dim = vec2<i32>(textureDimensions(t_velocity, 0));
    let vel_coord = clamp(vec2<i32>(in.pos.xy), vec2<i32>(0), vel_dim - vec2<i32>(1));
    if (textureLoad(t_velocity, vel_coord, 0).x > 1.0) {
        return curr;
    }

    let vel = textureSampleLevel(t_velocity, s_linear, in.uv, 0.0).xy;
    let prev_uv = in.uv - vel;
    if (prev_uv.x < 0.0 || prev_uv.x > 1.0 || prev_uv.y < 0.0 || prev_uv.y > 1.0) {
        return curr;
    }

    // 3x3 neighborhood YCoCg moments for variance-box ghosting rejection
    let texel = u_adv.screen_params.zw;
    var m1 = vec3<f32>(0.0);
    var m2 = vec3<f32>(0.0);
    for (var y: i32 = -1; y <= 1; y = y + 1) {
        for (var x: i32 = -1; x <= 1; x = x + 1) {
            let s = rgb_to_ycocg(
                textureSampleLevel(t_color_curr, s_linear, in.uv + vec2<f32>(f32(x), f32(y)) * texel, 0.0).rgb
            );
            m1 = m1 + s;
            m2 = m2 + s * s;
        }
    }
    let mean = m1 / 9.0;
    let stddev = sqrt(max(m2 / 9.0 - mean * mean, vec3<f32>(0.0)));
    let gamma = 1.25;
    let box_min = mean - stddev * gamma;
    let box_max = mean + stddev * gamma;

    let hist_rgb = textureSampleLevel(t_color_hist, s_linear, prev_uv, 0.0).rgb;
    let hist_ycocg = clamp(rgb_to_ycocg(hist_rgb), box_min, box_max);
    let clipped_hist = ycocg_to_rgb(hist_ycocg);

    // Attenuate blend slightly under fast motion to stay responsive on moving objects
    let speed = length(vel * u_adv.screen_params.xy);
    let motion_weight = clamp(u_adv.pass_params.x * (1.0 - clamp(speed * 0.04, 0.0, 0.45)), 0.0, 0.95);
    let resolved = mix(curr.rgb, clipped_hist, motion_weight);
    return vec4<f32>(resolved, curr.a);
}
