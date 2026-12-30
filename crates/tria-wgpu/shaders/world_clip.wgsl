// Selected native binary world-space section. Default perspective-center
// world_pos interpolation remains unchanged, including in Full4.
struct WorldClipUniform {
    planes: array<vec4<f32>, 6>,
    control: vec4<u32>,
};
@group(2) @binding(10) var<uniform> u_world_clip: WorldClipUniform;

fn world_clip_keeps(world: vec3<f32>) -> bool {
    let count = u_world_clip.control.x;
    let any_mode = u_world_clip.control.y == 1u;
    var keep = !any_mode;
    for (var i = 0u; i < count; i = i + 1u) {
        let p = u_world_clip.planes[i];
        // Both signed zeros are included; do not normalize or add epsilon.
        let inside = dot(p.xyz, world) + p.w >= 0.0;
        if (any_mode) {
            keep = keep || inside;
        } else {
            keep = keep && inside;
        }
    }
    return keep;
}
