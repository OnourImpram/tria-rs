# tria-wgpu

Render a `tria_render::Frame` into a desktop window, WebGPU canvas, application texture or native RGBA buffer. Scene extraction, camera matrices and materials come from the same Tria.rs crates used by the CPU renderer. The GPU crate has its own Cargo workspace and lockfile so the core can build without downloading graphics dependencies.

Run these commands from `crates/tria-wgpu`. Use the Rust toolchain pinned in the repository root.

## Try the orrery

The native example uses winit 0.30.12. Drag or use the arrows to orbit, scroll to zoom, press Space to pause, R to reset and Escape to exit. Set `TRIA_VIEWER_FRAMES=3` for a bounded presentation test.

```sh
cargo run --locked --features window --example viewer
cargo run --locked --features demo --example offscreen -- orrery.ppm
```

The second command writes a 1280 × 800 binary PPM and prints the adapter identity and draw statistics. It needs a graphics adapter but no display server. A software Vulkan adapter is sufficient. For example, use `WGPU_BACKEND=vulkan` with Mesa lavapipe on a Linux CI host.

## Run in a browser

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
./build-web.sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open [the local viewer](http://127.0.0.1:8000/). WebGPU requires a browser that exposes an adapter on localhost or HTTPS. The script builds the Rust library and generates JavaScript bindings inside `web/pkg`. The demo uses requestAnimationFrame, pointer and pinch gestures, physical-pixel resizing and reduced-motion preferences. Rendering stays in Rust and WGSL.

The optional smoke test uses Node and Playwright. Use a separate Node environment with `playwright` available and Chromium installed, or point `TRIA_CHROMIUM` to a Chrome headless shell executable. Run `node tests/browser.cjs` after building. The test serves only the demo files on a temporary loopback port. It starts a test browser with software Vulkan flags, checks actual image pixels, exercises zoom, reset, motion and portrait resizing, and destroys its test device when the canvas supports device inspection.

## Use from Rust

Reuse one renderer across frames. For native snapshots, `pollster` is sufficient to drive the initialization future. Applications with an async runtime can await it directly.

```rust
use tria_render::Frame;
use tria_wgpu::{GpuError, Options, Renderer, RenderedImage};

async fn capture(frame: &Frame) -> Result<RenderedImage, GpuError> {
    let mut renderer = Renderer::headless(Options {
        sample_count: 4,
        ..Options::default()
    }).await?;
    renderer.render_to_rgba(frame, 1280, 720)
}
```

`render_to_rgba` waits for completion on native targets. The returned byte array is tightly packed, top row first, with sRGB color and linear alpha. Encoder copies use aligned rows. Readback removes padding and normalizes BGRA targets to RGBA.

For a surface, pass an owned `Arc<winit::window::Window>` or `wgpu::SurfaceTarget::Canvas(canvas)` to `Presenter::new(target, width, height, options).await`. Update the camera aspect and call `resize` with physical dimensions when they change. `render(&frame)` returns `Ok(Some(stats))` after a presentation, or `Ok(None)` on timeout or while suspended at zero dimensions. A lost or outdated surface is reconfigured and retried once. A lost device needs a fresh presenter. The native device callback and the browser canvas device's loss promise feed `check_errors()` where the platform provides them. On the web an asynchronous error may first be visible on a later call.

For an existing application render target, use `Renderer::headless_with_format` and create a texture through `renderer.device()`. `render(&frame, &texture)` writes mip zero of a single-layer, single-sample 2D texture with `RENDER_ATTACHMENT` usage. Use the same device and output format. Supported output formats are 8-bit RGBA and BGRA with or without an sRGB suffix. Tria owns multisample attachments internally.

## Rendering contract

- All matrices are column-major with WebGPU depth in [0, 1]. Triangles are two-sided. The shader transforms normals with the inverse transpose and reconstructs a geometric normal when needed.
- Base textures contain sRGB bytes and linear alpha. Bilinear filtering respects independent repeat, mirror or clamp modes on each axis. Metallic and roughness are scalar factors. A GGX specular lobe, Schlick Fresnel, Smith masking, diffuse response, ambient fill and emission feed Reinhard tone mapping. Unlit surfaces bypass lighting and tone mapping.
- `Renderer::plan()` exposes the actual compiled pass order. The directional shadow pass uses a fitted orthographic light camera, a depth texture and nine comparison samples per shaded fragment. Shadows come from the scene: set `stage.csm`, which the CPU renderer reads too. `Options::shadow_size` adds one map over the whole scene for frames without `csm`, on the GPU alone. It is 0 by default.
- Opaque and masked draws sharing both mesh and texture allocations are instanced even when their scalar factors differ. Surviving masked fragments have full coverage. Blended instances are sorted by center distance and drawn individually with depth testing and no depth writes or shadow casting.
- Samples are resolved in linear light. Native sRGB targets handle output conversion. Plain unorm targets such as browser canvases receive a full-screen transfer from a linear RGBA16Float attachment. `Stats::color_draws` counts indexed scene draws, excluding the full-screen transfer and shadow draws.
- Mesh and texture caches use weak references. Keep shared assets alive to reuse uploads. Expired entries are retired at the next frame. `clear_cache()` explicitly drops asset and screen attachment caches. The instance buffer grows as needed. Screen attachments change on resize.

This renderer supports one directional light, one shadow map, a single base-color texture per draw and 1× or 4× sampling. The single shadow map loses precision in very large scenes. Sorting by object center can misorder intersecting transparent geometry. Coplanar overlapping faces should be separated because opaque batching can change tie order. There is no WebGL fallback in this crate. The portable CPU rasterizer remains available through `tria-render`.

## Verify

```sh
cargo fmt --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo clippy --locked --target wasm32-unknown-unknown --features demo --lib -- -D warnings
cargo test --locked --all-features
cargo test --locked --all-features --test readback -- --ignored --test-threads=1
```

The default tests parse and validate both WGSL programs through Naga and check shader packing, shadow bounds and pass order. The second test command requires an adapter and fails if none is available. It checks readback stride, depth, blending, mask coverage, texture sampling and addressing, cache lifetimes, shadow pixels, explicit and hardware sRGB transfers and CPU agreement at selected interior samples.

## API references

- [wgpu 24.0.5](https://docs.rs/wgpu/24.0.5/wgpu/) and [winit 0.30.12](https://docs.rs/winit/0.30.12/winit/)
- [WebGPU specification](https://www.w3.org/TR/webgpu/) and [WGSL specification](https://www.w3.org/TR/WGSL/)
- [Canvas configuration](https://developer.mozilla.org/en-US/docs/Web/API/GPUCanvasContext/getConfiguration) and [device loss](https://developer.mozilla.org/en-US/docs/Web/API/GPUDevice/lost)
