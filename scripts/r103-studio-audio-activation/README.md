# R103 Studio: truthful spatial audio activation, retry and pending ownership

## Narrow actual developer-visible defect

Exact accepted R102 main `ac966eebf065259d76d2672d8a2316fd93d3de56`
(tree `45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096`), Studio source SHA
`2814277201d26a56d9454ba35ad48f1edc72b7c2c7645acc06de6121e58436a0`.
At `apps/studio/index.html:3082-3137`, `audioCtx` is allocated before
asynchronous worklet module setup. A rejected worklet load leaves a context
without a node; a retry skips setup, resumes the context, and falsely publishes
Audio On / streaming while there is no node or PCM pump. The same false success
can occur if a second activation comes while the first module load is held, or
if the native context lacks AudioWorklet support entirely.

This fixture covers only the header spatial-audio activation ownership and
failure recovery. It does not change engine mixing, scene playback, decoder,
rendering, navigation, native scene authoring, import/export, or GPU startup.
It does not test speaker output, device sound quality, physical GPU, sustained
audio performance or clip looping. No auditory perception claim is made.

## Exact old product / actual tests

Old HTML and binding must be the accepted original R102 main Pages producer,
not a fresh build of the old helper or modified HTML. Main run 52941451117,
build job 163908429305, original Pages artifact 18321017237 (inner
artifact.tar, actual studio/index.html) and browser artifact 18320638311
(studio-pages.build.json). Full original SHA/size and complete accepted main
binding/source pins are in old-baseline.json. Its immutable SHA-256 is
e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0.
The actual old test host is a clean direct child of accepted R102 main, with
the five test-only files in this directory. The root may use its single
canonical original producer delivery; no extra browser or WASM build.

Actual browser: Playwright 1.62.1, its exact Chromium 151.0.7922.34, locally
served unchanged bound Studio HTML, desktop 1440x900 and touch mobile 390x844,
forced software CPU/WASM and reduced motion. Real trusted keyboard Enter /
touch activation of the visible existing audio control. The test wraps real
native WebAudio methods before product boot solely to observe successful
native connection/resume/suspend and successful MessagePort.postMessage.
It introduces only these controlled environmental conditions, not rewritten
product code or fake audio output:
- First AudioWorklet.addModule rejection, then genuine retry. Old target:
  false streaming On, exactly one failed module attempt, zero real node
  connection and zero native PCM. Desired: second module attempt succeeds,
  genuine connection and nonzero Rust/WASM f32 sends.
- Hold first real addModule behind a deterministic test barrier, then invoke a
  second genuine activation. Old target: false On while still held, no node or
  PCM. Desired: never publish On during pending worklet initialization; pending
  duplicate is fail-closed and the button stays focusable. Release executes
  the original browser method, then both old and desired must actually connect
  and send PCM.
- Actual AudioContext with controlled unavailable AudioWorklet getter. Old
  target: false streaming On despite capability absent and zero node/PCM.
  Desired: honest Off and explicit audio/unavailable/worklet failure.

Healthy controls in each lane: actual Audio On on a no-emitter preset reports
armed, has a real connected worklet but sends no PCM; actual Scene 05 selection
renders the native scene and posts nonzero PCM, Off suspends the actual context
and stops posts, then resume uses the one existing worklet and posts again.
The preexisting short sine is one-shot; later posts may be zero. This does not
claim sustained audible output. Every actual posted raw frame selected by the
capture is 2048 finite f32 values (8192 bytes, little-endian target), first at
most eight actual successful messages. Independent Python checks finite and
nonzero counts on literal bytes, source closure, trusted event order, preserved
paused authored/scene state, exact raw inventory and terminal classification.
The runtime does not classify unrelated failures or timeouts as old reds.

## Old admission runner

Use the exact original producer paths and clean direct-child test-only host:
```bash
bash scripts/r103-studio-audio-activation/run-old.sh \
  "$TEST_SOURCE" "$ACCEPTED_R102_SOURCE" "$ORIGINAL_PAGES_ROOT" \
  "$ORIGINAL_STUDIO_BINDING" "$FRESH_EVIDENCE"
```
Actual GitHub runner identity comes from GITHUB_SHA, GITHUB_RUN_ID,
GITHUB_RUN_ATTEMPT, GITHUB_JOB. No fabricated local environment identity.
Old browser exit must be exactly 1 (six precise old reds, two healthy),
empty stderr, independent raw guard exactly 0, exact SHA256SUMS. Setup failure
is exit 2 and cannot be admitted. Current test success requires six fixed
target outcomes and identical two healthy scenario contracts, browser exit 0,
same pure guard in desired mode. Current origin must bind same-job actual
candidate fresh build and runner. No product implementation or current build
is authorized by this old fixture.
