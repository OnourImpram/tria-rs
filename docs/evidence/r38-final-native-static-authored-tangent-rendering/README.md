# R38 final native named render receipts

This folder preserves the **original** successful native diagnostic artifact for the exact final R38 source, independently audited against hosted logs and its own immutable raw receipts. It does not replace the full mandatory release gates.

- Tested source: `69b8a755554b7fd90c144fede2c0e7d691866d0d`, tree `3890c8cd37ad6c0988068bda9f99a21178ca29c3`, detached with clean tracked worktree.
- Workflow-only helper: `fd4bfb5b00a1087389e4f5162f066a922ee8b2bb`, tree `5be28264bf58a7d1aaa9c65e039ca18c6566fa42`, direct child of the above. Only the two helper workflow paths differ; production and fixture files are unchanged.
- Hosted run [51696801268](https://github.com/OnourImpram/tria-rs/actions/runs/51696801268), job [159808373744](https://github.com/OnourImpram/tria-rs/actions/runs/51696801268/job/159808373744), conclusion success.
- Original artifact ID 17813786546, `tria-r38-native-named-final.zip`, 79088 bytes, SHA-256 `f76f93921759f2a94f0a5d8650748e2dfe3f87c9e92d0728467a2b0874b7ed47`.
- Independent raw replay: CRC and exactly 72 inner manifest entries verified across 73 regular portable file paths; exact 31 source hashes, Git blobs, and modes; all 22 command exits zero; seven unchanged original owner classifier receipts and whole wrapper stdout, correction JSON and zoom JSON reproduced byte-identically. Correction receipt SHA-256 `ba5509fe9e18f7368a994cb1a5a177ca41e3a4be0c5d6895666fab56e297d393`. All 763 structured rows exactly match the independently fetched hosted job log. The archived classifier source bytes and full exact workflow are sufficient to reconstruct the wrapper from its Python heredoc.
- Runtime: Rust 1.101.0, Linux x86-64, actual llvmpipe CPU Vulkan (Mesa 25.2.8, LLVM 20.1.2), Full 1×, Full 4× MSAA and Tier1/downlevel 1×; HDR Rgba16Float for the named mesh oracle. These are real software-adapter renders, not evidence about physical GPUs, general hardware performance, or all browsers.

## Actual strict named gates

| Gate | Actual result |
|---|---|
| R34 orthographic raw splat | CPU 3 witnesses + 9 controls; Vulkan 9 + 27; 4 references |
| R34 orthographic boundaries | math 1, CPU 2, Vulkan 6 |
| R30 strict projected splat/raw mask depth & cache | CPU 2 + Vulkan 6 |
| R35 textured particle coverage | 26 witnesses + 14 textured, 2 procedural, 2 zero-size controls; total exterior pixel difference 0 |
| Full named CPU/GPU library controls | CPU 97; GPU 43 tests, 15 ignored (ignored tests not claimed as executed by this library command), private named controls included |
| R36 authored tangent parity | CPU 8 + 18, Vulkan 24 + 54 |
| R36 zero/absent authored handedness | CPU 6, Vulkan 18 |
| R37 orthographic shading | CPU 15 + 43 controls + 3 references, Vulkan 45 + 129 + 9 |
| **R38 static low-world authored tangent recovery** | **CPU 15 witnesses + 36 controls; actual Vulkan 45 + 108**, all desired same-backend reference differences zero |
| R38 compatibility | CPU 9 + Vulkan 27, preserving low source, cancellation/parallel/zero, active bound pose, and unbound controls |
| Shader | 7 actual tests; six live WGSL; 19 ES300 entries; private static-source tangent interface 9 locations/23 components |
| Perspective stylized materials | 2 actual Vulkan modes × 10 cases, existing strict tolerances passed |

All 13 final wrapper markers end in `R38_FINAL_NAMED_GATES_GREEN`. See the original logs, per-test exit files, exact classifiers and resulting JSON receipts inside the ZIP. `independent-manifest.json` records hashes, provenance, exact raw audit, and numerical comparison.

## Honest inter-run comparison

On the exact final rerun we observed 760/763 structured rows byte-identical to the corresponding latest prior actual R37 final and R38 corrected v2 marker rows. Three prior R34 asymmetric-X zoom GPU rows changed only the **legacy comparison** separation count from 1020 to 1024 (all three adapter sample modes). Desired same-backend reference difference remains zero, desired/reference coverage remains 1052, legacy wide coverage 508, and fixed RGBA probes unchanged. All current R38 primary and compatibility markers and prior R36/R37 numeric controls match the latest strict R38 v2 run, as do 20 stylized metrics (maximum 0.212 under existing thresholds). The exact within-run image/depth/reference assertions pass. We do **not** assert a universal bitwise cross-run image match or a specific cause for the small legacy separation difference.

Earlier guarded-red and corrected-v1/V2 artifacts remain separately preserved; notably corrected-v1 passed all actual runtime and Clippy commands but failed rustfmt and is not relabeled green. This final successful receipt records test execution on the actual bound source only. No further renderer runtime, benchmark or platform claim is derived from offline replay.
