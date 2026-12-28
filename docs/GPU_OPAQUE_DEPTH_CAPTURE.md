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

## Explicit minimum Full4 depth capture

`Renderer::render_with_min_sample_depth_capture(&Frame, &wgpu::Texture)`
admits native Full tier with exactly four effective scene samples and the same
bounded opaque frame and ordinary caller target as the original one-sample
route. Full1 or other sample counts return `UnsupportedResolveSamples`; Tier1
returns `UnsupportedTier`. The original one-sample method and its typed
multisample denial remain unchanged.

The explicit graph stores the four-sample scene depth only for the additional
minimum-depth route. A private single-sample Depth32Float depth-only fullscreen
pass reads all four actual normalized hardware depths at each pixel, taking
their minimum. Each uncovered sample contains 1, so an empty pixel resolves to
1 and any covered nearer sample wins independently of sample index. This is
normalized hardware depth, not linear eye distance or an average. Ordinary color
resolve and post-processing are unchanged. The private render attachment is
copied into the same independently owned sampled-only `GpuDepthCapture`; neither
its view nor a cloned view exposes a writable attachment or host pixels.

The additional route is bounded to 4,194,304 pixels (32 MiB logical extra depth
payload for two single-sample depth surfaces, excluding ordinary frame attachments).
The caller manages aggregate retained captures. The original Full1 remains bounded
to 16,777,216 pixels. Portable denials precede caller-target writes; device/driver
errors after submission do not imply rollback, and outputs have no guarantee
across device loss or foreign-device use. This is a native capability and a
source-level resource bound, not physical GPU speed, memory usage, or general
Three.js parity.
