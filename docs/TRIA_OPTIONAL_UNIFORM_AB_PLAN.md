# Isolated optional uniform uploads: R48 paired software-WebGPU comparison

**Accepted baseline pinned; pair not yet executed.** The three acceptance
stoppers in the runner, independent verifier and workflow are now enabled
against exact accepted R47 main revision
`16ed53518b31250be406da5680cdd9f526a06573` (tree
`9c1ba5f8693c975ee67ea269545d5cc5356db778`). Run only on a fresh-bound
**isolated optional-upload-only** R48 candidate, never the combined R48 feature
branch. The comparator does not build Rust or use old bound binaries.

The separately hashed source-scope map pins the exact three owner files in
patch SHA256 `e701ac13e70bcc44a4900a8f67f0ebb0022ebce05e11abd7f1a6b7f1635be533`,
all seven harness additions, required fresh GPU WASM and binding/stamp, allowed
generated output and metadata paths. The runner and separate Python verifier
each reconstruct the complete Git name-status delta and old/new product file
hashes; unrelated shaders, assets, SDK, physics, cluster or site changes
invalidate this causal pair. Both source-bound revisions are checked in separate
clean tracked roots. A single added native test source makes binding inputs
215→216 with 11 outputs: no public ABI change. The same pinned compiler emits
private distinct dist roots; all emitted SDK files must be identical.

The unchanged authored fixture is the existing 256/1,024 opaque unlit,
untextured cubes, 800 × 600 physical/CSS, DPR1, sample1, linear exposure1 and
disabled effects. Both arms must actually use
`vs_unlit_opaque_untextured_static`/`fs_unlit_opaque_untextured_static` for one
indexed scene draw (36 indices × N instances), and the same
`vs_fullscreen`/`fs_post_linear_plain_encode` (non-sRGB) or
`fs_post_linear_plain` (sRGB) for one three-vertex output draw. Actual native
device, descriptors, HDR intermediate/output targets, samples, draws, shadow
and residency stats are independently checked.

Only around each untimed pre/post capture, an observer on
`GPUQueue.prototype.writeBuffer` and `submit` is scoped to the actual configured
native canvas device/queue. It delegates original arguments once, records the
actual regular GPU buffer label, allocation/usage, byte offset, explicit
source length and data offset, and the actual selected uniform payload bytes,
only after a call succeeds. A single submitted native command must follow the
writes. The before/after configured device must remain identical; both native
method descriptors are restored exactly in finally. Baseline must show the five
specific optional buffers (112,16,96,96,160 bytes) at offset zero, total 480
bytes, whereas candidate must show zero. All native nonoptional write
metadata and actual essential globals/CSM/IBL payloads must match. The guard
checks packed camera/clock, viewport, particle texture bit and SSAO radius
independently. The original native R48 test separately proves nonempty
custom, debug-line, splat, plain/textured/mixed particle and SSAO reactivation
with complete same-device readback; debug/textured routes are not exposed in
this public fixture.

The old strict images/geometry gates are untouched: authored probes, coverage,
palette and CPU pairing plus exact both CPU image/scene bytes and all cross-arm
pre/post GPU RGBA. Native configured device, software adapter, features,
format and 1× sample must match. Exact loopback response bodies match the
private immutable source/emitted module snapshot. Cold diagnostic separate;
warm 2 blocks ABBA then BAAB, one sample per slot; measured 2 blocks ABBA then
BAAB, three samples per slot, **12 steady samples per arm per size**. Queue
hooks are restored before warm and measured intervals; prior pipeline-use
observers only around untimed captures. Existing native fence completion
measurements exclude RAF turnover, focus, compositor and hooks. No steady
timing published until both sizes pass pre/post gates. Separate synchronous
submit, native fence wait and completion median/p95/MAD/min/max/block ratios.
No speed threshold or physical GPU/GPU execution/FPS claim.

A separate **actual local baseline-only diagnostic** on exact PR12 R47 npm
70-member 2,483,866-byte archive SHA256
`5482d489997c520401c18707003c9a48d7819816a4dbe976134305883f831d89`
used Chromium 158.0.8127.0 headless software SwiftShader. The actual configured
queue in four pre/post captures yielded the five unnecessary writes/480 bytes
out of 16 writes/4,352 bytes, exact native static scene and post entries, same
raw images between repeats. This is not the future headed paired benchmark,
does not attest candidate WebGPU behavior, and provides no comparable timing.

The optional workflow uses ordinary PR/manual event, contents-read permission,
no persisted credentials, exact event head and baseline Git tree, pinned
Playwright 1.62.1 and TypeScript 6.0.2, unique lvp ICD, CHROME_BIN unset and
genuine headed software Vulkan compositor control. Immutable retained evidence
includes 12 captured PNG+12 RGBA, four CPU scenes, one report with exact native
write traces and independent receipt; partial failure is retained, no fallback.
Existing R44, R45, official r188 and dynamic comparator workflows are unchanged.

After the exact isolated candidate is freshly bound, reproduce using clean
checkouts of both pinned source revisions:

```sh
git fetch --no-tags --depth=1 /exact/r47-main 16ed53518b31250be406da5680cdd9f526a06573
export TRIA_EXPECT_BACKEND=WebGPU TRIA_CHROMIUM_PROFILE=software-vulkan-headful
unset CHROME_BIN
xvfb-run -a -s '-screen 0 1600x1000x24' node scripts/benchmark-tria-optional-uniform-ab.mjs --baseline-root /exact/r47-main --candidate-root . --candidate-sha "$(git rev-parse HEAD)" --out dist/tria-optional-uniform-ab/paired
python3 -B scripts/verify-tria-optional-uniform-ab.py dist/tria-optional-uniform-ab/paired /exact/r47-main . "$(git rev-parse HEAD)" dist/tria-optional-uniform-ab/independent-receipt.json
```
