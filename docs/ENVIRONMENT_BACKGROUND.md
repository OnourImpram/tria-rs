# Independent native HDR panorama background

An image-based lighting (IBL) environment lights surfaces; it need not be
visible behind the scene. Native CPU and native Full single-sample or
four-sample GPU callers can now explicitly display an independent original
equirectangular HDR map,
with its own intensity. Existing render calls still use the authored solid
clear. This is a bounded opt-in profile, not a general skybox, Three.js
background parity, or browser Studio / JavaScript SDK feature.

```rust
use tria_render::{EnvironmentBackground, EnvironmentMap, Frame,
    NativeRenderProfile, SoftwareFramebuffer, ToneMapMode};
use tria_math::{Mat4, Vec3};

let eye = Vec3::new(0., 0., 4.);
let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y)?;
let projection = Mat4::perspective_rh_zo(1., 129./97., 0.1, 20.)?;
let mut frame = Frame::new_with_camera(view, projection, eye);
frame.clear = [0., 0., 0., 1.];
frame.post_process.tone_map = ToneMapMode::Aces;
frame.post_process.exposure = 2.0;
// Source radiance is tightly packed linear RGB, not gamma-encoded.
let map = EnvironmentMap::EquirectangularHdr {
    width: 2, height: 2, data: [2., 0.5, 0.].repeat(4).into(),
};
let profile = NativeRenderProfile {
    environment_background: Some(EnvironmentBackground {
        source: &map, intensity: 0.25,
    }),
    ..Default::default()
};
let mut cpu = SoftwareFramebuffer::new(129, 97).expect("viewport");
let status = cpu.render_with_profile(&frame, profile, 4)?;
assert!(matches!(status.environment_background,
    Some(tria_render::EnvironmentBackgroundStatus::Applied { source_texels: 4 })));
// On a supported native GPU Renderer:
// let (image, status) = gpu.render_to_rgba_with_profile(&frame, 129, 97, profile)?;
# Ok::<(), Box<dyn std::error::Error>>(())
```

The GPU also offers `render_with_profile` for a caller-owned color target.
The two optional status fields distinguish absence, application and explicit
legacy fallback. An authored unsupported background keeps the ordinary clear,
without preventing a separately admitted R55 screen-space refraction option.
Conversely, a rejected refraction request does not suppress an admitted
background. Existing `render`, CPU `render_with_workers`, and standalone
R54/R55 screen-refraction methods retain their previous behavior.

## Profile and conventions

- The raw source is borrowed `EnvironmentMap::EquirectangularHdr`, with
  positive dimensions, exactly width × height × 3 finite nonnegative values
  and a checked maximum of 8,388,608 texels (64 MiB logical RGBA16Float
  texture). Source and intensity-scaled radiance must fit the finite HDR16
  range before exposure. Nonunit exposure additionally checks the exposed
  maximum after conservative allowances for source upload and scene-target
  half-float rounding. The bounds may refuse an ambiguous near-limit source
  rather than silently saturate it. Unsupported inputs return a typed fallback.
- The separate, unjittered, rigid canonical RH perspective camera must have
  finite positive normal reciprocal projection scales no greater than 1e8.
  Ordinary off-axis perspective subviews (including the two supported
  projection shift terms of `CameraView::sub_view`) are additionally
  admitted when each reciprocal scale and each represented signed shift
  divided by its projection scale has magnitude at most 1024. Nonzero
  offsets must give normal represented shifts; the shifted camera basis
  must remain finite. The symmetric path retains its previous limits and
  arithmetic. Orthographic, combined-only, noncanonical, jittered and
  out-of-envelope off-axis cameras fall back. This is not a general
  cross-tile pixel or post-effect/history guarantee. The independent
  R55 screen-refraction projection restriction is unchanged.
  All six existing tone operators (Linear, Reinhard, ACES, AgX, Cineon and
  PBR Neutral) and positive finite exposure are admitted within the radiance
  limit, with clear alpha 1 and no fog, outline or active image/temporal
  effects. Exactly unit-exposure Reinhard follows the renderer's existing
  neutral PBR route: sky radiance is mapped once before blending, because
  its ordinary final pass is Linear. Every other admitted operator/exposure
  uses the existing final tone pass. Near-unit but nonexact Reinhard
  (represented |exposure - 1| <= 1e-6) returns UnsupportedPost because the
  old renderer's approximate inline threshold is intentionally unchanged.
  Ordinary mesh, MASK, BLEND, particles/splats and debug geometry retain
  their existing order and tests. The original profile does not add authored
  panorama rotation, blur, cube faces, image formats or serialization fields.
  A separate native GPU method below adds only visible panorama yaw.
- The sky ray uses the current camera view basis, independent of translation.
  CPU and Full1 use pixel centers; Full4 retains the native fragment location
  and ordinary multisample resolve, not an explicit per-sample sky shader.
  Longitude is atan2(+Z,+X)/(2π) with repeat addressing;
  latitude is acos(+Y)/π with pole clamping. At the exact pole, where
  longitude is arbitrary, the backdrop uses u=0 independently of signed
  horizontal zeros and camera roll. Legacy lighting-map sampling is not
  changed. CPU samples original f32 RGB directly; GPU uses a separate
  filterable half-float 2D source at LOD 0,
  not the prefiltered IBL cube. The actual device format/binding/dimension
  limits must admit the upload. Full4 additionally requires the existing
  HDR16 four-sample and resolve capabilities plus four-sample depth. Other
  effective sample counts and downlevel modes retain the old path. No
  hidden device or sample-count switch.
- CPU fills the already existing linear scene color; it does not allocate a
  second background image. GPU allows only one cached original panorama
  keyed by exact dimensions and copy-on-write revision; it reuses the upload
  for camera/intensity/tone/exposure changes. Temporary upload staging is separately
  bounded by the same logical byte cap. It draws one native fullscreen
  triangle inside the existing HDR scene pass, before ordinary geometry,
  without a synthetic Frame draw, blending or any depth writes. Its private
  pipeline matches the scene's effective sample count (one or four), while
  the original panorama texture stays single-sample. Full4 uses the existing
  multisampled HDR and depth attachments and the ordinary HDR resolve; no
  new graph attachment, extra scene pass or depth resolve is introduced.
  Dedicated resources are retired at default/fallback, cache clear or
  observed fault.
  An active background is not eligible for an exclusive ordinary render
  bundle or a direct-output fast path. No new public geometry Stats row
  represents this internal background draw.
- With both native options admitted on CPU or Full1 GPU, R55's existing
  immutable opaque-scene snapshot sees the displayed sky at clear depth 1. It does not treat the
  display panorama as lighting or reflection IBL. Existing foreground,
  exit-depth and optical fallback guards remain applicable. The separate
  R55 optical profile itself is still exactly Linear/exposure 1. Full4 GPU
  retains the old optical approximation and reports its independent
  UnsupportedSamples fallback even when the panorama is applied. An
  admitted non-linear or nonunit-exposure sky can coexist with an optical
  request that explicitly returns its old UnsupportedPost fallback.

## Explicit native GPU visible panorama yaw

Call `Renderer::render_with_environment_background_yaw(&frame, &target,
request, yaw)`, where `request` is the existing borrowed
`EnvironmentBackground { source, intensity }` and the finite yaw is a
radian angle in `[-PI, PI]`. A positive world +Y authored yaw samples
through its inverse: +PI/2 moves a +Z lookup to -X. Longitude wraps;
latitude and the exact-pole zero-longitude convention remain unchanged.
Both signed zeros retain the existing unrotated lookup. The same admitted
native Full1/Full4 HDR16 profile, intensity, canonical camera and post
bounds apply. The ordinary renderer and legacy profile API retain their
old clear/fallback behavior.

The explicit call returns `GpuEnvironmentBackgroundYawError` for invalid
yaw, the existing typed background admission/staging fallback, or a
target, frame or graphics error. A denied portable target, angle or
background request is not drawn to the caller's target. The admitted
native call completes submission and checks observed backend faults;
failure after submission is not a rollback. The target must belong to
the renderer's device, as for the existing texture-target API.
The existing background texture identity, sampler, pass, material and
geometry handling are unchanged; yaw only writes the private background
uniform and shifts the visible longitude lookup. A warm yaw-only change
does not replace or upload a panorama texture. No IBL orientation,
direct light, depth, picking, persistent/GLB property, Web/Studio API,
general Euler rotation or physical performance claim is added.

The independent native regression covers complete fixed-source and
authored shifted-reference images, signed cardinal/general angles in
scoped swatches, seam/pole/off-axis, spatially varying wide backgrounds,
foreground depth and fixed authored IBL/direct light, source replacement,
recovery, real source upload/pass observation and typed denials.

```sh
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib gpu::r83_background_yaw_tests::r83_actual_environment_background_yaw \
  -- --ignored --exact --nocapture --test-threads=1
```

## Reproducible native validation

The independent fixtures derive view rays and raw panorama sampling in f64
without calling the renderer sampler. Test-first old renderers failed all
21 desired visual witnesses per backend after same-backend positive
controls: 16 directional/intensity/HDR/translation/IBL probes, three whole
opaque/MASK/BLEND images and two R55 glass combinations. The corrected
native CPU and actual Full1 software Vulkan results pass all 21. The
software adapter used Mesa 25.0.7-2+deb13u1, LLVM 19.1.7, llvmpipe. The
GPU comparison uses exact actual same-backend clear samples. Ideal sRGB
is a separate diagnostic (at linear .5 the CPU's byte is 188 and this GPU's
is 187); no cross-backend byte-parity or physical GPU claim is made.

R57 extends the old explicitly Linear/unit-only admission rather than
changing default material or post-processing behavior. On the accepted R56
source, test-first native CPU and actual Full1 software Vulkan each rejected
21 of 22 requested neutral tone/exposure witnesses as UnsupportedPost,
with a passing Linear/unit control. On the extended path, all 22 per
backend match the whole independently rendered ordinary emissive reference,
including six foreground Opaque/MASK/BLEND cases. All old/reference RGBA
arrays and the Linear/unit control are cross-version byte-exact for each
backend. Independent ideal interior transfer diagnostics allow the actual
backend's neighboring quantization code; the target-to-reference whole-image
comparison is exact, not tolerant. The seven nonuniform pole witnesses
also expose two real CPU rolled-pole signed-zero errors, each fixed only at
the one exact center pixel; all seven GPU pole references already passed
and remain unchanged. All native CPU one/four-worker and depth controls
passed, as did native GPU scene Stats controls. Those R57 results were
single-sample GPU only. Neither arbitrary post effects, browser output,
downlevel nor hardware parity was established.

R58 admits the same explicit profile on native Full4 without changing the
background shader or the existing optical fallback. On the accepted R57
source, all 40 new Full4 visual requests returned UnsupportedSamples and
matched the actual old clear-based renderer, while all 40 separate Full1
controls were healthy. On the extended path, all 40 Full4 requests match
the independent same-sample references (30 complete RGBA images and 10
footprint-safe directional probes). Of the 240 baseline/corrected raw
arrays, all 200 old/reference/Full1 controls are byte-identical in these
runs; only the 40 intended Full4 target arrays changed. Opaque and passing
MASK each resolve 81 genuinely partially covered edge pixels on Full4 in
the reference; Full1 resolves none. The corrected target preserves every
one of those edge pixels, and its ordinary depth ordering and BLEND cases
match the complete reference. These are actual software Vulkan results
on llvmpipe, not hardware certification. All 61 retained R56 and 87
retained R57 GPU raw arrays also match their prior isolated software
Vulkan evidence in these runs, as do all 72 retained R55 glass raw
arrays. The Full4 cache fixture checks one single-sample source, existing
four-sample scene and single-sample resolve,
stable source and graph handles, and zero R55 optical snapshot resources.
No cross-host byte invariance or physical GPU claim is made.

```sh
cargo test --locked -p tria-render --test r56_environment_background -- --nocapture
# Set VK_ICD_FILENAMES to a verified local software Vulkan ICD:
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r56_environment_background_gpu -- --ignored --nocapture --test-threads=1
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r56_background -- --ignored --nocapture --test-threads=1
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r57_background -- --ignored --nocapture --test-threads=1
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r58_background_full4_cache_and_graph_lifecycle -- --ignored --nocapture --test-threads=1
```

Optional fixture environment variables `TRIA_R56_CPU_EVIDENCE` and
`TRIA_R56_GPU_EVIDENCE` save the actual target, legacy clear, independent
same-backend control and glass background inputs as raw tightly packed
RGBA8 (61 files per primary run). The raw high-resolution stripe is 1024×8,
most render targets are 129×97 and the glass targets are 129×129. No FPS or
universal performance claim is made. For the R57 pole/tone primary
tests, `TRIA_R57_CPU_EVIDENCE` and `TRIA_R57_GPU_EVIDENCE` separately save
87 raw 129×97 RGBA8 arrays per backend (29 cases, each old/reference/target).
The new admission fixtures verify the conservative pre-/post-exposure and
near-Reinhard fallbacks, zero source, and independent R55 optical fallback;
the private GPU cache fixture checks tone/exposure-only uniform changes
without reuploading the immutable source.

For the R58 native Full4 test, `TRIA_R58_GPU_EVIDENCE` separately captures
240 raw RGBA8 arrays: 40 cases, each rendered with legacy clear, independent
reference and explicit panorama on Full4 and a separate healthy Full1
context. Full4 opaque and passing MASK silhouettes must actually resolve
partially covered edge pixels; Full1 has only opaque endpoints. The target
must match the same-sample reference exactly (whole image for uniform
source/foreground cases, independent footprint-safe probes for nonuniform
sky). These tests do not assert whole cross-sample or cross-host byte parity.
