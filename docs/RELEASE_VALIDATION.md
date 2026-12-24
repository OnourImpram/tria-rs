# Reproduce the release controls

The browser gate checks a composited screenshot of the **visible canvas**, with overlapping page elements hidden for the capture. It counts sampled colors and coverage across a 4×4 grid. It is a nonblank/spatial-coverage test, not a perceptual golden-image comparison. Forced backend lanes must retain the same reported backend at every Studio scene; selecting a button does not count until that scene has actually presented a frame. Studio’s canvas capture hides overlays first and then requests a fresh successful render serial. A timed-out surface remains dirty; a rejected flat composited capture is retained and may be retried at most twice with another successful render. Persistent flat captures or a backend change always fail. The 390×844 WebKit lane is a **desktop WebKit mobile-viewport emulation on the CPU**. Every scene’s document and viewport are checked against the requested width, not the page’s potentially expanded `innerWidth`. It does not test iOS Safari or physical mobile graphics.

After building the SDK and installing Playwright:

```sh
# Software Chromium / WebGL2; requires a compatible default Chromium graphics setup.
TRIA_PAGE=web TRIA_WEB_BACKEND=webgl2 TRIA_EXPECT_BACKEND=WebGL2 node scripts/browser-smoke.cjs dist/gl

# Optional Linux Chromium headless / software WebGPU, no automatic fallback.
# Set this to your actual software Vulkan ICD.
TRIA_CHROMIUM_PROFILE=software-vulkan TRIA_VULKAN_ICD=/path/to/lavapipe.json \
  TRIA_PAGE=web TRIA_WEB_BACKEND=webgpu TRIA_EXPECT_BACKEND=WebGPU node scripts/browser-smoke.cjs dist/gpu

# Explicit headed Linux software Vulkan profile, full Playwright Chromium under X11.
# Requires Xvfb, full Chromium from playwright install, and a real software ICD.
export TRIA_CHROMIUM_PROFILE=software-vulkan-headful
export TRIA_VULKAN_ICD=/path/to/lavapipe.json TRIA_EXPECT_BACKEND=WebGPU
unset CHROME_BIN
xvfb-run -a -s "-screen 0 1600x1000x24" node scripts/verify-webgpu-compositor.cjs dist/raw
xvfb-run -a -s "-screen 0 1600x1000x24" node scripts/browser-smoke.cjs dist/studio
```

`CHROME_BIN` optionally selects an existing Chromium binary. The headed profile requires the full Playwright Chromium executable and refuses `CHROME_BIN`; its X11 display, explicit ICD, headless=false and strict WebGPU backend are not a fallback. The opt-in profiles are only for the stated software Vulkan lane; it does not ensure WebGL2 is available. Hardware CI is not silently redirected. To reproduce the negative control, repeat a successful web-package command with `TRIA_FLAT_CONTROL=1`. Only a nonzero exit with **Empty or localized canvas** proves the control, not a browser startup or adapter failure.

The R9 hosted Chromium 151 headless software Vulkan gallery produced three identical black composited captures despite completed real GPU fences. Later browser and distribution steps did not run. The headed Xvfb lane explicitly selects X11 and omits `--disable-vulkan-surface`, because Chromium describes that switch as substituting a copy/blit presentation path for a Vulkan swapchain ([Chromium switch source](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/gpu/command_buffer/service/gpu_switches.cc)). [Playwright's browser documentation](https://playwright.dev/docs/browsers) distinguishes the full headed Chromium build from its headless shell, and [its CI guide](https://playwright.dev/docs/ci) describes Xvfb for headed tests. This is a targeted diagnostic change, not yet a verified hosted fix. The raw diagnostic requires both a red GPU canvas texture copied before presentation and a red **visible** screenshot; its result never substitutes for the actual Studio screenshot/coverage/distinctness gates. Both raw and actual Studio checks run under the same headed Xvfb profile, both must pass, and both exits are preserved. With `TRIA_RAW_FLAT_CONTROL=1`, native red remains red but a hidden raw canvas must fail the visible screenshot check. Local headless Chromium 156 proved positive and negative; no local headed or physical-device evidence is claimed.

- `node --test scripts/test_browser_launch.cjs scripts/test_browser_evidence.cjs`: explicit launch modes, no fallback; distributed colors pass; flat and localized pixels fail; backend switches fail.
- `python3 scripts/test_release_quality.py`: exact 31-case parity inventory, independently declared mean tolerances, tier, completion and corruption controls.
- `python3 scripts/npm_consumer.py`: install the pinned dev compiler in a clean package copy, build via npm’s prepack lifecycle, install the generated tarball in an empty consumer, and initialize/render with both public entry points. The GPU entry point draws here with its **CPU renderer**; the browser gate tests its GPU rendering separately.
- Windows DirectX 12 CI requires actual Dx12 adapter diagnostics, a nonzero selected readback harness with every test passing, and no `NOT RUN:` capability skips. `python3 scripts/test_native_readback_evidence.py` covers skipped/empty/incorrect-backend logs, including ANSI/CRLF/BOM controls.
- macOS Metal CI runs an isolated typed adapter preflight. Only a real `GpuError::AdapterUnavailable` skips the suite. After a successful preflight a failing or partially skipped readback suite cannot be relabeled as an unavailable adapter.

In hosted CI, `tria-linux-diagnostics` is uploaded even on failure and excludes the source ZIP. Only the successful final verified source-package gate may upload `tria-distribution-linux`, containing the actual verified source ZIP. A partial graphics artifact is not proof of a source release. See the [R12 observed/failure controls](evidence/r12_ci_interface_controls.json).

See [the observed R5 release controls](evidence/r5_release_controls.json) for test environment and numerical evidence.

## Local Rust archives

Before expensive builds, run `python3 scripts/crate_bundle.py --preflight` from the tracked source root. It is read-only and reports all undeclared cross-crate literal sources, missing/untracked targets, conflicting copied destinations and unsupported includes; it does not automatically approve a new mapping. Run `python3 scripts/crate_bundle.py` with Cargo’s locked external dependencies cached. It produces the local `.crate` archives and an independent package-consumer report. Shared guide text, canonical scene schema and fixture bytes are copied from their single source into temporary staging folders, with compile-time include paths rewritten to remain inside each archive. Source checkout files are unchanged.

Every extracted crate is scanned for missing or cross-package literal Rust includes. The script then compiles and runs a fresh Ribbon rendering consumer, runs `tria` doctests and all archive-local `tria` CLI integration tests, runs `tria-wasm` asset-feature unit tests, and compiles the `tria-wgpu` window viewer example from the extracted archives with local Cargo patches only. The CLI schema/guide tests use required literal includes rewritten to staged archive-local paths. Both document bytes come from the single tracked source, and missing bytes fail compilation instead of reporting a skipped check as passing. The fresh crate report must include the separate `tria-cli-tests` gate. [R14 observed controls](evidence/r14_archive_cli_inputs.json) inspect the prior actual R11 crate and show the staged canonical bytes and independent tiny compiler missing-file controls; the full archive CLI result is established only when the production builder runs. A library-only build is no longer enough. Registry publication and a physical window rendering are not part of these gates.

[Observed R6 archive checks](evidence/r6_archive_controls.json) retain the actual original doctest error, package hashes, shared-include paths and copied-file digests, and results of the independent archive gates.

## Source distribution selection

`python3 scripts/package.py dist/tria-rs-source.zip` requires the built Studio HTML and the complete versioned crate inventory from `scripts/crate_bundle.py`. See the build sequence in [CONTRIBUTING](../CONTRIBUTING.md). Only tracked source files enter a checkout distribution. Packaging an already extracted source archive uses its manifest and checks every recorded source file before selecting it. Freshly rebuilt Studio and crate artifacts are permitted; extra stale crate filenames, missing artifacts, wrong package identities, omitted tracked crate source/test/example entries, unsafe or symlinked source files and invalid embedded WASM containers are rejected. `python3 scripts/test_package_inventory.py` exercises these controls with small synthetic fixtures; the package builder itself checks actual release artifacts. The archive also requires the fresh Web and Studio plus tested crate build-input reports, checks current source-controlled input hashes and actual artifact SHA-256, and preserves all three reports when repacking. `python3 scripts/test_web_sources.py` covers stale source, manual re-stamp rejection, exact generated output inventory and extracted-source repack. The npm prepack checks the Web binding and, in a source checkout, recalculates its Rust input inventory. This catches accidental stale same-version outputs; it is not a signature or independently trusted provenance. See [artifact bindings](ARTIFACT_BINDINGS.md).

### Portable archive names

A checksum-correct ZIP is not necessarily extractable. `verify_bundle.py` and the package writer reject file/parent conflicts, Windows device basenames and invalid characters, trailing dots or spaces, and collisions between path components under normalized Unicode casefold. The policy is deliberately conservative for cross-platform distribution: distinct names on a case-sensitive volume can collide on another filesystem. No filename is silently renamed; ordinary safe Unicode names remain valid. The same inventory check applies to tracked paths, SHA manifests, packaged ZIP entries and local crate member paths. [R11 controls](evidence/r11_portable_artifacts.json) show an actual extraction failure for a previously accepted file/parent conflict, actual Python Windows sanitizer alias controls, a genuine R9 archive and all 19 nested crate inventories passing, and a genuine frozen R10 binding checked in a Git checkout with `core.autocrlf=true`. These are integrity and portability checks, not authenticity or Windows/macOS hardware-run claims.
