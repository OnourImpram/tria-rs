# R33 bound native raw line and prior witnesses

Actual successful named runtime evidence for exact final bound R33 candidate. This is separate from the seven mandatory platform/distribution/format/Clippy release gates, not an aggregate substitute.

- Exact tested source `24bcced9a118e8e28f3cd8eefd10a0324347a1a2`, tree `c4ba52bca66eb2f57af3b8b81946d25cc8683bb2`; workflow-only helper `92ad04cdffbbce6544b1dc76bbe97b7734f5b255`, actual detached source and clean tracked tree, 12 exact production/fixture blob, mode and SHA-256 pins.
- [Actual run 51649862219 / job 159652872534](https://github.com/OnourImpram/tria-rs/actions/runs/51649862219/job/159652872534), original conclusion **success**.
- Original artifact 17793899490, **21,803 bytes**, SHA-256 `6bf17195edc1e303050c065a48a697f527e7ebb0ce127f7eab5579e60a1c58a1`, byte-for-byte original archive retained once.

| Exact command scope | Actual result |
| --- | --- |
| Corrected R33 coverage fixture | 1 test passed, 24 target + 36 positive rows all exact |
| Independent R33 varying-sample fixture | 1 test passed, 42 rows all exact including spatial/depth/RGBA ties, zero alpha, perspective and near-only clipping |
| Prior CPU renderer lib, R26 depth, R29 MASK | 92 + 2 + 2 actual tests passed, 28 original MASK marker rows |
| Prior R31 CPU PLY + MASK cross-feature | 1 named test passed, 2 exact angle rows |
| Prior R32 native CPU/GPU/cache | 3 named tests passed, 14 + 45 + 6 diagnostic markers |

All seven actual commands and all three original guards RC0. Targeted R33 duplicates now composite once per source segment/pixel, separate authored overlaps still twice; exact positives, coverage, depth and worker-budget outputs retained. Actual varying probes include unequal-W perspective [144,104,0,255] and near-only clipped [137,137,0,255]; all three non-writing policies, both directions. No general floating-point boundary/reversal or newly exhaustive nonfinite robustness claim.

Actual prior R32 GPU/cache adapter rows: software Vulkan **CPU** llvmpipe (LLVM 20.1.2, Mesa 25.2.8-0ubuntu0.24.04.5), Rgba16Float, Full1x, Full4x MSAA and downlevel1x. Same-backend image, depth/order and cache exact; no physical GPU or browser parity claim.

Independent archive audit: 32 unique safe members, CRC and all 31 SHA-256 manifest entries verified. All 198 diagnostic marker lines (61 coverage including summary, 42 varying, 28 old MASK, 2 cross CPU, 14/45/6 prior R32) match both actual hosted stdout and earlier scoped actual correction sequence under the same adapter version. All three exact original guards were replayed offline from immutable archive: RC0, byte-identical guard stdout, status and receipt JSON bytes. This replay runs only parsers, **not** additional native renderer tests.

Original R33 [guarded baseline archives](../r33-guarded-baselines/) and [scoped corrected runtime/formatter-failure archive](../r33-raw-line-corrected/) remain separate. The initial baseline fixture was inconclusive, the corrected baseline confirmed 24 actual reds with complete positives, the scoped correction passed runtime but failed on three test-only formatting hunks, and this subsequent exact final bound actual named workflow is genuinely green. No prior original wrapper result was rewritten.

Scope: actual native CPU and named software Vulkan controls; complete RGBA/depth comparisons in process, no raw pixel/PNG artifacts or broad performance claims. Worker budget comparisons are not proof of physical thread count. Addition of these receipts changes neither the bound R33 candidate nor any release ref.
