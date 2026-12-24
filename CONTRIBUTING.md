# Contributing to Tria.rs

The manifests declare Rust 1.88 as their minimum supported version. The dedicated pinned 1.88 Linux/WASM check lane tests that declaration independently of the rolling stable jobs; see [dependency reproducibility](docs/DEPENDENCY_REPRODUCIBILITY.md) for observed scope. `rust-toolchain.toml` selects the current stable one, with rustfmt, clippy and the target `wasm32-unknown-unknown`. The Python scripts need Python 3.11 or newer and no packages. The browser tests need Node.js, Playwright and a browser. [AGENTS.md](AGENTS.md) has the conventions of the code and the list of crates.

## Development loop

1. Reproduce a concrete failing case. For an import bug include a minimal redistributable fixture or generator. For rendering, report the adapter, OS, dimensions, target format and sampling mode.
2. Add a public API regression test. Cover nonfinite input, malformed relationships and stale handles where applicable. Preserve the last valid state if an operation is specified as transactional.
3. For cross-crate changes, document coordinate, ownership or data layout changes in a new [decision record](docs/decisions). Keep platform types out of the authoring model.
4. Run `python3 scripts/check.py` and `python3 scripts/consumer.py`. If you change what is drawn, also run `cargo test --manifest-path crates/tria-wgpu/Cargo.toml -- --ignored --test-threads=1`, which needs an adapter or a software driver and compares the GPU with the CPU renderer. `--adapter` of `check.py` runs only `readback.rs` of these tests, and `--window` opens a window. Run `python3 scripts/studio.py` and `node scripts/browser-smoke.cjs` when changing the Wasm or rendering path. Rebuild the modules of the web package with `python3 scripts/web_sources.py --build`. See [the benchmarking protocol](docs/BENCHMARK_PROTOCOL.md).
5. Include the commands run and failures observed. Keep historical measurements separate from new ones. Include feature and migration notes when public APIs change.

The CPU tests are useful without a GPU. A native adapter run is required for evidence about shader behavior. The CI jobs also describe the platform matrix. A workflow file represents configured checks. Only executed jobs prove a platform result.

## Packaging

These commands build an archive from the root, one without and one with the sources of all dependencies. Use a fresh directory for the vendor folder.

```sh
# Stage new source/fixture declarations first; preflight does not run Cargo.
python3 scripts/crate_bundle.py --preflight
cargo vendor --locked --versioned-dirs --sync crates/tria-wgpu/Cargo.toml --sync crates/tria-wasm/Cargo.toml \
  --sync apps/studio/Cargo.toml --sync apps/showcase-game/Cargo.toml ../tria-vendor
python3 scripts/notices.py ../tria-vendor
python3 scripts/web_sources.py --build
# Stage new Web binding and generated files before packaging.
git add packages/tria-web/wasm packages/tria-web/THIRD_PARTY.txt packages/tria-web/LICENSE-*
python3 scripts/studio.py
python3 scripts/crate_bundle.py
python3 scripts/package.py ../tria-rs-source.zip
python3 scripts/package.py ../tria-rs-full.zip --vendor ../tria-vendor
```

The crate bundler stages package manifests with exact local dependency versions, relocates shared fixture, canonical scene schema and guide references for standalone tests, examples and doctests, and includes license files. It omits registry lookup and package lockfiles for these local tarballs. A fresh program compiles against the extracted packages via Cargo patches and renders a pose. The archive gates also run the standalone `tria` CLI integration tests (including exact schema and guide scenes), doctests, WASM asset tests and the wgpu viewer compile. Missing copied documentation fails the CLI test compilation instead of silently passing. All five lockfiles remain in the distribution. No remote publication occurs. `tria-wgpu`, `tria-wasm` and both applications are marked private for Cargo publication. A registry release requires name and ownership review and an ordered release of dependencies.

`package.py` writes `BUNDLE.json` and `SHA256SUMS` into the archive. From a Git checkout, the archive writer enumerates all regular tracked source files (working-tree bytes), not recursive directory globs. Untracked local files, targets, editor settings and generated intermediate browser glue are not included. From a verified extracted archive, it validates every inventoried source file against the archived manifest; modified sources must be packaged from a Git checkout. The complete build flow above is required: the built Studio HTML must contain the compressed WASM module, and the `dist/crates` directory must contain exactly the versioned local crates derived from the source manifests, each with matching normalized Cargo name/version and tracked crate membership (except package lockfiles; the source ZIP retains them). Missing, unexpected or malformed artifacts stop packaging before replacing the existing ZIP. Use portable filenames: no file/parent collisions, Windows device names or invalid characters, trailing dots/spaces, or case/Unicode-equivalent aliases; safe Unicode filenames are accepted unchanged. In addition to membership, the generated Studio and crate validation reports bind source-controlled build inputs and actual artifact hashes. Packaging rejects stale inputs or altered files; Git commit signatures and independently trusted build provenance remain outside this local integrity mechanism. The fresh Studio builder writes `dist/Tria-Studio.html.build.json`; the crate builder always retains `dist/crate-check.json` next to `dist/crates/`. These reports are required and preserved in the distribution. The Web modules have a separate fresh binding in `packages/tria-web/wasm/BUILD_BINDING.json`; `--update` can record local manual bytes but cannot make them eligible for release. Stage the fresh Web generated files before creating the source ZIP. `studio.py --no-build` is a preview-only reuse mode, not a release binding. See [artifact bindings](docs/ARTIFACT_BINDINGS.md) for input boundaries and exact validation. It validates the supplied external package checksums against the lockfiles. Extract the ZIP, run `python3 scripts/verify_bundle.py`, then run `python3 scripts/verify_offline.py` on the full distribution. The latter requires Rust, the Wasm target and platform build tools. It verifies the exact locked vendor inventory first, then uses an empty Cargo home and an empty target directory for locked offline checks of all five workspaces on the host and WASM. A complete vendor-source audit or build is not established by a partial host registry cache.
