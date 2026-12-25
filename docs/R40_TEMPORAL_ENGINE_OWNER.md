# R40: renderer temporal history ownership (test-first)

**Status:** test-only design. No browser or native engine execution yet. The
synthetic JS and independent Python classifiers were exercised without loading
the product. A planned baseline is **not** evidence of a defect. Any missing
native capability, unsupported capture, unobserved sensitivity, or mismatched
fixture must remain inconclusive, not a product failure or a pass.

## Exact starting point

The initial fixture pins accepted R39 commit
`1f5a977e8ba2483683a30eb0477fcaf36140da16` and tree
`66008101d278b87d60c81bd4cd431864d75f2cb4`, the actual fresh producer
04ffe8631f285cbea4fd8d1aba6966dad6e6412f, helper
d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723, run/job
51703811442/159831301524 and artifact17816762699. The 4,969,057-byte archive
SHA256 is 59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d.
Its 65-member installed package has exact tar SHA256
9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7,
fresh 208-input/11-output binding
33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092,
and both original WASM modules. The runner and independent receipt verifier
contain exact matching immutable REFERENCE objects and rehash every installed
package member against the independently pinned producer report.

## Why this seam is worth testing

The same public `GpuRenderer.render(engine)` method accepts two different,
independently live engines from the GPU entry. The native WASM wrapper takes
the chosen engine's snapshot and then calls one Presenter. Each engine's Stage
has its own previous camera/motion history. The GPU renderer, however, keeps
persistent TAA and volumetric ping-pong textures at renderer scope. At this
exact producer, `crates/tria-wgpu/src/gpu.rs` derives validity from descriptor
and previous successful submission, not from the engine that produced the
history. `fs_taa_resolve` in `advanced_v6.wgsl` samples previous texture only
when the actual history flag is set; it variance-clips a 3×3 neighborhood and
blends current and previous color. These source facts suggest a cross-engine
history leak but do not establish its visible effect.

The test targets TAA alone. It neither tests nor claims a froxel problem.
No OIT, mesh cache, physics, asset, production API or shader change is part of
this fixture.

## Actual fixture protocol

Run fresh independent browser pages, 80×64 physical and CSS pixels, DPR1,
using the exact installed package and its genuine native GPU module. Each
page creates one renderer (forced WebGPU at effective 1× or forced WebGL2).
All owners are separate `TriaEngine` instances with one unlit opaque white
double-sided quad, two triangles spanning the left screen half. All have the
same perspective camera eye [0,0,3], target [0,0,0], up [0,1,0], FOV .8,
near .1 and far20. Explicit linear tone mapping, exposure1 and zero/disabled
unrelated effects. Change only the selected owner's clear color; a white
clear gives full opaque white, a black clear gives a white/black straight
edge at x40. No CPU draw or snapshot-producing reference operation before
the GPU captures; each successful native render advances exactly one owner's
frame counter. Raw owner scene/viewport/ray/post state and all independent
owner counters are retained.

WebGPU five fresh pages, 19 submitted/fenced frames:

| Case | Exact sequence | Purpose |
|---|---|---|
| cold | B black1, black2 | independent new renderer, first history invalid then ordinary valid |
| same-owner | S white1, white2, black1, black2 | required positive *visible* temporal sensitivity after same-owner edit |
| cross-owner | A white1, white2, independent pristine B black1, black2, A white3 | target first B and switch-back validity |
| disabled | C black, A white1, white2, independent B black | TAA disabled, native resolve absent and pixel ownership control |
| zero-blend | C black, A white1, white2, independent B black | real TAA resolve but blend exactly zero, pixel equality despite history policy |

Independent forced WebGL2/default SwiftShader page, four frames (C black,
A white1, A white2, independent B black), public TAA requested and documented
unsupported on this backend; no WebGPU resolve trace, same-backend cold /
switch equality. Both lanes must actually complete. No fallback/retry,
physical GPU or cross-backend pixel equality claim.

In a test-only page wrapper, intercept successful native calls to the exact
configured device's GPUQueue.writeBuffer, GPUDevice.createCommandEncoder,
GPUCommandEncoder.beginRenderPass/finish and GPUQueue.submit, with exact
native delegation/receiver/arguments/return and exception propagation. Only
collect a 448-byte copy of the advanced uniform at offset zero and command
encoder/pass linkage; no substituted native bytes, queue commands or error
scopes. Use same configured GPUDevice identity, current frame encoder→command
buffer→same queue submission, exact `Tria Pass 6.5d: TAA Resolve` label from
the submitted encoder, and exact `Tria AdvancedPassUniformV6` 448B layout.
Read little-endian f32 screen dimensions at384/388, taaBlend at400 and four
u32 flags at432..447. The nine source bindings include the exact WGSL and
uniform type. Compare the actual first 432 uniform bytes between cold B and
the black same-owner/cross-owner draws. Any missing actual native trace is
inconclusive, not evidence of absence. Restore all added JS method descriptors
after the case, check no native loss/error/observer failure, actual stable
backend, state, size and diagnostics before/after. Use the existing actual
queue fence or GL2 finish and two animation frames before each compositor
PNG; independently decode each PNG to full RGBA, then revalidate ready
state. Full capture raw PNG, RGBA and native write bytes are retained.

## Falsifiable classification and scope

For each full image alpha must be255 and RGB neutral within two byte levels.
At x<36 require all channels ≥248; black-background x≥44 require all ≤7;
all white-background pixels require white. These whole-image controls reject
blank/stale full-white target or malformed capture. For localized positive
TAA sensitivity compare first cold black B vs first black same-owner S:
at least 32 changed pixels in x36..43, maximum red-channel gain≥16,
no >2 difference outside the edge or >2 negative delta. The exact same
physical renderer profile and inputs must exhibit this actual sensitivity;
no assumed universal numerical byte threshold or CPU/GPU parity. The threshold
is a conservative sensitivity witness, not an accepted rendering quality
threshold. Exact raw same-backend equality is required where the fixture has
identical state and intentionally zero history influence.

- **Confirmed guarded red** only if all native draws, controls, owner states,
  raw image checks, packed layout and package pins pass; initial A warm flag0
  then1 and B own first scene/frame0; same-owner S history-sensitive image
  passes; independent B first actual flag1 with full RGBA exactly same as
  warm same-owner S's first black image (and localized gain vs cold B);
  independent switch-back A has flag1. Actual zero-blend resolve remains
  valid, disabled resolve absent, and GL2 control independently passes.
  WebGPU runner exits1 with precise status OBSERVED_CROSS_ENGINE_TAA_HISTORY.
- **No gap observed** only if first independent B flag0 and full RGBA
  byte-exact independent cold B, next B flag1, switch-back A flag0,
  same-owner S visible sensitivity remains, zero-blend first new-owner
  flags0 but native pass stays actual, all other controls pass. Exit0 status
  TEMPORAL_OWNER_ISOLATED. This validates only the sampled ownership case.
- **Healthy GL2 control** only on actual forced GL2, four frames, no native
  advanced writes/resolve, exact cold/switch equality. Exit0 status
  GL2_TEMPORAL_OWNER_CONTROL.
- Everything else, including mixed target validity, stale image, missing
  sensitivity, wrong device, unsupported feature, arbitrary exit, JSON guard
  error, or partial capture is **inconclusive** (not expected-red).
  Independent raw verifier exits nonzero and writes an inconclusive receipt.

For corrected replay use the same behavioral fixture/guard bytes. A temporary
provenance adapter may replace the two identical exact REFERENCE regions with
independently audited new source/package pins and inverse-restore the original
bytes. No behavior change or threshold adjustment. No corrected runtime
claim before actual full green. Any future scope beyond TAA needs its own
test/approval, including froxel validity, owner-token choice and failed
submission semantics.

## Commands (root-controlled hosted helper; not executed here)

One exact verified offline package installation plus pinned Playwright and
browser profile. Use a newly absent evidence directory per process; redirect
stdout/stderr and capture exact exit outside it. Both processes and both raw
receipt checks must run even if one is red/inconclusive; a joined wrapper
accepts only independently classified guarded red/no-gap WebGPU plus
healthy GL2. A baseline diagnostic success is not product green.

```sh
# Headed actual software Vulkan WebGPU under Xvfb; exact lvp ICD from host.
export TRIA_PACKAGE_DIR="$verified_package"
export TRIA_R40_PACKAGE_REPORT="$verified_report"
export TRIA_R40_TEMPORAL_BACKEND=webgpu TRIA_SDK_FEATURE_BACKEND=webgpu
export TRIA_SDK_FEATURE_WEBGPU_PROFILE=software-vulkan-headful
export TRIA_EXPECT_BACKEND=WebGPU
export TRIA_VULKAN_ICD="$exact_lavapipe_icd"
export TRIA_R40_TEMPORAL_EVIDENCE_DIR="$evidence/temporal-webgpu"
# Unset CHROME_BIN before this exact fenced headed lane.
xvfb-run -a node scripts/verify-webgpu-temporal-owner.cjs

# Separate default headless GL2 SwiftShader process; unset Vulkan profile/ICD.
unset TRIA_SDK_FEATURE_WEBGPU_PROFILE TRIA_CHROMIUM_PROFILE TRIA_EXPECT_BACKEND
unset TRIA_VULKAN_ICD VK_ICD_FILENAMES VK_DRIVER_FILES
export TRIA_R40_TEMPORAL_BACKEND=webgl2 TRIA_SDK_FEATURE_BACKEND=webgl2
export TRIA_R40_TEMPORAL_EVIDENCE_DIR="$evidence/temporal-webgl2"
node scripts/verify-webgpu-temporal-owner.cjs

# After saving each exact process exit in an adjacent file:
python3 scripts/verify-webgpu-temporal-owner-receipt.py \
  "$raw_lane_dir" "$exact_exit_file" "$receipt_file" \
  "$verified_report" "$verified_package"
```

Synthetic-only local preflight: JS syntax and 3 positive / 6 negative
classification controls; Python independent raw guard 4 positive / 10 negative
controls. No product/browser runtime, no hosted workflow/ref here.

Complete raw inventory: WebGPU 63 files (19 PNG + 19 RGBA + 19 native uniform
bins + 5 case reports + 1 report); GL2 10 files (4 PNG + 4 RGBA + case and run
reports). Total 23 PNG, 23 RGBA, 19 raw native uniform buffers, six cases,
two independent receipts and external raw logs/exits, no duplicated archive.
