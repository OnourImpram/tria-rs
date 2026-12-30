# Conservative native CPU static-draw frustum culling

`SoftwareFramebuffer::render_with_static_frustum_culling(&frame, workers)`
is an explicit native CPU rendering option for dense static indexed
triangle draws. It renders the ordinary frame and returns a
`CpuFrustumCullReport` on success. The ordinary `render` and
`render_with_workers` methods are unchanged. Worker zero means one.

```rust
let work = framebuffer.render_with_static_frustum_culling(&frame, 4)?;
// Actual successful main-color ScreenMesh preparations.
let prepared = work.prepared_draws;
let omitted = work.culled_vertices;
```

## Admission and conservative bounds

- A candidate is an original active indexed triangle-list draw with at
  least 1,024 vertices, an ordinary built-in Unlit, Standard or Physical
  material, no alpha cutoff, blending, optical transmission, line or
  point style, selection, skin stream/palette or morph stream/weights.
  Other draws remain on the ordinary path.
- The view must be a coherent, bounded, proper rigid camera with a
  supported orthographic or canonical perspective projection, matching
  the held unjittered view-projection and eye. The model must be affine.
  Matrix components, local bounds and represented interval arithmetic
  are conservatively restricted to finite magnitudes at most 65,536.
  Uncertain transforms, unusual cameras and out-of-profile extents are
  retained rather than rejected by the new optimization.
- Shadow, outline, jitter, custom-shader and overlay frames, together
  with the extended image-effect profiles excluded by the admission
  predicate, fall back to the ordinary main-color preparation. The
  optimization makes no visibility decision for auxiliary passes.

Mesh bounds cover every stored vertex, including vertices not referenced
by the index buffer. The certificate encloses both actual represented
f32 stages (model-to-world with exact affine W = 1, then world-to-clip)
in the original left-associated operation order. It is not a transformed
bounding sphere, an unbounded f64 estimate, or an alternative matrix
multiplication. A draw is omitted only when one of the six original
homogeneous clip distances is strictly negative across its whole bound
by the conservative 512 f32-epsilon times represented clip-magnitude
margin (magnitude at least one). This covers the rounding of preceding
legacy clip-plane intersections. Boundary, crossing and unproven
cases are retained; nothing new is clipped at the triangle level.

Existing layer-mask, empty-index and fully-masked exclusions precede
the count. The admitted path does not change render order, geometry,
materials, lighting, picking, authored draw indices or geometric
bounds. It does not add a persistent visibility flag or a return
of edited scene data.

## Error chronology and report

Frame validation still precedes framebuffer writes. The original
preparation batches account for all active input vertex occurrences
before deciding whether an eligible draw can skip its ScreenMesh
constructor. Retained draws still observe ordinary preparation and
transform errors in their original batch order. Earlier completed
depth writes and the ordinary error result are thus preserved in
the tested deterministic late-error case; the method is not an
atomic framebuffer transaction. Allocation/resource-exhaustion
outcomes need not match when work is removed. An unrepresentable
report count returns `FrameError::Size`.

The report counts occurrences, not unique meshes: `considered_draws`,
`retained_draws`, `culled_draws`, `culled_vertices`, and
`culled_triangles` describe original active main-color draws and
the omitted original vertex/indexed-triangle occurrences.
`prepared_draws`, `prepared_vertices` and `prepared_corners` count
successful ordinary main-color ScreenMesh constructions, their
original input vertex occurrences and actual returned screen corners.
Styled expansion can have different input vertex and returned corner
counts. The counts do not include auxiliary shadow, outline or overlay
work, triangle-strip traversal or fragments.

## Scoped actual evidence

The [R98 corrected native CPU job](https://github.com/OnourImpram/tria-rs/actions/runs/52686842094/job/163054156007)
completed successfully. Its independent evidence includes debug and
release compile-only API admission and actual one-worker/four-worker
renders over 13 charts and three error cases per profile. The 128
ordinary and 128 explicit full RGBA8/depth-bit attachment files
were byte-identical in corresponding pairs and to the prior genuine
old attachments. All 872 adjacent R97 raw attachments were retained
exactly. These counts describe the scoped CPU job, not the entire
corrected workflow or a general renderer equivalence assertion.

The two dense charts used 26 original 4,225-vertex indexed draws each,
including certified draws outside each of the six clip planes. The
independently observed ordinary constructor work and the corrected
report agree on the following per-chart results, in both tested
worker counts and build profiles:

| Tested chart | Ordinary → explicit preparations | Ordinary → explicit returned screen corners | Omitted original vertex occurrences | Omitted indexed triangle occurrences |
|---|---:|---:|---:|---:|
| Orthographic six-plane | 26 → 2 | 109,850 → 8,450 | 101,400 | 196,608 |
| Perspective six-plane | 26 → 2 | 109,850 → 8,450 | 101,400 | 196,608 |

The all-culled control had six considered draws, zero retained
preparations and zero returned corners (25,350 input vertex occurrences
omitted). A seven-draw boundary/uncertainty chart culled only one draw.
Crossing, unreferenced-vertex bounds, posed, styled, transparent,
outline, shadow and jitter controls preserved ordinary output; the
lit control omitted one of two eligible draws. The actual clipping
margin control demonstrates a one-ULP negative original far distance
rounding to positive zero during a preceding clip intersection. The
early/late transform and invalid-camera controls retained exact error
attachments; in the late case, accounting for the original 32 dense
draw occurrences (135,200 vertices) preserved the first batch's depth.
The original geometric-query ordinal and source Frame were unchanged
on the authored controls.

The old and corrected evidence uses the original source of Three.js
r188 only as a comparator for the concept of whole-object frustum
admission before geometry update. Tria.rs uses its own bounded
all-vertex proof, not Three.js's sphere-culling arithmetic. The table
reports exact work counts on the named native fixture, not timing,
frame rate, a physical GPU/VRAM result or a universal renderer
performance advantage.
