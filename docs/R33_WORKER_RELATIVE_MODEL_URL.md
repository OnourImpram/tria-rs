# R33: real dedicated worker model URL base probe (test only)

**Status: prepared, not executed.** This is a transport/CPU-image test using the asset-enabled GPU entry module, not a worker WebGPU or WebGL2 renderer test. No worker defect has yet been observed. The target hypothesis is specifically rejection of valid worker-relative model URL strings before an HTTP request, not failure of the module or renderer in a worker.

## Exact source and standards

The original reference is verified R32 final `192e8e306df2a4d963b7bf609ad126c648b54b9c`, tree `16434b943721271697573126157a31fe11f302b4`. Its `packages/tria-web/src/models.ts::Models.load` selects `document.baseURI` if a document exists and `undefined` otherwise, then calls `new URL(url, page)` before the bounded transport fetch. The final retrieved `response.url` already correctly supplies the sidecar base. An absolute string or URL object needs no ambient base. A relative string in a worker likely throws before fetch; this is a source hypothesis, not measured behavior.

See the WHATWG [HTML workers standard](https://html.spec.whatwg.org/multipage/workers.html) on the worker environment settings object's API base URL, the [Fetch Standard Request constructor](https://fetch.spec.whatwg.org/#dom-request), and the [URL Standard](https://url.spec.whatwg.org/#dom-url). A dedicated module worker's script retrieval URL, rather than its creator document's `<base>` or the SDK module URL, is the expected base for its native relative request.

## Preflight only

Both source scripts pass `node --check` under Node 24.24.0. Independent pure extraction of the embedded fixture and classification functions (no installed SDK, Playwright, server or Worker launched) verified 1045-byte glTF JSON, 96-byte buffer and 70-byte PNG header, nine final URL/sidecar route controls, nine wrong-sidecar rejection controls and six specific classifier controls. The wire SHA-256 values are `80067e33a7eed08902dd26c2474a029957aa57429a6a7262df1c1fc0ec455188`, `01b11a7117e0378bc7ea70211e19b73ea130cc6e0143cbed351f99b344f2e3bb`, and `6a34118ba2e0bf5da5ab14cb63b121e2e8b2987a876668a9b2f9c30e1357470b`, respectively. These are not browser results or evidence of a production defect.

## Opt-in invocation and acceptance

Prepare the exact audited installed package (`dist` and `wasm` from the same fresh npm tarball) and pinned browser/Playwright executable before running. The runner does not build, download, choose a GPU renderer, override network primitives, or fetch external assets. Run from an environment with the approved local Playwright installation:

```sh
TRIA_PACKAGE_DIR=/path/to/exact/installed/package \
TRIA_WORKER_URL_EVIDENCE_DIR=/new/empty/evidence \
node scripts/verify-worker-relative-model-url.cjs
```

The same-origin fixture serves `/main/index.html` with `<base href="/page-base/">`, a genuine nested module Worker at `/worker/nested/engine-worker.mjs`, a self-authored 96-byte glTF triangle buffer, and an opaque blue 1×1 PNG. Both native and SDK requests deliberately redirect original `/worker/nested/assets/entry.gltf?case=...` (or `/page-base/assets/entry.gltf` for the Window control) to `/resolved/<case>/model.gltf`, then require the escaped and queried final sidecar URLs. Neither main-window nor module-relative resolution can accidentally satisfy the dot-relative worker control. HTTP logs are actual server requests, not a mocked fetch. The worker and Window independently initialize the installed SDK. No remote asset is used.

The controls run in order:

1. Verify actual WorkerGlobalScope, missing document/window, exact script URL, module version and secure loopback context. Native `Request` + `fetch` dot-relative, root-relative and absolute each require the exact original URL, followed redirect, final response URL, and exact source bytes. Native cases deliberately do not import the model or read the sidecars.
2. Worker SDK absolute URL object and absolute string, then Window document-base-relative SDK string: exact requested filename `entry.gltf`, imported `triangle`, unit world bounds, blue `[0,0,255,255]` center after actual CPU draw, visible independent prior red sentinel, increased node count and one new frame, exact source/final/sidecar GETs and import progress. The three successful images must hash identically.
3. Pass dot-relative and root-relative worker strings *verbatim*. Capture exact typed errors and actual requests/progress. Healthy controls must precede either target. Each rejection must preserve the full previous canonical scene JSON, RGBA, node count, named prior sentinel and frame progression; zero requests and zero progress. The target-red classifier also requires a URL-related `TypeError` message.
4. Pre-aborted relative worker request must produce `AbortError` before network/progress and preserve scene/pixels. Drain and terminate worker; require no unexpected page or worker errors.

The raw evidence directory contains each native source JSON, before/after canonical scene JSON and RGBA for all six model cases, an ordered request log in `report.json`, hashes, exact browser/module/context details, centers, frame counts, progress, and any unexpected failure. Keep the raw directory when an assertion fails. Do not treat generic nonzero exit as proof of a bug.

- `RELATIVE_WORKER_GREEN` (exit 0): both worker-relative SDK imports pass the same exact controls as the absolutes.
- `OBSERVED_RELATIVE_WORKER_PREFETCH_REJECTION` (exit 1): both relative cases satisfy the specifically named rejection witness, all native/absolute/window/pre-abort/cleanup controls passed. This is a measured red target, never a green regression result.
- `UNEXPECTED_RELATIVE_RESULT` / `INCOMPLETE_OR_UNEXPECTED` (exit 1): mixed results, failed setup/control, timeout or any other error; no cause conclusion.

If verified red, a later narrow correction may use `document.baseURI` first, otherwise the genuine worker Location href when present, otherwise no ambient base. Keep URL objects/absolute strings, the final-response sidecar base, caller-visible naming, cancellation, transport ownership and byte budgets intact. A nonhierarchical opaque worker URL need not resolve arbitrary relative paths; Node must not receive an invented base. Verify the identical accepted target after correction and keep the raw before/after evidence; this source object makes no production change.

## Separate optional positive: transferred OffscreenCanvas (not part of this test)

Only after explicit approval, in a fresh headed environment with pinned actual browser/backend profile, create a normal visible HTML canvas in a real Window. Transfer it once with `transferControlToOffscreen` *before* acquiring any context, transfer the resulting OffscreenCanvas in the real module worker's message transfer list, and construct the worker engine and explicitly forced GPU renderer there. Record actual capability and backend, no fallback, no inferred support from `navigator.gpu` alone. Native transferred-canvas WebGPU/WebGL2 capability controls are separate fixtures and must not occupy the SDK canvas.

On the worker, observe the actual configured native device/context without retaining it or changing production behavior. After each worker-submitted distinct self-authored opaque scene, require submitted/ready state and a real same-device queue fence (WebGPU) or the owning GL context finish (GL2). Send bounded worker frame serial, viewport and renderer telemetry only after that stage; the main page waits for matching serial and actual placeholder presentation before independently decoding the visible DOM canvas PNG. Use distinct red/blue geometry and blank negative controls, exact physical dimensions, actual backend and no unexpected device/context errors. Don't substitute the worker's pixels for a black or stale DOM screenshot. On changed physical dimensions, resize through the worker-owned renderer/canvas; do not write HTML canvas width/height after transfer. Verify single-live canvas ownership, explicit release/reopen on the same backend, then terminate. If a real native capability/control cannot run or presentation is unsupported, preserve diagnostics and mark that lane unverified. Do not infer a worker renderer defect from the relative Model URL hypothesis, advertise hardware performance, or infer true BFCache restore from this optional probe.
