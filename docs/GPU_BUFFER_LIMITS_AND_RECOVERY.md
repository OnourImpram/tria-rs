# Whole-storage binding limits and failed-frame recovery

A graphics device has both a generic `max_buffer_size` and a distinct
`max_storage_buffer_binding_size`. Tria's full-tier frame-data storage streams
and per-mesh morph delta buffer are bound in their entirety. A generic buffer
allocation can therefore succeed while the whole binding is too large. The
renderer now rejects payloads beyond the smaller applicable actual device
limit as the existing `GpuError::BufferTooLarge { size, max }`, before attempting
an invalid storage allocation or morph packing. Geometric growth is checked and
capped at the legal binding range even for non-power-of-two or non-four-aligned
limits; a valid aligned payload is never rounded beyond that limit. Morph
products use checked count and byte arithmetic and fallible host reservation.
This does not apply the storage cap to downlevel data textures, vertex buffers,
or partially bound dynamic uniform buffers.

A second, independent lifecycle defect was that a cache update could replace
one or more frame-data buffers/views and then return a typed error from a
later upload. The previous frame's cached bind groups still referenced the old
resources. The next valid frame could appear to succeed while silently drawing
from stale rows. Now a failed cache update, or a successful reallocation, drops
the three buffer-dependent frame groups **immediately**, before any fallible
subsequent graph operation. The next valid frame rebuilds them; unchanged
successful updates still reuse existing groups. No automatic device loss,
backend fallback, or caller cache clear is needed for these typed failures.
The R10 draw record mirror and R11 material retention policies remain in place.

## Actual evidence using small constrained device limits

A raw [Chromium WebGPU limit negotiation probe](evidence/browser_gpu_limits_r12_before.json)
requested 32 KiB storage binding and 128 KiB generic buffer limits, but the
actual browser device reported the standard 128 MiB/256 MiB defaults and
accepted both 32 KiB and 64 KiB bindings. We did **not** allocate hundreds of MiB
just to reproduce a browser failure. Native `wgpu` permits a smaller requested
limit for this controlled fixture. The actual llvmpipe Vulkan device reported
49,152 bytes for storage bindings and 131,072 bytes for generic buffers. The
only test-only injection changes these requested limits, not the render path.

| Actual native fixture | Before | After |
| --- | --- | --- |
| 250 draw rows, 40,000 B (valid) | Rounded allocation 65,536 B; native bind validation failure | Capped allocation 49,152 B; all pixels match fresh reference |
| 400 draw rows, 64,000 B (too large for full-tier binding) | Allocation 65,536 B; native bind validation failure | Typed `BufferTooLarge { size: 64000, max: 49152 }` before invalid allocation |
| Following small draw | Still failed even after cache clear | Same-device full image exact without clear |
| 4 vertices × 257 morph targets × 48 B = 49,344 B | `Tria mesh morph bind group` exceeded 49,152 B binding limit | Typed `BufferTooLarge { size: 49344, max: 49152 }`; 256-target boundary (49,152 B) and later valid draw exact |
| 400 draw rows, forced downlevel | Not the full-tier storage path | Valid, exact reference image |
| Warm one draw, then 20 rows and a late debug-line upload of 134,400 B | Typed `BufferTooLarge { size: 134400, max: 131072 }` | Same typed error |
| Next valid 20-draw frame, full and forced downlevel | Reported 20 instances successfully but sampled stale old binding: 30 covered pixels vs 616 fresh | No stale cached binding; 616 covered pixels, **entire RGBA target exact** with fresh reference on both tiers |
| Further unchanged valid frame | Stale until explicit clear | Reuses the correctly rebuilt groups and pixels |

These measurements come from actual GPU commands and readback on a native
software Vulkan adapter (llvmpipe Mesa 25.0.7), not synthetic GPU-error
injection, physical-device memory benchmarks or browser hardware claims.
The valid 250-draw full-tier scene is also compared with an unconstrained fresh
renderer, and the 400-draw forced-downlevel scene matches its fresh reference.

[Before and after results](evidence/native_gpu_limits_r12.json) include exact
native error messages and measured coverage, as well as the raw browser
negotiation result. Before-test assertions intentionally reproduce the defects,
not a passing correctness guarantee. The original test-only fixture is archived
in [native_gpu_limits_r12_before.rs](evidence/native_gpu_limits_r12_before.rs).
To reproduce the before test in an isolated checkout of `d88f758`, append that
module to `crates/tria-wgpu/src/gpu.rs` and insert just after the `let limits =
match tier { ... };` block, before choosing sampler anisotropy:

```rust
#[cfg(all(test, not(target_arch = "wasm32")))]
let limits = constrained_limit_audit::constrain(limits);
```

Then run the before test with:

```sh
WGPU_BACKEND=vulkan cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib constrained_limit_audit -- --ignored --nocapture --test-threads=1
```

Run the repaired implementation's actual-device tests and pure growth-boundary
checks:

```sh
WGPU_BACKEND=vulkan cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib constrained_limit_tests -- --ignored --nocapture --test-threads=1
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib buffer_growth_tests
cargo clippy --manifest-path crates/tria-wgpu/Cargo.toml --lib --tests -- -D warnings
```

All three corrected real-device tests, the pure growth test (including an
extreme checked-arithmetic control), and strict Clippy passed. The lower limits
exist only in native `cfg(test)` fixtures; production defaults and browser
backend selection are unchanged. See also [draw data uploads](GPU_DRAW_UPLOADS.md)
and [material group retention](GPU_MATERIAL_GROUP_RETENTION.md).
