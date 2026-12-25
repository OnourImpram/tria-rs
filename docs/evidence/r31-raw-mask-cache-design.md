# R31 bounded raw MASK cache lifecycle tests (prepared source)

These two ignored native tests extend the already verified R30 exact raw MASK behavior. They have not been compiled or executed at proposal time. No new renderer behavior, cache policy, hardware claim or performance benchmark is introduced.

## Scope

The cache uses one Weak<MeshData>-keyed entry per live immutable source, containing the ordinary vertex/index buffers and at most one lazily uploaded 96-byte-per-index-occurrence raw MASK alternate. Stage/store ownership and independently retained Frame snapshots can legitimately keep an old source alive. Visibility/hiding does not imply that a still-owned allocation should be evicted. The public Stats report mesh entry and upload counts, not actual driver memory or aggregate geometry byte budgets. These tests inspect private live `wgpu::Buffer::size()` as logical byte sizes, not RSS, VRAM usage or physical reclamation.

R30 already verified a single lazy upload, same-source repeat, retirement, exact high-ID morph/skin and paint order in Full 1×, Full 4× and forced downlevel 1×. R31 adds repeated scene/store ownership transitions and a moderate index-occurrence size/actual constrained rejection recovery fixture, not another copy of those prior pose tests.

## 1. Repeated scene/store churn

For each mode, one stable varying MASK anchor remains resident. Across 12 cycles, two newly added Stage nodes share a fresh two-index varying-alpha source. Each cycle alternates red/blue dominance with a unique cycle-coded green component; both disjoint on-screen bands must have positive actual coverage; a same-run opaque render serves as the exact MASK(0) image reference. The first ordinary render uploads one ordinary mesh and no alternate, transitioning both nodes to MASK uploads exactly one 192-byte alternate, and the repeat uploads nothing. Hiding both nodes retains their still-owned mesh and alternate while the anchor image is byte-identical. Deleting both nodes, pruning Stage, and removing the Store key still allows rendering the old retained Frame byte-for-byte; the anchor-only frame retains two entries until the old Frame is dropped. The Weak source then has zero strong owners and the next anchor-only submission retires exactly the transient entry. Assert resident counts, exact logical buffer sizes and zero extra uploads, not allocator pointer reuse. Explicit clear-cache with live anchor forces exactly two uploads and then zero; dropping the anchor Frame and Stage allows zero resident entries. Distinct full images compared against all 12 earlier-cycle references detect stale cross-source reuse (no allocator address reuse requirement).

## 2. Bounded index expansion and constrained recovery

For each mode, 32,768 validated index occurrences reference only two vertices. The actual logical alternate size is 3,145,728 bytes, ordinary vertex bytes 192 and index bytes 131,072. Compare full MASK(0) image against the same device with one opaque ordinary segment at identical position/depth. Check one cold ordinary+alternate pair (two uploads), warm zero, and next-frame weak retirement after ownership drops. The 32,768-occurrence fixture is deliberately bounded and no more than 3 MiB of alternate vertex data. No throughput claim.

A second renderer uses the existing constrained native test device with `max_buffer_size=131072`, not a giant allocation. The even count fitting the device limit is computed analytically: 1,364 occurrences (130,944 bytes); next pair is 1,366 (131,136 bytes) and must return typed `GpuError::BufferTooLarge`. Its ordinary buffers fit and the rejected mesh must have no alternate. Rendering the same source in Opaque mode on the same device without clearing the cache must succeed, zero mesh uploads, exact reference color and no stale alternate. Dropping that source, then rendering a freshly allocated exact-fit MASK source must upload two buffers, have exact size/image, repeat zero, and ultimately retire. This tests the real guard safely and separates a portable validation failure from device loss. No allocation near a normal backend's maximum is necessary.

## Future exact verification

Run only these ignored tests on a suitable adapter, preserve actual adapter/tier/sample metadata, and keep Full 1×, Full 4× MSAA and forced downlevel 1× as separate modes. The existing R29/R30 test assertions are unchanged.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib raw_mask_stage_churn_respects_snapshot_ownership_and_exact_color -- --ignored --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib raw_mask_index_occurrence_bytes_and_constrained_recovery -- --ignored --nocapture --test-threads=1
cargo clippy --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --all-targets -- -D warnings
cargo fmt --manifest-path crates/tria-wgpu/Cargo.toml --all -- --check
```

Acceptance: all 36 churn rows (12 cycles × 3 modes), all 3 large-byte rows and all 3 constrained recovery rows with exact same-device RGBA controls, no asynchronous GPU errors. No timing assertions. Do not claim these results until actual native execution and strict lint/format verification.
