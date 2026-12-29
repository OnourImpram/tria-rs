# Explicit native CPU classic direct lighting

`SoftwareFramebuffer::render_with_classic_direct_lighting(frame, requests, workers)`
opts original frame draw ordinals into a standalone direct-lighting profile.
A `CpuDrawClassicDirectLighting` request selects either
`CpuClassicDirectProfile::Lambert` or
`CpuClassicDirectProfile::BlinnPhong { specular_color, shininess, specular_strength }`.
This does not add a persisted material shading model, edit the frame, or
alter the ordinary rendering of other draws. Empty requests use ordinary
rendering; the worker budget is clamped to 1–16.

## Supported profile

- At most 256 unique original ordinals, including layer-hidden draws. The
  ordinary frame validation and new admission run before any target writes.
  Invalid profile fields, ordinals, duplicates, surfaces, normal charts and
  unsupported frames have typed errors. Ordinary rendering errors after
  admission keep their existing behavior.
- Static, opaque, front-sided Standard triangle draws with positive affine
  models and cached inverse-transpose normal transforms. Selected materials
  use zero metallic, no active competing material lobes or emission, and no
  texture maps. Ordinary authored PBR roughness, IOR and specular fields
  are not inputs of the selected classic equation. The source material and
  mesh are never modified.
- Unit linear base/vertex RGB, opaque alpha, represented finite world/clip
  positions and nonzero transformed normals with squared magnitudes in
  `[1e-12, 1e12]`. Each pair of normalized original corner normals of a
  triangle has dot product greater than 1/1024, a conservative non-cancelling
  chart. The existing authored normal interpolation and face orientation
  are used, not a different geometry or generated normal source.
- No selected overlays, cast shadows, skinning or morph data. An unjittered
  conventional orthographic or perspective camera and neutral Linear
  post-processing, up to four directional lights plus the active sun,
  with their actual represented radiance bounded by 64 per channel.
  No ambient/hemisphere/environment lighting, local lights, shadow passes,
  fog, image effects or overlays. The explicit profile does not compose
  with other standalone CPU options.

## Direct-lighting equations

Let A be the ordinary linear surface base RGB times the interpolated
authored vertex RGB. Per admitted light of radiance I and normalized
shading normal N, light direction L and view V, use
`NL = clamp(dot(N,L),0,1)`. A zero NL contributes no light.

Lambert contributes `I * NL * A / pi`.
Blinn–Phong adds a normalized specular term to this diffuse term,
**without** the ordinary PBR Fresnel diffuse reduction:

- `H = normalize(L+V)`, `NH = clamp(dot(N,H),0,1)`,
  `VH = clamp(dot(V,H),0,1)`.
- `F = F0*(1-e)+e`, where
  `e = exp2((-5.55473*VH-6.98316)*VH)` and each F0 channel is the
  explicit linear `specular_color` in [0,1].
- `D = (shininess/2 + 1) * NH^shininess / pi`,
  `G = 1/4`.
- Total is `I * NL * (A/pi + specular_strength * F * G * D)`.

Shininess is finite in [1,128]; strength is finite in [0,1].
Positive or negative zero strength selects exactly the Lambert arithmetic,
but does not bypass request validation. Exactly undefined H contributes
no highlight. A zero F0 with positive strength still has the Schlick
grazing term. The equations use widened arithmetic on the represented
unit vectors, accumulate the ordinary active sun then directionals and
narrow once to linear framebuffer color.

Coverage, depth, picking, bounds, shared material and mesh identities,
ordinary display encoding, and every unbound draw use the existing paths.
The scoped equations are informed by pinned Three.js r188 direct Lambert
and Phong shader sources. This is not full MeshLambertMaterial or
MeshPhongMaterial parity, an indirect lighting, Web/GPU, import or
export implementation, or a performance comparison.
