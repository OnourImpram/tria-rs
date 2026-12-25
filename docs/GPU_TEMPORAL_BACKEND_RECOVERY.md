# Temporal history must not advance on backend error (R26)

The TAA and volumetric-froxel passes reuse two persistent texture views, alternating their read and write indices after a successful frame. Previously `Renderer::draw_view` called `queue.submit`, swapped both history pairs and marked them valid, **then** returned any observed backend error. A frame rejected by real GPU validation could therefore make unwritten or otherwise unreliable history appear valid. The next submitted valid frame could blend that history into its result. An ordinary nonempty custom WGSL source with a syntax mistake is a concrete way to exercise this path without an oversized allocation or device loss.

The mutable frame error checkpoint now runs before advancing either history pair. An observed backend/device error invalidates the history validity bits and returns the existing error; it does not swap views, clear/recreate the graph or caches, or reallocate history. A portable frame/limit rejection does not generate an uncaptured GPU callback, so still-valid history is not discarded merely because a frame fails prevalidation. Successful progression remains unchanged.

An asynchronous GPU error may also be observed outside the frame call. The real uncaptured-error callback now retains one private temporal-fault bit independently of the existing one-shot error message. Public `check_errors(&self)` still reports lost-device priority and consumes exactly the same first backend message. It does not consume the temporal-safety notification. The next mutable frame boundary checks and clears that bit under the same lock, so even a diagnostic already read by the caller cannot cause a possibly faulted earlier submission to be treated as trustworthy temporal data. This is deliberately conservative for any uncaptured backend fault because its delivery may not identify a particular renderer submission. No GPU waits, additional per-frame lock acquisition, resource eviction, synchronous browser polling or public signature changes are introduced. Device loss remains a persistent error as before.

## Actual native reproduction and verification

Production baseline `5bfc7477b625c1cf49ee2cf3ade19e41ae35bb79`. Software Vulkan llvmpipe Mesa 25.0.7-2+deb13u1 / LLVM 19.1.7, actual full HDR capability tier, 80×64 native RGBA readback. Both red and green runs use the same positive visible panel and enabled TAA/froxel passes. The real nonempty malformed WGSL source passes portable frame validation and produces `GpuError::Backend` from actual shader validation. The test also separately checks a typed portable invalid-camera frame preserves valid history and both read-view identities.

| Actual control | Before | After |
| --- | --- | --- |
| Cold renderer rejects GPU-invalid frame | TAA/froxel validity true/true | false/false |
| Warm renderer rejects same GPU-invalid frame | TAA/froxel validity true/true; prior read views changed | false/false; prior read views unchanged |
| Next valid image (cold and warm rejection) vs fresh renderer | 5,120 / 5,120 differing pixels; sample center `[116,70,61,255]` vs fresh `[176,120,108,255]` | 0 / 5,120 differing pixels; center exact |
| Explicit temporal invalidation only after rejection | Restores complete fresh image | Same exact image as automatic recovery |
| Portable invalid-camera rejection on warm renderer | Valid history and prior views retained | Same |

A separate real callback test seeds different fog density to establish that successful warm temporal history changes all 5,120 pixels versus a fresh render (this positive control remains unchanged). A native caller then generates an actual uncaptured malformed-shader validation error through the exposed device, consumes it via `check_errors` exactly once, and renders a valid frame. Before the repair the next frame retained the fault-marked temporal input and differed at all 5,120 pixels from fresh. Afterward the next valid whole image is exact to fresh. This is evidence of the independently retained safety notification and public diagnostic semantics; it is not a claim that an unrelated external native shader validation error necessarily corrupted the actual preceding texture data, nor direct evidence of browser callback timing. The conservative history reset on observed backend faults trades one temporal blend step for reliable recovery without reallocations.

The corrected tests first failed as expected on unmodified production source (one real backend-rejected frame test, one consumed diagnostic test), then both passed (2/2, 6.98 seconds). The existing real post bind-group/two-ping-pong reuse and actual R8 graph/resize/clear/switch/TAA tests passed, including native full 1×, full 4× MSAA, and forced downlevel (advanced temporal passes bypassed on downlevel). GPU library: 34 passed (13 adapter-gated tests ignored in the ordinary command). Strict GPU all-targets Clippy passed. No physical-GPU or actual browser asynchronous-delivery claim is made; browser builds and hosted runtime verification remain separate.

## Reproduce

Use an actual full HDR native adapter; select software Vulkan explicitly if desired (`WGPU_BACKEND=vulkan`, `VK_ICD_FILENAMES` pointing to a local lavapipe ICD). The adapter is printed. Apply only the test additions to the pinned baseline for the expected red results.

```sh
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib temporal_history -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib post_handles_reuse_graph_and_both_ping_pong_views_then_retire \
  -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --test red_r8_post_control -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib
cargo clippy --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --all-targets -- -D warnings
```

Actual output is archived with workspace-local build paths normalized: [rejected-frame red](evidence/native_gpu_temporal_recovery_r26_before.log), [consumed-diagnostic red](evidence/native_gpu_temporal_recovery_r26_diagnostic_before.log), [corrected native green](evidence/native_gpu_temporal_recovery_r26_after.log), [history-bind-group controls](evidence/native_gpu_temporal_recovery_r26_residency.log), [R8 post control](evidence/native_gpu_temporal_recovery_r26_r8.log), [library](evidence/native_gpu_temporal_recovery_r26_lib.log), [strict Clippy](evidence/native_gpu_temporal_recovery_r26_clippy.log).
