# Raw primitive MASK coverage: final isolated native verification (R30)

This report closes the **native** source proposal in [the R29 audit](r29-raw-mask.md). It preserves the unsuccessful alternatives too. It is not a statement of integrated browser, release archive, physical-GPU, or Three.js parity.

## Exact source and reproduction

- R28 baseline: `1b6b417959b8874d6af014857a0dde4991c1aeb4`.
- Actual runtime-tested source: `6af1c24c4b9db0ec494cdd193ef18a7157385981` (tree `b5338ec91490e076951c25dfb5e2fa30fab4c963`).
- Clean single-parent behavior commit: `c2727543c41d491e1f0b928a6f367469eb2d1f78`, the identical tree, 14 changed files, 1650 insertions and 48 deletions. No temporary CI helper or rejected shader variant.
- Separate compatibility-only commit: `379cbf7bc41a1f7348baad747228a64f04852dd2` (tree `f5a382e91cb661a89bfb85b2c75574fa01fc6346`, parent 6af). Its one-file explicit lazy `match` resolves a pre-existing Rust 1.101 Clippy diagnostic in local shadow alpha interpolation without changing the selected branch or f32 rounding. This is a separate R29 toolchain compatibility change; do not apply it twice when integrating the R30 behavior.

[Machine-readable immutable source and receipt manifest](r30-raw-mask-native-manifest.json) records path-level old/new Git blob identities, fetched UTF-8 byte counts and independently recomputed source SHA-256 values, all 15 hosted run/job/artifact identities and provider archive digests. [Selected actual hosted stdout](r30-raw-mask-native-selected.log) preserves timestamped native rows and failure/green markers, with ANSI color stripped.

| Evidence file | Bytes | SHA-256 |
| --- | ---: | --- |
| `r30-raw-mask-native-selected.log` | 92292 | `0d37d2f860f801cbc108537856bc3baa3833f8f6199b683645f51769e7bf9f7d` |
| `r30-raw-mask-native-manifest.json` | 19179 | `be8d6a5910ecf87dc8eb01c045f289b4664ce8e2401d7ccccd3c0190435bb17a` |

The final runtime archive 17775677174 was independently downloaded and hashed (33,256 bytes, 27 entries, SHA-256 `c77bc12a1cdf8621dbc7a75e568aab14fd71eb0fc77c648fa8df29f9bf9db4b5`). All 15 provider archive hashes were cross-checked against GitHub Actions artifact metadata on 24 December 2026. The other archives were not independently downloaded and hashed. The archive contains test logs, **not PNG screenshots**: exact complete native RGBA-buffer comparisons, CPU depth/pick assertions and sample/occlusion witnesses are the actual image evidence. Retained stdout is selected evidence, not a substitute for the complete original archived logs.

To reproduce the scoped CPU/native tests from the exact source with a usable Vulkan adapter:

```sh
cargo test --locked -p tria-render --test r29_raw_mask -- --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r29_raw_mask_gpu -- --ignored --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r29_raw_mask_segments_gpu -- --ignored --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike -- --nocapture
```

Actual native adapter was llvmpipe (LLVM 20.1.2, 256 bits), device type CPU, Vulkan, Mesa 25.2.8-0ubuntu0.24.04.5. Modes were Full 1×, Full 4× MSAA and forced WebGl2Downlevel 1× **on Vulkan**. GLSL ES300/Naga tests separately validate shader lowering; this is not a real browser WebGL2 execution.

## Actual failure chain and rejected alternatives

The historical R27 CPU WebAssembly baseline already showed 15/18 failures: raw lines, points and near-clipped lines ignored MASK next-up thresholds; the color/depth-occlusion witness remained red instead of the green/blue control. The historical result was an image witness, not direct WASM depth read. See [exact historical probe](r29-raw-mask-baseline.mjs) and [actual baseline log](r29-raw-mask-baseline.log).

The first native helper attempts stopped on a fixture identity bug: independent frames had different globally incremented NodeIds. The full PixelPick equality assertion remained intact; only stable fixture IDs and formatting changed. GPU was not run in either first attempt. The corrected-fixture expected-red [run 51597054403](https://github.com/OnourImpram/tria-rs/actions/runs/51597054403) reached 24/28 CPU and 72/84 GPU constant threshold/witness failures, with both named CPU functions and GPU test failing as intended, before production repair.

| Stage | Actual result |
| --- | --- |
| [V2 corrected 51597055905](https://github.com/OnourImpram/tria-rs/actions/runs/51597055905) | CPU 28/28, all 84 constant GPU rows, lower/equal/zero and next-up exact; two 4× near-only varying-gradient leaks remained (one pixel per direction). Rejected as incomplete. |
| [Center diagnostic 51597817691](https://github.com/OnourImpram/tria-rs/actions/runs/51597817691) | At (49,32), near/reversed cutoff1 yielded [187,187,0,255] instead of [0,255,0,255]. Resolved opaque alpha127; factor .25/.5 alpha40/79 implies approximate extrapolated alpha1.260/1.244 beyond authored max .8. These are quantized readback estimates. |
| [Centroid v3 51598535963](https://github.com/OnourImpram/tria-rs/actions/runs/51598535963) / [diagnostic 51598747336](https://github.com/OnourImpram/tria-rs/actions/runs/51598747336) | Reserved WGSL local identifier `common`; parsing failed before GPU images. No centroid behavior claim. |
| [Centroid v4 51598988780](https://github.com/OnourImpram/tria-rs/actions/runs/51598988780) / [diagnostic 51599094568](https://github.com/OnourImpram/tria-rs/actions/runs/51599094568) | After identifier-only repair, GLSL and WGSL compile, but exactly the same two 4× near leaks persisted. The selected diagnostic stopped at first 4× leak. Rejected; compiler success was insufficient. |
| [Sample-qualified probe 51600623900](https://github.com/OnourImpram/tria-rs/actions/runs/51600623900) | Still leaked one covered sample per near endpoint. Cutoff1 [137,225,0,255]; selected sample alpha bytes [35,0,29,0], estimates 1.098/.910, both above authored .8. Per-sample interpolation rejected as a general fix. One-byte ordinary RGB drift across separate hosts also appeared with original shader, so not attributed to vertex interface; use same-run exact RGB controls. |
| [Segment test-only red 51602098154](https://github.com/OnourImpram/tria-rs/actions/runs/51602098154) | All 27 actual rows; nine differences in Full4 low maximum (.9 and 1) and low minimum (.4) in both directions, plus point singleton next-up .8000001 leaks 1/2/1 pixels in Full1/4/Tier1. CPU reference exact. Named test rc101; the helper correctly failed when the extra point discrepancy exceeded its anticipated red guard. |

A whole-mesh alpha clamp cannot solve unrelated shared-index segment extrema. The validated final source confines only explicit raw MASK alpha to the original endpoint range per segment, or exact singleton alpha for points. It keeps original RGB, pipeline/vertex ABI, 96-byte vertex size, original morph/skin source ID, standard indexed paths, Opaque/BLEND, custom shader, styled primitives, shadow/selection and existing ordering. Varying masked raw LineList meshes lazily allocate one alternate unindexed vertex per original index occurrence, bounded by validated count, checked bytes, device limit and fallible reservation. The cost is 96 additional bytes per index occurrence for those meshes, not zero overhead for all rendering. The alternate lifetime remains the original weak-source mesh cache lifetime; contiguous buffer-mode runs preserve draw order. No threshold epsilon, no weakened oracle, no general raw texture or primitive picking feature.

## Final actual scoped green gates

Actual native [run 51603336745, job 159497280521](https://github.com/OnourImpram/tria-rs/actions/runs/51603336745/job/159497280521) used the exact corrected 6af tree, Rust 1.101.0 (4fe83d837, 2026-12-22). Required runtime markers:

```
R29_CPU_EXACT_GREEN cases=28
R29_GPU_EXACT_GREEN cases=84 modes=3
R29_SEGMENT_EXACT_GREEN max=12 min=6 singleton=9 pose_cache_modes=3
```

All 27 new extrema/singleton comparisons were zero differing pixels. Actual high original IDs above 65535, morph and skin pose, same-run Mask(0)/Opaque/BLEND complete RGB/RGBA images, interleaved equal-depth order, and lazy allocation/reuse/retirement controls all passed in all three modes. Actual cache witnesses printed `lazy_upload=1 reuse=0 retire=0 exact_pose_rgba=true` per mode.

- CPU exact native 2 tests (28 image/depth/pick rows), earlier constant alpha 4, line depth 2 and perspective line RGBA 2 tests passed.
- Actual targeted ignored Vulkan regressions: raw primitive 1, segment-extrema/cache 2; R19 exact alpha 4, R25 transmission 2, R26 line depth 1, R9 morph 1, R18 unpaired skin 2, R28 custom stage 1 and R23 custom cache 1 passed.
- Regular renderer: 215 passed, 5 ignored, 0 failed. Regular GPU all features: 49 passed, 81 ignored, 0 failed. The ignored totals are not claimed as executed; the targeted actual runs above are separate.
- Existing Naga/GLSL ES300 preflight: 6 passed; ABI, marker/byte guard, metadata and grouping unit filters: 9 passed. Both fmt gates passed.

The runtime helper overall failed solely at the pre-existing local_shadows.rs:338 Rust 1.101 diagnostic `unnecessary_lazy_evaluations`, before GPU Clippy. A separate equivalent explicit lazy `match` was committed. Its first helper [51604668537](https://github.com/OnourImpram/tria-rs/actions/runs/51604668537) failed a malformed grandparent-tree revision guard **before** Clippy; no implementation result. The corrected helper [51604877527, job 159502425197](https://github.com/OnourImpram/tria-rs/actions/runs/51604877527/job/159502425197) pinned both exact source trees and Rust 1.101.0, no image or WASM rerun. Actual strict output:

```
render_clippy=0
wgpu_clippy=0
render_fmt=0
wgpu_fmt=0
```

Scope: `cargo clippy --locked -p tria-render --all-targets -- -D warnings`, `cargo clippy --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --all-targets -- -D warnings`, both fmt checks. Artifact 17775623873, provider digest `b341b61e5b38df7bc0fa8d5b3bae90a0e97725abb8e251cf5ab66aa72be0bc9b`.

The native regression and compatibility gates are complete. For a combined release, merge the independent EWA projected-splat sign hunk in raster.rs rather than overwrite either renderer's whole blob; include explicit canonical relocation of shared `crates/tria-render/tests/support/r29_raw_mask.rs` in the extracted GPU archive. Rebuild exact combined source and run all integrated runtime, archive, shader and browser gates. Neither the isolated software Vulkan runs nor the shader-lowering tests certify browser execution, Apple/mobile, physical hardware, all ignored native tests, or a universal performance claim.
