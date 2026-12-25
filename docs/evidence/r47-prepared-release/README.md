# R47 native Prepared timing: extracted public evidence

This directory contains the independently checked numeric extraction of two
actual native release benchmark runs and the exact **test-only** reproduction
patch. It does not contain the original executor logs, binary, private
filesystem paths, or original ZIP. This is a derived public receipt, not a
byte-identical redistribution of the raw evidence.

- Original private archive: 43,690 bytes, SHA-256
  `7722388169d6764b8fe50b82b68484ac798e986efa449251adb9702793073d9b`.
- Original run 1 log: 153,253 bytes, SHA-256
  `04300093fa18be0adbfc6df85baa0eecd03a149db4c3fe77f720622fdd6306de`.
- Original run 2 log: 153,248 bytes, SHA-256
  `26d4e9cb5ad8b5efd8a26933e15b0111473350221969ef470597c8d14acdbc02`.

Each numeric CSV row was extracted from its corresponding original guard or
timing marker, with route, phase, order, repetition count and integer elapsed
nanoseconds preserved. The original logs were independently verified before
extraction. [source-map.json](source-map.json) records the fixture scope,
source object identities, executable digest and extraction provenance.
[control-rows.csv](control-rows.csv) has 112 exact controls;
[timing-samples.csv](timing-samples.csv) has 2,688 measured batch-average
samples. [summary.json](summary.json) records the descriptive statistics.

Run the standard-library-only verifier to check public file digests, the
complete row inventory and recomputed summary without any original private
log or external service:

```sh
python docs/evidence/r47-prepared-release/verify.py
```

## Reproduce in a disposable source checkout

The benchmark used the exact frozen R47 tree
`ae975554e7b6394892f81ad88edcb13ea3ecc26d`, plus the
[encoded test-only patch](test-only.patch.b64), decoded SHA-256
`bfe2059e9eabff7680e57b51237c6910f2cd4b0ba4631eabcca7fc6d714b62eb`.
These are source provenance identifiers, not a claim that an isolated helper
commit exists on a public ref. Compare the original path blob hashes in
[source-map.json](source-map.json) against the checkout before applying the
patch. The patch adds only a cfg(test) counter-write suppression flag and an
ignored timing test, not a runtime API or loader/shader/manifest change.

The patch is base64-encoded to retain the required unified-diff context
whitespace byte-for-byte. From the repository root, with matching source
anchors, decode and verify its original length and digest with portable
standard-library Python before applying it:

```sh
python -c "import base64, hashlib; from pathlib import Path; p=base64.b64decode(''.join(Path('docs/evidence/r47-prepared-release/test-only.patch.b64').read_text(encoding='ascii').splitlines()), validate=True); assert len(p)==11123 and hashlib.sha256(p).hexdigest()=='bfe2059e9eabff7680e57b51237c6910f2cd4b0ba4631eabcca7fc6d714b62eb'; Path('r47-prepared-timing-test.patch').write_bytes(p)"
git apply --check r47-prepared-timing-test.patch
git apply r47-prepared-timing-test.patch
cargo test --locked --release --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib r47_material_memo_prepared_paired_timing -- --ignored --nocapture --test-threads=1
```

The measured executable used Rust 1.101.0 release mode on an x86_64 Linux
AMD EPYC 9V74 cloud CPU, pinned logical CPU 3. Two fresh processes, four
prebuilt Frame snapshots per workload/preparation flag, 24 alternating
ABBA/BAAB blocks, 48 samples per route and 12–128 calls per sample. Source
packing counter writes were disabled during timing in both routes, with
test-only checks remaining. Shared-host scheduling and thermal conditions
were uncontrolled. For precise affinity reproduction, build with
`--no-run` and invoke the emitted exact test executable with the same test
selector using an available pinned logical CPU (e.g. `taskset -c 3`).
No timing threshold is asserted.

This measures complete native `Prepared::new` and destruction of its result
on the current compact R47 record representation, memo enabled versus the
same source's private memo-disabled path. It excludes Stage extraction,
renderer initialization, GPU work, queue submission, fence waits, image
readback and browser overhead. Batch-average p95 is not individual
per-frame p95. No full R46-vs-R47 submission, FPS, hardware-GPU or general
Three.js speed claim is made.
