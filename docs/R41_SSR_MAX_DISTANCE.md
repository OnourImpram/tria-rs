# R41 test-first: authored SSR maximum reflection distance

This is a baseline diagnostic, not a production repair, measured result or general reflection parity claim. It is based on exact accepted R40 `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, tree `aebc9276aad0ab4cf0e75bda904a1238936015f0`. The two scripts pin the exact actual fresh R40 producer/package, all 65 installed files, both actual WASM modules and full 208 input/11 output build binding with 11 focused native input hashes. The sole authorized hosted helper must independently verify the original fresh artifact, exact final bound source and complete package first, install offline, and use the exact original scripts. No product code, renderer bypass, external asset, synthetic native call, physical GPU or performance claim.

## Hypothesis and actual shader contract

The public SDK option `ssrMaxDistance` (`packages/tria-web/src/types.ts`) is the longest reflected ray in world units. Rust `crates/tria-render/src/frame.rs:1315–1316,1431` admits positive finite values. WASM `crates/tria-wasm/src/post.rs:100–124` copies values transactionally into a validated f32 config. Native `crates/tria-wgpu/src/scene.rs:1098` packs exact SSR intensity and distance at byte offsets 404 and 408 of the 448-byte AdvancedPassUniformV6. In contrast, `advanced_v6.wgsl:186–193` evaluates `max(u_adv.pass_params.z, 0.5)`, divides by 24 and marches from a .03 normal offset. Thus all admitted values below .5 are source-predicted to have the same march as .5. The fixture tests for actual visible forbidden far reflection, not just uniform packing or source token equality.

## Independent self-authored geometric witness

Odd physical viewport 97×73 DPR 1, perspective eye (0,0,0), target (0,0,-1), up Y, FOV .8, near .1, far 20. No temporal, volumetric, lens, bloom, SSAO, FXAA, grain, motion blur, selection or fog effects. Two opaque unlit, double-sided mesh quads:

- Receiver centered at p=(0,0,-1), uniform linear gray .1, tangent (.6,0,-.8), normal (.8,0,.6), half tangent length .1 and half vertical extent .12. Independent actual engine geometric ray/pick queries cover all nine center ROI pixels (47–49,35–37); their analytic intersections lie inside receiver, and direct target probe (71,36) and background probe (10,36) prove distinct visible geometry.
- Primary target at z=-1.05, world x ∈ [.20,.34], y ∈ [-.12,.12], independently visible red [1,0,0,1] or blue [0,0,1,1]. The target depth differs from the initial source-only design (-1.02) to place the true reflection depth crossing comfortably *inside* the target rather than require a subpixel edge hit. The same two exact positions/indices/camera are used for red and blue; only target color differs.

The center incident ray is (0,0,-1); reflected direction (.96,0,-.28), offset origin (.024,0,-.982). At t=.1 the projected target-plane x is .124752475 (through perspective rather than raw world-x equality); across all 3×3 ROI pixels the upper bound is .134404434, well below target x=.20. The short ray remains in front of its own receiver plane throughout; the projected-x ratio is monotone between endpoints while view z stays negative. For .5 over 24 steps, the independent analytic orbit finds an eligible candidate for each of the nine ROI rays at t=.1875–.3125; center t=.25, projected target x=.263498099, y=0, depth difference .00018197087 (positive and below the shader .035 fine threshold), away from the edge-fade region. These are analytic candidates, not actual render results. If the current SSR algorithm or adapter does not display the positive target sensitivity, the run is inconclusive without repair.

## Actual forced lanes and fail-closed classifier

A strict genuine WebGPU 1× headed software-Vulkan browser uses the existing native fence and actual configured device identity. The test-only native hooks observe exact current-device GPUQueue.writeBuffer to the 448-byte uniform, the same-frame command encoder and native submission, exact `Tria Pass 6.5b: Hi-Z SSR`, one Hi-Z mip0 and three downsample passes when enabled, none when disabled. It independently checks actual raw projection/view/near/viewport, all unrelated flags absent and exact four separately admitted positive f32 distances. All enabled uniforms must otherwise agree byte-for-byte (mask only the authored intensity/distance eight bytes, not camera, history or other effects). Actual queue fence + two RAF + visible compositor capture with no fallback, error or device replacement. Every physical PNG must independently decode exactly to its full raw RGBA; actual engine frame count advances only by one and geometry/camera/scene are unchanged apart from the three specified SSR settings.

Red eight actual frames: off .5, off .05, SSR enabled intensity0 at .5, enabled .05/.1/.25/.5 intensity1, .5 repeated after four invalid-setting rejections (0, -.125, NaN, Infinity). Each rejected bundled intensity .25 + invalid distance must emit the exact native error and leave the exact prior scene/options/frame unchanged. Blue separate fresh page/device: enabled intensity0 at .5, enabled .1 and .5. The blue-positive witness prevents treating a generic red artifact/other post-process as actual target reflection. Actual target primary channel ≥200 with other channels ≤15 on its direct interior; receiver neutral for off/zero/unsupported and independent background black. Each positive long target must have at least three ROI pixels of the matching primary increasing by ≥8, including the center by ≥8, and no wrong-channel increase >2. Disabled frames and repeat-long whole images compare exactly; off/zero ROI bytes may differ by at most 2. The independent enabled-zero route is the main no-reflection comparator. Separate real forced GL2 default SwiftShader profile runs the red eight frames with exact same full images for all settings, no native WebGPU advance/pass/write; this is a documented unsupported-effect control, not cross-backend parity.

The classifier requires exact actual target sensitivity in both primary colors and all healthy controls before classification:
- `confirmed_guarded_red`: runner exit1 and precise `OBSERVED_SSR_MAX_DISTANCE_FLOOR`; red .05/.1/.25 all exact whole-frame equality with actual .5, blue .1 exact whole-frame equality with blue .5. The shorter admitted actual SSR ray thus reflects the same outside-budget target despite distinct raw native uniforms.
- `no_gap_observed`: runner exit0 and `SSR_DISTANCE_RESPECTED`; red .05/.1 and blue .1 receiver ROI within two channel units of their own actual enabled-intensity-zero reference, with actual .5 sensitivity for each color and stable controls. Medium .25 is diagnostic rather than an artificial pass threshold (some ROI rays need >.25).
- `healthy_control`: separate GL2 original exit0 `GL2_SSR_UNSUPPORTED_CONTROL` exact native visible controls.
- Any missing actual sensitivity, incorrect geometry, fallback, invalid option/scene mutation, missing native pass/write, wrong extent, unresponsive/blank/stale capture, mixed/ambiguous output or arbitrary nonzero is inconclusive. Preserve all partial/failing raw evidence; do not patch.

Expected complete inventories: WebGPU 2 independent cases/11 actual frames/11 PNG/11 full RGBA/11 native scene JSON/11 exact native uniform bins/47 raw files, four invalid controls; GL2 1/8/8/8/8/0/26, four invalid controls. Request partition, exact raw case and report JSON, native trace, process terminal logs/exits, package before/after and independent math/PNG/actual classifier are mandatory. No new capture can be substituted for missing original bytes.

## Commands (actual hosted run requires parent authorization)

Use independently verified exact final R40 package and npm report, no recompilation, pinned Playwright1.62.1. The software Vulkan profile requires unique real lavapipe ICD and headed Chromium via Xvfb; unset inherited CHROME_BIN and other conflicting profiles/ICDs as in previous final R40 genuine browser gate. Separate actual GL2 process uses the established default software profile, no inherited forced Vulkan. Actual commands:

```sh
# Following strict artifact/package provenance and one offline install:
TRIA_R41_PACKAGE_REPORT="$verified_report" TRIA_PACKAGE_DIR="$installed_package" \
TRIA_R41_SSR_BACKEND=webgpu TRIA_SDK_FEATURE_BACKEND=webgpu \
TRIA_SDK_FEATURE_WEBGPU_PROFILE=software-vulkan-headful TRIA_EXPECT_BACKEND=WebGPU \
TRIA_VULKAN_ICD="$unique_lvp_icd" TRIA_R41_SSR_EVIDENCE_DIR="$new_webgpu_raw_dir" \
xvfb-run -a node scripts/verify-webgpu-ssr-distance.cjs

# Separately, with WebGPU profile/ICDs and CHROME_BIN unset:
TRIA_R41_PACKAGE_REPORT="$verified_report" TRIA_PACKAGE_DIR="$installed_package" \
TRIA_R41_SSR_BACKEND=webgl2 TRIA_SDK_FEATURE_BACKEND=webgl2 \
TRIA_EXPECT_BACKEND=WebGL2 TRIA_R41_SSR_EVIDENCE_DIR="$new_gl2_raw_dir" \
node scripts/verify-webgpu-ssr-distance.cjs

# For either, externally preserve exact runner exit and stdout/stderr log:
python3 -B scripts/verify-webgpu-ssr-distance-receipt.py \
  "$actual_raw_dir" "$runner_exit_file" "$runner_log_file" "$receipt_json" \
  "$verified_report" "$installed_package"
```

The independent guard exits 0 only after a *complete* strict classification (whether guarded red or no-gap); check actual runner outcome separately and require its exact named classification. The runner and independent guard both pin actual R40 npm report bytes. Expected diagnostic outcomes never replace existing release gates. Local pure self-tests of classifier and independent analytic/raw guard only, with no actual product/runtime, are described separately in the object receipt. Product repair would require a truly guarded actual red and explicit review. If proven, preserve all existing SSR approximation (step count, normal/ray offset, hierarchy, edge/Fresnel, depth algorithm), use the admitted positive maximum distance rather than silent .5 floor; no universal SSR correctness, performance or unsupported fallback feature claim.
