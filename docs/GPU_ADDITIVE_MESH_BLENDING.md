# Native GPU straight-alpha additive mesh blending

The explicit native method
`Renderer::render_with_additive_blended_draws(&frame, &target, &ordinals)`
borrows the original frame and its caller-owned color target for one call.
Each ordinal identifies the original `Frame::draws` element, not a material,
mesh, node ID, visible index, or already sorted instance.

```rust,ignore
// Draw 0 is a static untextured unlit alpha-blended triangle draw.
// Set its selected and shadows.cast fields to false.
renderer.render_with_additive_blended_draws(&frame, &target, &[0])?;
```

At a passing sample, source straight RGB and coverage alpha add to the existing
linear HDR attachment as follows:

- RGB = destination RGB + source RGB × source alpha.
- Alpha = destination alpha + source alpha.

The destination is not clamped between ordinary and additive transparent draws;
the ordinary final Linear display conversion produces the bounded sRGBA8
output. Existing floating-point attachment precision still applies. These are
the straight-alpha additive blend factors used by Three.js r188, not
premultiplied input or Porter-Duff source-over alpha. Unbound draws preserve
their ordinary blend state. All drawn triangles use the existing strict Less
depth test; transparency remains depth-read-only. Existing opaque occlusion,
stable back-to-front order and equal-depth ties are unchanged. Shared mesh and
material identities do not broaden a requested ordinal, and request-list order
does not reorder rendering.

## Bounded admission

- At most 256 distinct original ordinals. A requested draw is a finite affine,
  positive-determinant, single-sided static TriangleList with an ordinary
  authored Standard (legacy unlit) or Unlit material in alpha coverage BLEND
  mode. No MASK, optical transmission, texture slots, vertex-color stream,
  skin/joint/weight or morph state/stream, selected draw or shadow casting.
  Even hidden or empty-index bound draws must pass admission; they remain inert.
- Native Full1 or Full4 with negotiated RGBA16Float HDR and sRGBA8 format.
  A nonempty Tier1 request is explicitly denied. The caller-owned same-device
  target must be D2 sRGBA8, one layer, one mip, one sample, renderable.
- Neutral Linear display conversion at unit exposure, without bloom, SSAO,
  SSR, TAA, volumetric fog, depth of field, motion blur, FXAA, vignette,
  chromatic aberration, film grain, active outlines, debug lines, particles or
  splats. No composition with other explicit native profiles.

Empty requests delegate to the ordinary renderer, including on Tier1. Portable
denials are typed and precede target submission. On active requests the
renderer waits for completion and checks observed backend diagnostics. A
foreign-device resource violates the caller contract; asynchronous or backend
failure after submission is not a rollback of the target or renderer caches.

The sidecar preserves original draw identity and the existing sorted singleton
record stream. Its lazily created device-local pipeline uses the ordinary
transparent-cull shader, vertex layout, target format, sample count and depth
state with only the two additive blend components changed; clear-cache or
observed frame faults release that pipeline. The option adds no portable
material field, Web SDK, GLB mapping, packed GPU layout, particle blending
change, or default renderer mode. The optional sidecar and pipeline can add
overhead, not a performance or physical GPU/VRAM claim.
