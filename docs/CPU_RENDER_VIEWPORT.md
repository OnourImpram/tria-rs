# Independent CPU render viewports

Use `SoftwareFramebuffer::render_viewport` to assemble camera panels, minimaps,
or side-by-side comparison images without manually indexing color and depth
attachments. It is an additive native CPU reference-renderer operation.

Starting with an existing framebuffer and ordinary `Frame` snapshots:

```rust
// Both projections are authored for their respective local panel dimensions.
target.render_viewport(&left_frame, [0, 0], [320, 180], 4)?;
target.render_viewport(&right_frame, [320, 0], [320, 180], 4)?;
```

The first two-element array is the top-left origin in destination pixels,
including the ordinary downward image Y axis. The second is the nonzero
extent in pixels. Each rectangle must fit wholly within the target; no
partial clipping occurs. The caller still owns camera pose, aspect and
projection, including any separate camera subview.

Each call independently renders an ordinary frame at the requested local
resolution, with its own clear, depth test and supported image effects.
After successful rendering, color and depth replace the requested rectangle.
There is no blending with old color, or depth test against previously drawn
panels. Later overlapping rectangles therefore replace both nearer and farther
destination samples. Outside the rectangle every RGBA byte and depth bit is
unchanged. In particular, a clear pixel in the local view replaces earlier
destination coverage or alpha.

Invalid sizes, bounds, coordinate overflow and scratch attachment allocation
failure return the existing `FrameError::Size` (`invalid_size`). Other
returned errors retain the ordinary renderer's types. The destination is not
written until the independent render completes successfully, so every returned
error leaves both destination attachments unchanged.

The existing framebuffer cap of 16,777,216 pixels also bounds the admitted
scratch viewport. Its extra RGBA8 and f32 depth storage is eight bytes per
pixel (at most 128 MiB). The ordinary HDR intermediate uses another 16 bytes
per pixel (at most 256 MiB), plus the ordinary pipeline's effect, geometry and
lighting transients. This operation is not zero-copy or an allocation-free
render path. Its worker request is clamped to 1..=16, before calling the
ordinary renderer. Zero maps to one, and the existing CPU pipeline retains its
ordinary serial behavior on WASM.

Full-frame `render` and `render_with_workers` remain unchanged. An explicit
viewport equal to the entire target uses the same ordinary local render, but
still stages it before the destination write. This is not persistent viewport
or scissor state, crop-only rasterization, shared depth across cameras,
cross-panel image effects, a new picking coordinate convention, or composition
with separate CPU lightmap, opacity-mask, clip-plane, panorama or screen
refraction bindings. There is no new native GPU, Web SDK, or GLB API.

Three.js provides renderer viewport/scissor state. The scoped CPU operation
here instead uses independent completed local attachments, with explicit
replacement and returned-error atomicity. It is not a claim of general
Three.js renderer or performance parity.
