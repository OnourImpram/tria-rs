# Web SDK initialization, canvas ownership and resize contracts

The public TypeScript entry points are `@tria-rs/web` and `@tria-rs/web/gpu`.
Each owns a different WebAssembly module. In each module:

- Concurrent `initTria()` calls share the promise for the first request. Subsequent
  module paths or byte buffers during initialization are ignored. A failed first
  request rejects all joiners; callers can retry afterwards.
- `initTriaSync()` succeeds before initialization starts, is a no-op after successful
  initialization, and throws while async initialization is in flight. Await
  `initTria()` instead. Do not directly mix the raw `/wasm` initializer with the SDK.
- `GpuRenderer.create()` may be called once `initTria()` was, without waiting for it. It claims
  the canvas at once, lets the browser open the GPU, and goes on when the module is there. When
  the module does not arrive, it rejects with the error of `initTria()`.
- A canvas has precisely one pending or live SDK GPU-renderer owner. A second
  `GpuRenderer.create()` on that canvas rejects with `canvas_in_use`, including
  during automatic restoration. Failed creates relinquish ownership.
- `free()` is idempotent. For WebGPU, a freed renderer's suspended pending restoration
  will not reconfigure a replacement owner's canvas. For WebGL2, the old owner retains
  the claim until a canceled pending restoration completes (it may still use the
  shared context); wait for that pending promise to settle before reopening.
- GPU canvas dimensions must fit the unsigned 32-bit WASM ABI. The presenter checks
  nonempty dimensions against the actual device's limit before configuring it; zero
  dimensions suspend drawing. A representable but unsupported size requested during
  loss is checked when a replacement device is available. Samples must be 1 or 4;
  shadow maps must use a nonnegative, representable integral size. Unsupported
  dimensions/options reject rather than wrapping to smaller values.

## Reproduction and before/after evidence

On the R6 input revision, the generated wasm-bindgen wrapper could instantiate twice:
when a slow URL request overlapped a byte-buffer initializer (async or sync), the
late successful initialization replaced the live engine's heap. Sequential calls kept
the same memory; all four CPU/GPU overlap controls changed memory identity. Dereferencing
handles from the wrong heap is not a reliable error path; this is why the permanent
tests compare memory identity before using the engine.

In real WebGPU on Chromium, creating a second live renderer successfully reconfigured
the first canvas. Subsequent draws by the first renderer failed with a cross-device
texture validation error. The explicit claim prevents a second owner from opening at all.

On both real WebGPU and WebGL2, `resize(4294967296, 96)` succeeded but became a zero-sized
suspended frame. `resize(4294967360, 96)` reported a width of 4294967360 while the canvas
actually resized to 64. The SDK now rejects before invoking WASM or changing the
reported size.

## Repeatable tests

From the checkout root:

```sh
tsc -p packages/tria-web
node --test packages/tria-web/test/*.test.mjs
node scripts/verify-web-sdk-contracts.cjs
node scripts/verify-webgpu-lifecycle.cjs
```

The SDK contract verifier runs four fresh browser initialization cases and four actual
backend lifecycle cases (visible canvas and OffscreenCanvas for each). It forces the
backend, checks successful 528-triangle sphere submissions, checks for rejection
without dimension mutation, confirms stale owner cleanup does not release a new claim,
and triggers real WebGL2 context loss/recovery using the browser's test extension.

For the Linux software-browser setup, see [WebGPU lifecycle](WEBGPU_LIFECYCLE.md).
This verifier deliberately uses separate Chromium profiles: Vulkan with an installed
ICD for WebGPU, ANGLE/SwiftShader for WebGL2. The audited headless Vulkan setup did not
provide a usable native WebGL2 context, so a failure there is not evidence against Tria.

[Scoped R6 results](evidence/web_sdk_lifecycle_r6.json). These exercise both software
browser backends in isolated Chromium pages and fresh Node WASM workers. They do not
certify other browsers, hardware-driver performance, or concurrency through direct
use of generated raw bindings.
