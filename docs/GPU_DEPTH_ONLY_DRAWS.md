# Native GPU depth-only draws

Use invisible occluders to hide virtual geometry behind a proxy without
painting the proxy itself. The explicit native method
`Renderer::render_with_depth_only_draws(&frame, &target, &ordinals)`
borrows a frame and its existing color target for one call. Each ordinal
addresses the original `Frame::draws` list, not an instance slot, material,
node ID or filtered list.

```rust,ignore
// Draw 0 is a plain static unlit opaque triangle proxy.
// Set its shadows.cast and selected fields to false.
renderer.render_with_depth_only_draws(&frame, &target, &[0])?;
```

The accepted static opaque spans retain their exact built-in shader, culling,
model/VP transform, sample coverage, and strict Less depth test/write. Only
the HDR color write mask is empty: every color and alpha lane is untouched
at passing fragments. An earlier invisible proxy blocks subsequent farther
or equal-depth samples; a later invisible proxy preserves already drawn
color and updates depth. Subsequent nearer geometry still renders.

This is **not a depth prepass**. The existing native GPU opaque batches
retain their original packed group order (first-seen keys, then their
original instance order) and reflected/double-sided cull runs. Selecting
some members splits only their contiguous packed spans. Draws authored
A, B, A can already be packed A, A, B; this option preserves that GPU order,
not a newly imposed CPU authored order. The CPU renderer's separate
[depth-only entry](CPU_DEPTH_ONLY_DRAWS.md) follows its own ordinary authored
draw order. No GPU depth attachment is returned.

## Bounded admission

- At most 256 distinct original ordinals, static built-in unlit untextured
  TriangleList, opaque factor and vertex alpha one, no MASK, blend,
  transmission, selected draw, skin/joint/weight or morph state or stream,
  or shadow casting. A bound draw must also belong to an existing prepared
  static unlit opaque group; a mixed ineligible group is rejected, not
  regrouped. A correctly authored but camera-layer-filtered or empty-index
  proxy has no color/depth effect.
- Native Full1, Full4 or Tier1 single-sample rendering with negotiated
  RGBA16Float HDR and sRGBA8 output. The target must be a caller-owned
  same-device D2 sRGBA8 render attachment, one mip, one layer, one sample.
- Neutral Linear or Reinhard display conversion with unit exposure. Bloom,
  SSAO, SSR, TAA, volumetric fog, depth of field, motion blur, FXAA, vignette,
  chromatic aberration, film grain, active outlines, debug lines, particles
  and splats are excluded. No composition with other explicit profiles.

Empty requests delegate to the exact ordinary renderer. Portable admission
errors are typed and detected before target submission. On active calls,
the renderer waits for completion and checks observed backend errors.
A foreign-device resource violates the caller contract; asynchronous or
backend failure after submission is not a target rollback. Other draws
retain ordinary behavior, and no frame, material, mesh, cache key, picking
or shadow pass is mutated by the selection.

The per-render sidecar identifies original draw references, then their
existing packed record positions. Three immutable depth-only pipeline
variants are lazily created per renderer and released with its cache or
observed frame fault. No shader binding slot, portable material color-write
field, Web SDK, GLB mapping or geometry query is added. The extra spans and
lazy pipelines can add CPU/GPU overhead; these are correctness semantics,
not performance or physical GPU/VRAM claims.
