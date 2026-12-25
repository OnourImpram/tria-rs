# Studio visual evidence waits for real GPU work

A successful Studio submission serial does not mean GPU work has completed.
The local real WebGPU gallery showed a short two-animation-frame wait
(approximately 26 ms) while another fresh software-rendered gallery frame
required approximately 1.3 s to fence; an HTTP-origin frame required 2.0 s.

The Playwright Studio capture gate now obtains the native queue for the actual
configured WebGPU canvas and waits for its submitted work, with a 30-second
bounded timeout. A successfully configured device is observed via a WeakMap
for browsers without `GPUCanvasContext.getConfiguration()`. This is a
test-only hook installed before page navigation, not a production animation
change, and does not fence every frame. The pinned wgpu 24 browser queue
callback is not implemented, so the test deliberately uses the browser
`GPUQueue.onSubmittedWorkDone()` Promise. WebGL2 evidence uses the canvas's
live context and `finish()`.

Before and after composition and the screenshot, the accepted backend, scene,
visibility and exact fenced frame serial must remain valid. The existing
bounded fresh-capture retries, real composited screenshots, blank/localized
image thresholds and previously accepted image-hash rejection remain in force.
Capture records now include GPU fence duration and kind, canvas state, and the
dominant exact sampled RGB value to make a future uniform capture diagnosable.

**Do not substitute canvas readback for composited screenshots.** On a working
local WebGPU profile, reading the canvas synchronously within a submitted
frame showed 2,814 sampled colors. Reading it again after presentation showed
only transparent black, while the actual composited screenshot retained 2,786
colors. A direct post-presentation readback can invalidate a real picture's
evidence rather than preserve it.

## Controls

```sh
node --test scripts/test_browser_evidence.cjs
node scripts/test_studio_capture.cjs
# Optional actual software Vulkan + ANGLE WebGL2 queue controls, on Linux:
node scripts/test_studio_native_fence.cjs
```

The delayed-fence fixture publishes a successful submission marker while its
pixels are still blank, then completes the picture asynchronously. It must pass
the first capture only after the requested fence resolves. Changed serial and
timeout controls must reject. All existing transient/persistent blank and
duplicate-image controls remain strict.

Actual local native red-canvas controls passed both the current configured
device lookup and the simulated absence of that API (observed configure
fallback), plus WebGL2. See the [diagnostic record](evidence/studio_fence_r8.json).
The hosted Chrome 151/WebKit failures were not reproduced on local Chromium
156, so these readiness and diagnostic improvements are not evidence that the
hosted compositor issues are resolved; the hosted visual suite must still pass.
