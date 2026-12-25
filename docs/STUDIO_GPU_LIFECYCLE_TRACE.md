# Apple Studio WebGPU loss: exact observations and passive JS call trace

## Hosted evidence, not a causal claim

R27 temporary hosted run 51587941569, Apple job 159445880884, artifact
17768912157 (artifact ZIP SHA-256
1977b86df3008a79e5a6c14bc848012954b99a8fe198c02504ff36183a1a6c37)
reported an actual WebGPU loss and strict CPU backend rejection. Exact
selected decoded job-log lines were independently fetched from GitHub
and preserved in evidence/r27-apple-device-loss-job159445880884.log.
Job: https://github.com/OnourImpram/tria-rs/actions/runs/51587941569/job/159445880884
Host macOS 26.7.3 build25G342, macos-26-arm64 image20261215.0569.1,
Playwright WebKit26.5 revision2336, default headless, native Apple
Paravirtual Metal. Studio artifact SHA-256
6287ec79daba9a55905334c18404b785a57a75341244f019f4228aa8a0b2f612.

The R27 fixed splat region witness rejected the first stale index6
capture, old physics PNG SHA852a276847226b2e802aa377ae20b58c2d6fd2c2bfe2beb7feb3d36b438a4fdb,
both regions0/24, and the strict retry subsequently progressed to index7.
This is real hosted evidence of the narrower visual guard; not a fix
for device loss.

Chronology from the actual before-cleanup diagnostic:
- ms8904 and9150: two successful configure events on same device1
  (initial canvas800×600, physical993×784 respectively).
- ms20020, firstLoss event4: native reason destroyed, message empty;
  visible GPU scene index7 serial23, Live Shader Graph, engine auto,
  preset0, FRAG, no notice, no first uncaptured error.
- ms20104, notice event5: preset6, VERT+FRAG, engine cpu, GPU frame
  error: graphics device lost: browser WebGPU device unavailable.
- Failure snapshot: strict assertion CPU Rust/WASM vs WebGPU4×MSAA,
  CPU scene7 serial24 visible and GPU serial23 hidden. No cleanup has
  been performed by the smoke harness at snapshot time.

The loss precedes the observed preset6 request/fallback. A reported
native destroyed reason does NOT by itself establish an explicit JS
GPUDevice.destroy call, a renderer bug, a driver crash, or a specific
native backend fault. No actual hosted OS/GPU-process crash log has
yet established that causal route.

## Exact source trace

Tria R27 verified candidate b8f4f6aac2f30287ff8eed69f4b8f1c555fe9291,
tree8e706af9347aa58928e3bb48d53966e642279309:
- apps/studio/index.html selectScene lines666–679 replaces only the
  CPU Studio instance, calls old Studio.free, then syncs UI. The
  lexical GpuCanvas is separate and remains live.
- renderFrame lines819–832 calls gpu.draw and frees GPU only in the
  catch, then selects CPU, signals notice. Other explicit GpuCanvas
  free sites correspond to rebuild, stale async creation or context loss,
  not the ordinary scene switch.
- apps/studio/src/browser.rs GpuCanvas lines404–501 owns Presenter,
  has no custom Drop that invokes device.destroy. Renderer retains
  Device, Queue, Adapter and Instance. crates/tria-wasm/src/gpu.rs
  GpuRenderer Drop explicitly destroys a non-GL device, but that is
  the separate package SDK wrapper, not Studio's GpuCanvas.
- crates/tria-wgpu/src/gpu.rs native set_device_lost_callback is not
  compiled for wasm. Browser watches actual configured device.lost
  directly with a weak Rust fault state (lines392–400 and462–495).
  Empty native message maps to browser WebGPU device unavailable.
  Presenter::render at187–216 checks faults before acquiring surface.
- Exact wgpu24.0.5 upstream browser backend WebDevice explicit destroy
  separately delegates to the native method; WebDevice, ContextWebGpu,
  WebQueue, WebShaderModule, WebTexture, WebBuffer, WebRenderPipeline
  and WebSurface Drop do not call native destroy. API Device is Clone.
  Source:
  https://github.com/gfx-rs/wgpu/blob/v24.0.5/wgpu/src/backend/webgpu.rs#L2423-L2431
  https://github.com/gfx-rs/wgpu/blob/v24.0.5/wgpu/src/api/device.rs#L17-L20
  https://github.com/gfx-rs/wgpu/blob/v24.0.5/wgpu/src/api/device.rs#L403-L405

## Why the reported WebKit lost reason is ambiguous

Playwright1.62.1 pins WebKit revision2336 and browserVersion26.5 in
https://github.com/microsoft/playwright/blob/v1.62.1/packages/playwright-core/browsers.json.
The official UPSTREAM_CONFIG.sh pins WebKit base commit
343e13bf22dca9d0ec227801419aab0f9001a32f:
https://github.com/microsoft/playwright/blob/v1.62.1/browser_patches/webkit/UPSTREAM_CONFIG.sh.
The following is read-only inspection at that upstream base, not an
equivalence proof of every Playwright patch or the runner's built binary.

1. WebCore GPUDevice::lost caches the promise after the first call and
   maps native reason to GPUDeviceLostInfo with an empty message. This
   explains why the observed empty message does not classify the fault.
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebCore/Modules/WebGPU/GPUDevice.cpp#L146-L160
   GPUCanvasContextCocoa stores Ref<GPUDevice> in its configuration and
   getConfiguration returns this same device, not a new one per query.
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebCore/html/canvas/GPUCanvasContextCocoa.h#L91-L111
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebCore/html/canvas/GPUCanvasContextCocoa.mm#L501-L516

2. Concrete browser IPC-cancellation route: the ResolveDeviceLostPromise
   asynchronous IPC reply contains DeviceLostReason. RemoteDeviceProxy
   forwards that enum to the pending JS promise. DeviceLostReason is
   value-initialized as Destroyed (first enum member). Generic IPC reply
   cancellation with invalid/null decoder constructs default reply
   arguments (including that enum); Connection invalidation/destructor
   cancels pending asynchronous replies with null decoder. Thus internal
   GPU-process connection cancellation can surface destroyed without
   JS GPUDevice.destroy.
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/GPUProcess/graphics/WebGPU/RemoteDevice.messages.in#L52
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/WebProcess/GPU/graphics/WebGPU/RemoteDeviceProxy.cpp#L458-L464
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebCore/Modules/WebGPU/InternalAPI/WebGPUDeviceLostReason.h#L32-L35
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/Platform/IPC/Connection.h#L207-L209
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/Platform/IPC/Connection.h#L991-L1003
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/Platform/IPC/Connection.h#L1093-L1103
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/Platform/IPC/Connection.cpp#L519-L535
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebKit/Platform/IPC/Connection.cpp#L1628-L1646

3. Other native routes: internal WebGPU Device destructor and replacing
   or clearing its loss callback can invoke Destroyed; DeviceImpl
   destructor clears callbacks. Queue's internal created-but-uncommitted
   Metal command-buffer cap1000 also directly loses with Destroyed.
   We have no count evidence of this cap in the actual ~23-render
   Studio session and must not invent that diagnosis.
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebGPU/WebGPU/Device.mm#L367-L375
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebGPU/WebGPU/Device.mm#L629-L638
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebCore/Modules/WebGPU/Implementation/WebGPUDeviceImpl.cpp#L88-L92
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebGPU/WebGPU/Queue.mm#L139-L150

4. Some fatal Metal completion failures take a WebKit GPU-process
   termination path; other failed completions may invoke a submitted-work
   completion callback before device loss. The queue fence is required
   but it is not a proof the process never failed after submission and
   cannot substitute for strict actual visual capture.
   https://github.com/WebKit/WebKit/blob/343e13bf22dca9d0ec227801419aab0f9001a32f/Source/WebGPU/WebGPU/Queue.mm#L296-L337

These routes motivate observing application-level lifecycle invocations,
not ignoring native losses or changing renderer ownership. A successful
Studio frame at serial23 and reason destroyed do not prove an explicit
call or select one internal route.

## Passive diagnostic addition

Only test scripts are changed. The existing test-only configure observer
now records configure invocation before native delegation and successful
configure afterward, and passively traces native JS GPUDevice.destroy
and GPUCanvasContext.unconfigure. The latter records before and after
native delegation without changing the existing canvas-to-device fallback
map. After initial Studio boot, the two wasm-bindgen GpuCanvas.free and
Studio.free JS prototype functions are traced before scene interaction.
Wrappers preserve native receiver, all arguments, descriptor flags,
return value and thrown object. No new GPU request, configure, command,
fence, error scope, lost listener, or strong device/Studio instance
retention. WeakMap IDs for contexts and the existing observed device
IDs; stack text trimmed/sanitized and bounded to1024 chars. Record first
attempt per finite call kind plus counts (durable beyond ring eviction),
before/after markers, current scene/preset/serial/engine and hook
availability. A pre-call marker is an attempt, not proof the native
operation succeeded. A returned marker is not driver-level confirmation.

Uninstalled/unavailable/failed hooks are explicitly recorded. Even an
installed hook can only observe calls via that JS method, not WebKit
C++ internal calls, untracked receiver wrappers, direct wasm export
finalization, or code bypassing the method. No new retention to pin devices
or change lifecycle initially. Extra instrumentation can change timing;
a pass alone is not proof of repair. Preserve existing failure on loss,
backend change, blank/stale pixels, invalid scene, or fence timeout.

Local pure Node controls 6/6 on exact R27 candidate; combined
launcher/observer/scorer controls 15/15. This follow-up changes test
scripts only (Playwright init hook, no runtime Studio HTML or package
source), so no user-facing renderer performance penalty.
  node --test scripts/test_browser_launch.cjs scripts/test_studio_gpu_diagnostics.cjs scripts/test_browser_evidence.cjs
The standalone real native control requires actual configured and
getter-absent WebGPU and WebGL2 fenced red pixels first, then a scoped
validation operation plus uncaptured validation and explicit destroy
(unchanged negative operation) and subsequent unconfigure on its own
test canvas. It asserts same device ID, trace index before loss,
hook availability and native unconfigure return. Actual hosted results:

- Run51591215174 Apple job159456764332, exact temp source
  a7babd932d6ecc846432a360ef4ae23d1cfaa5e1, all five hooks installed,
  strict 10/10 actual WebGPU4×MSAA scenes, no errors/external requests.
  Old splat background rejected index6 attempt1 with both regions0/24;
  attempt2 actual splat both24/24, PNG SHA3421d63632dc3369addabe4f24a41f03b2fccfcb354094816e7faf72ac1831fa,
  serial22; next Live Shader Graph accepted serial25. Actual artifact
  17769144254 SHA6236f5284ec993822e18667a2fc269d3c29a4bb2253a85cc640bb1c73e9687dd:
  all ten accepted PNG digests distinct and match raw report; all six
  rejected digests match too. Successful replay is not a captured native
  loss and establishes no prior root cause or renderer repair. Bounded
  OS log in this success includes XPC/CoreAnalytics invalidations and
  IOSurface/shared-memory ownership permission warnings; those also
  happen during positive replay so do not establish prior cause.
- Prior same-run Linux actual control failed hosted headless white
  screenshot before deliberate lifecycle actions; see profile doc.
- Corrected headed job159462008532/run51592790826, exact source
  7e097aa05453af6cc2bc9a38051c5cc981d84ede: pure15/15, actual Chromium
  151.0.7922.34 configured and getter-absent WebGPU headed X11 and
  untouched headless GL2 all exact red [255,0,0,255]. Both WebGPU
  devices ordered native configure-call1/success2, unconsumed
  GPUValidationError3, explicit JS destroy-call4/returned5
  (device1 serial1), native loss6 destroyed, message Device was
  destroyed., unconfigure-call7/returned8. GL2 zero WebGPU
  devices/events. This verifies explicit JS interception on Chrome,
  not a mechanism for prior Apple loss. Artifact17771570637
  SHA521f8052fcac9ea87adf3d354016f961ddaf83af54655e5a1445affc4d2859d3.

Raw reports and independent artifact/PNG verification:
evidence/r28-lifecycle-apple-strict-actual.json,
evidence/r28-lifecycle-native-headful-actual.json and
evidence/r28-lifecycle-actual-verification.json. This source follow-up
is on exact R28 checkpoint1b6b4179; Apple actual replay tested R27
candidate and native standalone uses actual browser APIs, not the
R28 renderer. Full/current integrated browser/native validation
remains separate.
  node scripts/test_studio_native_fence.cjs

If strict Apple loss recurs, compare native firstLoss and pre-call
markers before application cleanup. If no intercepted call preceded
loss, collect separately authorized hosted GPUProcess/Metal crash
diagnostics narrowly scoped to the actual WebKit runner processes and
test fresh preset0 scene7 versus full traversal/splat→scene7. Do not
infer a driver crash, alter the main gate, accept CPU fallback or pin
native objects to hide evidence. Only a demonstrated causal renderer
or browser compatibility defect warrants an actual repair.
