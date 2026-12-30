# Explicit native CPU punctual lighting

`SoftwareFramebuffer::render_with_punctual_lighting(frame, requests, workers)`
selects the incident-light evaluator for original point and spot lights in a
bounded CPU render. It does not change the light rig or the ordinary rendering
entry points.

```rust,ignore
use tria_render::CpuPunctualLight::{Point, Spot};

// The first point and second spot use the explicit incident-light profile.
target.render_with_punctual_lighting(&frame, &[Point(0), Spot(1)], 4)?;
```

Point and spot ordinals are separate namespaces in the original
`Frame::lights.points` and `Frame::lights.spots` lists. They are not node
IDs or indices into a filtered visible-light list. The method returns
`Result<(), CpuPunctualLightingError>`. Empty requests delegate to ordinary
rendering, and the worker request is clamped to 1–16.

All admitted Standard surfaces receive the resulting light rig. Unselected
local sources keep their ordinary evaluator and order; ordinary Unlit
surfaces do not gain lighting. Directional lights, the active sun, emissive
contribution, authored material and vertex color, GGX, depth, coverage,
geometry and geometric queries retain their ordinary behavior.

## Incident-light profile

Let `d` be the distance from the represented world-space surface point to
the authored light position, and let `r` be the authored range. The selected
radial attenuation is:

- For either signed zero range: `1 / max(d², 0.01)`, with no finite cutoff.
- For positive range and `d < r`:
  `(1 - (d/r)^4)^2 / max(d², 0.01)`.
- For positive range and `d >= r`: exactly zero.

The near denominator floor is fixed. This is a fixed decay-two profile,
not a new variable decay or photometric unit setting. A coincident light
has no incident direction and contributes no direct selected lighting.

For a spot, use the normalized authored outward axis and the normalized
light-to-surface direction. Let `c` be their dot product,
`ci = cos(inner_angle)`, and `co = cos(outer_angle)`. The angular factor
is zero for `c <= co`, one for `c >= ci`, and
`t² * (3 - 2*t)` inside the penumbra, with
`t = (c - co) / (ci - co)`. This factor multiplies radial attenuation
and the authored linear RGB times intensity. A zero result contributes
no selected direct lighting rather than falling back to the old evaluator.

The selected source positions, represented surface delta, squared distance,
normalization, cone preparation and attenuation are evaluated with widened
finite arithmetic. Resulting incident direction and radiance narrow to the
existing renderer's representation before its unchanged material BRDF.

The reference is the finite-window inverse-square and spot smoothstep
convention in the pinned Three.js r188
[`lights_pars_begin.glsl.js`](https://github.com/mrdoob/three.js/blob/r188/src/renderers/shaders/ShaderChunk/lights_pars_begin.glsl.js).
It is not a claim of comprehensive Three.js lighting or material parity.
The ordinary Tria radial/spot functions, including their positive-range
requirement and legacy attenuation, remain available unchanged.

## Supported profile

- At most 64 unique requested original sources and 64 authored point and
  spot lights combined, including unselected sources. All authored local
  sources must have finite position components in [-65,536, 65,536],
  finite nonnegative range at most 65,536, finite nonnegative RGB and
  intensity, and widened per-channel RGB-times-intensity at most 64.
- Spots require a bounded finite nonzero direction, ordered angles
  `0 <= inner < outer <= π/2`, and a cosine interval at least 1/1024.
  The admitted source arrays are prepared once before target writes.
- At most 256 original draws; aggregate original occurrence caps are
  1,048,576 vertices and 3,145,728 indices. Hidden/layer-excluded draws
  and shared mesh occurrences count and are validated too. All original
  selected and unselected local sources are validated because ordinary
  unselected contributions still execute.
- Static opaque indexed `TriangleList` draws, effective Standard or Unlit.
  No alpha blending/masking, double-sided/reflected models, transmission,
  competing nonzero anisotropy, clearcoat, sheen or iridescence, or
  base/normal/metallic-roughness/occlusion/emissive/matcap textures.
  No selection effects, cast-shadow flag, skinning or morph data.
  Ordinary unit base/vertex RGB and opaque alpha are retained; effective
  IOR is at most 4, specular tint is in [0,1], and represented emissive
  radiance is in [0,64] per channel.
- A positive affine model with its consistent cached inverse-transpose
  normal transform and reliable positive determinant. Model, normal,
  view and projection matrices, eye, original positions/normals/tangents,
  transformed positions/normals/tangents and ordinary primary UV/normal
  transform have finite absolute component bounds of 65,536.
  Lit authored normals must normalize reliably; the three represented
  normalized vertex normals of each original triangle must have pairwise
  dot products above 1/1024. Unlit geometry does not require a nonzero
  shading normal.
- A coherent conventional rigid right-handed orthographic or symmetric
  perspective camera with positive projection XY scales and zero jitter.
  Every original vertex, including unreferenced vertices, must have
  finite positive view depth at most 65,536 and bounded represented clip
  coordinates with W at least 1e-6 and Z in [0,W]. Near/far or behind-camera
  crossings are outside the profile; ordinary lateral clipping remains.
- Neutral Linear tone mapping, unit exposure, opaque clear; at most four
  directional lights plus the active sun, with represented radiance in
  [0,64] per channel. No ambient, hemisphere, environment/IBL, rectangle
  lights, fog, active shadow passes, outlines, image effects, custom
  shaders, particles, splats or debug overlays.

This is a standalone explicit render option. No automatic scene-light
conversion, persistent light property, Web or GPU API, authored asset
conversion, shadows, indirect lighting, arbitrary profile composition,
or physical performance parity is claimed.

## Typed admission and atomic target rejection

For nonempty requests `Frame::validate()` runs first. All selection,
light, frame, draw and vertex admission and the fallible prepared source
arrays complete before either target attachment is written. Invalid
later or unselected inputs do not partially render earlier valid ones.
Ordinary allocation or rendering failures after admission retain the
existing renderer's behavior.

`CpuPunctualLightingError` distinguishes:

| Error | Meaning |
| --- | --- |
| `TooManyRequests { count }` | More than 64 requests. |
| `TooManyLights { count }` | More than 64 authored local sources. |
| `InvalidLight { light }` | Original point/spot ordinal is absent. |
| `DuplicateLight { light }` | Repeated original light selection. |
| `InvalidRange { light }` | Range outside the finite nonnegative bound. |
| `InvalidLightPosition { light }` | Nonfinite or out-of-bound authored position. |
| `InvalidLightRadiance { light }` | Invalid color, intensity or widened product. |
| `InvalidSpotDirection { light }` | Zero, nonfinite or out-of-bound direction. |
| `InvalidSpotCone { light }` | Invalid ordered angles or insufficient cosine separation. |
| `TooManyDraws { count }` | Original draw cap exceeded. |
| `TooManyVertices { count }` | Original vertex occurrence cap exceeded. |
| `TooManyIndices { count }` | Original index occurrence cap exceeded. |
| `UnsupportedSurface { draw_index }` | Unsupported material, mesh, model, ordinary UV transform or lit normal hemisphere. |
| `InvalidVertex { draw_index, vertex_index }` | Invalid original vertex or represented position, normal, tangent, UV or view/clip witness. |
| `UnsupportedFrame` | Unsupported camera, lighting, effects or display profile. |
| `Frame(FrameError)` | Ordinary validation, allocation or rendering failure. |

## Scoped evidence

The genuine old native [run 52651776346](https://github.com/OnourImpram/tria-rs/actions/runs/52651776346)
(job 162938918678, artifact 18199761815) observed the sole missing API
E0599 in debug and release, and passed the existing healthy ordinary and
independently authored reference observations. Independent verification
of all 1,130 archive members and 1,129 checksum rows preserved 640
complete primary attachments and 432 adjacent R96 attachments, with
worker 1/4 and both build profiles. The old no-call observations are not
typed denials of the new method.

The corrected native [run 52657915662](https://github.com/OnourImpram/tria-rs/actions/runs/52657915662)
(job 162958963073, artifact 18201899174) passed both compile-only API
probes and twelve exact selected runtime tests across debug and release.
Independent verification of all 1,380 archive members and 1,379 checksum
rows observed:

- 872 complete primary RGBA/depth attachments, including all 640 literal
  original old attachments and 232 new desired/atomic attachments. All
  19 old visual differences matched the independent baked reference
  exactly; seven healthy neutral cases stayed unchanged. Depth remained
  literal to the original reference, with worker 1/4 and debug/release
  agreement.
- 98 distinct typed denial labels for each worker and build profile:
  392 actual typed marker rows across both profiles, testing 784 target
  attempts (sentinel and previously populated target per row), plus
  eight separate final atomic target attempts. The eight old no-call
  pairs remain distinct; they are not typed denials.
- All 432 complete adjacent R96 indexed-flat-shading attachments were
  reproduced exactly. The previous full R96 archive was physically
  re-read; the original R97 old receipt and checksum inventory were
  joined to the previously verified, independently sealed originals.
  The shared Three.js r188 inner source archive was reused byte-for-byte.

The actual source guard verified all 401 focused normalized paths.
Ordinary platform quality, official comparison, distribution and
deployment gates remain separate. These observations establish only
the admitted CPU profile; no general shader-equivalence, renderer
superiority, physical GPU or performance claim is made.
