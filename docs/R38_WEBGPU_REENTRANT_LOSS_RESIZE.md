# R38 actual WebGPU reentrant loss-resize diagnostic (test only)

Status: actual first R38 diagnostic ran, but remained inconclusive under the strict classifier (see retained receipt below). The fixture CSS correction is test-only. No production changes.

Original actual hosted run 51689154057/job 159783046540, helper `e5ee9e3d38a7b7359feb46d0dfe262b6eab6fefe`, artifact 17809318397 (80,841 bytes, SHA-256 `d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe`). Four complete real WebGPU captures preceded a rejected reference capture. Actual nested callback returned 81×49, the outer returned and restored 97×65, and old/restored/reference native device identities were distinct. The independent reference's true canvas/engine/desired extent was 81×49, but default CSS flex cross-axis stretch made the locator PNG 81×65. The exact physical screenshot assertion rejected it, runner exit 2, original independent receipt `classification=inconclusive`, `classificationVerified=false`, `targetPass=false`, `validationError=exact complete case inventory`. That original evidence remains incomplete and is not considered guarded product red or green. The one-line fixture-only `align-items:flex-start` leaves actual drawing buffer, capture decoder, expected extents, independent raw parser, test cases and target classification unchanged. A separately authorized browser-only replay must complete all three cases before any production correction can be considered.

## Exact candidate and hypothesis

R37 final bound `ad9391c249681ae1e474d73f525ccce0743fa429` / `4f368c6d51dc3984a185db03366bf5dfb9e7c2e6`. The original fresh producer artifact 17809170179 (run 51684138710/job 159766459222, SHA-256 `61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5`) contains the exact npm65, CPU/GPU WASM and binding208/11. The runner and independent raw guard pin the complete original package report and all installed bytes, not results derived from the target.

The exact current `packages/tria-web/src/gpu.ts` blob `5d13aaccd8306b60e07ba05398bff786a3af91fb`, lines 294–309, commits desired size after invoking synchronous `#lose` on typed device loss. `#lose` at lines 419–430 clears the raw renderer and calls the user's `onLost`. That callback can call public `resize` successfully while the raw renderer is absent. The source predicts the newer inner resize will be overwritten by the earlier outer assignment when it returns. This is distinct from previously verified asynchronous late GL2 restore handling, ordinary lost resize, fixed creation options, and animation admission.

Prior real R36/R37 recovery receipts established intentional native configured-device destruction and settled actual `device.lost` first-operation resize from SDK ready to lost with typed error. They did not exercise this reentrant API case.

## Exact actual fixture

One isolated page, native WebGPU canvas/device, engine and queue-fenced opaque unlit red sphere for each of three cases. Force WebGPU, samples1, no shadow, autoRestore:false; explicit hosted software-Vulkan headful profile, no fallback, no synthetic event or fake native handle. Observe the actual configured GPUDevice using the existing passive diagnostics and actual configuration getter (bounded exact delegate fallback for unavailable getter), intentional `destroy()`, actual `device.lost` reason destroyed, native loss recorded before deliberately calling first SDK resize. Require initial 65×65, healthy ordinary resize 97×65 and return 65×65 plus negative dimension atomic control. Target callback calls `resize(81,49)` synchronously while outer `resize(97,65)` is reporting actual loss; exact chronology, same owner return, callback's successful newer desired value and no premature retained engine/scene/frame changes. Explicit typed lost render and manual restore once, real distinct new device, exact callback and visibility/fence controls. Independent second actual reference canvas/device/engine, 81×49 then 97×65, exact same-engine full decoded GPU and CPU RGBA/scene comparisons at the observed extent, not arbitrary cross-engine color equality. Additional independent cases: no nested resize retains outer, later standalone lost resize after outer return retains inner. All six actual stages per case, 18 original PNGs independently decoded into 36 full CPU/GPU RGBA and 18 scene files. No extra GPU frame or synthetic native error; lost barrier absence is inconclusive.

Required target red only: exact genuine barrier, full actual healthy/negative controls, callback entry old65×65 and successful inner81×49; outer returns overwritten97×65; actual restored viewport97×65 and independently matching outer reference, only one old destroyed device, exactly one manual restored callback. Original runner exits 1, exact status `OBSERVED_REENTRANT_RESIZE_OVERWRITTEN`; guard classifies `confirmed_guarded_red` only if all three complete and all raw/log/report guards pass. Target green: callback entry accepted outer, successful inner persists at outer return, actual restore81×49 matches fresh reference, both independent controls pass, exact exit0/status `REENTRANT_NEWER_RESIZE_RETAINED`, `no_gap_observed`. Any mixed outcome/absent barrier/unrelated failure is inconclusive and is never passed by the external guard. Do not weaken expected target or accept a generic error. Source-only hypothesis until actual.

## Runtime commands for an approved future diagnostic

Use separately approved exact helper that independently audits original ZIP and installs original npm offline exactly once, no rebuild. Pinned Playwright1.62.1, Chromium software profile and Mesa Vulkan ICD discovery, Xvfb as existing final replay. The exact existing browser launch/fence files must be adjacent and pinned; no browser automation or hosted launch was performed by preparing this source. Use a new raw evidence directory (must not already exist).

```sh
export TRIA_PACKAGE_DIR=/path/to/verified/original/package
export TRIA_R38_PACKAGE_REPORT=/path/to/exact/original/npm-report.json
export TRIA_R38_LOSS_RESIZE_EVIDENCE_DIR=/new/raw/directory
export TRIA_CHROMIUM_PROFILE=software-vulkan-headful
# Set the existing verified software Vulkan ICD environment as established by prior final replay.
xvfb-run -a node scripts/verify-webgpu-reentrant-loss-resize.cjs
python3 -B scripts/verify-webgpu-reentrant-loss-resize-receipt.py RAW_DIR EXIT_FILE LOG_FILE RECEIPT_JSON
```

The outer diagnostic captures the original process exit, complete raw artifacts on failures, then independent guard. Guard exit0 means a specific classification verified, not necessarily product green; inspect targetPass. Input/provenance checks and exact mandatory healthy guards for both controls are not negotiable. Actual correction would rebind provenance pins only with byte-exact inverse and use the same actual behavioral fixture. Do not claim physical GPU, Safari/BFCache, performance or a fix without independent observed raw evidence.

Pure local Node and Python `--self-test` classify four synthetic exact red/green/control rows and eight inconclusive negatives each. Syntax and pure controls, no browser/runtime/build.
