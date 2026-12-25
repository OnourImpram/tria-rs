# Independent native HDR panorama background

An image-based lighting (IBL) environment lights surfaces; it need not be
visible behind the scene. Native CPU and Full single-sample GPU callers can
now explicitly display an independent original equirectangular HDR map,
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
frame.post_process.tone_map = ToneMapMode::Linear;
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
  texture). Source and intensity-scaled radiance, including a conservative
  allowance for source half-float rounding, must fit the finite HDR16 range.
  Unsupported inputs return a typed fallback, not silent saturation.
- The separate, unjittered, rigid, symmetric RH perspective camera must have
  finite positive normal reciprocal projection scales no greater than 1e8.
  Orthographic, combined-only, noncanonical and jittered cameras fall back.
  Tone map is Linear, exposure 1, clear alpha 1, no fog, outline or active
  image/temporal effects. Ordinary mesh, MASK, BLEND, particles/splats and
  debug geometry retain their existing order and tests. The first profile
  does not add authored panorama rotation, blur, cube faces, image formats,
  or scene serialization fields.
- Each pixel uses its center and the current camera view basis, independent
  of translation. Longitude is atan2(+Z,+X)/(2π) with repeat addressing;
  latitude is acos(+Y)/π with pole clamping. CPU samples original f32 RGB
  directly; GPU uses a separate filterable half-float 2D source at LOD 0,
  not the prefiltered IBL cube. The actual device format/binding/dimension
  limits must admit the upload. Full4/MSAA and downlevel modes explicitly
  retain the old path. No hidden device or sample-count switch.
- CPU fills the already existing linear scene color; it does not allocate a
  second background image. GPU allows only one cached original panorama
  keyed by exact dimensions and copy-on-write revision; it reuses the upload
  for camera/intensity changes. Temporary upload staging is separately
  bounded by the same logical byte cap. It draws one native fullscreen
  triangle inside the existing HDR scene pass, before ordinary geometry,
  without a synthetic Frame draw, blending or any depth writes. Dedicated
  resources are retired at default/fallback, cache clear or observed fault.
  An active background is not eligible for an exclusive ordinary render
  bundle or a direct-output fast path. No new public geometry Stats row
  represents this internal background draw.
- With both native options admitted, R55's existing immutable opaque-scene
  snapshot sees the displayed sky at clear depth 1. It does not treat the
  display panorama as lighting or reflection IBL. Existing foreground,
  exit-depth and optical fallback guards remain applicable.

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

```sh
cargo test --locked -p tria-render --test r56_environment_background -- --nocapture
# Set VK_ICD_FILENAMES to a verified local software Vulkan ICD:
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r56_environment_background_gpu -- --ignored --nocapture --test-threads=1
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r56_background -- --ignored --nocapture --test-threads=1
```

Optional fixture environment variables `TRIA_R56_CPU_EVIDENCE` and
`TRIA_R56_GPU_EVIDENCE` save the actual target, legacy clear, independent
same-backend control and glass background inputs as raw tightly packed
RGBA8 (61 files per primary run). The raw high-resolution stripe is 1024×8,
most render targets are 129×97 and the glass targets are 129×129. No FPS or
universal performance claim is made.
