# R35: CPU OffscreenCanvas worker and public consumer type witness

**Status: prepared; not executed.** This is an additive developer interoperability question, not a measured runtime defect. The existing R34 CPU blit context/hardware/owner guards are not weakened. The two independent lanes establish (1) exact installed TypeScript API admission or exclusion and (2) genuine existing worker runtime behavior, rather than trying to infer one from the other. No provider asset or GPU renderer is part of this test.

## Exact baseline

Final R34 bound source `ec776386c8eb1feddf6d395c3bf2e114313c3489`, tree `727e875c65cb1c00dbc0c08e90f29199ea2930cf`. Fresh build source `9acd33ddf1dc70e30ec867e8e63b1ef7084c8d31`, run 51657766098, job 159679240469, artifact 17798416651. Original fresh ZIP SHA-256 `3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f` (4,838,628 bytes), npm tar SHA-256 `18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15` (2,415,282 bytes, 65 files). Binding 208/11, input digest `893de6b9cb8209093bdd2190688164c87e22f2cebd47f4ad93d652e4e2c13d7a`, binding file SHA-256 `edbcad53f115331d41d42ce6cd57449dfe4311820106648a5097a4e523942760`.

These are actual existing package bytes independently read without installing or executing them. The packed `dist/engine.d.ts` contains `renderToCanvas(canvas: HTMLCanvasElement): void;`. Exact engine.ts blob `f829060ba7c6e97f74aacf1c845339ebc311fab2` (66,494 bytes); emitted engine.js SHA-256 `c182d89a0674b70115dde745a25ff745a0795391d5d07aa8b059051ebfc319bb` and engine.d.ts `6319876c013b6286100c9efcdf10a858211e2c60366eefb38a2791f535a26691`. The body checks engine liveness and actual 2D context before render/resize, uses width, height, raw CPU render and ImageData/putImageData. It does not require document. Other SDK surfaces already admit OffscreenCanvas. Thus a TypeScript developer cannot currently express this valid-looking CPU 2D call without a cast; actual support must be measured before widening the signature. The current documentation says “without extra JS pixel copies,” but the code explicitly copies its view into a new Uint8ClampedArray for ImageData. Do not claim zero-copy or change memory ownership as part of a type interoperability correction.

The test-only `scripts/r35-cpu-offscreen-package.cjs` checks exact original package identity, immutable 12 entry/controls/binding/WASM members and the three source/emitted engine identities, exact public declaration, all binding output hashes and original native bytes. An outer helper must independently verify the full artifact provenance, npm archive and all 65 member identities before supplying the actual isolated package. For a later authorized TypeScript-only correction, all three corrected engine source blob/emitted JS/emitted declaration SHA pins must come from that independent pre-execution compile and package view receipt, not the test report. No native rebuild or other package substitution.

## Lane A: actual installed strict public consumer, no runtime

Install the exact audited npm tar offline in a fresh isolated ES module project with package.json type=module (no source imports, no other package resolution). Provide its node_modules/@tria-rs/web and the already pinned TypeScript 6.0.2 compiler entry from the approved toolchain. The test runner does not install, download or run application code.

```sh
TRIA_OFFSCREEN_TYPE_PROJECT=/path/to/fresh/consumer \
TRIA_OFFSCREEN_TSC=/path/to/typescript/bin/tsc \
TRIA_PACKAGE_DIR=/path/to/fresh/consumer/node_modules/@tria-rs/web \
TRIA_OFFSCREEN_TYPE_EVIDENCE_DIR=/new/empty/type-evidence \
node scripts/verify-cpu-offscreen-types.cjs
```

The script writes exactly three isolated consumer source files (each imports both public entries) and six separate tsconfigs for cases x Bundler/NodeNext. Strict ES2022 + DOM + ESNext.Disposable, noEmit, skipLibCheck false, types=[], TS6.0.2. Every actual compile emits its raw stdout/stderr including traceResolution and its case receipt. Require both public subpaths resolve to the actual installed dist/index.d.ts and dist/gpu.d.ts (realpath equality), not checked-out src or another package.

- HTMLCanvasElement from document.createElement: both entries compile without diagnostic in each mode, proving old contract and compiler/resolver setup.
- OffscreenCanvas(1,1): target actual compile must either succeed (already supported) or fail with exactly two TS2345 diagnostics at the two target arguments (known lines/columns, exact OffscreenCanvas not assignable to HTMLCanvasElement). No @ts-expect-error, any, casts or generic compiler error accepted.
- Incomplete structural object {width:1,height:1}: both entries must reject at the exact two target args with TS2345 and expected canvas parameter type in both modes. Retained negative control when signature becomes the union; don't accidentally accept arbitrary host object.

`OBSERVED_OFFSCREEN_TYPE_EXCLUSION` (runner exit 1): only exact specified target diagnostics in both mode runs, HTML positives and invalid negatives passed, declarations resolved exactly. This is guarded type feature-gap red. `OFFSCREEN_TYPES_ACCEPTED` (exit 0): all four positive consumer calls accepted in both modes while invalid negative remains. `MIXED_OR_UNEXPECTED` / `INCOMPLETE_OR_UNEXPECTED` (exit 2): no cause conclusion.

## Lane B: actual genuine dedicated Worker CPU 2D runtime (independent of type exit)

Use the same audited package bytes and pinned actual local Chromium/Playwright, read-only package directory, new empty evidence directory. No TS execution or compiler needed for this lane.

```sh
TRIA_PACKAGE_DIR=/path/to/audited/installed/package \
TRIA_OFFSCREEN_WORKER_EVIDENCE_DIR=/new/empty/worker-evidence \
node scripts/verify-worker-cpu-offscreen.cjs
```

The loopback same-origin fixture serves dedicated module workers at /worker/offscreen-cpu-worker.mjs?entry=cpu or asset-module. Require actual WorkerGlobalScope and DedicatedWorkerGlobalScope, document/window undefined, OffscreenCanvas and ImageData constructors, secure context, exact browser/Node module version and actual corresponding entry/CPU or asset-enabled Wasm request (no other module). No native/SDK GPU renderer, iframe, simulation, pointer event, external file or network primitive override.

For each entry, first independently verify native worker OffscreenCanvas(1,1) with genuine 2D context, actual ImageData put/get and exact [17,34,51,255]; do not preoccupy the SDK canvas. The worker then imports the actual installed entry, creates a 64x48 engine, opaque black clear and linear tone, a visible self-authored unlit triangle, true bounds [-1,-1,0]..[1,1,0], and a new SDK OffscreenCanvas(1,1). Call public renderToCanvas on actual OffscreenCanvas (no casts because JS fixture). Four actual phases:
1. First red geometry, destination 1x1 -> 64x48.
2. Same-size red repeat, exactly identical full bytes.
3. Material updated to blue at same size: exact blue center, full image hash differs, no stale red.
4. Engine resized 72x40, destination still 64x48 before public blit; exact 72x40 readback, visible blue center and opaque black corner.

For every phase separately renderCpu as actual reference, verify +1 frame; renderToCanvas same scene, verify +1 frame, no intervening extra frame, actual destination sizes before/after, actual acquired context owns the same OffscreenCanvas and has the same identity across repeat and resize, exactly one authored scene node, exact 4×width×height reference/readback bytes, opaque alpha, red/blue center, black background corner, nonblank geometry pixels >0 but not a solid clear. All four phases include actual reference+canvas RGBA raw files, separate case and report JSON, scope and HTTP request log. If partial phase/incorrect bytes/alpha/layout, keep raw files and phase error. No extrapolation to transferred visible canvas, GPU backend, touch, BFCache or other browser.

`WORKER_CPU_OFFSCREEN_RUNTIME_SUPPORTED` exit 0 only if both modules pass all native and SDK controls. `INCOMPLETE_OR_UNSUPPORTED` exit 1 on any setup/SDK/browser/pixel/frame failure; preserve exact errors and partial raw receipts. If native 2D capability is healthy but SDK worker runtime fails, investigate that separately; do not widen API from type evidence alone.

## Independent helper and correction acceptance

Use one separately approved hosted browser/type helper, one independently audited original package, one exact compiler install and Chromium installation, distinct processes/evidence and original exit records. Type red can be expected **only** if exactly classified and actual worker lane green; runtime failure makes the scope unresolved even if type diagnostics match. Independent raw verifier should recompute the six TypeScript source/config/log hashes, exact named diagnostics and resolver traces, and worker phase files' sizes/full equality/alpha/color/nonblank/frame/dimensions/cross-phase hash differences, exact Worker and request pins, no extra error/cleanup. Preserve original artifact and receipts on expected diagnostic exit (do not use generic nonzero). Report actual browser, Node, TS, package and both raw modules. The original type/worker source fixtures must remain unchanged in a corrected replay.

Only after actual baseline type exclusion and actual worker runtime support, a separate minimal additive `renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void` public signature and truthful JSDoc may be proposed. Existing implementation, live guard, context admission before raw render/resize, memory copy behavior and API/ABI remain unchanged (unless actual TS union requires a type-only local expression, validated first). Corrected emission type lane must accept HTML and Offscreen in both modes while rejecting invalid structure; identical worker runtime lane still passes. Outer helper exact audited TypeScript-only source/emit/map/declaration diff, unchanged R34 native bytes and both real worker entries. Keep R34 incompatible destination controls intact. No statement about performance or worker GPU capability from this witness.
