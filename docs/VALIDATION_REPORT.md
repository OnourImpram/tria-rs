# Tria.rs 0.3.0-alpha.1 · Validation report

**Run date · 15 December 2026**  
The engineering baseline is the recovered round 1 ZIP. Its 21 Rust files contained 2,598 physical lines. This distribution contains 83 Rust files and 15,420 physical lines including tests, examples and benches. The 55 Rust files under source directories contain 11,938 lines. These counts exclude the vendor tree and generated Wasm. See [inputs](SOURCE_ARCHIVES.json) and the extracted bundle's BUNDLE.json for the accounting.

## Gates

| Check | Result | Evidence |
|---|---|---|
| Eight root packages | 123 passed with debug assertions and 123 passed in release | [core](evidence/core.json) |
| Facade without default features | 9 passed, including the public example | [core](evidence/core.json) |
| GPU library | 5 unit checks and 1 documentation example passed. All 6 adapter tests were subsequently run and passed | [GPU](evidence/gpu.json) |
| Studio | 2 passed, covering four exhibits, framing, invalid data, geometry selection and local OBJ | [Studio](evidence/studio.json) |
| Code quality | Three workspaces passed rustfmt, native Clippy with all targets and features, rustdoc with warnings denied, and Wasm library Clippy | [core](evidence/core.json), [GPU](evidence/gpu.json), [Studio](evidence/studio.json) |
| Native window | winit on Xvfb presented three frames. Final frame had 81 instances, 66,096 triangles, five indexed color draws, five shadow draws and zero new mesh or texture uploads | [GPU](evidence/gpu.json) |
| Native offscreen | Actual Vulkan commands, image readback, MSAA, PCF shadows, filtering, texture addressing, eviction, masks, alpha, sRGB conversion and depth exercised | [results](evidence/frame_comparison.txt), [PNG captures](evidence/images) |
| Local HTML | Chrome 134 and 159 passed file startup, WebGPU, CPU mode, sample changes, selection, controls, effects, PNG pixel checks, model loading, invalid file recovery and mobile-width layout. No external HTTP requests were observed | [Chrome 134](evidence/chrome-134.json), [Chrome 159](evidence/chrome-159.json) |
| Numerical reference | 76,800 output groups, 680,960 scalar comparisons, zero groups outside the recorded tolerance | [comparison method](NUMERICAL_VALIDATION.md) |
| External assets | 53 of 72 paths instantiated, 52 passed the extended exercise. All 28 accepted GLB paths produced visible output across 60 CPU frames | [path-level findings](ASSET_CORPUS.md) |
| External consumer | A temporary Rust application outside the workspaces rendered and picked the four-triangle ribbon. It then built the README program, rendered a 512 × 512 PPM and checked its center hit | [consumer harness](../scripts/consumer.py) |
| Local packages | Nine normalized .crate tarballs were unpacked into a fresh consumer with Cargo patches. It compiled both backend types and rendered the animated ribbon on CPU | [archive hashes](evidence/packages.json) |
| Empty Cargo home | The vendored tree passed the root test suite, native backend all-target checks and Wasm Studio compilation with offline resolution | [commands](evidence/offline.json) |
| Dependency versions | Compared 257 registry package versions with a pinned RustSec advisory database snapshot. Two indirect dependencies matched maintenance notices | [triage](evidence/advisories.json), [limits](../SECURITY.md) |

**137 successful Rust test cases** in the primary run count the root suite once, six regular GPU checks, six adapter checks and two Studio tests. Repeated build profiles, reduced feature runs, browser actions, corpus inputs and numerical comparisons are excluded from that total. The main script's root, GPU and Studio records contain 20 completed checks. An ignored adapter test in the default command is expected and must appear again in the explicit adapter run.

## Platform boundary

- Linux x86-64 ran Rust 1.88.0, native winit in Xvfb and Mesa Vulkan llvmpipe in software. Chrome used a test SwiftShader Vulkan configuration. The browser driver flags are in the [smoke test](../scripts/browser-smoke.cjs).
- The Windows GNU target passed `cargo check --workspace --locked --target x86_64-pc-windows-gnu` and `cargo check --manifest-path crates/tria-wgpu/Cargo.toml --all-features --examples --locked --target x86_64-pc-windows-gnu`. No native Windows application was linked or run.
- Physical GPU behavior, macOS Metal, Windows DX12, actual mobile devices, Firefox and Safari remain unverified. A narrow Chrome viewport tests layout only. The configured GitHub Actions jobs have not been executed remotely here.
- Performance measurements are scoped to the [specific workloads](BENCHMARK_PROTOCOL.md). No general claim of Three.js parity or relative rendering speed follows from them.
- Sampled frames and bounded parser tests do not constitute conformance certification, prolonged memory testing or a comprehensive security audit. See the [release boundaries](ROADMAP.md).

## Reproduce

```sh
python3 scripts/check.py --group core --report dist/core.json
python3 scripts/check.py --group gpu --adapter --window --report dist/gpu.json
python3 scripts/check.py --group studio --report dist/studio.json
python3 scripts/consumer.py
python3 scripts/studio.py
node scripts/browser-smoke.cjs
python3 scripts/crate_bundle.py
```

The standalone browser report records the HTML SHA-256. Compiler paths, build environments and wasm-bindgen output can affect binary identity on a rebuild. Compare semantics and pixels on new builds. Use the bundle checksum verifier for the exact delivered files. For the Three.js comparisons supply the original external ZIP identified in [the source audit](THREEJS_SOURCE_AUDIT.md).
