# Same scene, two paths

One authored scene, two renderer routes. This is a small reproducible exercise,
not feature parity with an entire engine or a ranking of engines.

## First run

From a checkout with the committed WebAssembly modules:

```sh
(cd packages/tria-web && npm ci && npm run build)
node scripts/benchmark-render-paths.mjs --cpu-only --quick
```

Open `dist/same-scene/cpu-16.png` for 256 cubes. To test the larger CPU-only
workload too, add `--sides 16,64`.
A CPU-only run explicitly reports WebGPU and the reference as **NOT RUN**.
The receipt includes exact RGBA and scene hashes, telemetry, and raw timings.
For the single-frame side-by-side demo, serve the checkout on loopback:

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/packages/tria-web/examples/same-scene.html`. Choose
256, 1,024 or 4,096 cubes. The CPU image remains available if WebGPU cannot
start. The page requests WebGPU only, never labels WebGL2/CPU as WebGPU. It
reports a submitted GPU frame, not a readback test or a timing measurement.

## Browser measurement

Install the repository's pinned Playwright dependency and Chromium according
to the existing browser gate. Run:

```sh
node scripts/benchmark-render-paths.mjs --quick
node scripts/benchmark-render-paths.mjs --sides 16,32 --out dist/same-scene/full
# Explicit stress diagnostic (known strict pairing failure on observed software GPU)
node scripts/benchmark-render-paths.mjs --quick --sides 64 --out dist/same-scene/stress
```

The default is the verified 256-cube first-run workload. The separate 1,024-cube
control also passed on the observed software adapter. The 4,096-cube visual
stress workload did not meet the strict paired controls on that adapter; it is
not a claimed pass. See [actual scoped evidence](evidence/r27-same-scene/README.md).

Quick mode is two warm-up passes and two trials of three measured passes. Full
mode is twenty warm-up passes and five trials of sixty passes per workload.
`CHROME_BIN` and `TRIA_CHROMIUM_PROFILE` use the existing explicit launch
profiles. Default Chromium requests SwiftShader. Actual configured-device info
is recorded when exposed; software adapters aren't hardware GPUs. The runner
uses loopback-only allowlisted files and blocks external network requests.

The same deterministic 8-vertex/12-triangle cube is shared with four opaque
unlit linear RGB colors, identical transforms and perspective camera, black
background, 800×600 physical pixels, one sample, and linear clamped tone mapping
with exposure one. No lights, shadows or post-effects. CPU and GPU metrics are
separate because they measure different completed operations:

- Node `renderCpu()` includes Stage extraction and RGBA byte output, not PNG
  encoding.
- Browser synchronous render-call time includes extraction and submission.
  Start-to-native-device-queue-completion is separate: actual
  `GPUQueue.onSubmittedWorkDone()` on the canvas's configured device. Animation
  frame turnover, compositor and screenshot are outside the timed interval.
- Module initialization, scene construction, renderer setup and first render
  times are separate. A skipped GPU frame fails the requested measurement.
- CPU trial-ending RGBA bytes must hash identically to the first frame. An
  actual fenced browser screenshot is checked with independently projected
  seven interior color probes, nonblank coverage, all four palette bins and
  opaque alpha. Foreground-union mask IoU ≥0.97, mean absolute RGB byte error ≤5,
  and palette/probe per-channel tolerance ≤2, not just a nonblank image.

Raw times, p50/p95/min/max, host/browser metadata, source checkout, built file
hashes, actual PNG and RGBA bytes are preserved in `dist/same-scene`. Requested
path failure exits nonzero. These are serialized fixed-scene latencies, not
interactive FPS, animation throughput, cross-platform speed or a general
CPU-vs-GPU speedup. Shared host load and frequency are uncontrolled.

## Optional pinned Three.js reference

Only if you have the exact authorized archive from
[`three.json`](evidence/three.json), specify the local path:

```sh
node scripts/benchmark-render-paths.mjs --three-archive /path/to/trusted-three.js-dev.zip
```

The runner verifies SHA-256 before extracting the flat built JS modules. It
never downloads an alternative. Without the archive, this route is **NOT RUN**;
a mismatch aborts before executing code. The reference is its actual
`WebGPURenderer`, one opaque `InstancedMesh`, same geometry/transforms/linear
colors, camera and physical size. It must pass the same pixel controls against
both actual Tria routes. Missing build modules or an unavailable backend fail the
requested comparison explicitly. Only a receipt saying `VERIFIED` establishes
execution. Different command packing/batching/caches remain possible, so even
this narrow scene is not a general performance or feature parity claim.
