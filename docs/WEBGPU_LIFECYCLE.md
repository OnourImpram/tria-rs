# Browser WebGPU: presentation and recovery

A successful adapter request or buffer write does not prove that a browser can present to
a canvas. Start with a **real canvas** and wait for the submitted GPU work to complete.
Only then run the engine on the same browser profile. The test below forces WebGPU: a
WebGL2 fallback is not counted as a pass.

## Run

From a checkout, build the SDK with its compatible TypeScript compiler and make Playwright
and Chromium available. Point `CHROME_BIN` at an existing Chromium executable if you
are not using a Playwright-managed browser.

```sh
tsc -p packages/tria-web
node scripts/verify-webgpu-lifecycle.cjs
# Short run: native presentation preflight, then the late-restoration regression.
node scripts/verify-webgpu-lifecycle.cjs handover
```

The script only serves the local SDK over loopback. If it cannot present with plain
JavaScript it exits nonzero **before** importing Tria. It also exits nonzero for an engine
or callback failure. Each case has a fresh browser context; results are JSON lines.

| Case | Evidence required |
| --- | --- |
| raw | 70 native canvas clears with presentable textures, each submitted, fenced and followed by an animation frame. No Tria involved. |
| manual | Destroy the actual 4× MSAA renderer device, observe `device_lost`, restore to a different device and draw the same sphere. |
| auto | Same with default automatic recovery at 1×; ordered callbacks and 65 extra fenced frames after restoration. |
| budget | Lose four consecutive devices: three automatic restorations, a fourth loss requiring explicit restoration, then a fenced frame. |
| churn | Four create/draw/free cycles on one canvas; use-after-free reports `freed`, and a second `free()` is harmless. |
| handover | A loses its device. Delay its replacement request, free A, then open and draw with B on the same canvas. Complete A's request. A must reject as freed without ever replacing B's configured device; B must keep drawing. |

The handover test gates a single real `requestDevice` promise to reproduce the legal
ordering deterministically. Rendering, disposal, devices and canvas configuration remain
real. It explicitly compares the configured device before checking two more fenced draws.

## Headless Linux profile

The `linux-vulkan` profile adds `--use-angle=vulkan --enable-features=Vulkan
--use-vulkan=swiftshader --disable-vulkan-surface` to Chromium's WebGPU and SwiftShader
test flags. In our headless environment, Chromium **also needed an installed Vulkan ICD**
for this combination to present successfully. We used a Mesa lavapipe ICD pointing to its
actual installed driver library and an existing private XDG runtime directory. When these
are not discoverable automatically, set the paths for your own installation:

```sh
export CHROME_BIN=/path/to/chromium-headless-shell
export VK_ICD_FILENAMES=/path/to/working-lavapipe-icd.json
export XDG_RUNTIME_DIR=/path/to/your/private-runtime-dir
TRIA_GPU_PROFILE=linux-vulkan node scripts/verify-webgpu-lifecycle.cjs
```

For diagnosis, compare `TRIA_GPU_PROFILE=angle-swiftshader` or `default` with the
`raw` case alone. The former uses the SwiftShader ANGLE compositor and the latter adds
no special compositor switches. An environment where both pass is fine. Chromium
156.0.8078.79 on the audited host lost the native device on the first swapchain submission
under the ANGLE-only profile. Browser diagnostics reported
`Could not find SharedImageBackingFactory`; the promise rejected with
`A valid external Instance reference no longer exists.` The Vulkan profile with the
configured ICD passed. A raw failure is not a reason to rewrite engine ownership.

These are software-rendered Chromium results, not evidence for hardware drivers, Safari,
Firefox, browser workers, WebGL2 or performance. Keep screenshot/pixel checks separate:
a returned draw count proves neither GPU completion nor visibly correct pixels.

## Ownership rule

A pending WebGPU restore may resolve after its renderer was freed. On R4, the late raw
renderer configured the canvas *before* JavaScript could reject it as freed, replacing
the new live owner's device. Its replacement then produced a cross-device texture
validation error. The wrapper now opens the replacement suspended (zero dimensions),
checks the owner, and only then applies the latest requested size and binds the canvas.
A late or failed candidate is released. Ordinary initial opens and WebGL2's
browser-managed context restoration are unchanged.

The [R4/R5 control results](evidence/webgpu_lifecycle_r5.json) record the baseline failure, fixed cases and native-only negative control.

## Contexts without the optional configuration getter

The device's real `GPUDevice.lost` promise drives loss detection. A browser can
support WebGPU without exposing `GPUCanvasContext.getConfiguration()`. The old
renderer silently skipped detection in that case. The [actual Chromium
compatibility baseline](evidence/webgpu_loss_observer_baseline.json) masked
only that optional getter before opening the SDK; real `configure`, GPU work,
`device.destroy`, native `device.lost`, and visible screenshot capture remained
in use. This is not a claim about a specific Safari or other browser version.

All four baseline cases initially produced the same fenced, visible 96×96 red
sphere (192 covered red pixels, 528 triangles). Both unmasked manual and auto
controls observed the real loss, emitted `lost:device_lost` then `restored`,
configured a different native device, and produced the same complete RGBA
image after a new fence. Both getter-absent cases instead reported successful
528-triangle draws repeatedly, remained `ready`, emitted no callbacks, and
still had the destroyed native device configured. Explicit `restore()` in the
masked manual case returned success without changing the device. No lost-device
frame is accepted as visible evidence just because draw statistics returned.

The fallback observes the actual device in the first nonzero configuration on
**that native context instance only**, preserving the ordinary getter path. A
one-shot own-property observer saves the existing descriptor, restores it (or
removes its temporary own property) before invoking the original native
`configure` with the correct receiver and unchanged config, and captures the
actual device's `lost` promise after native configuration succeeds. The guard
also restores the descriptor if configuration never invokes it. It does not
replace the prototype, hook other canvases, use a global async intercept, or
recreate the observer on ordinary animation frames or later resizes. A zero-size
staged replacement performs no configuration or observer mutation until an
owner is accepted. The same weak-state loss listener handles both paths.

The fallback explicitly rejects a context whose method cannot be reversibly
observed or whose real native loss promise cannot be obtained, rather than
claiming a ready but unobservable device. This avoids relying on the pinned
wgpu 24 browser loss callback, whose implementation attaches a JavaScript
`Closure` and drops its Rust owner. Native and WebGL2 paths are unaffected.

```sh
# Actual Chromium compatibility gate after generating the Web WASM and TypeScript.
node scripts/verify-webgpu-loss-observer.cjs \
  --compare docs/evidence/webgpu_loss_observer_baseline.json
# Replay the defect in an isolated pre-fix SDK build:
TRIA_PACKAGE_DIR=/path/to/r11/packages/tria-web \
  node scripts/verify-webgpu-loss-observer.cjs --baseline
```

The follow-up gate requires the real native loss/draw/fence controls,
full-screenshot parity on restored devices, exact original own descriptor
restoration and unchanged prototype, a locked non-configurable/non-writable
own-method negative control with retryable typed `gpu_error`, OffscreenCanvas,
separate live canvases and zero-size suspension, and the delayed same-canvas
owner handover. The [WASM static typecheck](evidence/webgpu_loss_observer_static_r18.json)
passes with existing dependency metadata and no code generation. The separate
[regenerated integrated browser evidence](evidence/webgpu_loss_observer_integrated_r18_21.json)
passes all nine actual Chromium 156 software-WebGPU cases: six real
loss/recovery configurations restore identical 192-red-pixel full RGBA images;
locked descriptors reject twice without native configuration, and independent
canvases plus delayed owner handover retain the correct device. This verifies
the compatibility simulation, not a physical mobile or specific Safari device.

A separate [preconfiguration loss diagnostic](evidence/webgpu_preconfigure_loss_integrated_r20.json)
ran six actual configured/first-zero-size loss cases, present/absent getter and
manual/automatic restoration. All ultimately configured a different real device
and reproduced the fenced visible image, with no sustained false-ready state.
The immediate same-JavaScript-turn resize/draw may still return draw statistics
before the already-resolved loss promise's listener executes; those statistics
are not a GPU-completion or visible-rendering claim. No production change was
justified by this diagnostic.
