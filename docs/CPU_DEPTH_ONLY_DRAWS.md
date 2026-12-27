# CPU depth-only draws

Invisible occlusion geometry is useful for placing rendered objects behind
real-world proxies or withholding color for parts of an ordinary scene.
`SoftwareFramebuffer::render_with_depth_only_draws(&frame, &ordinals, workers)`
is a standalone native CPU option. Each ordinal addresses the original
`Frame::draws` list, not a filtered list, node ID or material.

For example, bind the mesh at original draw ordinal 0 for one render:

```rust,ignore
// The proxy is an opaque, untextured, static plain unlit triangle draw.
// Set its shadows.cast and selected fields to false before constructing the frame.
framebuffer.render_with_depth_only_draws(&frame, &[0], 4)?;
```

The existing frame order is preserved, including the original layer and
empty-index filtering, homogeneous clipping, front/back winding and half-open
pixel coverage. At an accepted sample the occluder writes the same depth as its
ordinary plain unlit opaque draw, without changing **any** HDR color or alpha
lane. It does not retroactively erase a color drawn earlier. For example,
an invisible near proxy before a farther blue mesh blocks the blue mesh in
its covered region; the same proxy after the blue mesh keeps the blue color
and replaces its depth. Nearer subsequent geometry can still draw. Coplanar
samples follow the renderer's strict nearer-depth test, not a less-or-equal
test. The returned depth attachment includes these occluders while ordinary
geometric picking sees the unchanged frame.

The bounded initial scope is up to 256 distinct original ordinals. Every
bound draw must be an ordinary opaque, unmasked, untextured built-in unlit
triangle (authored Standard with the legacy unlit flag or Unlit), with no
joint/weight or morph streams, active skin/morph state, selection or shadow
casting. Other original draws use their ordinary rendering path. A correctly
bound draw outside the active camera layer has no color or depth effect.

Nonempty requests require exact unit exposure with only Linear or default
Reinhard display conversion; bloom, SSAO, TAA, SSR, volumetric fog, depth of
field, motion blur, FXAA, vignette, chromatic aberration and film grain must
be disabled/zero. Active selection outlines, debug lines, particles and
splats are not supported in this entry point. Ordinary frame validation,
the count bound, unsupported profiles/draws and invalid/duplicate indices
return typed `CpuDepthOnlyError` before target writes. Later ordinary
rendering errors have the same behavior as the existing renderer. The worker
count is clamped to 1 through 16; empty requests delegate to ordinary
rendering.

This is an explicit per-render borrowing API, not a change to Material,
Frame, draw ordering, the shadow passes, geometry queries or serialization.
It does not compose the separate world-clip, opacity-mask, baked-lightmap,
panorama or screen-refraction profiles. No GPU, Web SDK or broader
Three.js material color-write parity is claimed.
