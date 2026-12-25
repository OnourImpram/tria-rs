# R31 native glTF dependency preflight: actual scoped validation

These are the two unmodified GitHub Actions evidence ZIP archives for the native
dependency manifest workstream. Both were independently read in memory: exact
archive length and SHA-256 matched the hosted receipt, ZIP CRC verification passed,
all 18 member names were unique, and `SHA256SUMS` covered and verified all 17
other members. Each archive is stored once, without extracted log duplicates.

## Source and runner identity

Both runs used the standard Ubuntu 24.04 hosted runner and the repository's
stable toolchain: rustc 1.101.0 (4fe83d837, 2026-12-22), Cargo 1.101.0
(6b5fa4792, 2026-12-16), rustfmt 1.12.0-stable and Clippy 0.1.101
(4fe83d837d, 2026-12-22), x86_64-unknown-linux-gnu. Each workflow verified its
helper-only delta, detached the exact production source/tree before commands,
recorded source file hashes, and verified the production source was clean afterward.

| | Original scoped run | Corrected scoped run |
|---|---|---|
| Source commit | `614fa574ef93ef6bb0d79055a7a47732a187a996` | `a3128af89f8c8c8a0a5314294ce05e58e57b065e` |
| Source tree | `acc83552d1af5037b307498a8b7b7ac7efef9845` | `155b294e3513ffaf58cefdfd87e235e2346d1a9e` |
| Helper commit | `91bc5a7884de5b23f9f77eeff9ecb75a08c5c088` | `0990338b179da524d46457c6ea549b355a61233d` |
| Run / job | [51618663885](https://github.com/OnourImpram/tria-rs/actions/runs/51618663885) / 159548706440 | [51619722219](https://github.com/OnourImpram/tria-rs/actions/runs/51619722219) / 159552269291 |
| Conclusion | Failure (fmt and feature-off strict lint only) | Success |
| Artifact ID | 17782215365 | 17780829757 |
| Original filename | tria-r31-native-manifest-51618663885-1.zip | tria-r31-native-manifest-v2-51619722219-1.zip |
| Archive | [original-run.zip](original-run.zip) (21,687 bytes) | [corrected-run.zip](corrected-run.zip) (19,768 bytes) |
| ZIP SHA-256 | `df1de0b3ec47b97631ed04daf7ad7afc7a1ef854527d43e8dbf4d7c2e954e337` | `5060945f129a54936542aeae7f3e0cb94955f66f24a2c5ff22d2f98d8d8532d8` |

## Scope and results

Each run invoked `cargo test --locked -p tria-assets --test r31_gltf_dependency_manifest`
separately under default (Draco), no-default-features and all-features. The
workflow checked every named test's successful output plus its exact
10-pass/0-fail/0-ignored/0-filtered summary. The complete package test suites
were also run in all three feature configurations. Those suite totals include
the manifest tests again, as well as existing tests and doc tests; they are
not counts of distinct new tests.

| Gate | Original | Corrected |
|---|---:|---:|
| Named manifest tests, default | 10/10 | 10/10 |
| Named manifest tests, no-default | 10/10 | 10/10 |
| Named manifest tests, all-features | 10/10 | 10/10 |
| Complete asset suite, default | 79 passed | 79 passed |
| Complete asset suite, no-default | 73 passed | 73 passed |
| Complete asset suite, all-features | 88 passed | 88 passed |
| Package rustfmt check | Failed (exit 1, format differences) | Passed |
| Strict Clippy, default | Passed | Passed |
| Strict Clippy, no-default | Failed (exit 101, dead-code lint) | Passed |
| Strict Clippy, all-features | Passed | Passed |
| Final source identity/cleanliness | Passed | Passed |

The first run's native behavioral tests passed in all feature configurations,
but its overall conclusion was correctly a failure. The raw format diff is
recorded in `fmt.log`. The no-default strict Clippy failure was confined to
Draco-only wire fields in `raw.rs` that predated this work: that file had
identical bytes at final R30 (8a15dc8e...) and the first tested source
(blob 0de6c2f8baa170a1e39494ec711f8103c69648e9). This is a feature-specific
lint failure, not evidence of a runtime defect.

The corrected source applies only the reported formatting changes, precise
field-local `cfg_attr(not(feature = "draco"), allow(dead_code))` annotations
for the four existing typed fields (without changing their Serde schema),
and a negative malformed OPTIONAL Draco metadata assertion within the
existing feature-gate test. The corrected run passed that same named test
under all three feature configurations. Its native preflight and legacy
loader both reject the malformed typed descriptor before any resolver call.

The native manifest shares source/metadata/version/required-extension gates
with final import. It returns unique literal external URI names (buffer order,
then image order) and checks the necessary logical byte lower bound for
each declared external buffer before deduplication. It performs no external
resolution or embedded/image decoding. This is dependency metadata admission,
not full asset validation, transport readiness, or renderer conformance.

## Recheck this evidence

```sh
sha256sum original-run.zip corrected-run.zip
python3 - <<'PY'
import hashlib
import zipfile
for name in ("original-run.zip", "corrected-run.zip"):
    with zipfile.ZipFile(name) as z:
        assert z.testzip() is None
        members = z.namelist()
        assert len(members) == len(set(members)) == 18
        covered = set()
        for line in z.read("SHA256SUMS").decode().splitlines():
            digest, path = line.split(None, 1)
            path = path.removeprefix("./")
            assert hashlib.sha256(z.read(path)).hexdigest() == digest
            covered.add(path)
        assert covered == set(members) - {"SHA256SUMS"}
        print(name, z.read("source-receipt.json").decode())
        print(z.read("status.tsv").decode())
PY
```

The exact raw command output and exit codes are inside each archive
(`commands.tsv`, `status.tsv`, `manifest-witness.tsv`, `source-files.sha256`
and per-gate logs). [receipt.json](receipt.json) records the independently
checked source and result metadata. The first archive is retained as failed,
not relabeled or replaced by the corrected evidence. Temporary workflow helper
commits are not part of production source.

These scoped **native** results do not verify fresh WASM, the Web asynchronous
transport or raw bridge, GPU/browser rendering, external producer assets,
full integrated R31, or published distributions. Those are separate gates.
