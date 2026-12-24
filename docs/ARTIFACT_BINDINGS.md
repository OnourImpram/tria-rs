# Fresh local build-input bindings

The source distribution contains a self-contained Studio and nineteen local `.crate` packages. Before this gate, matching artifact names, versions, member inventory and ZIP checksums could all be correct while the tracked source had changed after building the artifact. The [R9 controlled evidence](evidence/r9_artifact_bindings.json) reproduces that exact mismatch using real prior release bytes and harmless local source edits.

## Build and package

```sh
python3 scripts/studio.py
python3 scripts/crate_bundle.py
python3 scripts/package.py dist/tria-rs-source.zip
python3 scripts/verify_bundle.py dist/tria-rs-source.zip
```

The builders record deterministic JSON sidecars:

- `dist/Tria-Studio.html.build.json`: hashes all selected Studio build inputs, the built HTML, the compiled WASM and the embedded WASM module. The default build runs locked Cargo and wasm-bindgen. `--no-build` writes a `reused_wasm_unverified` record for local previews, which is not eligible for a release ZIP.
- `dist/crate-check.json`: hashes the exact tracked crate staging inputs and every output archive, and retains results of the isolated archive/include/consumer/doc/asset/viewer gates. An optional external `--report` is a copy, not a replacement for the sidecar next to `dist/crates/`.

The source-controlled input hash set is recalculated before and after each build, and at packaging. Crate inputs are all tracked crate files (including tests, examples and fixtures), the root Cargo configuration, lockfile, toolchain, licenses, guide and packaging scripts. Studio inputs follow local Cargo path dependencies transitively, bind their manifests, source and shader trees, literal compile-time includes and path-attribute references, the Studio-specific lockfile, template, node editor, licence notices and build scripts. Build-script packages are conservatively bound as whole packages, and an unsupported nonliteral include fails instead of being silently omitted. The source selection policy includes the applicable build/packaging scripts and does not bind unrelated evidence reports or documentation.

Reports record the fixed command contract, actual Cargo/Rust versions and, for Studio, wasm-bindgen/Python/zlib versions. Relevant compiler flags and Cargo configuration contents are recorded by digest, without publishing raw private options. These environmental digests identify recorded build options, not a requirement that a later extraction machine have the same environment. Source-controlled contract changes invalidate old bindings. The package gate needs no compiler; it verifies both fresh-mode reports, exact input inventories and output hashes (and the Studio embedded-WASM digest). Existing artifact containers, crate identity and member-inventory checks remain.

Extracting a verified ZIP and packaging it again retains the sidecars exactly. Rebuilding either artifact requires its corresponding fresh report, and changes to unrelated evidence files do not require another Wasm build. Older releases without bindings remain historical archives; they must undergo a fresh build to satisfy the new gate.

These are local source-to-output freshness and integrity checks. The metadata is not signed, and an adversary able to forge the source, reports and artifacts can forge the recorded hashes. Do not treat this mechanism as third-party attestation or proof of supply-chain authenticity. The historical R7 fixture replay in the evidence uses deliberately synthetic binding metadata solely to exercise the validator; genuine R9 sidecars are emitted only by the production builders after their checks.
