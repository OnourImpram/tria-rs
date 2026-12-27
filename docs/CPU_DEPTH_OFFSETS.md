# CPU normalized polygon depth offsets

A decal or coplanar annotation often needs a deliberately small depth
advantage without changing its geometry. The standalone native CPU entry
point `SoftwareFramebuffer::render_with_depth_offsets(&frame, &offsets, workers)`
takes explicit `CpuDrawDepthOffset` bindings for original `Frame::draws`
ordinals, not node IDs, materials or filtered draw slots.

For example, to give an eligible overlay at original ordinal 1 a small
nearer-depth advantage for one render:

```rust,ignore
use tria_render::CpuDrawDepthOffset;

framebuffer.render_with_depth_offsets(
    &frame,
    &[CpuDrawDepthOffset { draw_index: 1, offset: -1.0 / 64.0 }],
    4,
)?;
```

The frame keeps its authored order, layer/empty filtering, homogeneous
clipping, front/back winding and half-open pixel coverage. An eligible
covered sample must first have ordinary represented geometric depth in
`[0, 1)`. Then exactly one `f32` addition of the signed constant is applied
to that represented normalized depth. The result takes the same strict
nearer-depth test `0 <= adjusted < stored_depth` and, if admitted, writes
the ordinary opaque unlit color and adjusted depth. There is no clamping;
an offset cannot resurrect a geometric far-plane sample or force an
out-of-range adjusted sample to pass. Earlier and subsequent draws are
compared against the same stored depth, with ordinary first-wins ties.

Up to 256 distinct original ordinals are admitted. Each must refer to an
opaque, unmasked, untextured built-in unlit triangle draw (authored Standard
with the legacy unlit flag, or authored Unlit). Authored custom and other
models, selected draws, shadow casters, skin/joint/weight streams and morph
targets or active pose weights are excluded. Hidden draws are still
validated but have no color or depth effect. The finite signed offsets
are bounded to [-1/16, 1/16]. Both signed zero values are ordinary no-ops
after every request is validated and duplicates rejected.

Nonempty requests require Linear display conversion, unit exposure, and
all image-wide/depth-derived effects disabled or zero: bloom, SSAO, TAA,
SSR, volumetric fog, depth of field, motion blur, FXAA, vignette, chromatic
aberration and film grain. Active selection outlines, debug lines,
particles and splats are not supported in this profile. The ordinary frame
and entire request list are checked before target writes with typed
`CpuDepthOffsetError`. Later ordinary renderer errors retain existing
behavior. Empty requests delegate to ordinary rendering; the worker
budget is clamped to 1 through 16.

This transient native CPU depth-test/write option does not change the
material, frame, geometry, ordinary picking, shadow passes or serialization.
It does not compose the separate standalone world-clip, depth-only,
additive-blend, bump-map, opacity-mask, baked-lightmap, panorama or
screen-refraction profiles. Three.js r188 exposes polygon-offset factor
and units through hardware render state; this bounded normalized constant
offset is not that hardware slope-factor/units contract. No hardware GPU,
Web SDK or general material parity is claimed.
