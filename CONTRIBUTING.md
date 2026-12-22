# Contributing to Tria.rs

Start with the source package. Rust 1.88.0 is pinned. Python scripts use the standard library on Python 3.11+ and the local Cargo installation. The browser tests use Node.js, Playwright and a Chromium test browser. See the [quickstart](README.md) for tool installation.

## Development loop

1. Reproduce a concrete failing case. For an import bug include a minimal redistributable fixture or generator. For rendering, report the adapter, OS, dimensions, target format and sampling mode.
2. Add a public API regression test. Cover nonfinite input, malformed relationships and stale handles where applicable. Preserve the last valid state if an operation is specified as transactional.
3. For cross-crate changes, document coordinate, ownership or data layout changes in a new [decision record](docs/decisions). Keep platform types out of the authoring model.
4. Run `python3 scripts/check.py` and `python3 scripts/consumer.py`. For changes involving native surfaces or draw results, add the `--adapter --window` flags to the first command. Run `python3 scripts/studio.py` and `node scripts/browser-smoke.cjs` when changing the Wasm or rendering path. Rebuild the modules of the web package with `python3 scripts/web_sources.py --build`. See [the benchmarking protocol](docs/BENCHMARK_PROTOCOL.md).
5. Include the commands run and failures observed. Keep historical measurements separate from new ones. Include feature and migration notes when public APIs change.

The CPU tests are useful without a GPU. A native adapter run is required for evidence about shader behavior. The CI jobs also describe the platform matrix. A workflow file represents configured checks. Only executed jobs prove a platform result.

## Packaging

Run `cargo fetch --locked` for the root, the GPU crate and Studio when using the lean source tree on a new machine. To rebuild the release locally, use the commands below from the root. The full distribution already includes the vendor directory. Use a fresh directory for a vendor refresh.

```sh
cargo vendor --locked --versioned-dirs --sync crates/tria-wgpu/Cargo.toml --sync apps/studio/Cargo.toml ../tria-vendor
python3 scripts/notices.py ../tria-vendor
python3 scripts/studio.py
python3 scripts/crate_bundle.py
python3 scripts/package.py ../tria-rs-round3-source.zip
python3 scripts/package.py ../tria-rs-round3.zip --vendor ../tria-vendor
```

The crate bundler stages package manifests with exact local dependency versions, relocates fixture references for the facade's standalone tests and example, and includes license files. It omits registry lookup and package lockfiles for these local tarballs. A fresh program compiles against the extracted packages via Cargo patches and renders a pose. All three application/workspace lockfiles remain in the distribution. No remote publication occurs. The GPU crate and Studio are marked private for Cargo publication. A registry release requires name and ownership review and an ordered release of dependencies.

The archive writer excludes local targets, editor settings and generated intermediate browser glue. It validates the supplied external package checksums against the lockfiles. Extract the ZIP, run `python3 scripts/verify_bundle.py`, then run `python3 scripts/verify_offline.py` on the full distribution. The latter requires Rust, the Wasm target and platform build tools. It sets an empty Cargo home and disables Cargo network use.
