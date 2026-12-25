# R30 installed ribbon CPU workload: actual local baseline

**One actual correctness-gated fresh-process measurement**, not a projection, browser/GPU benchmark, Three.js comparison, or claim of general renderer superiority.

## Exact provenance

- Harness source-only object `ef7d0304ce192439d2b084af987c43199986932b`, benchmark script Git blob `5d46e49f581c6107bf891ade316c9a726f9859c3`, SHA-256 `1bb70ecb9dfa8a98caf918583227056c6bb3968c47c56a8fb56885b18e51068f`. All three harness/test/document blobs were independently matched exactly against the available local source.
- Exact already audited R30 package `@tria-rs/web@1.0.0`, local npm tar `tria-rs-web-1.0.0.tgz`, **2,386,667 bytes**, SHA-256 `2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1`. A separate temporary consumer installed it offline with scripts disabled, no dependency fetch or build. All 61 installed regular non-symlink files were independently byte-compared to corresponding archive members and checked against the original trusted package report. The tar is not duplicated here.
- Original package report preserved exactly in `web-package-report.json` (14,568 bytes, SHA-256 `f981d380c4eb3501348f8e956d4aecfb3624ba0936d285f5e1468449f0137594`); package binding input SHA-256 `1b17f0ed6db8f717a5c82ec480d7b05dd6a6eef1175dbebe61adc01f081449a3`. Actual asset-enabled WASM bytes 4,668,438, SHA-256 `b6fd0c2c0ff9aca54b097cfe1b4d4b54cb61ca09758a1570db250d0414af4e5d`. Wrapper, glue, binding and all runtime-subset digests in raw report.
- Repository synthetic `ribbon.glb`, 2,664 bytes, SHA-256 `c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0`. No external asset or comparator.
- Actual host as reported by Node: v24.24.0, Linux x64 kernel 6.18.64, AMD EPYC 9V74 80-Core Processor (9 visible logical CPUs and availableParallelism=9; not a dedicated physical 80-core measurement). Host loadavg 0.27 / 0.19 / 0.10 before and after the short workload, uncontrolled frequency/OS caches/GC. Asset-enabled WASM CPU only; no GPU adapter initialized.
- Actual benchmark exit 0, empty stderr, status VERIFIED. Original raw report `ribbon-measurement.json` 18,156 bytes, SHA-256 `52e7bade863990e6be2e8be9cf30338ee57458f22bda67c29f44f7fae01e0db9`.

## Correctness gate before steady measurements

Fixed 192×144 viewport and camera fitted once to terminal `Lift and billow` pose. All three nonblank, distinct, nonclipped actual images, lift joint, bounds, exact named Ribbon node/triangle pick and changed pixel extent matched the R30 trusted package receipt, including **3/3 whole-RGBA SHA-256 digests**:

| Pose | Bounds XYZ | Changed pixels | Pick | Actual RGBA SHA-256 |
|---|---|---:|---|---|
| 0 s | 2,1,0 | 2450 | (78,95), triangle0 | 01e1dc72b302dc53192710d716b2ce911ccec474e596d1c1758b61e5311c92fd |
| .5 s | 2,1.5,.5 | 2589 | (78,78), triangle1 | 8db2edd52e41bac36c572e3ab3e15e99d0fb4bc948584169a408e6071419a923 |
| 1 s | 2,2,1 | 2796 | (108,72), triangle2 | a8421b042d47a97913c67a4308d8918e594404c435771ea819dcab6d068e8b0d |

Six warm-up frames and **150 timed frames** hash-verified in-process. Five trials × ten three-pose cycles, all 30 frames/trial verified. Every trial terminal witness matched preflight and original R30 receipt. The original package report includes prior image fingerprints; this benchmark produces hashes, not new PNGs. Protocol's separate injected/logical-clock tests 19/19 passed locally before actual benchmark, not themselves performance data.

## Measured wall-clock API latencies (milliseconds)

One fresh process; SDK/glue/inventory bytes read before import may warm caches. First asset render follows separately measured empty render; the report does not collapse phases into a single startup number.

| Phase | ms |
|---|---:|
| SDK import | 24.081 |
| WASM file read | 9.582 |
| synchronous WASM init | 49.420 |
| engine create | 2.261 |
| initial camera | 0.763 |
| empty CPU render | 8.967 |
| GLB load | 16.597 |
| clip setup + fixed camera fit | 1.711 |
| first pose seek | 0.099 |
| first asset CPU render | 9.023 |

Separate 150-sample streams, independent recomputation (p95 nearest rank ceil(0.95 × 150) = 143rd sorted sample):

| API | Minimum | Median | p95 | Maximum |
|---|---:|---:|---:|---:|
| pose setter | 0.007411 | 0.0118925 | 0.040070 | 0.167290 |
| renderCpu | 0.992962 | 1.5688855 | 3.739089 | 4.183302 |

Trial render medians (ms): 1.579, 1.305, 1.261, 1.822, 1.652. The raw JSON contains every timing sample, and the independent summary records exact recomputation. The CPU call includes public API traversal, software rasterization, and returned RGBA copy. Verification and memory sampling are outside measured API intervals yet may affect caches/GC. No FPS estimate, combined frame budget, speedup, or hardware ranking inferred; no comparator executed.

## Memory scope

Actual WebAssembly linear memory capacity 1,638,400 bytes after initialization, 2,883,584 bytes after first asset render, unchanged through warm-up, all five trials, and engine disposal. Whole-process RSS 42,946,560 bytes before SDK import, 54,861,824 after WASM init, 67,575,808 after first asset render, 87,506,944 after final trial and disposal. These are point samples including Node, audit/harness, module and returned bytes, not peak or live allocations, GPU residency, renderer-specific memory or proof of leak. The source explicitly records heap and external/ArrayBuffer metrics; they may overlap and GC is uncontrolled. Stable WASM capacity is not a guarantee about live objects.

## Preserved bytes

The evidence-only child retains the exact original JSON, independent audit summary, complete package audit, protocol test log, offline-install log and trusted package report. Raw files were SHA-256 and Git-blob verified before upload. Neither the audited npm tar nor another actual benchmark run is added here.

| File | Bytes | SHA-256 |
|---|---:|---|
| `ribbon-measurement.json` | 18156 | 52e7bade863990e6be2e8be9cf30338ee57458f22bda67c29f44f7fae01e0db9 |
| `independent-audit-summary.json` | 7299 | 92f2083919f9c51d37874e555d2b391a04ae650a6b166b00d1a800e2ed0b4dbd |
| `package-full-audit.json` | 344 | 4738dd7ef495bd5cd01a6360dd8d6f73ae43e47458f4b0bdde5ad0200ba8a11e |
| `protocol-tests.log` | 1717 | b3ea4b76a5bcb1a7c394b65a76876212a47879983cf111dbb3f63aec04d14cc6 |
| `offline-install.log` | 173 | 255286af4201f6a4db1347b693cb8596f1d38bf42de886513ea56f1f01303964 |
| `web-package-report.json` | 14568 | f981d380c4eb3501348f8e956d4aecfb3624ba0936d285f5e1468449f0137594 |

No source, release candidate, PR, package or gate changed by this evidence archive. This is the specific measured installed R30 package, fixture, host and Node process, not a new R31 renderer run or quality/performance claim over another engine.
