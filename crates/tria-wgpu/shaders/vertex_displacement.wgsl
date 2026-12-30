// Native Full-only independent vertex red displacement. The existing
// fragment entry, original authored streams and material rows stay unchanged.
struct VertexDisplacementUniform {
    offset_scale: vec4<f32>,
    rotation_factors_chart: vec4<f32>,
};
@group(2) @binding(10) var t_vertex_displacement: texture_2d<f32>;
@group(2) @binding(11) var s_vertex_displacement: sampler;
@group(2) @binding(12) var<uniform> u_vertex_displacement: VertexDisplacementUniform;

fn displace_local_vertex(position: vec3<f32>, normal: vec3<f32>, charts: vec4<f32>) -> vec3<f32> {
    let factors = u_vertex_displacement.rotation_factors_chart;
    if (factors.y == 0.0 && factors.z == 0.0) {
        return position;
    }
    let uv = select(charts.xy, charts.zw, factors.w != 0.0);
    let scaled = uv * u_vertex_displacement.offset_scale.zw;
    let sine = clamp(sin(factors.x), -1.0, 1.0);
    let cosine = clamp(cos(factors.x), -1.0, 1.0);
    let coord = vec2<f32>(scaled.x * cosine - scaled.y * sine, scaled.x * sine + scaled.y * cosine)
        + u_vertex_displacement.offset_scale.xy;
    let red = clamp(textureSampleLevel(t_vertex_displacement, s_vertex_displacement, coord, 0.0).r, 0.0, 1.0);
    let distance = red * factors.y + factors.z;
    if (distance == 0.0) {
        return position;
    }
    // Admitted authored squared length is bounded and positive. Explicit
    // magnitude/sign/zero lanes make the host's possible-red envelope
    // conservative independently of normalization rounding.
    let magnitude = clamp(abs(normal) / sqrt(dot(normal, normal)), vec3<f32>(0.0), vec3<f32>(1.0));
    let direction = magnitude * sign(normal);
    let delta = direction * distance;
    return select(position, position + delta, delta != vec3<f32>(0.0));
}
