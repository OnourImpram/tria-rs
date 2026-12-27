# Independent CPU panorama and IBL yaw

Native callers can explicitly orient the visible HDR panorama and the authored
HDR image-based lighting (IBL) independently for one CPU render. Use
`SoftwareFramebuffer::render_with_environment_yaw(&frame, options, workers)`,
with `CpuEnvironmentYaw { background, lighting_yaw }`. A displayed background
is `Some(CpuYawBackground { source, intensity, yaw })`; the lighting angle is a
separate `Option<f32>` acting on the existing `frame.environment`.

Finite angles in `[-PI, PI]` are radians about world +Y. A positive authored
angle samples world directions through its inverse, so +PI/2 maps a +Z lookup
to -X. Exact cardinal angles use signed coordinate permutations; other angles
use represented sine/cosine. Both signed zeros are accepted identities after
validation. Absence means the ordinary authored clear or unchanged IBL lookup,
respectively. The empty option follows ordinary CPU rendering.

The background samples the raw, independent linear RGB panorama with the
existing longitude wrap, clamped latitude, HDR budget/range, intensity and
camera admission, including supported shifted perspective views. Lighting
rotates only the existing SH9 diffuse lookup normal and sharp/raw or filtered
cube reflection directions. Direct world lights, view and normal geometry,
material factors, visibility, ordering, color coverage, depth, and picking
retain their ordinary semantics. There is no regenerated environment map,
SH coefficient rewrite, cache-key change or extra image allocation.

## Deliberately bounded admission

A nonempty request requires neutral Linear post conversion with exact unit
exposure, opaque clear, no fog, image effects, active outlines, shadow maps,
extra shadow-caster list, debug lines, particles or splats. All authored draws
(including hidden layers) must be static, positive-affine, nonselected,
noncasting, single-sided opaque indexed triangle draws with a built-in
Standard or Unlit authored model. Material maps, blending, mask cutoffs,
transmission, clearcoat, sheen, iridescence, anisotropy, skinning and morph
data are outside this scope; vertex alpha, when present, must be exactly one.
A legacy unlit override does not admit an authored custom shader.

Lighting yaw, even zero, requires valid authored HDR IBL and an existing
canonical separate rigid unjittered perspective or orthographic camera
with positive horizontal and vertical projection scales. A visible background
uses its separate original perspective-only admission. The typed error
`CpuEnvironmentYawError` reports invalid angles, missing or unsupported IBL,
unsupported frame/camera/draw, existing background failure, or an ordinary
`FrameError`. Complete frame and requested option admission precedes writes
to either attachment, including denied hidden/zero requests; later ordinary
renderer failures keep ordinary behavior. Worker count is clamped to 1–16.

This is a standalone native CPU per-call feature. It is not a general
environment Euler rotation, a material persistence or import/export property,
a GPU/Web feature, a PMREM comparison or a change to the existing
`NativeRenderProfile` API. Unrequested legacy behavior remains unchanged.
