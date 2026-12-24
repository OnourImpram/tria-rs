# R31 browser PLY recovery witness (test-only, R30 package verified)

This standalone script extends the verified R30 PLY fixture with **real native loss + resize** and **browser transferable-byte ownership**. It does not make a production change, download a model, invoke a stale disposed engine, or infer a renderer defect from code inspection. Use the final bound SDK, not older WASM or a fallback.

## What is tested

- **WebGPU:** one manual-recovery renderer; actual MessageChannel transfer of a padded Uint8Array view with preserved offset/length. Both sender and successfully loaded receiver buffers detach, returned/original byte storage is zeroed, and the live native degree-3 cloud is never reloaded. Capture initial projected +Z image (center red ~137). Destroy the actual configured GPUDevice, await its actual lost Promise and diagnostic event, then **resize first, before render** to 97×65. A source hypothesis is that configuring an already lost surface before checking device errors may cause a real error or incorrect recovery; preserve the actual native configure trace and SDK result rather than invent a no-configure contract. Require typed device_lost state, retained desired size, no engine frame mutation, and rejected lost render. Detached/malformed load must preserve degree 3 and resident count 1. Camera moves to −Z while lost without projection: the old 65×65 CPU image must stay exact. Restore suspended at zero size; zero draw must not mutate the engine. Resume 65×65 on a genuinely new device: the original projected image must match. Resize to 97×65, triggering reprojection with the latest −Z camera (red ~211, changed physical extent; distinct new pixels). Compare with an independent freshly projected engine on the same restored backend and exact return to 65×65/front image.
- **WebGL2:** one manual-recovery renderer, actual WEBGL_lose_context extension and native loss/restored events. Verify typed lost render and rejected premature restore. Valid degree-1 replacement while lost clears the previous projected batch; malformed input cannot overwrite it. Resize while lost to 97×65. After actual native context return and explicit SDK restore, first image must be fully opaque black with resident count 1, degree 1, not old projected pixels. Explicit projection yields red ~153 and new image; successful scene import retires runtime cloud and returns whole opaque black at current size. A restored GL context need not be a new JS object.
- Native queue/GL completion, two compositor RAFs, actual screenshot decoded to RGBA, true backend and ready state before/after capture. GPU draw and CPU draw each advance frame_count once; zero-size/lost no-draw does not. Mesh stats are not used as splat counts. Native diagnostics permit exactly the intentional old WebGPU device loss (destroyed reason and old configured identity), no unexpected device loss or uncaptured error; no synthetic events or fallback. The old device is purposefully retained only in this test so actual identity and native destroy can be checked. If a configuration getter is absent, a temporary test-only delegating configure observer records actual devices without prebinding a canvas and restores the original descriptor.

The R30 Node PLY suite already covers cross-realm/offset/forged metadata and detached invalid inputs. This adds **actual browser transfer before and after successful native load** plus restoration, not another copy of those unit tests. Packed replacement legacy clear behavior is deliberately excluded: the strict PLY clear contract is what is asserted. Device loss, restoration and resizing must not be counted merely from telemetry or a screenshot repeating an old frame; the subsequent changed size/SH and geometry-independent color controls prove distinct visible content.

## Execution (only when separately approved)

Use the final verified fresh package (e.g. TRIA_PACKAGE_DIR for an isolated readonly installed SDK with compiled dist and bound wasm). Existing Playwright 1.62.1 software browser profiles, independent forced invocations. Run both even if one fails, archive raw results instead of retrying/weakening. No external downloads except the already authorized test browser/dependencies; no additional WASM build if a final bound SDK is available.

```sh
# Linux existing headed software WebGPU profile (no headless fallback).
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -name 'lvp_icd*.json' -type f -print -quit)"
test -f "$icd"
unset CHROME_BIN
export TRIA_VULKAN_ICD="$icd" VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
TRIA_SDK_FEATURE_BACKEND=webgpu TRIA_SDK_FEATURE_WEBGPU_PROFILE=software-vulkan-headful \
  TRIA_EXPECT_BACKEND=WebGPU TRIA_SPLAT_RECOVERY_EVIDENCE_DIR=dist/ply-recovery-webgpu \
  xvfb-run -a -s "-screen 0 1600x1000x24" node scripts/verify-web-splat-recovery.cjs

# Independent original WebGL2 default profile; clear Vulkan overrides.
unset CHROME_BIN TRIA_SDK_FEATURE_WEBGPU_PROFILE TRIA_VULKAN_ICD VK_ICD_FILENAMES VK_DRIVER_FILES TRIA_EXPECT_BACKEND
TRIA_SDK_FEATURE_BACKEND=webgl2 TRIA_SPLAT_RECOVERY_EVIDENCE_DIR=dist/ply-recovery-webgl2 \
  node scripts/verify-web-splat-recovery.cjs
```

The report preserves reached stage, exact actual callback order, native loss reason and device/context observations (including configure calls and first errors), desired/canvas/engine sizes and before/after telemetry. It stores raw CPU and decoded GPU RGBA plus actual PNG for each pictured stage, including raw files retained before size/content assertions. It does not reuse CPU pixels in place of screenshots. An external independent receipt can verify SHA-256 and decode PNGs as R30. Zero-size/lost stages are not treated as visible captures. Independent references compare full per-backend image hashes, not broad CPU↔GPU parity. Every failure is a failure; a capability missing or a native first-operation loss problem is not hidden behind fallback.

**Status:** standalone source syntax and a pure fixture-byte/analytic check passed. Degree-1 PLY is 731 bytes (26 float32 columns, 104-byte vertex); degree-3 is 1,774 bytes (62 columns, 248-byte vertex). Independent little-endian decoded opacity/scale and SH coefficients give expected center red 153/201 and 137/211. Both actual forced software-browser lanes passed against the exact installed
R30 package in [run 51618612137](https://github.com/OnourImpram/tria-rs/actions/runs/51618612137).
The [independent raw evidence](evidence/r31-ply-recovery/README.md) covers
nine actual PNGs, 18 paired and two lost-state CPU RGBA files. The first
resize did invoke a configure call on the destroyed WebGPU device (count
1 to 2), but returned typed device loss and recovered without unexpected
error. No user-facing defect was reproduced, no production recovery fix
is claimed, and these results are not evidence from the final R31 package.

## Separate manual Back/Forward Cache check (not run)

The Playwright Chromium configuration disables BFCache by default and
Playwright does not support cache-restoration navigation as a normal
lifecycle wait. A back-navigation pass in this automated gate is not
proof of BFCache restoration. On an eventual installed-package demo,
use stock headed Chrome DevTools' **Back/forward cache** test; record
`pageshow.persisted === true` and the same one-time page instance token
and time origin, then a genuinely fresh camera/frame, one application
listener/loop (zero for event-driven rendering) and a working fresh load.
If ineligible, record the browser reason and qualify the run as cold
navigation. See [Playwright navigation scope](https://playwright.dev/docs/navigations#backforward-cache-bfcache)
and [Chrome DevTools](https://developer.chrome.com/docs/devtools/application/back-forward-cache).
