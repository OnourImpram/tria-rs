# R42 test-first: conservative normalized Hi-Z depth at odd mip extents

This is a test-only, not-yet-executed native fixture. Exact R41 final baseline `af0a66214dbf975bb8ef6104b16689741ac92ee1`, tree `d5354284229f1abd31f354b1ce154867319aee81`. No actual R42 GPU, product correction, browser, branch or hosted execution has occurred in the preparation.

## Exact source hypothesis

The shipped `crates/tria-wgpu/shaders/advanced_v6.wgsl` (SHA-256 `ee33bf933f867fd9ed97f1396767005f7eebfd79d2893ad51f3555bb50bb1cc8`) downsampling fragment reads only the 2×2 block starting at `vec2<i32>(in.pos.xy) * 2`. The actual R32Float texture and per-level views use ordinary mip extents (floor-half, minimum 1). The actual Hi-Z fetch in this same shader computes the normalized UV times the actual mip dimensions and truncates/clamps. A minimum-depth hierarchy must not return a depth farther than a fine texel accessed at the same UV. Odd extents can incorrectly omit a fine texel at an interior UV and at the final row or column.

Exact pure witness: base 97×73 to 48×36, fine pixel (50,36) center UV (101/194,1/2), actual normalized coarse lookup (24,18). Existing 2×2 block reads source x48,49 and y36,37, omitting source x50. With only that fine depth .375 among clear depth1, actual-source hypothesis predicts coarse depth1, although fine.375. A hypothetical sampled march depth .385 would satisfy the actual SSR fine depth comparison but incorrectly take the coarse skip .385+.0005<1. Even 96×72 queries coarse(25,18) for the same pixel and includes the source. This is arithmetic/source evidence only, not an observed composition error.

Independent normalized footprint oracle: Each source texel and destination bin is a normalized half-open interval. Include every positive-overlap source texel, i.e. source i contributes to destination j iff i·D<(j+1)·S and (i+1)·D>j·S. This includes all normalized fine-center lookups in the purely checked sizes1..256, with at most three source texels per axis, and is exactly the same 2×2 result on even extents. The exact conservative normalized min is the intended oracle; do not change the product until actual guarded evidence confirms the gap.

## Actual target and controls

One ordinary pure Rust interval-oracle test plus one separately ignored native test, in an appended cfg(test) module in gpu.rs, no production behavior or ABI changes. The native test uses `Renderer::headless(Options::default())`, exact actual Vulkan full HDR (Rgba16Float), sample1, the private already-created product `pipelines.advanced.hiz_downsample`, its real common/binding layout, one previous-mip view and one destination-mip view per actual draw. An independently test-owned R32Float image with upload and staging readback usage allows exact raw mip readback without changing the actual transient pool or product API. Real native encoder/draw/queue, wait, map, check_errors, raw tightly packed f32 LE. Product shader source and native pipeline are not reimplemented by the fixture. The separate strict archive classifier requires software Vulkan Cpu llvmpipe/lavapipe, actual adapter, actual test name, actual all complete records and an exact terminal expected-red assertion or success.

Nine cases, 32 complete mip images, 56,043 total texels. All raw depths are binary-exact 1, .625, .375, .25. Healthy controls: nontrivial even96×72 complete min chain, odd97×73 all-clear complete chain, exact mip0 uploads for all cases, and even98×74→49×37 first reduction before the next odd level. Independent guarded target pixels:

| Case | Mip | Coarse pixel | Existing-source prediction | Conservative min |
|---|---:|---|---:|---:|
| odd-x-interior | 1 | (24,18) | 1 | .375 |
| odd-y-interior | 1 | (24,18) | 1 | .375 |
| odd-xy-terminal | 1 | (47,35) | 1 | .25 |
| tiny-three | 1 | (0,0) | .625 | .375 |
| thin-vertical | 1 | (0,2) | .625 | .25 |
| thin-horizontal | 1 | (2,0) | .625 | .25 |
| even-then-odd | 2 | (12,9) | 1 | .375 |

Pure synthetic source recurrence predicts 31 exact differing mip texels and 12 normalized fine-center conservativeness violations across the seven independent target cases, versus zero for the normalized overlap oracle. The strict separate Python classifier independently reconstructs both recurrences and every full raw f32 level, cross-checks reported mismatch counts, all target values, healthy controls and exact full inventory. Actual legacy exact raw bytes with all cases complete, 31 mismatches, 12 violations, Cargo exit101 and the named final assertion classify `confirmed_guarded_red`; actual conservative exact raw bytes with 0 differences, 0 violations, original exit0 and exact named 1/1 result classify `no_gap_observed`. An unexpected driver failure, wrong tier, missing/incomplete raw, compile error, generic nonzero, mixed outcome or altered input is inconclusive, not red.

## Proposed actual commands (not run yet)

Use root-approved one exact software Vulkan fixture job with pinned installed Mesa lvp ICD, explicit `WGPU_BACKEND=vulkan`, `VK_ICD_FILENAMES` and `VK_DRIVER_FILES` exact selected unique file. Run ordinary `cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib gpu::r42_hiz_tests::normalized_footprints_cover_every_fine_center -- --exact --nocapture`, then actual ignored `TRIA_R42_HIZ_EVIDENCE_DIR=<absent-output-directory> cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib gpu::r42_hiz_tests::actual_product_hiz_normalized_conservative_mips -- --ignored --exact --nocapture --test-threads=1`. Capture raw original exit and log without treating any nonzero as accepted. Strict external `python3 -B scripts/verify-r42-hiz-native.py <raw-dir> <log> <exit-file> <receipt-json>` accepts only the above explicit measured classes. Store raw directory, log, exit, receipt and exact source/helper/provider identity. The pure Python `--self-test` checks both synthetic oracle outcomes and nine invalid controls, not native evidence. Strict fmt, Clippy, regular Naga advanced shader and actual native product pipeline tests remain required when actual root authorizes.

This is an intermediate native depth-pyramid correctness invariant, not a full visible SSR screenshot, physical GPU, broad renderer correctness or performance claim. Any future SSR image witness is a separate control after actual guarded native red; no speculative implementation.
