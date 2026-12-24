# Reproduce the release controls

The browser gate checks a composited screenshot of the **visible canvas**, with overlapping page elements hidden for the capture. It counts sampled colors and coverage across a 4×4 grid. It is a nonblank/spatial-coverage test, not a perceptual golden-image comparison. Forced backend lanes must retain the same reported backend at every Studio scene; selecting a button does not count until that scene has actually presented a frame. Studio’s canvas capture hides overlays first and then requests a fresh successful render serial. A timed-out surface remains dirty; a rejected flat composited capture is retained and may be retried at most twice with another successful render. Persistent flat captures or a backend change always fail. The 390×844 WebKit lane is a **desktop WebKit mobile-viewport emulation on the CPU**. Every scene’s document and viewport are checked against the requested width, not the page’s potentially expanded `innerWidth`. It does not test iOS Safari or physical mobile graphics.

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

## Local Rust archives

Run `python3 scripts/crate_bundle.py` from the source root with Cargo’s locked external dependencies cached. It produces the local `.crate` archives and an independent package-consumer report. Shared guide text and fixture bytes are copied from their single source into temporary staging folders, with compile-time include paths rewritten to remain inside each archive. Source checkout files are unchanged.

Every extracted crate is scanned for missing or cross-package literal Rust includes. The script then compiles and runs a fresh Ribbon rendering consumer, runs `tria` doctests and `tria-wasm` asset-feature unit tests, and compiles the `tria-wgpu` window viewer example from the extracted archives with local Cargo patches only. A library-only build is no longer enough. Registry publication and a physical window rendering are not part of these gates.

[Observed R6 archive checks](evidence/r6_archive_controls.json) retain the actual original doctest error, package hashes, shared-include paths and copied-file digests, and results of the independent archive gates.

## Source distribution selection

`python3 scripts/package.py dist/tria-rs-source.zip` requires the built Studio HTML and the complete versioned crate inventory from `scripts/crate_bundle.py`. See the build sequence in [CONTRIBUTING](../CONTRIBUTING.md). Only tracked source files enter a checkout distribution. Packaging an already extracted source archive uses its manifest and checks every recorded source file before selecting it. Freshly rebuilt Studio and crate artifacts are permitted; extra stale crate filenames, missing artifacts, wrong package identities, omitted tracked crate source/test/example entries, unsafe or symlinked source files and invalid embedded WASM containers are rejected. `python3 scripts/test_package_inventory.py` exercises these controls with small synthetic fixtures; the package builder itself checks actual release artifacts. The archive also requires the fresh Web and Studio plus tested crate build-input reports, checks current source-controlled input hashes and actual artifact SHA-256, and preserves all three reports when repacking. `python3 scripts/test_web_sources.py` covers stale source, manual re-stamp rejection, exact generated output inventory and extracted-source repack. The npm prepack checks the Web binding and, in a source checkout, recalculates its Rust input inventory. This catches accidental stale same-version outputs; it is not a signature or independently trusted provenance. See [artifact bindings](ARTIFACT_BINDINGS.md).
