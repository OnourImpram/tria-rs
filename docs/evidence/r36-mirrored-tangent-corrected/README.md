# R36 static mirrored authored tangent hand correction — actual scoped native receipt

**Scope:** finite ordinary static mesh model reflections, authored nonzero tangent handedness, compared against independent baked geometry on the same backend. These are native CPU and actual software Vulkan tests, not a physical-device, browser, performance, general cross-backend parity, mirrored single-sided culling, skin-deformation, or arbitrary determinant-range claim.

## Immutable run and status

- Common guarded baseline: `b147f80f88aa0726df056dbc18d115a2f7241a69` (tree `16848431472b0d39741b9a8340ca558eb350b5b4`). Original CPU and GPU guarded-red archives are preserved once in [R36 common native baselines](../r36-guarded-native-baselines/).
- Tested correction: `51565f47e290a3a2c821beaf758c24b8a7e6df45` (tree `00d53f5b10bb6ef293139861c822ee04658bb258`).
- Temporary helper: `bd94f8e4a09173de3284a0a2c77c1bf1957f5829` (tree `758abe4853b177e07bbcb75d932d675295c83135`). Hosted [run 51673873926, job 159732604576](https://github.com/OnourImpram/tria-rs/actions/runs/51673873926/job/159732604576), first attempt. It checked out the exact detached correction, clean tracked state, verified 20 source pins and four exact correction paths.
- **The original scoped job failed overall only on formatting.** All ten runtime/test commands and both strict all-target/all-feature Clippy commands returned 0. Rustfmt returned 1 independently for tria-render and tria-wgpu. Neither original build nor original failure is relabelled green.
- Original unmodified archive [tria-r36-mirrored-tangent-corrected.zip](tria-r36-mirrored-tangent-corrected.zip), artifact `17804660325`, **36,193 bytes**, SHA-256 `73d2cc7d728cd10699cd1a987f5c7ac34358d769722941d0f82baedb7e9f9d74`. Independent audit verified ZIP CRC, 44 unique portable root members, all 43 member SHA-256 entries, source pin inventory and both classifier receipts. No raw PNG or full image files were produced by this run; exact full-image comparisons are actual Rust test assertions with numeric logs.
- Formatter-only child `e337765220726411c5615c84a5a02bae7c6471a9` (tree `95ecc7814740ac221925445da1af19c1f434ebfe`) applies the six exact emitted rustfmt hunks in three files; whitespace and two optional argument-list trailing commas only. Shader bytes and existing correction logic untouched. No native runtime or new formatter execution has occurred on this child at this receipt. Fresh integrated strict formatting/lint plus the final native named replay are still required.

## Actual runtime results

| Gate | Actual result |
| --- | --- |
| Primary CPU | 8/8 mirror witnesses matched independent corrected baked image exactly; 18/18 positive controls; depth, pick, worker comparisons exact |
| Primary software Vulkan | 24/24 mirror witnesses exact corrected baked images across WebGpuFull samples1 and samples4, WebGl2Downlevel samples1; 54/54 positive controls |
| Zero/absent tangent sentinel compatibility | CPU 6/6, GPU 18/18 exact full-image references; both represented zero signs retain old behavior; absent-tangent fallback unchanged |
| CPU lib | 95 passed, 0 failed; new nonzero sign and signed-zero bits test plus prior particle/line/splat and broad multilight controls |
| GPU lib | 42 passed, 0 failed, 15 ignored (not claimed executed in this unit command) |
| Existing signed normal scale | Actual Full and Tier1 Vulkan pass |
| Existing small nonzero morph | Actual Full and Tier1 Vulkan baked color/normal/tangent/shadow pass |
| Existing tangent-only morph | One existing actual Vulkan test passed, existing threshold retained |
| Naga and GLSL | 6/6 tests, all six live WGSL modules and 19 Tier1 ES300 entries within budgets; intentional raw exploratory probe diagnostics not promoted into composed-shader capability claims |
| Clippy | renderer and WGPU strict scoped commands RC0 |
| Rustfmt | renderer and WGPU RC1, six actual hunks preserved |

Host: Rust/Cargo 1.101.0, rustfmt 1.12.0-stable, Clippy 0.1.101; native x86_64 Linux. Adapter: actual Vulkan llvmpipe, device type CPU, LLVM 20.1.2, Mesa 25.2.8-0ubuntu0.24.04.5, HDR Rgba16Float. No relation to physical GPU performance asserted.

## Independent immutable replay

Both primary CPU/GPU classifiers were executed against original archived logs and exact original parser bytes, producing byte-identical archived receipts. All 109 primary markers match the hosted logs. Independently compared against complete prior actual guarded-red marker lists, every one of the 32 witness rows changed from `reference_diff=1024, legacy_diff=0` to `reference_diff=0, legacy_diff=1024`, separation remains 1024 and actual center matches previously independent expected center; all positive controls, adapters, image coverage and geometry checks match exactly. Example mirror X, authored +1, Normal CPU actual changed from [127,25,204,255] to [127,230,204,255], matching desired rather than old-sign reference. All 29 zero-hand markers match hosted logs. No thresholds relaxed. Exact helper wrapper guard was re-executed against archived receipts and reproduced the byte-identical correction receipt SHA-256 `f05c002e47f5353c6958ed17353b4d5d916b5f112f5f9a3e9bc0dc5ab801d42c`, markers and terminal RC1 (only the two rustfmt exits).

The [independent manifest](independent-manifest.json) records the full member inventory, actual classifier and wrapper results, source hashes, exact wrapper guard and six emitted format hunks. The original ZIP is the evidence, not a regenerated or synthetic replacement. Final integrated execution must independently validate the formatted source and other joined changes.
