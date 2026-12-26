# Native CPU independent opacity masks

`SoftwareFramebuffer::render_with_opacity_masks` is an explicit, borrowed
native CPU coverage option. It lets an authored cutout texture control holes
independently of the base-color texture, without changing or copying the
base image, material, mesh, or frame.

Bind requests to the ordinal of the desired draw in the **final** `Frame::draws`
array (after application or Stage sorting, before renderer visibility filtering
and vertex/band batching). Multiple draws can have independent bindings; each
ordinal can appear only once. The draw must already author an explicit alpha
cutoff and opt out of casting shadows.

```rust
use tria_render::{
    ColorSpace, CpuDrawOpacityMask, CpuOpacityMaskError, CpuOpacityMaskUv,
    Frame, SoftwareFramebuffer, Texture, TextureTransform,
};

// The caller has prepared an ordinary noncaster, nonselected MASK draw.
fn draw_with_opacity(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    draw_index: usize,
    opacity: &Texture,
) -> Result<(), CpuOpacityMaskError> {
    assert_eq!(opacity.color_space(), ColorSpace::Linear);
    target.render_with_opacity_masks(
        frame,
        &[CpuDrawOpacityMask {
            draw_index,
            source: opacity,
            uv: CpuOpacityMaskUv::Primary,
            transform: TextureTransform::default(),
        }],
        1,
    )
}
```

The source must be decoded **linear RGBA8**. Only its green channel is
coverage, independent of RGB appearance or stored alpha. The chosen chart
is clipped and perspective-interpolated with the geometry, then its own
transform is applied. `Primary` is the mesh's current primary sampling
stream; `Complementary` follows `MeshData::secondary_sampling_uv`, including
retained source UV0 when the imported primary is authored UV1. It is not
unconditionally the asset's TEXCOORD_1. The source view's secondary-UV bit,
stored mips and CPU surface mip opt-ins do not affect this binding.

Nearest and bilinear level-zero sampling respect the source's wrapping
and filter. The ordinary sampler's address and weight order is retained
for varying green values, clamped to the unit coverage interval. If all
positive-weight taps have the same green byte, preserve that byte's exact
normalized value. In particular, an all-white green mask cannot introduce
a cutout merely because four rounded bilinear weights miss one by one ULP.
Ordinary RGB/alpha sampling, including the base MASK texture, is unchanged.

The new per-sample coverage is:

```text
ordinary base factor alpha * vertex alpha * base texture alpha * opacity.green
```

The base-map alpha is omitted if no base map is bound. Coverage below the
existing cutoff is discarded before color/depth writes. Equality still
survives, and survivors are opaque as in an ordinary MASK. The new source
never modulates RGB, changes draw order or changes authored winding.

## Supported scope

- Standard or Unlit **effective** shading, indexed static triangle lists with
  explicit MASK cutoff, no authored blend or optical transmission. Selected or
  shadow-casting draws, skin/morph attachments and source skin/morph streams,
  other shading models and other topologies are rejected. Existing receiver
  shadowing of admitted draws is unchanged.
- All binding and ordinary frame validation happen before target writes.
  Duplicate or invalid ordinals, unsupported surfaces/sources, missing
  complementary chart or invalid transform yield typed `CpuOpacityMaskError`.
  As with the native CPU baked-lightmap path, widened UV domain and
  scale/offset-sum checks use a conservative bound of `f32::MAX / 1024`;
  finite fields alone do not suffice.
- An exceptional nonfinite represented interpolated coordinate or resulting
  coverage on an extreme frame discards only that bound fragment. Later
  ordinary rendering errors retain the behavior of `render_with_workers`;
  there is no new transaction guarantee for unrelated renderer failures.
- Empty bindings retain ordinary rendering. Geometric ray and pixel
  queries do not sample opacity. This standalone call does not compose
  separate baked-lightmap, world cutaway or native background/refraction
  profile requests.

This is a **native CPU-only** opt-in inspired by independent opacity-map
coverage semantics. It is not a persistent material/scene-file field, GPU
or Web SDK feature, GLB import/export extension, alpha blending,
alpha-to-coverage, or clip-shadow policy. Ordinary rendering remains
available unchanged; callers may still precompose alpha into a base map.

## Verification

The old fixture verifies existing base-alpha rendering independently from
the intentionally absent new API. The desired fixture checks complete RGBA8
and bit-exact depth against independently authored rectangles and analytic
pixel coverage, with two worker budgets, original draw ordinal, decoy
channels, threshold and cutoff equality, wrap, complementary UV provenance,
bilinear samples, existing base/vertex/factor multiplication, empty and
white-mask controls, and unchanged geometric picks. Eleven rejected
bindings check framebuffer atomicity. The private green sampling test
also checks constant positive-weight taps and ordinary varying wrap/filter
arithmetic, including a represented white-sum rounding counterexample.

```sh
cargo test --locked -p tria-render --test r69_opacity_mask_legacy
cargo test --locked -p tria-render --test r69_opacity_mask_desired
cargo test --locked -p tria-render --lib frame::tests::r69_opacity_green_constant_and_varying_level_zero -- --exact
```
