# Native CPU world-space cutaways

The ordinary CPU reference render remains unchanged. For a scientific
section view, inspection tool or CAD-style cutaway, explicitly bind one
world-space halfspace to an original triangle draw for a single render:

```rust
use tria_math::Vec3;
use tria_render::CpuDrawClipPlane;

let planes = [CpuDrawClipPlane {
    draw_index: 0,
    normal: Vec3::X,
    constant: 0.0,
}];
// Keep the x >= 0 half of original frame.draws[0].
// Given a SoftwareFramebuffer and a valid Frame:
framebuffer.render_with_world_clipping(&frame, &planes, 4)?;
```

The represented plane value is `normal.dot(world) + constant`; nonnegative
samples remain. The normal must be finite and nonzero; the constant must be
finite. The plane need not be normalized. Different draws can each have one
plane, identified by their original `Frame::draws` ordinal (not the index
of a filtered visible draw or a triangle batch). Layer and material visibility
still apply. The frame and all requests are validated before writing the
framebuffer; invalid ordinals, duplicate bindings, invalid planes and
non-triangle topology return a typed `CpuWorldClipError`. Later ordinary
rendering failures retain the behavior of the original renderer.

World position comes from the existing posed and model-transformed triangle.
The usual view-frustum clipping, half-open raster coverage, depth test and
perspective interpolation remain in place. The CPU rasterizer calculates
widened plane values on the represented triangle corners and tests their
perspective-correct sign at each existing sample before any color or depth
write. It does not rebuild triangles or interpolate new UV/depth values.
The selected-object outline mask uses the same bound halfspace. Exceptional
nonfinite represented world corners after view-frustum clipping discard that
triangle in the opted-in path. This is finite represented-sample arithmetic,
not an exact geometric intersection predicate for arbitrary extreme transforms.

The option is ephemeral and native CPU triangle-only. It intentionally does
not change shadow casters, geometric picking (including ordinary pixel
picking), debug lines, line/point meshes, particles, splats, mesh topology,
materials or serialization. It creates no cut-face caps, uses the ordinary
CPU lighting/post pipeline, and does not compose with the separate explicit
screen-transmission, HDR panorama or baked-lightmap render entry points.
No GPU, Web SDK, glTF/GLB, or general Three.js clipping parity is claimed.

The two scoped integration fixtures
`r64_cpu_world_clip_desired` and `r64_cpu_world_clip_varying_desired`
compare ordinary and bound images to independently authored cut geometry
and analytic screen-space controls. The latter uses a varying-W trapezoid
with a separately derived perspective UV field to require byte-exact
retained old color/depth and worker equality: it does not relax retained
depth to the rounding tolerance of independently retriangulated geometry.
