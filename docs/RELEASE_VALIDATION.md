# Reproduce the release controls

The browser gate checks a composited screenshot of the **visible canvas**, with overlapping page elements hidden for the capture. It counts sampled colors and coverage across a 4×4 grid. It is a nonblank/spatial-coverage test, not a perceptual golden-image comparison. Forced backend lanes must retain the same reported backend at every Studio scene; selecting a button does not count until that scene has drawn. The 390×844 WebKit lane is a **desktop WebKit mobile-viewport emulation on the CPU**. Every scene’s document and viewport are checked against the requested width, not the page’s potentially expanded `innerWidth`. It does not test iOS Safari or physical mobile graphics.

After building the SDK and installing Playwright:

```sh
# Software Chromium / WebGL2; requires a compatible default Chromium graphics setup.
TRIA_PAGE=web TRIA_WEB_BACKEND=webgl2 TRIA_EXPECT_BACKEND=WebGL2 node scripts/browser-smoke.cjs dist/gl

# Optional Linux Chromium / software WebGPU, no automatic fallback. Set this to your actual software Vulkan ICD.
TRIA_CHROMIUM_PROFILE=software-vulkan TRIA_VULKAN_ICD=/path/to/lavapipe.json \
  TRIA_PAGE=web TRIA_WEB_BACKEND=webgpu TRIA_EXPECT_BACKEND=WebGPU node scripts/browser-smoke.cjs dist/gpu
```

`CHROME_BIN` optionally selects an existing Chromium binary. The opt-in profile is only for the stated software Vulkan lane; it does not ensure WebGL2 is available. Hardware CI is not silently redirected. To reproduce the negative control, repeat a successful web-package command with `TRIA_FLAT_CONTROL=1`. Only a nonzero exit with **Empty or localized canvas** proves the control, not a browser startup or adapter failure.

- `node --test scripts/test_browser_evidence.cjs`: distributed colors pass; flat and localized pixels fail; backend switches fail.
- `python3 scripts/test_release_quality.py`: exact 31-case parity inventory, independently declared mean tolerances, tier, completion and corruption controls.
- `python3 scripts/npm_consumer.py`: install the pinned dev compiler in a clean package copy, build via npm’s prepack lifecycle, install the generated tarball in an empty consumer, and initialize/render with both public entry points. The GPU entry point draws here with its **CPU renderer**; the browser gate tests its GPU rendering separately.
- macOS Metal CI runs an isolated typed adapter preflight. Only a real `GpuError::AdapterUnavailable` skips the suite. After a successful preflight a failing or partially skipped readback suite cannot be relabeled as an unavailable adapter.

See [the observed R5 release controls](evidence/r5_release_controls.json) for test environment and numerical evidence.
