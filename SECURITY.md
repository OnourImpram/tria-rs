# Security and scope

The current version is 1.0.0. It has had no outside security review. Treat new model data as untrusted. Do not provide credentials, private model files or personal information with a report. Use a private maintainer channel for sensitive defects. No public vulnerability intake address is configured by this source archive.

## Deployment guidance

- The core import functions read memory and never fetch URLs themselves. Map each permitted sidecar URI explicitly to trusted bytes. Do not concatenate an asset-provided path onto a filesystem root or automatically retrieve remote URLs.
- Review [actual parser limits](docs/ASSETS.md). Bound input bytes, output pixels, primitive count, morph expansion, frame count and concurrent jobs separately. Constrain memory, CPU and wall time at the process boundary for a public conversion service. No in-process parser budget protects against every form of resource exhaustion.
- The `tria` command reads image files and glTF side files only from the folder of the scene or model. `tria mcp` opens no files and no network connections. It refuses scenes whose drawing would take minutes, but has no limit in seconds.
- Studio reads a local file in the browser. Test runs verify no HTTP requests during the recorded interactions. CPU rendering and parsing occur on the browser thread, so large inputs can cause a stall. The browser smoke script's software-rendering switches belong in an isolated test session.
- Signed releases, binary provenance attestations, third-party review, long fuzz campaigns and a registry security contact are outside this distribution. An archive from `scripts/package.py` holds a list of checksums, which `scripts/verify_bundle.py` checks. The list finds damage. Build-input bindings additionally detect stale local artifacts. Neither mechanism proves who made the archive or authenticates an untrusted report.
- Report a minimal input, exact version, observed failure, expected behavior and any required adapter or platform details. Regression tests should be small, redistributable and deterministic.

## Dependency review

The [inventory](docs/DEPENDENCIES.csv) and the [version comparison](docs/evidence/advisories.json) were made before version 1.0.0. They cover the 257 registry packages of the three lockfiles of that time, not the packages added since, among them `draco-core`, `ktx-rs`, `exr` and `skrifa`. There are five lockfiles now. `python3 scripts/dependency_inventory.py` produces their current exact registry-package/checksum union, and the vendored release checker validates each listed file. This is dependency integrity evidence, not a new RustSec advisory scan; repeat the advisory comparison separately before release. The old one records the exact RustSec advisory-db Git commit, archive digest, matched names, excluded versions and maintenance warnings. Reproduce with a local ZIP of [the database](https://github.com/RustSec/advisory-db) and `python3 scripts/check_advisories.py PATH_TO_DB_ZIP`. It uses the Rust semver library and skips withdrawn records.

At the recorded snapshot two indirect dependencies needed maintenance review. `paste 1.0.15` enters via metal and wgpu-hal. `ttf-parser 0.25.1` enters via the optional native window decoration stack. Neither is in Studio's normal Wasm dependency tree. Recheck their upstream replacements. Version filtering alone cannot certify that the code is secure, detect unpublished issues or replace independent inspection.
