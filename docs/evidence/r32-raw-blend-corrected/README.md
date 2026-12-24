# R32 raw BLEND: scoped actual correction receipts

The renderer correction is **not** represented as two green CI workflows: both original jobs concluded failure, with original ZIPs unmodified. The actual renderer runtime succeeded in the first job; the exact fixture/formatter follow-up commands succeeded in the second. The second wrapper failure was independently reclassified offline against its original artifact, without repeating any runtime. The final integrated R32 gate is still required.

## Baseline and tested source

The common release-owned `../r32-guarded-baselines/` evidence preserves the expected-red baseline (run 51632110293, renderer artifact 17785654100), original enum-label classifier failure, and exact offline reclassification. It is not duplicated here. Native CPU BLEND alpha .999/1 previously wrote unwanted depth; actual GPU zero-alpha raw lines and points wrote unwanted depth, and near raw BLEND lost correct cross-topology compositing. Opaque/MASK and far-order controls passed.

- Runtime source: `d163b4f52dc08a97b1f1994a37c7c4d10d164e4c`, tree `c538ec79e9717548c85d0e267a20f5f712bf6435`.
- Final scoped source: `4743960fada29e8bcc932903507870f4d7ba1c3b`, tree `9beea282bb8c208e88efbe6f6e5447ffccb032bd`. One selected-triangle test-control correction and actual rustfmt-only hunks. No production behavior delta relative to the runtime source.

## Original actual jobs

| Receipt | Original conclusion | Observed command results |
| --- | --- | --- |
| [run 51634009452](https://github.com/OnourImpram/tria-rs/actions/runs/51634009452/job/159600068165), artifact 17788445512 | failure | Seven named runtime/old-control commands and both strict Clippy commands RC0. Regular GPU lib 41 pass, one test-only selected-record failure, 15 ignored; fmt RC1 in both manifests. |
| [run 51635703274](https://github.com/OnourImpram/tria-rs/actions/runs/51635703274/job/159605727424), artifact 17788536346 | failure | Regular lib 42 pass, 0 fail, 15 ignored; shader suite 6 pass, 0 fail; strict Clippy and fmt, both manifests, all RC0. Wrapper sole failure on multiline named Wave A shader output. |

The first archive contains real software Vulkan Full 1x, Full 4x MSAA and downlevel 1x, Mesa 25.2.8 llvmpipe CPU adapter, Rgba16Float. CPU 2 positive controls/8 depth cases/4 order cases; actual adapter 6 positive controls/24 depth cases/12 order cases/3 adapter rows; cache transition 3 modes. Invisible alpha zero produces no colored pixels and all BLEND depth differences are zero; full-image compositing controls and reversed insertion match references exactly. Opaque and MASK blockers remain exact. CPU overlap line49/point1, GPU line48/49/48 by tier/point1. CPU center [188,0,137,255], Vulkan center [187,0,137,255], each against its exact same-backend reference.

Old regression controls passed: R29 CPU28 and GPU84 constants, 9 gradient, 12 segment maximum, 6 minimum, 9 point, 3 pose/cache rows; R31 cross-feature CPU2/GPU6, 36 churn, 3 byte, 3 limit rows. All 287 original diagnostic marker lines were compared in sequence to actual hosted logs. No raw image files were emitted; complete image comparison runs inside each test. Do not claim physical GPU or browser equivalence.

The first selected-control fixture incorrectly expected a raw line in the outline records. The established outline path intentionally collects TriangleList only. The corrected fixture continues to select the raw line and additionally selects an ordinary transparent triangle, asserting the sole selection record from that triangle. Runtime production behavior unchanged. Nine exact host fmt hunks applied, no semantic changes.

The second original parser assumed `name ... ok` adjacent. The named Wave A test instead emits all 19 source-enumerated GLSL ES 3.00 validation rows, followed by standalone `ok`. The archived original classifier replay returned RC1 and byte-identical original receipt. The corrected *offline* classifier keeps all original gates, handling only that exact named multiline case with source-ordered rows, 0 storage, at most 11 UBO and 16 textures, positive GLSL size, and immediate terminal `ok`. It returned RC0. Missing terminal/row, duplicate row, storage/UBO/texture violation and NOT RUN negative parser probes all reject. No shader/renderer rerun or altered source.

See the original ZIPs, independent manifest, original/corrected parser, exact parser diff and offline replay JSON in this directory. ZIP SHA-256 and member SHA-256/length, CRC, exact detached commit/tree, original job result and every named numerical row are recorded in the manifest.

Scope: actual **native software Vulkan** and native CPU, no claim of broad device parity, WebGL/browser execution, raw image archive, benchmark/performance, or final R32 integrated release certification.
