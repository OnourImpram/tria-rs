# Isolated static unlit vertex path: R46 paired software-WebGPU comparison

**Accepted R45 baseline pinned; comparison not executed.** The three explicit
acceptance stoppers in the runner, independent verifier, and workflow are true.
Reference is exact accepted R45 main `020ba61402424fd93626ed010072facc5bca86f6`
(tree `5ca02c3f70776ceb7fa5133a0d73d1a0cde77d20`). All eight owner product
old/new file hashes were independently verified against this accepted baseline
and the restored isolated renderer patch. No benchmark result or general
performance improvement follows from the pure controls. Run this optional
workflow only on a fresh-bound **isolated renderer-only** R46 candidate, not on
a combined R46 feature branch.

The treatment is exactly the eight renderer/test/documentation paths from the
reviewed development object `e31c50643a8fc47aae5f5223e3fcc98d9617438b`
(tree `7460db2c490fcb1aef841423088e58e9b9e65cdc`). The separately hashed
source-scope map pins each old/new byte SHA, required harness additions, required
fresh binding and GPU WASM change, optional generated module outputs, and
metadata only. The runner and independent verifier reconstruct the complete
Git name-status delta and actual product file hashes; unrelated shader/SDK/
physics/asset/site changes invalidate this causal experiment before rendering.
Both exact source-bound revisions are checked in clean tracked roots, and their
unchanged authored scene is compiled in separate private TypeScript output
roots with the same pinned compiler. No native build in the benchmark job.

The same fixed 256/1,024 opaque unlit, untextured authored cube workload,
800 × 600 physical/CSS, 1 sample, DPR1, linear exposure1 and prior disabled
effect flags is unchanged. This time the *native indexed scene entry pair*
changes:

| Variant | Native vertex entry | Native fragment entry |
|---|---|---|
| Accepted R45 | `vs_main` | `fs_unlit_opaque_untextured` |
| Isolated R46 | `vs_unlit_opaque_untextured_static` | `fs_unlit_opaque_untextured_static` |

Each variant must actually issue the same one indexed scene draw, 36 indices
times N instances, one material batch with no shadow draws/textures, and one
nonindexed three-vertex `vs_fullscreen` output draw. The **same actual**
plain post fragment `fs_post_linear_plain_encode` (non-sRGB target) or
`fs_post_linear_plain` (sRGB target) must be observed before and after on both
variants. Native descriptors, not debug labels or inferred shader intent, prove
scene and post entries, HDR intermediate format, output target matching the
actual configured canvas, topology, sample count, native device, and direct
draw tuples. Reject missing/unknown/misrouted pipeline, hidden draw, invalid
sample count, different format, altered post pass, or half-applied VS/FS
treatment. The already proven R45 target-format observer is reused unchanged.

The strict prior visual gates are unchanged: independent authored pixel
probes/coverage/palette, CPU-to-GPU pair thresholds, exact CPU raw/scene bytes
and all cross-variant pre/post GPU RGBA hashes. Actual adapter, format,
feature set, samples, physical/CSS dimensions and configured-device identity
must match or remain stable as appropriate. Exact current browser response
bodies bind to immutable module snapshots; no network beyond the loopback
server during benchmark. The cold first render is separate. Warm ABBA/BAAB
(one render per slot), measured ABBA/BAAB (three renders per slot), 12 measured
passes per route per workload. No pipeline-use observer during steady trials;
restore creation hooks beforehand and independently re-observe postflight.
Record synchronous submit, native queue-fence await and submit-to-fence elapsed
median, nearest-rank p95, min/max, MAD and each block ratio. No publication of
steady timing before **both** workloads pass the pre/post controls. No speed
threshold; a slower candidate is a valid finding. No physical GPU execution,
interactive FPS, cross-host ratio, broad feature parity or general speed claim.

The separate workflow `.github/workflows/tria-static-vertex-ab.yml` uses
ordinary PR/manual trigger, read-only contents, no persisted credentials, exact
event head and exact baseline SHA/tree, pinned Playwright1.62.1 and TypeScript
6.0.2, one unique lvp ICD, CHROME_BIN unset, genuine headed software Vulkan
compositor witness, strict independent raw verification and retained partial
evidence on failure. Expected image inventory: 12 paired PNGs, 12 RGBA buffers,
4 CPU scenes and one report, plus separate compositor control. Existing R44
unlit A/B, R45 post-only A/B, official r188 and dynamic hierarchy workflows
remain unchanged. The dynamic hierarchy is a separate workload, not this
single-treatment experiment.

After staging only the reviewed renderer product/harness and freshly bound
modules against the exact accepted R45 baseline:

```sh
# Use exact clean baseline and candidate. Fetch baseline Git object locally
# into candidate as in the workflow, so the exact delta can be validated.
git fetch --no-tags --depth=1 /exact/r45-main 020ba61402424fd93626ed010072facc5bca86f6
export TRIA_EXPECT_BACKEND=WebGPU TRIA_CHROMIUM_PROFILE=software-vulkan-headful
unset CHROME_BIN
xvfb-run -a -s '-screen 0 1600x1000x24' node scripts/benchmark-tria-static-vertex-ab.mjs --baseline-root /exact/r45-main --candidate-root . --candidate-sha "$(git rev-parse HEAD)" --out dist/tria-static-vertex-ab/paired
python3 -B scripts/verify-tria-static-vertex-ab.py dist/tria-static-vertex-ab/paired /exact/r45-main . "$(git rev-parse HEAD)" dist/tria-static-vertex-ab/independent-receipt.json
```
