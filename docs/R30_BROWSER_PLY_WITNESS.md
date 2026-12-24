# R30 browser PLY splat witness

This standalone test-only verifier requires the fresh R30 integrated web package (strict 3DGS PLY loader and CPU projected-conic correction). It does not fetch models or external images. All binary PLY fixtures are self-authored in the page, with standard named float32 properties. It compares actual CPU RGBA and real composited canvas screenshot pixels on a forced browser backend; the CPU result is never accepted in place of a GPU screenshot.

The 65×65 odd viewport centers pixel (32,32) on the optical axis. Explicit linear tone mapping, black opaque clear, sample count 1 and FOV 1 provide a small analytic witness. Splat opacity is 0.9. Degree 0 DC gives approximately [179,179,179,255] after alpha blending and sRGB encoding; degree 1, 2 and 3 change red with the specified view-dependent SH terms and preserve green/blue. ±5 channel tolerance accounts for backend numeric conversion; each backend independently keeps exact repeated-image hash relations, a stronger degree 3 than degree 1 swing, and degree 2 reflection/antipodal behavior. Degree 3 uses Z-lobe coefficient index 11, not xyz index 9. The rotated anisotropic degree-0 PLY witness independently tests correct orientation at upper-right/lower-right pixels in both CPU and GPU; no full cross-backend byte parity claim.

The test verifies successful PLY replacement clears the projected batch before project(), a camera-only move at unchanged viewport does not implicitly project, malformed load preserves both the visible batch and resident cloud (reproject), empty/low-opacity projection is blank, and opaque geometry blocks a splat in front but blends behind. Packed degree-0 shares the existing appearance. Blank controls require every pixel to be exactly opaque black, not merely sampled pixels. Behind geometry must lift green by at least eight code values over the preceding same-splat view, with an analytic RGBA check (approximately [137,196,179,255]). Resident cloud counts distinguish empty from low-opacity projected-away splats; applying a stage must not advance the draw frame counter. All frames require the expected actual ready GPU backend, exactly one CPU and one non-skipped GPU render/telemetry progression, native queue completion, and actual decoded screenshot. Any device loss, uncaptured GPU error, wrong backend or unexpected pixel fails; no fallback or substituted readback. Raw evidence optionally includes actual screenshot PNG, decoded GPU RGBA, CPU RGBA and per-stage hashes/report.

Run with the existing SDK feature launch profile; use separate backend-specific invocations on Linux. Build TypeScript and verify regenerated bindings first, not an older WASM artifact.

```sh
# Linux with Playwright bundled full Chromium, Xvfb and explicit Mesa lavapipe.
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
unset CHROME_BIN
export TRIA_VULKAN_ICD="$icd" VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
TRIA_SDK_FEATURE_BACKEND=webgpu TRIA_SDK_FEATURE_WEBGPU_PROFILE=software-vulkan-headful \
  TRIA_SPLAT_PLY_EVIDENCE_DIR=dist/splat-ply-webgpu \
  xvfb-run -a -s "-screen 0 1600x1000x24" node scripts/verify-web-splat-ply.cjs

# WebGL2 uses its existing independent launch profile, without Vulkan overrides.
unset TRIA_VULKAN_ICD VK_ICD_FILENAMES VK_DRIVER_FILES TRIA_SDK_FEATURE_WEBGPU_PROFILE CHROME_BIN
TRIA_SDK_FEATURE_BACKEND=webgl2 TRIA_SPLAT_PLY_EVIDENCE_DIR=dist/splat-ply-webgl2 \
  node scripts/verify-web-splat-ply.cjs
```

An alternate built SDK path can be served read-only with TRIA_PACKAGE_DIR. The verifier is not a claim of exact rendering equivalence to any external producer, physical GPU performance, or unsupported model/encoding/glTF support. The exact bound R30 package passed 22 stages per forced software browser in [run 51613935902](https://github.com/OnourImpram/tria-rs/actions/runs/51613935902); [independent raw evidence](evidence/r30-browser-ply/README.md) retains all 44 actual PNGs, decoded buffers and strict receipts. Replay later packages before claiming their acceptance.
