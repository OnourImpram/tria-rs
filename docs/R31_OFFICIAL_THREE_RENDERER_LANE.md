# Separate official Three.js release renderer comparison lane

> **R43 update:** the local-only official release option is now wired into the
> same-scene runner. See [the current invocation and gate](SAME_SCENE.md#official-released-threejs-r188-reference).
> The R31 preparation and historical observations below are preserved as they
> were at that stage.

The original optional comparator is the historical user-provided ZIP in
[`docs/evidence/three.json`](evidence/three.json): package version
`0.187.0`, runtime revision `188dev`, archive SHA-256
`a0c306829305cd4a2a38dea1e9befb10a5f95314274250894680e3f3005053a7`.
Its existing `--three-archive` route and exact revision/hash requirements
remain unchanged. In the absence of that exact archive it is **NOT RUN**.
The official released npm package is **not** an alternative input to that
route, and its future results must not be relabeled as historical results.

A proposed second, explicitly selected lane is **official-release-r188**.
The existing actual [Three.js GLB interchange witness](THREEJS_GLB_BRIDGE.md)
and its exact R29 packed-package replay used official `three@0.188.0`
(`REVISION` `188`) to export a triangle; neither initialized a Three.js
renderer or a Tria GPU device. Both proved one actual GLB export / installed
CPU import, render and geometric pick, not a renderer comparison. The
R29 replay ZIP (SHA-256
`4aa2df8fd825ea2dd2a88e007ed00b7cd97928eac215025f73e19ebf810bee55`)
reports `PASS`, `browser.renderer: none` and the exact same official archive
SHA-256 as the original [bridge report](evidence/three-glb-bridge/report.json).
The actual archive and its WebGPU renderer modules are not retained in the
current authorized input set. No individual renderer module hash or
renderer import/result was observed. This lane is currently **NOT RUN**.

## Exact input preparation, without rendering

Use only the already pinned official npm archive, available locally through
an explicitly authorized retrieval or supplied file:

| Item | Immutable pin or actual observed identity |
| --- | --- |
| Release | `three@0.188.0`, expected runtime `REVISION` `188` |
| Exact observed archive bytes | 4,490,394 |
| Exact observed archive SHA-256 | `6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9` |
| Official npm SHA-512 SRI | `sha512-GaivmqgAanchd5Jcw3qV2BY6HwWjkJsYDIuG7MHFNAiVFqrJJjgUtZR+wfCNNIfoWb7pFGcI5nywzfeyvCamYg==` |
| Official npm SHA-1 | `879daea3c8c4236dc03ad440dc9cb06702d70b43` |
| Official Git tag | `r188`, tag object `8fdbde6ae66652f1fe0f5017cb3bf19cf41b1c33` |
| Official Git commit/tree | `ef8cc6431ec0caea30aa9326dcf5d55d83f77391` / `82d33590963df3224ce385ce28723865158a741f` |

The archive is pinned independently by the npm SRI, npm SHA-1 and actual
archive SHA-256, not by a mutable version or GitHub-generated ZIP hash.
The helper [`three_release_renderer_input.py`](../scripts/three_release_renderer_input.py)
is provenance-only. It reads the exact local bounded archive bytes once,
checks all pins before parsing, checks the package metadata and WebGPU
export, and inventories the flat built JS modules as immutable byte arrays.
It never extracts arbitrary paths, executes code, installs packages or
creates a browser. It rejects duplicate/case-colliding selected paths,
links and missing/oversized required build members. Its catalog gives each
module's **actual** byte count and SHA-256, including `three.webgpu.js`
and `three.core.js`; no per-module value is guessed. The archive pin
transitively pins the exact selected bytes. No fixed guessed list of the
entrypoint's transitive imports is substituted for observing those actual
requests during a future browser module import.

```sh
# Current absence: NOT RUN, no download
python3 -B scripts/three_release_renderer_input.py
# When the exact local official tarball has been authorized/provided:
python3 -B scripts/three_release_renderer_input.py --archive /path/to/three-0.188.0.tgz
# Pure, synthetic provenance controls only:
python3 -B -m unittest discover -s scripts -p test_three_release_renderer_input.py -v
```

An absent local archive is `NOT RUN`; a supplied wrong archive fails before
module execution. A successful catalog is only `verified-input`, with
`comparisonStatus: NOT RUN` and a null actual runtime revision. The
synthetic tar controls intentionally cannot satisfy the real archive pin.
Actual positive parsing of the pinned renderer archive remains **pending**
until the input is available. The helper's byte catalog and served-receipt
validation are preparation, not an enabled benchmark route.

## Future renderer lane wiring (not done here)

After the final release and explicit measurement approval, introduce a
separate option such as `--three-release-archive /path/to/three-0.188.0.tgz`,
mutually exclusive with `--three-archive`, with a separate evidence
output directory and a comparator identity of `official-release-r188`.
Do not change the existing historical version gate, accept either version
implicitly, or run both in response to one supplied archive. If the
selected reference is absent, record its own `NOT RUN` without fetching,
installing or substituting a newer release. A successful provenance check
authorizes only the exact build snapshot, not a performance result.

The official reference route must serve only the immutable bytes from the
verified snapshot at a separate flat `/reference-release/*.js` loopback
prefix (no npm install, path fallback, alternate build or external fetch).
Observe the actual body path and SHA-256 for every response used by the
renderer module import; match them to the catalog using
`verify_served_modules`. Require successful dynamic import of the official
`three.webgpu.js`, an actual runtime revision exactly `188` (as a string),
and no unexpected/transitive missing module, external request or page error.
The helper's validation is pure: the future browser/server must provide
actual served-byte observations, not retype expected hashes. Pass this
input/identity gate before any official reference scene setup or timing.
Keep the trusted archive digest, module catalog and actual requested module
hashes alongside the measured artifact. This is distinct from the actual
GLTFExporter Git blob pin used by the interchange witness.

Reuse the existing R31 same-scene gate and observer source
(`85ec1b2c8bdbaab02d9173349f5224d2e99ece97`, tree
`75bc000dc644f4cd2eede1005d9bfd1c60fddd7f`, separately verified pure controls),
not a simplified or weakened comparison gate. If module import or observed
actual renderer behavior differs from these requirements, retain the failure
or `NOT COMPARABLE`; do not loosen the published acceptance because of a
version change. The current provenance tests do not claim to exercise that
actual renderer, browser or GPU path.

## Same authored workload and quality

Use the original `workload(side)` from
[`same-scene.mjs`](../packages/tria-web/examples/same-scene.mjs), unchanged:
8 vertices, 36 indices, 12 triangles per cube, deterministic float32
positions/scales, four authored linear colors, perspective camera, opaque
black background at 800×600 physical pixels and DPR 1. Workloads 16² and
32² (256/1,024 cubes) first; 64² (4,096) remains the same strict stress
case. No render-quality reductions, resize, or adaptive work count.

The Tria route uses the original public SDK node instances, unlit
materials, linear tone, exposure 1, one resident mesh, no shadows or
post-effects, explicit WebGPU and sample count 1. The official reference
must build the identical indexed geometry and transforms/colors with
`InstancedMesh` and `MeshBasicMaterial`, opaque, default front-face
culling, depth test/write on, no lights or shadows, no texture or post-
effects. Use the same perspective projection/eye/up/target/near/far,
black clear alpha 1, `WebGPURenderer` with antialias false and alpha false,
pixel ratio 1, `NoToneMapping`, and `SRGBColorSpace`. Validate actual
backend/physical dimensions and used render-pipeline sample count, not
just construction options. Both routes must report the exact submitted
triangle and instance counts; Tria's resident mesh/shadow telemetry and
the official reference's own draw-call counts remain visible. They need
not use the same draw batching or internal algorithms; this is authored
content/output quality parity, not equality of implementation work.

Before any steady measurement for either requested GPU path, require:

- Actual native configured-device queue completion, no fallback, lost
  device, uncaptured error or page error. Collect actual adapter identity
  (vendor, architecture, device, description, fallback flag), matching
  surfaced identity, browser version/launch profile/mode/flags and canvas
  format. Unknown or different identity is not comparable. Actual enabled
  feature sets are retained and must be stable within each route; they
  need not be identical between implementations. Matching surfaced
  identity is not proof of a particular physical GPU or identical features.
- Visible physical **and** CSS canvas 800×600, actual DPR 1, same physical
  decoded screenshot size, actual rendered pipeline samples exactly 1.
  Verify physical dimensions and route device stability throughout trials.
- Native fence and presentation turnovers followed by actual screenshot
  decode, strict nonblank coverage, opaque alpha, palette and interior
  probes; both browser images must pass unchanged CPU pairing and direct
  Tria↔Three pairing: mask IoU at least .97, foreground-union RGB MAE at
  most 5. No software image replacement or stale capture.
- Untimed pre- and post-trial controls; exact same-route decoded RGBA
  SHA-256 between pre/post for this static scene. No first-pass/setup or
  steady clock publication for a failed pair. Preserve rejection evidence
  and separately valid CPU route; do not report a relative timing on a
  rejected or missing reference.

Use the existing alternating trial order and separate phase definitions:
JS module import, Tria WASM initialization (null for Three), scene build,
renderer setup, first submit/fence, then separate synchronous submission,
native fence wait and submit-to-completion raw samples. No CPU-to-GPU
latency ratio, no GPU execution-time attribution, no FPS ranking. Record
actual adapter/OS/browser version, source/WASM/package and renderer module
hashes; distinguish explicitly requested software adapters from hardware.
The two browser renderer devices may coexist; record host concurrency,
frequency/load policy and order rather than generalizing a single run.

The actual R27 4,096-instance strict failure is **not superseded**:
mask IoU `0.9654199600038091` (< .97) and RGB MAE
`6.268998190648509` (> 5) on the recorded software-adapter setup.
Neither a historical Three result nor a fresh official Three renderer result
is available at present. Even if a future authorized official comparison
passes on another package/host, preserve the original failed evidence and
identify the different run and provenance; do not reinterpret it as a pass.
