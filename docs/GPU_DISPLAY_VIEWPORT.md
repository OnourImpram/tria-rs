# Independent native GPU display viewports

Use `Renderer::render_display_viewport` to compose independent camera panels,
minimaps, or comparison views directly into a caller's native GPU color texture.

```rust
// A caller-owned sRGBA8 texture supporting COPY_DST, from this renderer's device.
let left = renderer.render_display_viewport(&left_frame, &atlas, [0, 0], [320, 180])?;
let right = renderer.render_display_viewport(&right_frame, &atlas, [320, 0], [320, 180])?;
```

The origin is in top-left destination pixels, and the size is the nonzero local
render extent. The caller authors each camera pose, projection and aspect ratio
for its own extent. Rectangles must fit wholly within the target; there is no
partial clipping or coordinate wraparound. The renderer and target must use
`Rgba8UnormSrgb`; the target must be a same-device 2D, one-layer, one-mip,
single-sample texture with `COPY_DST`. A render-attachment usage on the target
is not required. The renderer keeps its negotiated tier and sample count; the
single-sample local display color is the ordinary renderer's completed output,
including its ordinary resolve on multisampled profiles.

Each call renders the existing ordinary scene into a new independent local
color attachment, with fresh ordinary depth/clear and supported local image
effects. Then a GPU texture copy replaces precisely the rectangle, including
alpha. Outside samples are not copied or rendered. Later overlapping
rectangles replace earlier samples, even when a later local fragment is farther
away than a prior camera's fragment. There is no shared depth, composition
blend, CPU texture readback, host staging buffer or portable texture upload.
Returned `Stats` describe the ordinary local frame; the extra copy is not
another scene draw.

Portable validation, including invalid frame data, occurs before scratch
allocation or any destination write. Invalid descriptors, invalid rectangles,
exceeding the scratch/device extent budget, and unsupported frames are typed
`GpuDisplayViewportError`; ordinary GPU errors are preserved in `Gpu`. Jitter,
TAA, volumetric froxel fog, SSR and motion blur are deliberately rejected,
including requests for them on downlevel tiers. Other ordinary render
validation is retained. The destination is not submitted for copy until the
local render has completed without an observed backend fault, including
already consumed one-shot diagnostic markers. The copy is then submitted and
polled for completion. This is not a cross-device texture validator, a
guarantee against an unobserved asynchronous fault, or transactional rollback
after the destination copy has been submitted.

The extra single-sample color attachment is bounded to 16,777,216 logical
pixels (64 MiB of RGBA8). Ordinary scene uploads, HDR/depth, MSAA and effect
transients are additional and depend on the renderer/device. This is not a
physical VRAM measurement or an allocation-free operation. Ordinary renderer
cache and history lifecycle still apply; no persistent viewport/scissor state
is added.

The [CPU viewport](CPU_RENDER_VIEWPORT.md) separately replaces both color and
depth in a software framebuffer. This native GPU entry replaces only completed
color and is not a Web SDK, GLB, shared-depth, or explicit capture-map/LUT
composition API. Three.js provides viewport/scissor state; this operation
instead stages an independent local frame, then performs a contained color
copy. It makes no universal backend or performance claim.
