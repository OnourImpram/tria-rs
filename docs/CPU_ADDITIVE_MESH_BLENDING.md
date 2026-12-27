# CPU additive mesh blending

Glow meshes, rings and translucent effects sometimes need to add light rather
than dim the surface behind them. The ordinary CPU renderer uses source-over
blending for transparent mesh triangles. The explicit standalone native CPU
option `SoftwareFramebuffer::render_with_additive_blended_draws` uses a
different blend operation for the bound original `Frame::draws` ordinals:

```rust,ignore
// Draw 2 is a static unlit alpha-blended triangle mesh, not selected or
// casting shadows. Its optional base map must meet the scope below.
framebuffer.render_with_additive_blended_draws(&frame, &[2], 4)?;
```

The pass keeps ordinary clipping, winding, visibility layers, half-open
coverage, perspective-correct unlit color and authored frame ordering. At a
sample that passes the existing strictly nearer depth test, the new operation
adds straight source RGB times source alpha to destination linear HDR RGB, and
adds source alpha to destination alpha. Source alpha is bounded to the unit
interval; zero coverage changes nothing. The operation **does not write depth**.
There is no intermediate HDR clamp or new transparent sort: subsequent ordinary
draws see the accumulated lanes, and the existing final Linear display
conversion encodes/clamps RGB to sRGB8 and alpha to a linear byte.

The initial contract is at most 256 distinct original draw ordinals. Bound
draws must be static triangle meshes using authored Standard with the legacy
unlit flag or authored Unlit, and ordinary `alpha_blended()` coverage (explicit
blend or a factor alpha below one). No MASK, transmission, custom or other
authored shading route, other texture slot, active skin/morph or joint/weight
and morph streams, selection or shadow casting participates. Supplied vertex
colors must be in [0,1]; the ordinary absent-color default is allowed. A
decoded nearest, one-level ordinary primary-UV base map is optional, with the
existing bounded UV transform and addressing. Compressed, other-UV and
mip-sampling views are not admitted. Unbound draws keep ordinary blending;
a valid bound draw outside the active camera layer is inert.

Nonempty requests require exact unit exposure and Linear tone mapping, with
bloom, SSAO, TAA, SSR, volumetric fog, depth of field, motion blur, FXAA,
vignette, chromatic aberration and film grain disabled/zero. Active selection
outlines, debug lines, particles and splats are excluded from this option.
Ordinary frame validation, unsupported frames/draws, count and
invalid/duplicate-binding checks return typed `CpuAdditiveBlendError` before
attachment writes. Later ordinary rendering errors retain ordinary behavior.
Empty bindings use ordinary rendering even on those other frame profiles.
Worker requests are clamped to 1–16.

The RGB and alpha equations are the scoped straight-alpha additive factors
used by Three.js r188 WebGL and WebGPU blend state (source-alpha/one for RGB,
one/one for alpha). That is a factor-level reference, not a claim about equal
buffer color spaces, attachment clamping, default depth writes, full material
compatibility or rendered pixel equivalence. This per-call binding does not
mutate Material or Frame, particle blending, geometry picking, shadows,
serialization or default rendering. It does not compose the separate
world-clip, opacity-mask, depth-only, lightmap or native panorama/refraction
profiles. No GPU, Web SDK, general transparency-order or performance claim.
