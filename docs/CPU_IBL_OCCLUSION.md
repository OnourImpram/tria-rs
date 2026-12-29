# Explicit native CPU indirect IBL occlusion

`SoftwareFramebuffer::render_with_ibl_occlusion(frame, draw_indices, workers)`
opts original retained frame draw ordinals into independent indirect visibility.
It uses the existing authored occlusion texture and scalar rather than adding
a material field or changing the source. An empty slice delegates to ordinary
rendering. The worker budget is clamped to 1–16.

## Supported profile

- At most 256 unique original ordinals, including invisible or zero-strength
  draws. The frame is validated first and requests are checked before target
  writes. Ordinary rendering failures after admission retain their existing
  behavior.
- Static opaque front-sided Standard or Physical triangle meshes, positive
  nondegenerate affine models, valid transformed normals, unit-range vertex
  RGB and opaque alpha. Selected models use ordinary IOR in 1–4. Skinning,
  morph targets, selection overlays and shadow casters are outside this route.
- Existing authored decoded RGBA8 linear, nearest-filtered, single-level AO
  maps; no compressed data or CPU mip policies. Red alone is sampled with the
  existing PBR UV transform and selected primary or complementary chart
  (including retained source UV0). Source metadata and bytes are never changed.
  Existing finite UV-domain and transform bounds apply.
- An authored procedural sky or equirectangular HDR environment, with up to
  1,048,576 HDR texels. Environment intensity, raw radiance, signed SH coefficient
  magnitude and the intensity-scaled radiance/coefficient magnitude are
  bounded by 64. Alpha/coverage, existing environment map/cube and split-sum
  table are unchanged.
- An unjittered conventional perspective or orthographic camera, neutral
  Linear post-processing, up to four ordinary directional lights plus the
  active sun. Direct radiance and effective emission are bounded by 64 per
  channel. No ambient, additional hemisphere/SH fallback, local lights,
  shadows, fog, image effects or overlays. Competing selected material maps
  and lobes (base/normal/MR/emission/matcap, transmission, anisotropy, film,
  clearcoat and sheen) are excluded. Other explicit sidecar render methods
  are not composed in this initial profile.

## Visibility, not a new lighting model

Let A be the existing scalar occlusion computation, `1 + strength * (red - 1)`. At A = 1 the ordinary IBL path is retained literally;
at A = 0 indirect diffuse and specular are both zero. Otherwise, use
view/roughness-dependent specular visibility
`S = clamp((clamp(N·V,0,1) + A)^(2^(-16r-1)) - 1 + A, 0, 1)`.
The ordinary clamped GGX roughness is r.

For visibility v and a unit RGB channel c, use bounded multibounce factor
`M(v,c) = clamp(((v*(2.0404*c-0.3324)+(0.6417-4.7951*c))*v+(2.7552*c+0.6903))*v, v, 1)`,
with exact neutral endpoints. Apply M(A, diffuse albedo times the nonmetal
share) only to the existing diffuse SH term; apply M(S, blended F0) only to
the existing split-sum reflected term. The visibility factors are evaluated
with widened real arithmetic and narrowed to the renderer representation.
Existing direct light, emission, material, depth, visibility, and unselected
rendering paths retain their previous meaning.

The scoped equations are informed by the pinned Three.js r188 AO shader and
physical lighting source, adapted to Tria's existing environment model. This
does not claim Three.js PMREM, full BRDF/IBL, asset-import, GPU/Web or general
material parity. No public persistent material or wire field has changed.
