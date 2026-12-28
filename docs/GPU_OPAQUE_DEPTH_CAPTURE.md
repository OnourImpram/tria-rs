# Native opaque depth capture

`tria_wgpu::Renderer::render_with_depth_capture(&Frame, &wgpu::Texture)` is an
explicit native route returning `(Stats, GpuDepthCapture)`. The caller supplies
the same-device ordinary sRGBA8 single-sample, single-layer 2D color target.
`GpuDepthCapture::view()`, `width()`, and `height()` expose an owned sampled
Depth32Float view and its extent, not writable texture storage or host pixels.

The initial route admits Full tier, one sample, a conventional unjittered camera,
neutral Linear profile, and bounded static ordinarily opaque, untextured,
effective-unlit triangle draws with no sidecars, IBL, shadows, overlays or post
effects. Depth is hardware-normalized [0,1], clear 1 with strict Less testing,
not linear eye distance. Full multisampling and Tier1 return typed denials;
other unsupported targets, formats, frames and capture budgets are distinct
errors. Ordinary rendering does not allocate this output.

The explicit graph route encodes one full-device texture copy into an
independently owned sampled output, without host mapping or an extra scene draw.
The returned capture and a cloned sampled view are not overwritten by later
frames, transient reuse, resize or cache clearing. This does not guarantee
survival after device loss, foreign-device use, or rollback after submission
failure. Each capture is limited to 16,777,216 pixels (64 MiB logical depth
payload); callers must manage aggregate retained captures. These are source-level
resource bounds, not measured VRAM or performance promises.

The official Three.js r188 DepthTexture reference establishes a bounded
conceptual comparable surface, not general pixel, renderer or hardware parity.
