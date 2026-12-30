# Explicit native CPU indexed-face flat shading

`SoftwareFramebuffer::render_with_flat_shading(frame, requests, workers)`
selects original frame draw ordinals for geometric face shading instead
of the ordinary interpolated authored normals. The request is a slice of
`usize` ordinals, not mesh IDs, node IDs, or indices into the visible
draw list. The method returns `Result<(), CpuFlatShadingError>`.

For example, given an admitted frame and framebuffer,
`target.render_with_flat_shading(&frame, &[1, 3], 4)?` shades original
draws 1 and 3 with their original face normals. Other draws, including
instances sharing the selected meshes and materials, retain ordinary
rendering. Empty requests use ordinary rendering; the worker request is
clamped to 1–16.

## Supported profile

- At most 256 unique original draw ordinals. The aggregate selected
  occurrence budget is 1,048,576 vertices and 3,145,728 indices.
  Repeated shared meshes and hidden or layer-excluded draws count
  toward these limits; their requests still undergo full validation.
- Static opaque indexed `TriangleList` draws using Standard or Normal
  shading, including ordinary double-sided draws. No legacy Unlit flag,
  alpha blend or mask, transmission, competing anisotropy, clearcoat,
  sheen or iridescence, or normal, metallic-roughness, occlusion,
  emissive or matcap texture maps. Selected geometry has no skinning
  or morph data, selection effect or cast-shadow flag.
- Unit linear base and vertex RGB with opaque alpha; effective IOR at
  most 4, unit specular tint and represented emissive radiance in
  [0,64] per channel. An optional decoded RGBA8 base-color texture may
  be linear or sRGB, with constant opaque alpha, nearest filtering,
  one stored level and no active CPU mip sampling. Its ordinary primary
  UV chart, wrapping, color decoding and transform remain unchanged.
- Positive affine models with a consistent cached inverse-transpose
  normal transform and reliable positive determinant. Reflected models
  are outside this profile. Model, normal and view/projection matrices,
  eye, original local and represented world coordinates, authored
  normal/tangent data, ordinary primary UVs, and applicable base and
  normal UV transforms have an absolute finite bound of 65,536. Zero
  authored normals are permitted: the selected direction is geometric.
- A separate coherent conventional rigid right-handed orthographic
  or perspective camera, positive projection XY scales and no jitter.
  Every selected original vertex, including unreferenced vertices, must
  have finite positive view depth at most 65,536 and bounded represented
  clip coordinates with W at least 1e-6 and Z in [0,W]. Consequently,
  near/far/behind-camera crossings are rejected rather than silently
  extending the profile. Ordinary lateral clipping remains supported.
- Neutral Linear tone mapping, unit exposure and opaque clear.
  Up to four directional lights plus the active sun, with represented
  radiance bounded by 64 per channel. No ambient, hemisphere,
  environment or local lights, fog, active shadow passes, outlines,
  image post effects or overlays. This is a standalone render option,
  not a composition with other explicit CPU render profiles.

## Original-face direction and ordinary raster behavior

For each requested original triangle, use the same represented
world-space vertex positions as the existing static rasterizer. Widen
those positions before subtracting the two original indexed edges and
computing their cross product. Reject a degenerate or numerically
uncertain direction rather than normalizing cancellation noise.
Normalize the geometric direction and orient it toward the camera
using the ordinary parallel view direction for an orthographic camera,
or the eye relative to the original face plane for a perspective camera.
Reject an uncertifiable facing sign, including an eye on the face plane.

One prepared direction belongs to each original indexed triangle.
It is reused for every fragment and laterally clipped fan piece of that
face, independently of the stored authored normals and canonical screen
corner ordering. There is no mesh expansion or per-fragment geometric
cross product. The ordinary raster's culling rule still determines
whether a face can be seen; double-sided facing does not enable a
culled single-sided face.

The selected path retains ordinary perspective-correct position,
UV and vertex-color interpolation; Standard direct lighting and GGX;
Normal diagnostic output; alpha, output conversion, original draw/face
order, coverage and depth tests. Stored geometry, normals, indices,
materials, node bindings, query bounds and picking remain unchanged.
This method changes the selected shading direction, not the mesh or a
persisted material flag.

## Errors and target ownership

The ordinary `Frame::validate()` gate runs first on nonempty requests.
All explicit request admission and prepared face directions complete
before the existing renderer writes either target attachment. A late
invalid selected draw does not partially render an earlier selected
draw. Ordinary allocation or rendering failures after admission retain
the existing renderer's behavior.

`CpuFlatShadingError` distinguishes:

| Error | Meaning |
| --- | --- |
| `TooManyDraws { count }` | More than 256 requests. |
| `TooManyVertices { count }` | Selected vertex occurrence budget exceeded. |
| `TooManyIndices { count }` | Selected index occurrence budget exceeded. |
| `InvalidDraw { draw_index }` | Original ordinal does not exist. |
| `DuplicateDraw { draw_index }` | Same original ordinal requested more than once. |
| `UnsupportedSurface { draw_index }` | Surface, material, geometry or model outside the bounded profile. |
| `UnsupportedTexture { draw_index }` | Unsupported base texture source/filter/alpha/mip policy. |
| `InvalidTransform { draw_index }` | Unsupported primary chart or UV transform. |
| `InvalidVertex { draw_index, vertex_index }` | Unsupported original vertex position, normal/tangent or represented view/clip coordinates. |
| `InvalidTriangle { draw_index, triangle_index }` | Degenerate or uncertifiable original geometric face or facing sign. |
| `UnsupportedFrame` | Camera, lighting or display profile unsupported. |
| `Frame(FrameError)` | Ordinary validation, allocation or rendering failure. |

## Scoped actual evidence

The test-first native recovery [run 52613423679](https://github.com/OnourImpram/tria-rs/actions/runs/52613423679)
observed the missing API as the sole E0599 diagnostic in debug and
release, then passed the existing healthy smooth-normal and independently
authored flat-reference panels. The first old CPU job was skipped after
an unrelated shared-source gate failed; the recovery preserved that
chronology and did not treat the skip as a test result.

The corrected native [run 52626547572](https://github.com/OnourImpram/tria-rs/actions/runs/52626547572)
(job 162854268406, artifact 18189561543) passed both compile-only API
probes and twelve exact selected runtime tests across debug and release.
Independent verification of all 1,276 archive members and 1,275 checksum
rows observed:

- 17 independently authored panel cases. Thirteen old visual differences
  matched the new baked flat-normal reference exactly, and four healthy
  neutral panels stayed unchanged.
- 432 complete primary RGBA/depth attachments, including 272 literal old
  attachments and 160 new desired or atomic attachments. Selected
  coverage/depth stayed byte-identical to the corresponding old and
  baked geometry, with worker 1/4 and debug/release byte agreement. The
  largest covered-depth difference from the independent analytic model
  was 5.960464477539063e-8.
- 236 actual typed rejection observations (59 cases, two worker settings,
  two compiler profiles), with both sentinel and previously populated
  framebuffer targets checked for atomicity; 456 ordered marker rows
  per compiler profile, including retained controls.
- All 768 adjacent R95 native fog attachments were literal to the prior
  successful original. The complete current capture held 1,200 raw
  attachments (19,660,800 bytes).

This was scoped actual native CPU evidence on formatter-normalized
source, not an arbitrary Three.js parity or hardware benchmark. The
later test-only lint changes replace complete triple slice iteration
with equivalent fixed-size array iteration, preserving order, the
ignored trailing remainder and all asserted behavior. The product source
is unchanged; those edits alone are not a second hosted CPU runtime
observation. Ordinary release quality and distribution checks are
separate mandatory gates.

The geometric-face convention is informed by pinned Three.js r188
Normal/Standard flat shading and the shader's geometric view-position
derivative direction. The implementation here prepares a bounded
original indexed world-space face direction; it does not reproduce
arbitrary derivative behavior, general Three.js material behavior,
asset-import semantics, near/far clipping support for selected faces,
Web/GPU execution or physical performance parity.
