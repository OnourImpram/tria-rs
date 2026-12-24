# R34 guarded native baselines

Exact verified R33 product parent `24bcced9a118e8e28f3cd8eefd10a0324347a1a2` (tree `c4ba52bca66eb2f57af3b8b81946d25cc8683bb2`). Test-only combined source `ec125383756ed016a8f0a56ee7a9929d727ecdcf`, tree `6a3885c93ec6793d99d33aad631f42f353ebbe57`, adds precisely four fixtures/design paths without production or generated-module edits. Its previous bundle and crate-input inventory are intentionally stale; it is not a release artifact. Temporary workflow-only helper `05b2cefe637549160b59eef3934bd413e0e772f0` (tree `285b4a9cff9969876c1c200376bce15bfa22190a`) detached to the test-only source and verified every fixture SHA-256 and Git mode/blob. The normal CI branch exclusion only applied to the temporary branch.

[Actual run 51653556383](https://github.com/OnourImpram/tria-rs/actions/runs/51653556383), first attempt, completed all five diagnostic jobs successfully. Every original Rust command exited 101 with the exact predicted failure after complete positive controls. A successful diagnostic classifier is **not** a successful corrected product test. Both source and original logs remain immutable. Each original uploaded archive is stored once alongside its provider digest, complete member inventory and independent replay receipt in `receipts.json`. Offline replay of all five strict classifiers from original stdout was byte-identical to hosted classification JSON. No source edits or further render/physics execution were needed for the audit.

| Lane | Exact actual baseline | Positive controls |
|---|---|---|
| Physics debug | Six corrected-position fault witnesses: two overflow-equal suppressions, two overflow-unequal suppressions, two massive-deep nonfinite outcomes | Ten finite legacy controls, 16 total guarded rows |
| Physics release | Same six witnesses | Same ten controls and all 16 numeric rows; classification JSON byte-identical to debug |
| Native assets | Three named shared-instanced-morph assertions failed with exact child alias, CPU-deformed child positions and GPU-mode emitted weights | Three named fixture/ordinary peer/limits-and-override controls; six total tests |
| CPU renderer | Three isotropic orthographic raw splat zoom witnesses failed | Nine controls, one reference footprint |
| GPU renderer | Nine witnesses failed over three actual modes | 27 controls, three references; actual Vulkan llvmpipe Mesa 25.2.8 (LLVM 20.1.2), GPU Full 1x and 4x, Tier1 1x, Rgba16Float |

The native-assets GPU-mode control inspects mode-dependent state, not a real GPU drawing claim. The separate renderer lane explicitly required and validated actual software Vulkan adapters. No physical hardware, universal graphics performance, or full format compatibility claim. A compiler error, wrong fixture, missing adapter, malformed row, skipped test or arbitrary panic would have been inconclusive, not a verified defect.

All five original archive/member manifests and source pins were validated before narrow corrections were authorized. The corrected source, fresh modules and final release gates require separate actual evidence.
