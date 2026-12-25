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

## Optional historical pinned Three.js reference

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

## Official released Three.js r188 reference

The official **three@0.188.0** npm release (`REVISION` `188`) is a separate
explicit local input. It is not the historical `188dev` ZIP. Use the already
verified official tarball, with the exact npm SRI, SHA-1, SHA-256 and byte count
listed in [the release input record](R31_OFFICIAL_THREE_RENDERER_LANE.md):

```sh
node scripts/benchmark-render-paths.mjs --quick --sides 16,32 \
  --three-release-archive /path/to/three-0.188.0.tgz \
  --out dist/same-scene/official-r188
```

The two reference options are mutually exclusive. The runner does not download
or install Three.js. Before setup or timing, it verifies the selected local
release archive, serves only its verified flat built modules from loopback,
checks the browser's runtime revision, and compares actual server response
bytes with the browser's received module body bytes. The receipt includes all
actual import paths, sizes and hashes; unexpected or mismatched module
responses fail the requested route. The historical ZIP route remains pinned to
its own revision, archive and `/reference` prefix.

The official reference uses the same unchanged authored cube field, geometry,
camera, dimensions, sample count and colors. Its required linear-to-sRGB
presentation adds one internal fullscreen output triangle. In the first actual
headed run, official r188 reported 3,073 triangles for 3,072 authored ones and
the original count gate correctly stopped, without publishing GPU timings
([actual hosted run 51755808820](https://github.com/OnourImpram/tria-rs/actions/runs/51755808820/job/159999178493)).
The immutable r188 source explains the extra work: the [output pass](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/src/renderers/common/Renderer.js#L2377),
[fullscreen primitive](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/src/renderers/common/QuadMesh.js#L19)
and [counter semantics](https://github.com/mrdoob/three.js/blob/ef8cc6431ec0caea30aa9326dcf5d55d83f77391/src/renderers/common/Info.js#L228).
For the exact pinned release, separate per-render counter deltas now require
one 36-index instanced scene draw and exactly one three-vertex nonindexed
output draw: 3,072+1 or 12,288+1 triangles, two actual draw calls, with authored
geometry/instance counts unchanged. The counter check is independently backed
by actual native WebGPU direct draw arguments on the configured device during
untimed pre/post captures; unknown, indirect, missing or extra draws fail.
The native draw observation is removed before steady samples, which retain
the validated counter deltas without resetting the reference renderer's
cumulative counters or disabling its output color transform. The historical
188dev archive counter contract is unchanged.

All existing actual device,
native fence, independent image and postflight gates remain mandatory. A
failed match publishes no steady timing for the rejected pair. An unavailable
WebGPU renderer cannot be replaced by WebGL2/CPU under a WebGPU label. Report
only measured scope, including the actual surfaced adapter (software or
hardware), browser, workloads and sample counts; no general ranking follows.

Pure comparison/provenance regression tests (no browser or competitor code):

```sh
node --test scripts/test_same_scene_gate.mjs scripts/test_same_scene_official_release.mjs
python3 -B -m unittest discover -s scripts -p test_three_release_renderer_input.py -v
```

The [actual R43 local diagnostic](evidence/r43-three-release-local/README.md)
verified the official module import and both CPU workloads, but the local
headless SwiftShader device failed before visual preflight. A separate direct
WebGPU control reproduced the same native error without either engine. That
run has no comparative GPU timings. Use the separate headed software-Vulkan
workflow for a supported presentation profile; its results must still pass
all strict gates.
