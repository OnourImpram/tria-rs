
// Shadows of point and spot lights and rectangular area lights. Appended to
// `clustered_pbr_v5.wgsl`. The same math in Rust is in `tria-render`, files
// `local_shadows.rs` and `local_lights.rs`.

// Cube face along d for a point light, in the same order as the CPU views.
fn local_shadow_face(d: vec3<f32>) -> i32 {
    let a = abs(d);
    var axis = 4;
    var value = d.z;
    if (a.x >= a.y && a.x >= a.z) {
        axis = 0;
        value = d.x;
    } else if (a.y >= a.z) {
        axis = 2;
        value = d.y;
    }
    return axis + select(0, 1, value < 0.0);
}

fn local_shadow(light: GpuLight, world_pos: vec3<f32>, n: vec3<f32>, l: vec3<f32>, dist: f32) -> f32 {
    // Every face of a point light shares the same texel size and bias.
    let first = i32(light.spot_angles.z + 0.5) - 1;
    let info = u_csm.local_info[first]; // texel at distance 1, bias, 0, 0
    let step_uv = u_csm.local_params.x;
    let nl = saturate(dot(n, l));
    let slope = sqrt(max(1.0 - nl * nl, 0.0));
    let q = world_pos + n * (3.0 * info.x * dist * slope) + l * info.y;
    // Choose the face after applying the normal offset. At cube seams the
    // actual receiver can lie beyond even the original face's overscan.
    var slot = first;
    if (light.position_or_dir.w <= 1.5) {
        slot = slot + local_shadow_face(q - light.position_or_dir.xyz);
    }
    let clip = u_csm.local_vp[slot] * vec4<f32>(q, 1.0);
    if (clip.w <= 0.0 || abs(clip.x) > clip.w || abs(clip.y) > clip.w || clip.z < 0.0 || clip.z > clip.w) {
        return 1.0;
    }
    let p = clip.xyz / clip.w;
    let uv = vec2<f32>(0.5 + p.x * 0.5, 0.5 - p.y * 0.5);
    let layer = i32(u_csm.local_params.y + 0.5) + slot;
    var total = 0.0;
    for (var y: i32 = -1; y <= 1; y = y + 1) {
        for (var x: i32 = -1; x <= 1; x = x + 1) {
            let delta = vec2<f32>(f32(x), f32(y)) * step_uv;
            total = total + textureSampleCompareLevel(t_shadow, s_shadow, uv + delta, layer, p.z);
        }
    }
    return total / 9.0;
}

// Integral of the cosine to +Z over a spherical polygon, clipped at Z = 0 edge by edge.
struct HorizonSum {
    total: f32,
    leave_at: vec3<f32>,
    enter_at: vec3<f32>,
    crossed: bool,
};

fn horizon_start() -> HorizonSum {
    return HorizonSum(0.0, vec3<f32>(0.0), vec3<f32>(0.0), false);
}

// angle(a, b) * unit(cross(a, b))
fn edge_vector(a_in: vec3<f32>, b_in: vec3<f32>) -> vec3<f32> {
    let a = safe_unit(a_in);
    let b = safe_unit(b_in);
    let axis = cross(a, b);
    let sine = length(axis);
    if (sine > 1e-6) {
        return axis * (atan2(sine, dot(a, b)) / sine);
    }
    return axis;
}

fn edge_integral(a: vec3<f32>, b: vec3<f32>) -> f32 {
    return edge_vector(a, b).z;
}

fn horizon_edge(sum: HorizonSum, a: vec3<f32>, b: vec3<f32>) -> HorizonSum {
    var out = sum;
    if (a.z <= 0.0 && b.z <= 0.0) {
        return out;
    }
    if (a.z > 0.0 && b.z > 0.0) {
        out.total = out.total + edge_integral(a, b);
        return out;
    }
    let cut = mix(a, b, a.z / (a.z - b.z));
    if (a.z > 0.0) {
        out.total = out.total + edge_integral(a, cut);
        out.leave_at = cut;
    } else {
        out.total = out.total + edge_integral(cut, b);
        out.enter_at = cut;
    }
    out.crossed = true;
    return out;
}

fn horizon_share(sum: HorizonSum) -> f32 {
    var total = sum.total;
    if (sum.crossed) {
        total = total + edge_integral(sum.leave_at, sum.enter_at);
    }
    return clamp(total / TAU, 0.0, 1.0);
}

fn any_across(axis: vec3<f32>) -> vec3<f32> {
    let helper = select(vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, 1.0, 0.0), abs(axis.x) > 0.9);
    return safe_unit(helper - axis * dot(axis, helper));
}

fn rect_corner(center: vec3<f32>, x: vec3<f32>, y: vec3<f32>, i: u32) -> vec3<f32> {
    let k = i & 3u;
    let sx = select(-1.0, 1.0, k == 1u || k == 2u);
    let sy = select(-1.0, 1.0, k >= 2u);
    return center + x * sx + y * sy;
}

fn rect_form_factor(center: vec3<f32>, x: vec3<f32>, y: vec3<f32>, n: vec3<f32>) -> f32 {
    let t = any_across(n);
    let to_local = transpose(mat3x3<f32>(t, cross(n, t), n));
    var sum = horizon_start();
    for (var i: u32 = 0u; i < 4u; i = i + 1u) {
        sum = horizon_edge(sum, to_local * rect_corner(center, x, y, i), to_local * rect_corner(center, x, y, i + 1u));
    }
    return horizon_share(sum);
}

// Form factor for the normal that receives the most light from the whole rectangle.
fn rect_facing_form_factor(center: vec3<f32>, x: vec3<f32>, y: vec3<f32>) -> f32 {
    var sum = vec3<f32>(0.0);
    for (var i: u32 = 0u; i < 4u; i = i + 1u) {
        sum = sum + edge_vector(rect_corner(center, x, y, i), rect_corner(center, x, y, i + 1u));
    }
    return max(length(sum) / TAU, 1e-20);
}

// x = share of the GGX lobe that hits the rectangle, y = factor on the grazing Fresnel gain.
fn rect_highlight(center: vec3<f32>, x: vec3<f32>, y: vec3<f32>, n: vec3<f32>, v: vec3<f32>, roughness: f32) -> vec2<f32> {
    let alpha = roughness * roughness;
    let nv = max(dot(n, v), 0.0001);
    let mirror = n * (2.0 * dot(n, v)) - v;
    let lean = clamp((0.13 + 0.61 * alpha) * alpha, 0.0, 1.0);
    let axis = safe_unit(mirror * (1.0 - lean) + n * lean);
    var in_plane = n - axis * dot(n, axis);
    if (dot(in_plane, in_plane) > 1e-6) {
        in_plane = safe_unit(in_plane);
    } else {
        in_plane = any_across(axis);
    }
    let wide = 2.0 * alpha / (1.0 + 0.41 * alpha);
    let narrow = wide * (nv + (1.0 - nv) * clamp(0.3 * alpha, 0.0, 1.0));
    let to_lobe = transpose(mat3x3<f32>(in_plane / wide, cross(axis, in_plane) / narrow, axis));

    var sum = horizon_start();
    var leave_at = vec3<f32>(0.0);
    var enter_at = vec3<f32>(0.0);
    var crossed = false;
    for (var i: u32 = 0u; i < 4u; i = i + 1u) {
        let a = rect_corner(center, x, y, i);
        let b = rect_corner(center, x, y, i + 1u);
        let ha = dot(a, n);
        let hb = dot(b, n);
        if (ha > 0.0 && hb > 0.0) {
            sum = horizon_edge(sum, to_lobe * a, to_lobe * b);
        } else if (ha > 0.0 || hb > 0.0) {
            let cut = mix(a, b, ha / (ha - hb));
            if (ha > 0.0) {
                sum = horizon_edge(sum, to_lobe * a, to_lobe * cut);
                leave_at = cut;
            } else {
                sum = horizon_edge(sum, to_lobe * cut, to_lobe * b);
                enter_at = cut;
            }
            crossed = true;
        }
    }
    if (crossed) {
        sum = horizon_edge(sum, to_lobe * leave_at, to_lobe * enter_at);
    }

    let k = (roughness + 1.0) * (roughness + 1.0) * 0.125;
    let shadowing = geometry_schlick(nv, k);
    let gain = shadowing * shadowing / (1.0 + (0.19 + 0.155 * alpha) * alpha);
    return vec2<f32>(horizon_share(sum) * gain, 1.0 / (1.0 + 0.57 * alpha));
}

fn film_tint(mat: PhysicalMaterial, cosine: f32) -> vec3<f32> {
    let opd = 2.0 * max(mat.iridescence_params.y, 1.0) * mat.iridescence_params.z * cosine;
    return vec3<f32>(0.5) + 0.5 * cos(opd * vec3<f32>(0.0098, 0.0114, 0.0135));
}

fn eval_rect_light(
    light: GpuLight,
    world_pos: vec3<f32>,
    mat: PhysicalMaterial,
    albedo: vec3<f32>,
    metallic: f32,
    roughness: f32,
    f0: vec3<f32>,
    n: vec3<f32>,
    v: vec3<f32>,
) -> vec3<f32> {
    let center = light.position_or_dir.xyz - world_pos;
    let x = light.spot_dir_range.xyz;
    let y = light.spot_angles.xyz;
    if (dot(cross(y, x), center) >= 0.0) {
        return vec3<f32>(0.0);
    }
    let share = rect_form_factor(center, x, y, n);
    if (share <= 0.0) {
        return vec3<f32>(0.0);
    }
    if (mat.flags.y > 0u) {
        // Toon: band the cosine and not the falloff, like the other lights.
        let steps = f32(mat.flags.y);
        let greatest = rect_facing_form_factor(center, x, y);
        let received = greatest * floor(min(share / greatest, 1.0) * steps + 0.5) / steps;
        return albedo * light.color_intensity.rgb * received;
    }
    let transmission = clamp(mat.clearcoat_ior_trans.w, 0.0, 1.0);
    let l = safe_unit(center);
    let h = safe_unit(l + v);
    let vh = saturate(dot(v, h));
    let nh = saturate(dot(n, h));
    let nv = max(dot(n, v), 0.0001);
    let grazing = pow(1.0 - min(nv, 1.0), 5.0);
    let highlight = rect_highlight(center, x, y, n, v, roughness);

    let f90 = vec3<f32>(grazing_reflectance(mat, metallic));
    var f_body = f0 + (f90 - f0) * pow(1.0 - vh, 5.0);
    var f_gloss = f0 + (f90 - f0) * (grazing * highlight.y);
    let film = clamp(mat.iridescence_params.x, 0.0, 1.0);
    if (film > 0.0) {
        f_body = mix(f_body, film_tint(mat, vh), film);
        f_gloss = mix(f_gloss, film_tint(mat, nv), film);
    }

    let body = (1.0 - metallic) * (1.0 - transmission) * share;
    var diffuse = (vec3<f32>(1.0) - f_body) * albedo * body;
    if ((mat.flags.x & 2u) != 0u) {
        diffuse = eon_diffuse(albedo, roughness, n, l, v) * PI * body;
    }
    var sheen = vec3<f32>(0.0);
    if ((mat.flags.x & 8u) != 0u) {
        let inverse_r = 1.0 / clamp(mat.sheen_color_rough.w, 0.04, 1.0);
        let sine = max(1.0 - nh * nh, 1e-4);
        sheen = mat.sheen_color_rough.xyz * ((2.0 + inverse_r) * pow(sine, inverse_r * 0.5) * 0.125 * share);
    }
    let coat = clamp(mat.clearcoat_ior_trans.x, 0.0, 1.0);
    let coat_fresnel = 0.04 + 0.96 * grazing;
    var coat_light = 0.0;
    if (coat > 0.0) {
        let coat_rough = clamp(mat.clearcoat_ior_trans.y, 0.045, 1.0);
        coat_light = coat * coat_fresnel * nv * nv * rect_highlight(center, x, y, n, v, coat_rough).x;
    }
    let under_coat = 1.0 - coat * coat_fresnel;
    return ((diffuse + f_gloss * highlight.x + sheen) * under_coat + vec3<f32>(coat_light)) * light.color_intensity.rgb;
}
