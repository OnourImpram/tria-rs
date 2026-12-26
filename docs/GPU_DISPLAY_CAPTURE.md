# Native display captures on unlit monitors

Render a scene miniature, dashboard view or static in-world display with the native
`tria_wgpu::Renderer` and sample its completed display image in a later frame.
This explicit route is not a general material texture graph.

```rust,ignore
let capture = renderer.capture_display(&source_frame, 320, 180)?;
let maps = [tria_wgpu::GpuDisplayMap {
    draw_index: monitor_draw_ordinal,
    capture: &capture,
}];
let stats = renderer.render_with_display_maps(&monitor_frame, &target, &maps)?;
```

Use a native `Renderer::headless_with_format` negotiated as `WebGpuFull`, one
sample, HDR scene format and `Rgba8UnormSrgb` output, with `Options::shadow_size
= 0`. The target for the second frame is an ordinary same-device render
attachment of the renderer's output format. The first call creates a private,
single-mip, single-sample sRGBA8 attachment with render/texture-binding usage
only. It completes native submission before returning. There is no source
buffer mapping, CPU image conversion, or portable texture upload of the capture.
Ordinary authored textures in the source or unbound draws may still upload as
before.

Both frames use the bounded opaque ordinary triangle route: visible draws
must be static, nonselected, noncasting, nonblended and without MASK,
transmission, custom shader or skin/morph streams; opaque clear and tint alpha.
Use `ToneMapMode::Linear`, exposure 1, no jitter, no image effects or fog, no
shadow maps, particles, splats or debug lines. Ordinary supported material
lighting and authored maps can remain in unbound draws. For a capture-bound
draw, use an effective Unlit material, white base tint, zero emissive, no maps
or line/point styles, no receive shadow, identity base UV transform and ordinary
primary finite UVs of magnitude at most 65536 (no retained alternate source
UV0). Vertex colors must be absent or white. Sampling is nearest at level zero
with clamp-to-edge and the normal sRGB decode; the existing final sRGB display
conversion applies. This route is for completed display color, not linear HDR
or arbitrary alpha/color-management round trips.

At most 256 borrowed bindings use original frame draw ordinals, before layer
filtering and opaque batching. Their order is not a separate render order.
Different captures can address members of one ordinary instanced group. Only
their packed color spans use the existing general material pipeline with a
frame-local capture view; other spans retain their original material and
specialized pipeline. No authored material, scene, mesh, portable texture or
GPU record layout is mutated. Captures belong to their creating renderer and
survive `clear_cache` and ordinary target resize; they are not cloned or
registered in its ordinary portable texture cache. Their GPU resource lives as
long as the allocated capture and any submitted use. The opaque capture handle
cannot be supplied as a render target, preventing attachment-texture feedback
through this API.

Invalid extent/target/frame data returns the existing typed GPU error. Unsupported
render profile, unsupported frame, duplicate ordinal, absent/filtered draw,
unsupported bound material/attachment and foreign renderer each have a distinct
`GpuDisplayCaptureError` under `GpuError::DisplayCapture`. Complete authored
request/packed-record validation precedes target writes. Device/backend faults
are errors, not a certificate of successful completion or an atomic guarantee
after submission. Empty bindings retain ordinary material rendering within this
admitted profile. Full4, Tier1 and plain unorm are not admitted.

No automatic reflection/mirror, scene feedback, arbitrary render-target
materials, PBR/HDR capture map, Web, CPU, GLB, mipmap generation or physical-GPU
performance claim. The focused native tests compare the existing host-copy
workaround with independent complete display-pixel charts, capture identity,
shared-mesh ordinals, clear/resize and typed-denial unchanged-target controls,
using actual software Vulkan debug and release execution.

```sh
cd crates/tria-wgpu
cargo test --locked --test r74_display_capture_legacy r74_display_capture_legacy_host_copy -- --ignored --exact --nocapture --test-threads=1
cargo test --locked --test r74_display_capture_desired r74_display_capture_direct_monitor_and_atomic_rejections -- --ignored --exact --nocapture --test-threads=1
```
