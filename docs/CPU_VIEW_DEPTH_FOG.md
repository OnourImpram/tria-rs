# Explicit native CPU view-depth fog

`SoftwareFramebuffer::render_with_view_depth_fog(frame, requests, workers)`
opts selected original frame draw ordinals into a standalone fog profile.
Each `CpuDrawViewDepthFog` specifies a `CpuViewDepthFogProfile::Smoothstep`
or `Exp2` with an explicit linear RGB fog color. It replaces the existing
radial fog for that draw only, including for ordinarily unfogged Unlit
surfaces. It does not change a material or the frame's fog settings.
Unbound draws retain their ordinary lighting and legacy fog behavior.
Empty requests use ordinary rendering; workers clamp to 1–16.

## Supported profile

- At most 256 unique original ordinals, including hidden and neutral
  requests. Ordinary frame validation and complete request admission occur
  before target writes. Ordinary rendering failures after admission retain
  their existing behavior. The aggregate selected vertex/index occurrence
  budget is 1,048,576 vertices and 3,145,728 indices.
- Static, opaque, single-sided Unlit (including the legacy unlit flag)
  or Standard triangle draws with positive affine models and consistent
  cached inverse-transpose normal transforms. Unit linear base/vertex RGB,
  opaque alpha, represented emissive radiance in [0,64] per channel,
  effective IOR at most 4 and unit specular tint. No selected texture
  maps, transmission, competing clearcoat/sheen/iridescence/anisotropy,
  overlays, cast shadows, skinning or morph data.
- Separate coherent rigid conventional orthographic or perspective
  camera and projection, no jitter, positive projection XY, bounded
  model, normal and view/projection matrix coefficients, eye, local and
  world vertex coordinates, normal/tangent data and primary normal-UV
  basis (absolute bound 65,536). Standard transformed normals have
  squared length in [1e-12,1e12], and each original corner-normal pair
  has unit-direction dot product greater than 1/1024.
- Every selected original vertex, including unreferenced vertices, has
  positive view depth at most 65,536 and finite bounded represented clip
  coordinates. W is at least 1e-6 with Z in [0,W]. Near/far/behind-camera
  crossings therefore return typed `InvalidDepth` rather than implicitly
  extending this profile. Ordinary lateral clipping, coverage and
  depth testing are unchanged.
- Neutral Linear tone mapping and unit exposure, opaque clear color;
  up to four directional lights plus the active sun with represented
  radiance bounded by 64 per channel. No ambient, hemisphere,
  environment, local lights, shadow passes, post effects or overlays.
  The optional ordinary radial fog must independently have a valid
  bounded finite color/range/density, even if replaced for selected
  draws. This explicit profile does not compose with other standalone
  CPU render options.

## Fog equation and display convention

Let `d = -(view * worldPosition).z` at the ordinary perspective-correct
fragment position. Depth is positive in view space, not the Euclidean
distance to the eye or the normalized depth buffer.

For Smoothstep, require finite `0 <= near < far <= 65536`, then
`t = clamp((d-near)/(far-near),0,1)` and `f = t*t*(3-2*t)`.
For Exp2, require finite density in [0,16] and use
`f = 1-exp(-(density*d)^2)`. Either signed zero density means no fog.
Both profiles require finite unit linear fog RGB.

Use continuous sRGB transfer on the ordinary lit/unlit linear surface
RGB and fog color, mix those encoded RGB values by `f`, then apply
the inverse transfer to return to the existing linear HDR buffer.
Endpoints use the literal underlying linear RGB or fog color. The
ordinary final Linear output conversion supplies byte quantization;
there is no prior HDR clamp, separate alpha fog, double display
conversion or blending of quantized bytes. For example, surface
`[2,.5,.25]`, fog `[.75,.25,.5]` and factor .5 give RGB bytes
`[255,162,162]`, not a pre-clamped surface mix.

The selected route keeps authored lighting, vertex interpolation,
coverage, depth, picking, material and mesh ownership unchanged.
The equations are informed by pinned Three.js r188 fog vertex/fragment
and uniform color-space sources for a default sRGB drawing buffer.
This is a bounded native CPU profile, not arbitrary Three.js material,
tone-mapping, offscreen target, Web/GPU, or full atmospheric parity.
