# Explicit native GPU display color lookup tables

A caller may apply a borrowed, validated [`DisplayColorLut`](CPU_DISPLAY_COLOR_LUT.md)
to the completed, already quantized display image on a supported native full-tier
renderer. This is an explicit separate queue operation, not a change to ordinary
rendering, post-processing or the scene-linear/HDR pipeline.

```rust,ignore
// Both textures are caller-owned and created on renderer.device().
// `source` has COPY_SRC (and RENDER_ATTACHMENT if rendered into it);
// `destination` has COPY_DST (and COPY_SRC if later copied/read back).
renderer.render(&frame, &source)?;
let lut = tria_render::DisplayColorLut::new(edge, &rgb_entries)?;
renderer.apply_display_color_lut(&source, &destination, &lut, 0.65)?;
// Later work on renderer.queue() is ordered after this submission.
```

## Scope and color contract

- Native full-tier `Renderer` with 1 or 4 scene samples, little-endian targets.
  Source and destination themselves are distinct, equal-size D2
  `Rgba8UnormSrgb` textures with one layer, mip level and sample. Source must
  provide `COPY_SRC`; destination must provide `COPY_DST`. Both must belong to
  the renderer's device. Tier1 is a typed `UnsupportedTier`, including zero intensity.
- Input is the final displayed, quantized sRGB RGB bytes. The pass decodes
  with the existing CPU f32 transfer table, applies the independently authored
  R-fastest grid (edge 2–65, inclusive endpoints), trilinear interpolation and
  intensity in normalized linear display RGB, then quantizes against the existing
  CPU f32 encoder interval thresholds. Alpha is copied literally, including
  hidden RGB at alpha zero, and the source texture is never changed.
- WGSL evaluates trilinear/intermediate arithmetic in f32, while the CPU
  LUT uses f64 interpolation. The exact safe-margin fixture does not establish
  arbitrary CPU/GPU byte parity near quantization boundaries. No HDR, gamut,
  `.cube`/`.3dl`, GLB, browser SDK or other texture format support is implied.
- Zero intensity is an exact same-format GPU copy without allocating grading
  scratch or tables. Self-aliasing is rejected. Portable format, usage, extent,
  intensity and limit checks precede any destination write. Cross-device or
  later asynchronous device/backend failures retain ordinary wgpu semantics;
  success is queue submission, not a completion fence or synchronous error proof.

## Resource bound

One padded raw copy buffer is also the compute storage buffer. One invocation
owns each RGBA8 word, leaves row padding untouched, and retains the alpha byte.
A texture-to-buffer copy, compute dispatch and buffer-to-texture copy are
submitted in order. No image staging map or CPU pixel readback is used. LUT and
transfer table uploads contain only authored table values and transfer constants.

The padded image scratch is limited to 32 MiB per nonzero call; dimensions,
checked row layout and all relevant negotiated storage/buffer/compute limits are
validated, including the equivalent bound on the zero-copy route. The largest
65³ table uses 3,295,500 bytes, transfer tables 2,048 bytes, and parameters 32
bytes. Maximum modeled buffer allocation per nonzero call is 36,852,012 bytes;
for a 3840×2160 target, the padded image uses 33,177,600 bytes. Each renderer
lazily retains one immutable device-local grading compute pipeline and its bind
group layout, reused across nonzero calls regardless of image extent, LUT edge
or intensity. Portable rejections and zero-intensity copies never initialize
this pipeline. Renderer drop or `clear_cache()` drops its retained handles;
the next nonzero grading call recreates them on that renderer's device. Pixel scratch, transfer
and LUT table, parameter buffers, and bind groups remain per-call resources.
The queue/backend may retain submitted resources until completion; these are
logical per-call buffer sizes, not peak physical VRAM measurements. The
constructor reuse check counts returned wgpu API pipeline objects, not driver
compilation or a measured timing improvement. Ordinary rendering never uses
this grading pipeline.

## Verification scope

The native regression fixture is designed to check genuine Full1/Full4 Vulkan
rendering and explicit Tier1 rejection, byte-exact alpha/source retention,
identity at edge 2 and 65, independent permutations, products, asymmetric
piecewise curves, intensity endpoints and half strength, all 256 byte/alpha
codes on an odd-width padded target, and real completed render/exposure/FXAA
sources. Typed invalid requests retain the full destination sentinel. The
CPU R66 independent LUT fixture remains a separate color/depth proof. These are
scoped native software-GPU capability and oracle tests, not physical-device
speed or general Three.js addon parity.
