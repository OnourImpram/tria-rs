# Installed ribbon: CPU correctness-gated measurement protocol

This is a single-package, single-fixture developer onboarding workload.
It is not a Three.js comparison, GPU benchmark, browser frame-rate
measurement, or prediction of workload-wide performance. It deliberately
uses the asset-enabled `@tria-rs/web/gpu` WebAssembly module and calls only
its CPU rendering, scene, model and geometric picking APIs. No renderer,
adapter, browser, GPU or window is initialized.

## Exact inputs and invocation

Use a **local, trusted, audited** Tria Web npm tarball and its corresponding
`web-package-report.json` from `scripts/npm_consumer.py` (or the exact
release evidence). Do not use an npm registry dependency, workspace symlink,
source import, or old built module. The runner has no download or install
step. From the source root, with Node 22.18 or later, create a separate clean
consumer and install the supplied archive offline:

```sh
ROOT="$PWD"
ARCHIVE="/absolute/path/to/tria-rs-web-1.0.0.tgz"
RECEIPT="/absolute/path/to/web-package-report.json"
CONSUMER="$(mktemp -d)"
printf '%s\n' '{"name":"ribbon-measurement","private":true,"type":"module"}' > "$CONSUMER/package.json"
cp "$ROOT/scripts/benchmark-ribbon.mjs" "$CONSUMER/benchmark-ribbon.mjs"
(cd "$CONSUMER" && npm install --offline --ignore-scripts --no-audit --no-fund "$ARCHIVE")
(cd "$CONSUMER" && node benchmark-ribbon.mjs \
  "$ROOT/crates/tria-assets/fixtures/ribbon.glb" "$ARCHIVE" "$RECEIPT") > ribbon-measurement.json
```

Each invocation uses a fresh Node process. Retain only reports from a
successful exit with `status: VERIFIED`. The command emits no partial
report on a failed correctness or provenance check. Use a new output
filename for each run; a failure is not a timing result. Retain the trusted
archive, original package report and harness revision alongside its JSON.
The harness checks the archive's length and SHA-256 against the trusted
receipt, exact package name/version, installed public module resolution,
fresh Web binding, and the runtime subset of the receipt: package manifest,
binding, all emitted JS wrappers, asset-module glue and the exact module
bytes read for initialization. It does not independently regenerate the
release package receipt or authenticate an arbitrary receipt provided by
an untrusted party. The binary digest is checked again on the loaded bytes
before initialization. All relevant hashes are recorded in the output.

The repository-owned synthetic `ribbon.glb` is exactly 2,664 bytes,
SHA-256 `c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0`
(Tria.rs Contributors, MIT OR Apache-2.0; `build_ribbon.py`). The existing
[installed first-use witness](evidence/r27_ribbon_first_use.md) recorded
actual poses and pixels; the new measurement protocol rechecks its
geometry and selection instead of assuming that a new build is identical.
No new asset, third-party model, screenshot, or comparator is included.

## Correctness before steady timing

The fixed fixture, viewport 192×144, initial camera eye `[0,0,4]` and target
`[0,0,0]`, default material/lighting/post configuration and animation
`Lift and billow` (`loop: once`, `speed: 0`) match the existing CPU example.
Fit the camera exactly once to the terminal pose (the envelope of this
fixture) and then rewind. Render all three poses with that fixed camera:

| Pose (s) | Lift joint Y | World bounds size XYZ | Interior pixel | Triangle index |
|---:|---:|---|---|---:|
| 0 | 0 | `[2,1,0]` | `[78,95]` | 0 |
| 0.5 | 0.5 | `[2,1.5,0.5]` | `[78,78]` | 1 |
| 1 | 1 | `[2,2,1]` | `[108,72]` | 2 |

Require the clip, no import warnings, exact clocks, joint and posed bounds,
nonblank opaque-background comparisons, changed pixels away from all
viewport borders, and the expected named Ribbon node and geometric
triangle hit at the stated non-background pixel (not alpha-selection).
Every preflight frame has a distinct RGBA SHA-256. Image hashes are derived
from the *current* checked package, not frozen to prior renderer bytes.
No camera refit, resize, random data, simulation tick or implicit time
advance occurs during the workload.

Warm up with precisely two unmeasured cycles of 0, 0.5, 1. Reject if any
returned frame differs from its preflight hash or its clock is wrong.
Then use five trials, each containing ten identical three-pose cycles
(30 pose seeks and 30 CPU renders per trial, 150 measured calls of each
kind across the report). Immediately verify the hash of *every* frame
against its preflight pose, not just the last frame. At each trial end also
recheck terminal clock, joint, bounds, changed extent and pixel pick, and
retain the terminal hash. A failure anywhere aborts without publishing
clock samples. Memory and validation calls take place outside measured
API intervals. In particular, no PNG encoding, export, pick query, input
preparation or validation is included in the timed steady calls.

## Timing and memory interpretation

`phasesMs` contains separate wall-clock durations for dynamic SDK import,
WASM file read, synchronous WASM initialization, engine construction,
initial camera setup, first empty render, GLB load, clip setup plus fixed
camera fit, first seek to pose zero and first **asset** CPU render. This
is not a single number for startup. Cold means first module evaluation,
WASM initialization and scene setup in a fresh Node process, not a cold
disk/cache or isolated CPU. The provenance/inventory/receipt checks read
wrapper/glue bytes before import, allocate memory and can warm OS caches.
The first asset render comes after allocating an empty framebuffer; the
empty render is separately reported. Cold phase samples are retained only
if the complete correctness protocol passes.

Each `trial` stores all raw `poseSeekMs` and `renderCpuMs` samples in the
same cyclic pose order, the verified frame count and terminal RGBA hash.
The overall steady summary reports separate medians of both operation
streams. `renderCpu()` includes the public API's synchronous traversal,
software rasterization and returned RGBA byte copy; `model.time = t`
measures the public pose setter. The renderer may also perform pose work
while drawing; neither is a pure internal kernel timing. Hashing and
other verification between calls may affect caches and GC. This is a
call-latency sample protocol, not uninterrupted throughput or FPS. Do
not sum or compare the medians as if they measured an animation frame
budget or another engine's equivalent work. No timing threshold, speedup
or hardware ranking is asserted. For comparisons, use the same exact
fixture, output quality, package pin, Node version and controlled machine;
record load/frequency policy and repeat complete fresh-process runs.

`memory` captures unmodified numeric byte counts from
`process.memoryUsage()` (`rss`, `heapTotal`, `heapUsed`, `external`,
`arrayBuffers`) and the actual asset module's
`wasm_memory().buffer.byteLength`. Linear memory is `null` before
initialization, not measured as zero. Samples are taken before/after SDK
import, after initialization, construction, load, first asset render,
preflight, warm-up, every trial and successful engine disposal. These are
point-in-time **whole-process** metrics, including the host, receipt and
harness, compiled module, buffers and runtime overhead. Some metrics
overlap; sampling is not a peak or an allocation attribution, and GC,
allocator caching and OS accounting are not controlled. WebAssembly
linear memory capacity is not live allocations or GPU residency and may
remain at its high-water mark after disposal. Do not infer that a
nondecreasing capacity/RSS implies a leak, or that any value measures
VRAM. No GPU-memory instrumentation is involved.

## Protocol-only tests and evidence status

```sh
node --test scripts/test_benchmark_ribbon.mjs
```

These tests use injected synthetic pixel/scene data, a logical clock and
standard `WebAssembly.Memory` only to exercise the harness. They cover
phase boundaries, exact counts and hashes, incorrect input receipt/module,
blank/clipped/duplicate frames, wrong lift/bounds/triangle/node/hit,
nondeterministic warm-up/steady frames, failure cleanup and memory
capacity changes. These are **not** actual Tria renders, timing samples,
installed-package benchmark evidence or GPU validation. The subsequent
[independent R30 installed CPU measurement](evidence/r31-r30-installed-ribbon-cpu/README.md)
records one actual host/workload with full pose and timed-frame verification.
It is a descriptive baseline, not a measured R31 result or a speedup.
A future paired release comparison requires identical fixture, camera,
quality and matching actual host/toolchain conditions with alternating
fresh processes; independent run medians are distinct from consecutive
frame samples.
