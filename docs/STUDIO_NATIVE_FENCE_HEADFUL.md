# Native lifecycle control: explicit headed WebGPU presentation

The dedicated exact passive trace validation run51591215174 at
a7babd932d6ecc846432a360ef4ae23d1cfaa5e1, Linux native-controls
job159456764773, passed the new pure diagnostic control but failed the
first actual red screenshot at scripts/test_studio_native_fence.cjs:17:
actual [255,255,255,255], expected [255,0,0,255]. Host was Chrome
Headless Shell151.0.7922.34 (Playwright revision1234) with installed
Mesa lavapipe ICD. The genuine native queue fence preceded the actual
screenshot. The failure was BEFORE deliberate invalid buffer, destroy,
and unconfigure controls. It is not actual evidence of native trace
success or failure, and not a diagnosed product bug. Preserve the
strict assertion; do not accept white, infer underlying cause, or
substitute GPU readback.

Job:
https://github.com/OnourImpram/tria-rs/actions/runs/51591215174/job/159456764773
Artifact17770785346:
https://github.com/OnourImpram/tria-rs/actions/runs/51591215174/artifacts/17770785346
933 bytes, SHA-256
11bd8a34c4b01ebc616eec649bf1040fa770aa5d1aba78c37ad6914690ae210e.
Selected decoded job-log lines (pure pass, white failure, artifact
finalization, only two timestamp-only blank line trailing spaces removed)
are retained at
evidence/r28-native-fence-hosted-headless-failure-job159456764773.log.
Original unmodified selected lines in the durable checkpoint have SHA-256
9e3e03b789fc817771751471f58efc42c2884f4942ecf1f107b5f89982b0dd0f.

Prior hosted WebGPU screenshot paths used the explicit full Chromium,
headed Xvfb software-Vulkan profile successfully. Reuse that already
implemented launch helper only for the two standalone WebGPU controls
when explicitly selected. The WebGL2 control keeps the original
headless ANGLE SwiftShader arguments. Default native control behavior
remains unchanged. The selector rejects unknown profile, wrong platform,
absent DISPLAY/ICD, CHROME_BIN override or wrong expected backend and
never retries/falls back. Actual pixel must remain exactly red before
the subsequent controlled native validation/destroy/unconfigure test.
Optional evidence directory saves the original screenshot bytes, with
actual sampled pixel and selected launch profile printed before any
assertion (including a failure).

## Separate one-job correction, not a rerun of the prior failed path

On hosted Ubuntu24.04, install mesa-vulkan-drivers, libgl1-mesa-dri,
xvfb and xauth; install Playwright1.62.1 and its full Chromium browser
with dependencies, exactly as the proven hosted profile. Discover actual
lavapipe ICD using find (no hardcoded platform filename), require its
existence. Example scope for this standalone control:

    export TRIA_NATIVE_FENCE_WEBGPU_PROFILE=software-vulkan-headful
    export TRIA_EXPECT_BACKEND=WebGPU
    export TRIA_VULKAN_ICD="$icd" VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
    export TRIA_NATIVE_FENCE_EVIDENCE_DIR=dist/lifecycle-native
    unset CHROME_BIN
    xvfb-run -a -s "-screen 0 1600x1000x24" node scripts/test_studio_native_fence.cjs

Retain XDG_RUNTIME_DIR and actual driver metadata, pure controls and
artifact upload on failure. Log every actual control's browser version,
headless/headed mode and flags. On temporary workflow-only branches
where the original regular CI file is disabled, run the focused native
launcher unit tests with Node's test-name-pattern native lifecycle
rather than unrelated workflow-text assertions.

On the isolated complete trace source, pure Node tests (browser-launch,
browser-evidence and diagnostic controls) passed 15/15 after this
selector change, with no browser or compiler invoked locally.
Actual separate corrected hosted job159462008532/run51592790826
succeeded on exact temporary source7e097aa05453af6cc2bc9a38051c5cc981d84ede.
Actual Chrome151.0.7922.34 configured/getter-absent WebGPU headed X11
and legacy headless GL2 each exact red [255,0,0,255]. Both WebGPU
controls observed explicit destroy-call4/returned5 then native loss6
(device1, reason destroyed, original message Device was destroyed.),
unconfigure-call7/returned8 and real unconsumed validation error3.
GL2 no WebGPU device. Native artifact17771570637 raw SHA-256
521f8052fcac9ea87adf3d354016f961ddaf83af54655e5a1445affc4d2859d3;
all three original PNGs independently decoded exact center red.
Raw result evidence/r28-lifecycle-native-headful-actual.json and full
verification evidence/r28-lifecycle-actual-verification.json.

This is only a presentation-profile correction to the standalone test,
not a renderer fix or a claim about the Apple device-loss cause. Test
scripts match exact hosted native source bytes. No user-facing runtime
behavior or performance change; no actual R28 integrated rerun in this
test-only evidence follow-up.
