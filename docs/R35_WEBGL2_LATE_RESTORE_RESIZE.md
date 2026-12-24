# R35 test-only: late invalid desired WebGL2 resize during actual restoration

**Prepared, syntax checked and pure classifier checked only. No actual R35
browser run, source correction or device-state defect is claimed yet.**
The intended baseline is final R34
`ec776386c8eb1feddf6d395c3bf2e114313c3489`
(tree `727e875c65cb1c00dbc0c08e90f29199ea2930cf`), exact fresh Web artifact
17798416651, producer run51657766098/job159679240469. Original ZIP
SHA `3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f`,
npm SHA `18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15`,
binding SHA `edbcad53f115331d41d42ce6cd57449dfe4311820106648a5097a4e523942760`,
CPU SHA `2d62d8ab31233811a8555f84112c0f3555066381a6f4f34c394fb3a3a488c625`,
GPU SHA `376374c658ac27248e0d2b3370752ec2d7f969e4ea154812081ce1dd1930d5ff`.
The baseline uses the audited original 65-member package without rebuilding
TypeScript or native/WASM. R34 final actual earlier recovery/first-operation
verification passed; this late invalid queued extent is a separate candidate.

## Hypothesis and exact source anchors

In `packages/tria-web/src/gpu.ts` (blob
`804ec8fa972879b277485946755816b75340a6f0`), resize lines 280–297 validates
representable u32, invokes native resize if a raw renderer exists, then
records the desired extent. While lost/restoring, raw is null and the
latest desired extent waits for the restoration. The `#open` method
lines 370–405 captures the current valid size before awaiting native
renderer creation. WebGPU's staged resize is inside the failure handler;
the WebGL2 path currently applies a newer desired extent **after**
committing raw and ready state and clearing error. Thus a late device-limit
rejection could produce a rejected restore Promise yet leave ready state
and invalid reported desired dimensions. This is a source hypothesis,
not an observed browser defect.

Native `crates/tria-wasm/src/gpu.rs` blob
`b93638ecc373318d47c5b9f6c0bda5e8836d5ed4`, lines116–119,
changes its real size only after successful Presenter resize.
`crates/tria-wgpu/src/presenter.rs` blob
`cd49e3bee31130bfbac053280c41c23445de734a`, lines144–165,
checks actual extent before touching configuration.
`crates/tria-wgpu/src/gpu.rs` blob
`1c4e7b5581c22f5fd6244266b7d245bb07ae3d78`, lines2053–2059,
uses device.limits().max_texture_dimension_2d and typed GpuError::Size.
No intentionally large-area allocation or OOM check is involved.

## Strict actual protocol

A standalone verifier, `scripts/verify-webgl2-late-restore-resize.cjs`,
uses the same previously proven Chromium default headless SwiftShader
profile, forced native WebGL2, no fallback, a tiny self-authored opaque
blue sphere with black background, and real native fence + compositor
animation frame before actual locator PNG. CPU frames are independently
exported; full raw RGBA and scene bytes are preserved. It creates
three independent pages/renderer owners: late-invalid, late-valid,
unchanged. Each uses an actual 65×65 native canvas and manual restoration
(autoRestore=false). No fake raw renderer, synthetic context event,
prototype or context-method interception, or external asset.

1. In each ready page, query the actual native GL MAX_TEXTURE_SIZE.
   Test width MAX_TEXTURE_SIZE+1, height **1** only. Limit must be bounded
   and greater than healthy fixture sizes. Require a typed
   `TriaGpuError` code `invalid_size` from ordinary ready resize and an exact
   unchanged snapshot (ready/no error, original desired/native/engine
   extent, counter and scene). A full subsequent actual fenced image
   must match the initial healthy image. If native rejects differently,
   the probe is inconclusive and never tries progressively larger sizes.
2. Genuine WEBGL_lose_context native loss and return; require trusted
   lost/restored events, SDK canceled lost event, the manual SDK remains
   lost and actual context is back. Requery same actual GL limit; if it
   changed stop rather than trying a bigger size. Native context identity,
   loss callbacks, initial engine/scene/frame state are checked.
3. In **one synchronous page task** call manual `restore()`, immediately
   observe SDK restoring while actual context is native-live, native event
   count2 and callback count1. If barrier observed, queue desired extent
   MAX_TEXTURE_SIZE+1×1 for late-invalid or 97×65 for late-valid; no late
   change for unchanged control. Record immediate state and exact resize
   result. No await, timer or synthetic event between restore call,
   barrier and queued resize. Attach real Promise settlement handler only
   to prevent unhandled rejections. Await bounded actual restoration.
4. Late-invalid requires exact same typed rejection as prior ready
   guard, queued desired invalid extent retained, native canvas and
   drawing buffer both still 65×65, actual native context live, original
   frame count/scene unchanged and no onRestored yet. A guarded red
   additionally requires SDK ready/error null and a real old-native-size
   fenced frame while SDK desired is wrong, matching initial healthy
   full CPU and GPU bytes. Call that draw **only** if actual canvas and
   drawing buffer are known small and prior preallocation rejection
   exactly validated; no draw is attempted at the invalid target.
   Correct atomic result instead requires SDK lost and matching stored
   typed invalid-size error; no draw while lost. Other results are
   inconclusive. In either real outcome request valid 97×65 and restore,
   require ready, actual matching extent, correct callbacks for actual
   success, real GPU/CPU/fresh-reference image match.
5. Late-valid 97×65 and no-late 65×65 must both restore once, same forced
   backend, correct ready dimensions/callback and actual fresh-reference
   full images. The unchanged control additionally matches its initial
   image. No native event or barrier means no target conclusion; ordinary
   real restoration control can pass separately.

Run only against the exact intended audited package and pinned actual
Chromium dependencies, from repository root:

```sh
TRIA_PACKAGE_DIR=/path/to/verified-installed/package \
TRIA_SDK_FEATURE_BACKEND=webgl2 \
TRIA_GL2_LATE_RESTORE_EVIDENCE_DIR=/new/empty/path \
node scripts/verify-webgl2-late-restore-resize.cjs
```

The output statuses are intentionally fail closed:

- Exit1 `OBSERVED_LATE_INVALID_FALSE_READY`: all three genuine pages,
  typed ready prechecks, actual barrier, two late healthy controls, exact
  rejected/false-ready state and old native frame, valid recovery/fresh
  comparison, no unexpected errors. Only this complete result establishes
  the hypothesized bug.
- Exit0 `OBSERVED_LATE_INVALID_REJECTED_ATOMICALLY`: complete actual
  barrier, typed lost/error after rejection, successful valid recovery,
  and all healthy controls. Actual target no gap on that package.
- Exit2 `BARRIER_NOT_OBSERVED`: actual control restoration healthy but
  scheduling target not observed. Never a successful target.
- Other errors, mixed outcomes or incomplete controls:
  `INCOMPLETE_OR_GATE_FAILURE`, exit1. Generic nonzero is not proof.

Expected complete red evidence: 13 actual PNGs, 26 full CPU/GPU RGBA, 13
scene JSON, 3 raw case reports and joined report. Expected complete
atomic no-harm evidence: 12/24/12, 3/1 case/joined reports (no false-ready
frame). Actual raw rows include native trusted event records, callbacks,
precise dimensions/counters, queue barrier, typed errors, visual hashes,
real stats, fence and visible nonblank opaque-blue center witness.
Future independent receipt must re-decode every PNG and compare its full
RGBA bytes, reconstruct all image equality/state/counter/callback/event
checks, validate safe native max+1×1, actual barrier and exact outcome,
and independently verify original package/build provenance. Keep all
partial logs and original raw ZIP once. No relaxations on missing actual
evidence.

Pure test-only preflight: Node syntax and eight synthetic **classifier**
controls passed (two complete target statuses, five inconclusive controls,
one absent real barrier). The pure classifier test does not execute any
actual browser, native GL, GPU/CPU renderer or package.

If and only if the guarded actual false-ready reproduces, the proposed
scope is moving application of the latest WebGL2 desired size into the
restoration attempt before publishing ready state, retaining typed
error/lost state after failed resize and actual valid recovery. No
speculative runtime patch, no blanket GPU reset, context replacement,
fallback, or broad resize validation change. Software-host visual proof
does not establish physical hardware behavior, performance or BFCache.
