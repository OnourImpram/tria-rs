# R32 actual native WebGL2 first resize before context-lost event

Actual [run 51632806668](https://github.com/OnourImpram/tria-rs/actions/runs/51632806668), job 159596027017, attempt 1 **success**, target status `OBSERVED_NO_HARM`. Exact test-only source `4b548c9bf3250baee599019da06ecc5bbf08e334` / tree `2b1b02fbd96b7c0723f98334ebd53715045188a5`, direct child of final R31 product `48734171d9287bd3a319a27a0b11ced4e0eda9f5` / tree `dd6c26a5e605e3906733bafdc46f22157b8743f3`. Dedicated workflow-only helper `c0952e9af8edc5c558f75a2a617c7e9e969aaa97` / tree `722762dd986557e084b58f7521211784062c3f79` is not part of product source. Script SHA-256 `8dd48b0a36316569f7accbdf031c6a67c32717ade717c19f668b14aa6a1d4911`; unchanged test script in this cumulative evidence source, documentation updated afterward.

## Actual package and host

Reused the independently verified exact R31 fresh original artifact 17785247319, 4,736,461 bytes, SHA-256 `0e045b0a25efdee009e5fa590afc02ab30fee5c5a22fd1a3cdc7d922f030d131`, producing run 51626605558 / job159575322510. 70/69 manifest, 65-file npm archive SHA-256 `4bcca002808e308ab298e2d1d63e8c93c69ba1b219b97fe336de03e86a92d9df`, fresh source binding 208 inputs / 11 outputs, canonical source digest `039b1a6a7048b286c325d6a665342904d5ac47b0d847551797cf6de0ec9d000b`, exact binding SHA-256 `1b7f88750dc5a1bf88a2c1e3163c801a7bce0ea046d4a52d7d34b519be0aa066`. All exact source and original npm/WASM bytes gated; no Rust, WASM or TypeScript rebuild. Playwright 1.62.1, Chromium 151.0.7922.34, explicitly forced headless software WebGL2 (ANGLE SwiftShader), WebGL2 · GLES HDR, no fallback.

## Genuine barrier and actual result

One same JS task called actual `WEBGL_lose_context.loseContext()` followed immediately by native state/readiness check and changed positive 97×65 resize, **before** any actual context-lost event or SDK callback. Observed barrier: `isContextLost()===true`, SDK still ready, native event count 0, SDK callbacks 0; engine/canvas65×65, frame 6. `renderer.resize(97,65)` returned the same renderer without any exception, canvas/desired extent became 97×65, engine remained65×65/frame6, native context still lost, SDK still ready, no event/callback yet. Healthy ordinary resize had independently proved that extent valid.

All 19 selected native canvas/GL instance hooks installed and exact property descriptors restored. The ordinary no-op resize observed no hooked calls. Both healthy ordinary changed resize and first-lost changed resize observed precisely 8 delegated JS entry-point calls, all returning: canvas width and height setters once each; deleteFramebuffer once, bindTexture twice, createFramebuffer once, bindFramebuffer once, framebufferTexture2D once. No dropped records, no exceptions. This is evidence of calls made to selected JS/native boundary methods, **not** evidence of actual GPU allocation, execution or driver work while lost. The lost path did not immediately mark SDK lost until the browser's genuine event arrived; that was observed and did not cause a harmful outcome.

Actual trusted cancelable `webglcontextlost` was already defaultPrevented by the SDK; subsequent trusted actual contextrestored, manual original backend restore. Intentional lost GL status 37442 (CONTEXT_LOST_WEBGL), no unexpected GL status. Lost render and premature restore returned typed `device_lost`; no after-event resize repair was required. SDK callbacks exactly `lost:device_lost, restored`. No page errors, console warnings/errors, unexpected native diagnostics or faults.

## Independent actual pixel and lifecycle audit

Original provider artifact 17787002785 is preserved once as `hosted-artifact.zip`: 88,659 bytes, SHA-256 `d4e89af78c0d9bf5372c3caa9c0e5197c33de95970f30651932b950be90759a4`. Independent offline audit verified ZIP CRC, all 44 manifest entries /45 files, exact original package input/producing source, hosted receipt and raw first-operation record. All six actual PNGs independently decoded with Pillow to byte-identical GPU RGBA; all 13 raw RGBA files verified (six paired CPU/GPU + lost-state CPU).

- Initial, pre-loss return and final returned65×65 exact CPU/GPU hashes, center RGBA [137,179,179,255].
- Ordinary healthy resized, real restored and independent fresh-reference97×65 exact CPU/GPU hashes, center [211,179,179,255].
- Lost state CPU preserved original projection with no GPU frame or premature engine resize. Original frames0→11 (one lost-state CPU frame); fresh independent engine0→2.
- Exact fresh reference within this actual WebGL2 device/context path, no cross-backend equality requirement.

This actual observed timing path did **not** reproduce user-facing harm. No speculative production fix is justified or included. Existing 53-image R31 visual/recovery evidence is unchanged. This single small manual-loss software Chromium test is not proof of physical GPU, all browsers, every scheduling path, unrelated device faults, workers/Offscreen, automated restoration, repeated loss, large data, BFCache or throughput.

The hosted input/first-operation/receipt and manifest files are copied unchanged from the original ZIP. `independent-audit.py` independently checks the archived bytes, native barrier, physical/telemetry and image relations (requires Pillow + previously verified original fresh R31 package ZIP):

```sh
python independent-audit.py hosted-artifact.zip \
  d4e89af78c0d9bf5372c3caa9c0e5197c33de95970f30651932b950be90759a4 \
  88659 success /path/to/verified-fresh-r31-web.zip
```
