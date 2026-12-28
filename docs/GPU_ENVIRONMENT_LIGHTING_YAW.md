# Explicit native GPU environment-lighting yaw

`Renderer::render_with_environment_lighting_yaw(frame, target, yaw)` is an
opt-in native Full1/Full4 route for the authored linear-HDR environment light.
It is separate from `render_with_environment_background_yaw`: the visible
background, authored source, camera, direct lights, geometry and ordinary
renderer API do not change. The angle is a finite represented `f32` in
`[-PI, PI]`, in radians about world +Y. Positive yaw rotates the authored
environment; the SH diffuse and base-layer specular cube lookup directions use
the inverse rotation (for +PI/2, +Z looks up -X). Both signed zeros retain the
original lookup direction. Cardinal quarter-/half-turns use exact component
permutations/signs. This is not a persistent scene transform or a new
material field.

The caller provides a same-device, single-layer/single-level/single-sample
2D sRGBA8 render-attachment texture. The device must support the ordinary
filterable/renderable HDR16 path and requested 1× or 4× sampling. Tier1 is
explicitly denied. The admitted frame uses the neutral linear display profile,
a conventional separately represented unjittered rigid camera and ordinary
static positively oriented opaque untextured single-sided Standard or Unlit
triangles; alpha is one, with no posed/selected/custom/caster/optical or
competing-lobe draws, fog, post effects, debug/particle/splat overlays or
shadow state. Admission checks every original draw, including hidden ones.
An authored IBL source is required; procedural or missing sources are not
implicitly accepted. Bounds include at most 16 Mi source pixels, finite
linear RGB in [0,256], absolute SH coefficient sum per channel at most
1024, and finite outer intensity in [0,4]. A prospective cube's represented
half-float data is checked before upload; unsupported data/frames, ranges,
angles and tiers have typed errors, while ordinary frame/target/backend
errors retain `GpuError` as their cause.

Yaw-only requests reuse the same device-local completed trusted authored
source cube. Each invocation supplies private direction parameters; no
source mutation, re-prefiltering or upload solely for a yaw change is
needed. A replacement upload is pending before the queue writes and
trusted only after its originating successful frame submission and checked
completion. A failed/aborted attempt or observed backend fault invalidates
that trust; a later strict request must refresh before reuse. The legacy
ordinary source path remains in place; a renderer that has entered the
strict route must not reuse an uncertain cube on an ordinary source draw
either. No-IBL frames and cache-clearing do not publish a pending upload.
Portable admission denials precede target writes. No rollback is promised
for caller-target writes after submission, and related renderer/cache
resource side effects are not a transaction.

There is no new Web/Studio API, GLB field, Tier1 fallback, simultaneous
explicit background-and-IBL operation, general Euler or PMREM equivalence,
optical/clearcoat IBL orientation, physical-device timing, VRAM saving or
universal performance claim. The ordinary shared WGSL uses its zero mode
by default. The comparison reference is Three.js r188's independent
authored environment rotation/inverse world lookup, not an equivalence of
its complete lighting model.

The test-first fixture independently derives cardinal charts using source
reorientation, verifies complete RGBA and direct/unlit/background controls,
and observes actual IBL mip queue writes (not modeled byte estimates). It
also checks signed-zero, source replacement, exact bounds, warm/cold denial
sentinels, no-IBL/cache clear transitions, an explicitly injected pre-submit
abort and a separately genuine consumed backend callback. The old hosted
runtime performed these checks and emitted the full raw witness; its
original helper failure is retained (stale lifecycle row-count assertion).
The independently replayed corrected old guard requires all 54 chronological
lifecycle records. Corrected runtime and final ordinary platform checks
remain mandatory before admission.
