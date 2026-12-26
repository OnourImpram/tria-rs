# Native CPU display color lookup tables

A finished CPU image can now be graded with a borrowed cubic color lookup
table. This is an explicit display-space pass, not a material property or
a new default render effect. Use it after rendering and, if appropriate, an
ordinary `EffectChain`.

```rust
use tria_render::{DisplayColorLut, DisplayColorLutError, SoftwareFramebuffer};

fn rotate_channels(target: &mut SoftwareFramebuffer) -> Result<(), DisplayColorLutError> {
    // A 2×2×2 authored table: F(r, g, b) = (b, r, g).
    // R increases fastest, followed by G and then B.
    let texels = [
        [0., 0., 0.], [0., 1., 0.],
        [0., 0., 1.], [0., 1., 1.],
        [1., 0., 0.], [1., 1., 0.],
        [1., 0., 1.], [1., 1., 1.],
    ];
    let lut = DisplayColorLut::new(2, &texels)?;
    target.apply_color_lut(&lut, 0.5, 4)
}
```

## Color and storage contract

- `DisplayColorLut::new` borrows an immutable slice. It accepts a cubic grid
  edge size from 2 through 65 inclusive, exactly N³ RGB entries (R fastest),
  and finite components in [0, 1]. It does not copy or take ownership of the
  caller's table. The largest accepted grid has 274,625 RGB entries
  (3,295,500 bytes of `f32` data).
- Input and output grid coordinates are normalized **linear display-referred
  RGB in the sRGB primaries**. For RGB coordinate `v` along one axis, the
  grid coordinate is `v * (N - 1)`; the closed upper endpoint refers to the
  last node. The renderer trilinearly interpolates the eight adjacent values,
  using widened arithmetic, without treating this LUT as a material texture.
- The source is the framebuffer's existing quantized sRGB8 RGB, decoded
  using the renderer's ordinary transfer function. Finite intensity in [0, 1]
  mixes that decoded source with the table result in linear display RGB.
  The result is encoded once. Zero intensity is an exact no-op.
- Every pixel is included, including background and transparent pixels.
  The existing alpha byte is not recomputed or interpreted as a weight,
  and the depth attachment is never read or changed by the pass. Every
  represented depth bit is retained.
- Invalid size, length, component, or intensity produces a typed
  `DisplayColorLutError`. Intensity validation precedes framebuffer writes.
  Native worker requests are clamped to 1 through 16 (zero means one);
  WebAssembly code executes this Rust pass serially.

This API is a **CPU reference renderer** capability. The separate
[native GPU display LUT](GPU_DISPLAY_COLOR_LUT.md) consumes the same borrowed
table on a bounded completed-display texture path, with f32 interpolation.
Neither API is a browser SDK option, HDR/pre-tone-mapping or arbitrary gamut
transform, LUT file parser (including `.cube`), GLB extension, or full Three.js
addon parity.
A table authored for display-encoded RGB is not automatically converted by
this API. Without an explicit call, rendering and every existing effect
remain unchanged.

## Verification

The old positive fixture renders fourteen independent unlit color swatches
at two exact depths, with an alpha-bearing clear and the existing exposure
effect. It checks every RGBA byte and depth bit under two worker counts.
The separate desired fixture checks identity (including the maximum edge
size), exact channel permutation, asymmetric two-node product maps with a
true three-axis term, both cells of a three-node piecewise map, unit and
half intensity and zero intensity, ordinary exposure followed by grading, all 256
byte codes and varied alpha/depth bit sentinels, bounded worker requests,
and typed validation with unchanged framebuffer on failure. The independent
references use analytic color functions rather than the LUT sampler.

```sh
cargo test --locked -p tria-render --test r66_cpu_display_lut_legacy
cargo test --locked -p tria-render --test r66_cpu_display_lut_desired
```

The tests cover the stated CPU color contract; they are not a physical-GPU
comparison or a performance measurement.
