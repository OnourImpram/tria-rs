# R32 GLB dependency manifest: scoped native evidence

This directory preserves the **original** native-only validation run. Its overall
conclusion was **failure, solely from three rustfmt line-layout differences**.
Its behavioral tests and strict Clippy gates passed in every tested feature
configuration. No fresh WASM, Web SDK execution, browser, or GPU rendering was
performed in this run. The later integrated gates must validate the exact
formatted source and fresh bindings separately.

| Item | Exact value |
|---|---|
| Tested source | `bff17ce4465ec1219f63e9d04dab44cdb6603e70` |
| Tested tree | `8e818a742762c7227bb7185a3faac7e35dc25b47` |
| Temporary helper | `7538ff1964196c76d7fa86a3a6f387287053ad3c` |
| Run / job | [51633302336](https://github.com/OnourImpram/tria-rs/actions/runs/51633302336) / 159597697172 |
| Artifact ID | 17786923426 |
| Raw archive | [original-run.zip](original-run.zip), 21,203 bytes |
| SHA-256 | `7a34fd8e3e1e9b8e60b1bc7c538496d257d7d748a47547b1cc2648f8db9719a9` |
| Whitespace-only corrected source | `cea42595e0f1367ea542dadc91500f905b91f27a` |
| Corrected source tree | `f07e84056095b370de71db81e02cdf17cdaae18b` |

The hosted Ubuntu 24.04 runner used stable rustc 1.101.0
(4fe83d837, 2026-12-22), Cargo 1.101.0 (6b5fa4792, 2026-12-16),
rustfmt 1.12.0-stable and Clippy 0.1.101. Before running commands, the
helper verified its two-path workflow-only change, detached the exact tested
source/tree, recorded source file digests and checked source cleanliness.
Source/tree remained unchanged afterward.

| Gate | Actual |
|---|---:|
| New named GLB manifest tests, default | 5/5 |
| New named GLB manifest tests, no-default | 5/5 |
| New named GLB manifest tests, all-features | 5/5 |
| Full asset suite, default | 84 passed |
| Full asset suite, no-default | 78 passed |
| Full asset suite, all-features | 93 passed |
| Strict Clippy default/no-default/all-features | 3/3 passed |
| WASM crate source formatting only | Passed |
| Asset crate formatting | **Failed (exit 1)** |
| Final source identity and cleanliness | Passed |

The full suite counts include the five new tests again and doc tests;
they are not additional distinct regressions. The five named groups cover the
GLB embedded BIN logical charge combined with repeated external declarations,
borrowed versus owned resource budgets, container BIN span and zero padding,
external-only GLB without BIN, URI-less meshopt placeholders and required
extension precedence without resource resolution. This is bounded metadata
admission, not full decoder or renderer conformance.

The correction applies **only** the three exact formatter hunks captured in
`fmt-assets.log`: one condition line in `crates/tria-assets/src/gltf/mod.rs`
and two assertion expression lines in the new tests. Non-whitespace bytes
are identical in each affected file. Neither a standalone corrected native
rerun nor a fresh Web build is claimed here. The original wrapper failure is
retained rather than replaced or reclassified.

The prior Web baseline separately confirmed two controls and five desired
external GLB URL cases failing specifically on native MissingResource. That
shared raw baseline is kept once in the R32 guarded baseline evidence; it is
not duplicated here. The new Web/raw tests require fresh generated bindings.

## Recheck the original artifact

```sh
python3 - <<'PY'
import hashlib, zipfile
with open("original-run.zip", "rb") as f:
    data = f.read()
assert len(data) == 21203
assert hashlib.sha256(data).hexdigest() == "7a34fd8e3e1e9b8e60b1bc7c538496d257d7d748a47547b1cc2648f8db9719a9"
with zipfile.ZipFile("original-run.zip") as z:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names)) == 20
    covered = set()
    for line in z.read("SHA256SUMS").decode().splitlines():
        digest, path = line.split(None, 1)
        path = path.removeprefix("./")
        assert hashlib.sha256(z.read(path)).hexdigest() == digest
        covered.add(path)
    assert covered == set(names) - {"SHA256SUMS"}
    print(z.read("source-receipt.json").decode())
    print(z.read("status.tsv").decode())
    print(z.read("suite-witness.tsv").decode())
PY
```

The original ZIP is unmodified and contains raw commands, exits, source digests,
all per-gate logs, exact named-test witness, full-suite counts and the format
diff. ZIP CRC and all 19 internal file hashes were independently verified.
[receipt.json](receipt.json) records the verification and precise correction
mapping. Temporary workflow helper commits are not production source.
