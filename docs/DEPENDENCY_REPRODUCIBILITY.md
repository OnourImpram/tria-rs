# Dependency, offline and minimum Rust verification

Tria's five independent Cargo workspaces keep their own lockfiles: root core, `tria-wgpu`, `tria-wasm`, Studio, and the showcase game. The union includes platform-conditional and optional registry packages, even when they are not built on the current host. A successful Linux build does not establish an offline distribution for the other workspaces or targets.

## Exact lockfile and cache inventory

```sh
python3 scripts/dependency_inventory.py --report dist/dependency-inventory.json
# Optional: inspect the registry cache already on this machine, without a download.
python3 scripts/dependency_inventory.py --cargo-home "$HOME/.cargo" --report dist/cache-inventory.json
```

The report records the five lockfile SHA-256 digests, unique crates.io package identities and lockfile checksums, and every workspace that uses each version. Conflicting identities or unsupported external source types fail explicitly. A cache probe distinguishes a present unpacked source directory from the SHA-256 of an actual cached compressed `.crate` archive. Neither is a build or fresh security advisory scan.

The observed R8 source revision has 277 unique registry package identities. The local Linux runner held 220 matching cached archive digests and was missing 57 archives/source directories. A real five-workspace `cargo vendor --locked --offline` invocation stopped with missing `android-activity 0.6.1`. This is a cache-availability result, not a claim that Tria cannot compile for Android. Metadata queries across six host/WASM/mobile target triples succeeded in 25 of 30 workspace/target pairs; all five failures were `tria-wgpu` target-specific cache misses. Metadata resolution is not cross-compilation.

## Verify a complete vendor distribution

Run the [full packaging sequence](../CONTRIBUTING.md) with network access once to obtain the exact vendor sources, including those conditional on other platforms. The [Cargo vendor reference](https://doc.rust-lang.org/cargo/commands/cargo-vendor.html) documents `--sync`, `--versioned-dirs`, and `--locked`. Keep the generated source-replacement configuration. Then extract the full ZIP and run:

```sh
python3 scripts/verify_bundle.py
python3 scripts/verify_offline.py --preflight-only
python3 scripts/verify_offline.py
```

Preflight requires the exact directory set from all five lockfiles, each directory's locked package checksum in its Cargo-generated metadata, and every listed regular file with the expected SHA-256. There must be no missing, extra, symlinked or changed vendor files. It also verifies the distribution's source-replacement configuration. The metadata check is not a signature or independent reconstruction of the original registry archives.

A successful preflight explicitly reports **no build**. The full check uses both a newly empty Cargo home and a newly empty target directory, rather than inherited compiled artifacts. Its nine locked offline commands cover core (full and minimal), native GPU and its WebGL WASM library, the standalone WASM bindings (host tests and WASM target), Studio WASM, and the showcase game (host tests and WASM target). The result records commands, toolchain and status, with log tails on failure. This establishes Cargo's offline compilation and test behavior on the installed host/WASM toolchain; Cargo's offline mode is not a general OS network sandbox for arbitrary build scripts. Physical GPUs, mobile devices and other cross-platform binaries need their separate tests.

The CI `offline-vendor` job is explicitly available on a manual workflow run. It fetches the full vendor set once, then runs the same cold checks, independently of ordinary cached build jobs. The local R8 proof uses a tiny genuine Cargo-vendored fixture across all five workspace positions: all nine commands passed cold, a previously cached target location was unused, and a missing dependency unique to an omitted workspace or a changed vendor file was rejected before building. It does **not** claim that the actual full Tria vendor build ran on this partial cache.

## Declared minimum Rust version

The manifests declare `rust-version = "1.88"`. This is a compatibility policy, not evidence that every current dependency and target compiled with it. See Cargo's [rust-version reference](https://doc.rust-lang.org/cargo/reference/rust-version.html). The rolling `stable` toolchain in `rust-toolchain.toml` remains useful for ordinary tests; the [rustup toolchain reference](https://rust-lang.github.io/rustup/concepts/toolchains.html) explains selecting a numbered compiler as well as release channels.

The dedicated CI `msrv-linux-wasm` lane installs Rust 1.88.0 and the WASM standard library explicitly, uses `cargo +1.88.0 check --locked`, and covers both the core feature sets and all four standalone workspaces. It is separate from latest-stable and physical target testing; a configured job does not prove successful execution.

The R8 local verification used the actual official Rust 1.88.0 compiler (6b00bc388) and Cargo 1.88.0, with the same locked sources, not a copied manifest declaration. The ordinary installed stable toolchain was 1.100.1. The measured local commands and their exact statuses are in [the R8 evidence](evidence/r8_dependencies.json); do not infer MSRV compatibility of untested toolchains, platforms or later commits.

## Security review boundary

The previous RustSec snapshot described 257 registry packages. The current exact locked union is recorded here; it does not carry forward the older advisory comparison as a new scan. Run the separate RustSec review with an updated, trusted local advisory database as described in [SECURITY](../SECURITY.md). Dependency checksum integrity does not imply vulnerability absence.
