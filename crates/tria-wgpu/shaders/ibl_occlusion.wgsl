// Explicit native indirect visibility only. The admitted static opaque profile
// keeps the original GGX/SH/cube inputs, direct-light and emissive paths.
fn ibl_multi_bounce(a: f32, color: vec3<f32>) -> vec3<f32> {
    if (a == 0.0 || a == 1.0) {
        return vec3<f32>(a);
    }
    let p = 2.0404 * color - vec3<f32>(0.3324);
    let q = vec3<f32>(0.6417) - 4.7951 * color;
    let r = 2.7552 * color + vec3<f32>(0.6903);
    return clamp(((a * p + q) * a + r) * a, vec3<f32>(a), vec3<f32>(1.0));
}

fn ibl_spec_visibility(nv: f32, a: f32, roughness: f32) -> f32 {
    if (a == 0.0 || a == 1.0) {
        return a;
    }
    return clamp(pow(nv + a, exp2(-16.0 * roughness - 1.0)) - 1.0 + a, 0.0, 1.0);
}
