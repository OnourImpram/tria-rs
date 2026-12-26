# Exact native custom WGSL pipeline identity (R23)

`CustomShaderSource::new` calculates the public FNV-1a `hash` field, but native callers can edit the public `wgsl`, `hash`, `label`, and `uniform_params` independently. `Stage.custom_shaders.replace(handle, ...)` is valid without replacing the handle, and extracted `Frame` snapshots keep their original source. Previously the cache trusted only `hash` plus render-pipeline state. That incorrectly reused a stale shader on hot reload or a hash collision and compiled duplicate pipelines for identical text with different hash metadata.

The GPU cache now indexes exact WGSL text with a nested state map (`transparent`, `double_sided`, `sample_count`, and HDR `format`). A hash-table lookup checks the full string for equality. The caller's public hash remains an initialized compatibility fingerprint, not a correctness condition. Both preparation and opaque/transparent draw encoding use the same identity. A borrowed `&str` lookup does not clone source on cache hits or on insertion of another state for existing text; the cache owns one text per distinct source. Labels and independently uploaded uniform params are not pipeline identity. A genuine text change can compile another pipeline without discarding old snapshots. `clear_cache()` still removes all custom pipelines; the public count sums pipeline states, not unique source strings.

Tradeoff: exact string hashing/equality and retained source text replace a caller-supplied `u64` lookup, and each distinct text has an inner state map. R23 did not change the custom-pipeline cache lifetime; the subsequent R59 retention policy is described below. The measured source-key payload below excludes map overhead, shader compiler/driver allocations and other resource owners. No throughput, hardware GPU memory, or arbitrary-WGSL browser API claim is made.

## Actual evidence

Baseline source: `85d3254f7cec42b63baa1cab5d41cce2a1efd24e`. Actual native wgpu 24.0.5 using Vulkan on llvmpipe (Mesa 25.0.7 / LLVM 19.1.7), 96×96 RGBA readback, sample count 1, native full and explicitly forced downlevel tiers. These are software-rendered Vulkan capability modes, not physical hardware or actual browser WebGL2.

| Control | Before (both tiers, opaque) | After (both tiers, opaque and transparent) |
|---|---|---|
| Red→green hot reload with unchanged hash | Reused cache red `[255,0,0,255]`, fresh green `[0,255,0,255]`; 1 cached pipeline | Both green and complete images identical; 2 pipelines for old/new text |
| Deliberately equal public hashes, distinct red and green WGSL | Both red; 1 pipeline vs distinct-hash reference 2 | Red and green; complete image identical to distinct-hash reference, 2/2 pipelines |
| Same WGSL, different label/params | Red and green, 1 pipeline | Red and green, 1 pipeline |
| Same WGSL, different public hash hint | Identical pixels, 2 pipelines | Identical complete pixels, 1 pipeline |

The before-fix fixture intentionally asserts the reproduced incorrect behavior in both tiers. The corrected regression failed on the unmodified production cache at the first expected-green assertion, then passed all four tier×blend combinations. It also re-renders the original red snapshot after hot reload and verifies full RGBA equality to its original image, and clears/rebuilds the cache without changing the green output. All comparisons use every byte of the readback image in addition to sampled positive colors.

A separate private-cache test compiles four real, distinct blend/cull pipeline states for one 194-byte WGSL source on each tier. Changing params, label and public hash preserves all four real pipeline handle identities. The map retained exactly one 194-byte text key (194-byte string capacity) for four variants, then released the source key and pipeline entries on clear. The test does not equate key payload with actual resident device memory. The pre-existing seven-preset plus texture custom shader test passed and still counted eight pipelines. Native library tests: 31 passed, 8 adapter-gated tests ignored in the ordinary library run (the new residency test explicitly run separately). Strict all-targets Clippy passed.

## Reproduction

Use an actual Vulkan adapter or a deliberately selected software Vulkan ICD. Run with `WGPU_BACKEND=vulkan`, and `VK_ICD_FILENAMES` pointing to the local lavapipe ICD for the measured software path. The adapter and capability tier are printed by the tests.

```sh
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r23_custom_shader_cache -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib custom_pipeline_source_is_retained_once_across_state_variants \
  -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --test v1_multipass_rtx pass4_all_seven_tria_shader_presets_live_gpu_pipeline_cache \
  -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib
cargo clippy --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --all-targets -- -D warnings
```

Archived reproduction source and raw logs are in [`docs/evidence`](evidence/):

- `native_gpu_custom_shader_cache_r23_before.rs` (run as `crates/tria-wgpu/tests/r23_custom_shader_cache_probe.rs` on the pinned baseline only) and `native_gpu_custom_shader_cache_r23_before.log`.
- `native_gpu_custom_shader_cache_r23_red.log` (corrected regression against unmodified baseline; expected fail).
- `native_gpu_custom_shader_cache_r23_after.log`, `native_gpu_custom_shader_cache_r23_residency.log`, `native_gpu_custom_shader_cache_r23_presets.log`, `native_gpu_custom_shader_cache_r23_lib.log`, and `native_gpu_custom_shader_cache_r23_clippy.log` (repair verification).

## Bounded inactive variants (R59)

After a submission passes the renderer's existing backend-error trust check, the native GPU cache marks all exact custom shader text/state variants in the prepared draw stream as current. It retains those variants without a per-frame cap and at most 32 previously submitted inactive variants in deterministic last-use order. Repeated draws of the same variant use their last draw order. An inactive source's exact text is released when its final cached variant is removed. The map still shares one source text across blend, cull, sample-count and HDR-format variants; labels, parameter values and public hash hints do not affect identity.

A rejected frame does not commit new recency or retire previously submitted variants. A failed attempt may have compiled new, unsubmitted entries. Starting with R60, the next validated cache update discards only those entries before it can compile more. A portable preflight rejection still leaves the cache untouched, and trustworthy submissions retain the existing R59 policy. This prevents unsubmitted entries from accumulating across successive admitted attempts; one current failed frame may still have compiled several variants. These are cache entry policies, not limits on pending commands, driver/GPU memory, or the total number of shaders a scene can use. An old immutable frame can recreate a retired pipeline using its exact source, and `clear_cache()` remains a complete explicit reset. The public count remains the number of current cache entries.

The independent native fixture exercises 80 source replacements, over-limit simultaneous active variants, current-handle reuse, old immutable-frame replay, four blend/cull states, rejected inputs and cache clear in both native full and forced downlevel Vulkan capability modes. It compares every RGBA byte against an independent parameter-only shader reference and checks analytic nonzero colors. To run the fixture on a selected native Vulkan adapter:

```sh
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib \\
  gpu::r59_custom_pipeline_retention_tests::r59_actual_custom_pipeline_inactive_history_is_bounded \\
  -- --ignored --exact --nocapture --test-threads=1
```

Set `TRIA_R59_CUSTOM_RAW` to a fresh directory to retain the complete pair readbacks. This fixture is a cache-residency and rendering-correctness check, not a physical device-memory or latency benchmark.

### Rejected submission control (R60)

The separate native fixture first establishes 33 submitted custom variants, then attempts 40 distinct, well-formed WGSL fragment programs missing the required entry point without a successful render between them. It requires each actual current backend rejection, exact prior pipeline handles, unchanged portable invalid-frame controls and complete independent reference/recovery images. The fixture checks the unsubmitted-entry history policy, not a driver-memory or latency estimate.

```sh
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r59_custom_pipeline_retention_tests::r60_actual_failed_custom_programs_do_not_accumulate \
  -- --ignored --exact --nocapture --test-threads=1
```

Set `TRIA_R60_CUSTOM_RAW` to a fresh directory to retain the complete successful image pairs and actual rejection diagnostics.
