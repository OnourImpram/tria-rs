# Native CPU scalar bump maps

`tria::render::SoftwareFramebuffer::render_with_bump_maps` provides a standalone,
borrowed, per-render binding for scalar-height shading. It is not geometry
displacement. It changes a covered triangle sample's ordinary shading normal,
not the mesh, visibility, triangle order, culling, coverage, depth, geometry
queries or shadow geometry. The ordinary framebuffer API and authored tangent
normal maps are not changed.

Example, with an existing validated CPU frame, framebuffer and height texture:

```rust
use tria::render::{CpuBumpMapUv, CpuDrawBumpMap, TextureTransform};

target.render_with_bump_maps(
    &frame,
    &[CpuDrawBumpMap {
        draw_index: 0, // original ordinal in frame.draws
        source: &height_texture,
        uv: CpuBumpMapUv::Primary,
        transform: TextureTransform::default(),
        scale: 0.5,
    }],
    4,
)?;
```

The source is a decoded linear RGBA8 texture using nearest filtering with exactly
one stored level. Only its red channel represents height; green, blue, alpha and
its ordinary PBR UV-view flag are ignored. Choose `Primary` or
`Complementary` explicitly; the latter means the mesh's established complementary
sampling stream, including a retained authored UV0 when present. The selected
finite, bounded UV transform and source address modes apply to the current
sample and its two forward neighbors. Scale is finite and signed in
`[-1, 1]`. Zero scale, constant height, zero sampled differences, or an
exceptional local derivative stencil keeps the ordinary normal.

The renderer derives world-position and UV stencils from the clipped triangle's
represented screen edges and homogeneous weights, with samples at the current
pixel, one pixel right and one pixel down. It normalizes the two local world
directions, forms the cross-product surface-gradient basis with the ordinary
face-oriented normal, then uses the signed determinant and scaled height
differences to obtain the perturbed unit normal. Widened temporary arithmetic
keeps this local calculation independent of the existing coverage and depth
interpolation. For example, an alternating red nearest chart on a front-facing
plane under an orthographic camera has two opposing tilted normals, with a
clamped terminal texel returning to its original normal.

Three.js r188 exposes material bump maps and uses a scalar red height gradient
and surface-gradient cross products in
[`bumpmap_pars_fragment.glsl.js`](https://github.com/mrdoob/three.js/blob/r188/src/renderers/shaders/ShaderChunk/bumpmap_pars_fragment.glsl.js).
This is a related shading method, not a claim of equivalent hardware derivative
quads, arbitrary material compatibility, or complete rendered parity with
Three.js.

## Initial admission and limits

- At most 256 unique original draw ordinals. Static indexed triangle lists,
  positive admitted affine model orientation, ordinary single-sided opaque
  **Standard** or **Normal** shading, without material texture maps, optical
  transmission, anisotropy, clearcoat, sheen or iridescence. Selected draws,
  shadow casters, skinning, morphs and reflected or uncertain model orientation
  are excluded.
- A separately represented coherent rigid orthographic or conventional
  symmetric perspective camera with positive projection axes and no jitter.
  Neutral Linear tone mapping, unit exposure, no active image effects, fog,
  shadows, active outline, debug lines, particles or splats. Transparent
  background clear alpha is allowed. Unbound draw visibility and ordinary
  material paths remain unchanged.
- `CpuBumpMapError` distinguishes an out-of-range ordinal, duplicates, count,
  unsupported surface/source/frame, missing complementary UV, scale,
  transform and ordinary frame errors. All requests, including hidden draws and
  zero scales, plus normal frame validation are checked before target writes.
  A later ordinary rendering failure has the ordinary renderer's behavior.
- Empty bindings use ordinary rendering, with the worker request clamped to
  1–16. The renderer does not retain the binding or reorder the frame.

No GPU, browser SDK, persistent material field, GLB import/export, shadow
perturbation, authored normal-map combination, mipmapped/bilinear height
sampling, or other explicit per-render profile composition is promised by this
initial native CPU API.

## Actual regression evidence

The [R79 corrected native proof](https://github.com/OnourImpram/tria-rs/actions/runs/52089286661) independently verifies 712 complete raw buffers across the admitted debug/release and worker profiles, including all 208 literal historical control buffers and 152 desired atomic-denial images. The independently calculated normal and lighting witnesses agree for the bounded cases. No GPU appearance, timing or renderer-to-renderer pixel parity claim is made.
