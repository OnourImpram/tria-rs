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


## Multi-plane section volumes

The separate native CPU entry `render_with_world_clip_volumes` accepts one
borrowed volume per original draw, with one to six planes and at most 256
requests per render. For example, intersect the closed x and y halfspaces
on one draw, leaving every unbound draw unchanged:

```rust
use tria_math::Vec3;
use tria_render::{CpuClipKeep, CpuDrawClipVolume, CpuWorldClipPlane};

let planes = [
    CpuWorldClipPlane { normal: Vec3::X, constant: 0.0 },
    CpuWorldClipPlane { normal: Vec3::Y, constant: 0.0 },
];
let requests = [CpuDrawClipVolume {
    draw_index: 0,
    planes: &planes,
    keep: CpuClipKeep::All,
}];
framebuffer.render_with_world_clip_volumes(&frame, &requests, 4)?;
```

`CpuClipKeep::All` keeps the intersection; `CpuClipKeep::Any` keeps the
union. Each plane uses the same inclusive represented-sample sign as the
single-plane API, including non-normalized normals and coplanar samples.
Plane order and repeated planes within a volume are allowed. Duplicate
volume requests for one draw are rejected. The original single-plane API
and its duplicate-draw rule remain available, unchanged. An empty volume
list follows ordinary rendering; the new entry limits worker count to
1 through 16. Before a framebuffer write, it validates the frame and
all volume requests, including a later invalid request after a valid
one, returning `CpuWorldClipVolumeError` for invalid draw, duplicate
draw, plane count, plane value, budget or topology. Later ordinary render
errors retain the renderer's existing behavior.

The renderer evaluates widened plane triplets at the original raster samples
with a bounded stack array (at most six plane triplets per clipped triangle).
It does not re-triangulate the geometry; retained ordinary color, depth and
selected-object outline arithmetic remain in their original coordinate
domain. As with the single-plane route, actively sectioned draws are outside
the separately admitted static authored rear-normal-map correction. The same
scope exclusions above apply: no caps, shadow or geometric-query clipping,
other primitive clipping, sidecar composition,
persistent material or scene changes, GPU, Web SDK or GLB state. The
native volume fixtures compare full attachments, intersection/union and
closed boundaries against independent authored references; varying-W
controls additionally require the original retained color/depth bits.
