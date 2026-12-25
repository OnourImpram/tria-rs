# Studio browser GPU failure diagnostics

R25 hosted Apple graphics (run 51580640380, job 159421541686, head
a7d18109323191fd00c9b673829809d81fe67489) failed on the eighth Studio
scene, Live Shader Graph (zero-based index 7), after selecting preset6
displaced_waves and confirming VERT+FRAG metadata. The error observed a
backend change from WebGPU 4× MSAA to CPU Rust/WASM. The original
artifact did not preserve a native loss or backend error reason. Studio
renderFrame catches any thrown gpu.draw exception, not only device loss,
frees the GPU and selects CPU. No Apple cause or repair is established.

The existing test-only configure observer and fence already see the
configured native GPUDevice. Attach passive uncapturederror and lost
observers once per device. No new device, queue operation, context
acquisition, error scope or configuration. Do not cancel the event.
Record native loss reason verbatim; a destroyed reason can be app
cleanup after an earlier fault. The event ring is bounded at64 with
first native error and loss preserved; text is control-character
sanitized and length bounded. Observe UI notices as they change and
snapshot even if hidden or replaced.

A failed Studio gate writes studio-failure-diagnostics.json before
intentional browser.close(), with artifact SHA, requested scene,
rendered scene/serial, backend, preset, stage, notice and native event
order. Snapshot timeout2.5s; diagnostics must never replace the
original failing assertion or permit fallback/blank/stale acceptance.

## Evidence and reconstruction status

Before the cloud workspace was lost, the isolated original diagnostic
change passed pure controls and actual Chromium156.0.8078.79 software
WebGPU configured/getter-absent and WebGL2: 3/3 exact fenced red
center [255,0,0,255]. Each actual WebGPU device ID1 recorded native
GPUValidationError for incompatible MAP_READ|VERTEX buffer, uncaptured
event defaultPrevented false, then explicit destroy reason destroyed
and message Device was destroyed. GL2 observed no WebGPU device.
The initial usage0/no-flush standalone negative timed out; the
corrected test confirmed a native scoped validation rejection and
flushed only its isolated negative operation. That initial timeout was
not a product failure. Original raw logs lost; these are prior observed
results, not rebuilt raw logs. The native test must be rerun after
reconstruction.

Original actual strict GL2 attempt with wrongly inherited explicit
Mesa ICD failed startup to CPU, producing the diagnostic file before
teardown and preserving the original Wrong backend at scene0 assertion.
The UI notice was:
GPU unavailable; running real Rust/WASM CPU renderer. surface creation
failed: Failed to create surface for any enabled backend: {Gl:
InstanceError { message: "canvas.getContext() returned null; webgl2 not
available or canvas already in use", source: None }}.
GPU hidden, CPU scene0 serial1 visible, no WebGPU device. This was a
configuration negative control, not product regression. Correct default
GL2 environment removed forced ICD and passed all10 scenes; its
surviving report is archived separately.

Controls to repeat after reconstruction:
- node --test scripts/test_studio_gpu_diagnostics.cjs scripts/test_browser_evidence.cjs
- node scripts/test_studio_native_fence.cjs (with actual configured profiles)
- strict full Studio browser smoke, maintaining all existing assertions.

These are reconstructed source/test edits after cloud reset, not the
original commit bytes. No production change or hosted rerun is claimed.
