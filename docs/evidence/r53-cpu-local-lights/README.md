# R53 native CPU local-light measurement receipt

This directory is a public-safe numeric extraction of actual native runs:
one legacy/legacy null process and two optimized paired processes. No timed
sample was excluded. The original actual logs were independently checked
for their exact ordered marker inventories, real process CPU affinity,
zero exit codes and complete test successes before extraction.

- `timings.csv`: all 1,008 measured per-call batch-average nanosecond samples.
- `controls.csv`: all 63 actual image/depth control digest rows: 14 each from
  original debug, corrected debug and corrected release, plus seven per
  timing process. The Rust tests assert complete same-run image/depth equality;
  recorded digests bind cross-run results, not archived pixel arrays.
- `summary.json`: independent summary from the original timing logs, including
  all medians, p95 batch averages, extrema and all paired-block ratios.
- `source-map.json`: exact measured source anchors, Rust/CPU information,
  binary hashes, original raw-file hashes and original operation witnesses.
- `baseline-test-only.patch.gz.b64`: byte-preserving gzip/base64 encoding of
  the exact original test-only patch used for the legacy/legacy null build.
- `verify.py`: standard-library independent replay of the public numeric
  inventory, controls, summaries and source/patch integrity.
- `SHA256SUMS`: public file digests.

Run `python3 docs/evidence/r53-cpu-local-lights/verify.py` from the repository
root. Follow [the CPU renderer note](../../CPU_LOCAL_LIGHT_PREPARATION.md)
for a new paired run. The null sample's two route labels refer to the same
original local-light implementation, not two different optimizations.

For a new null run, start an isolated checkout of exact original source
`99d1b24b91be16abb4e68fbc0796f591e7dc9ffe`. From this receipt directory
in the current checkout, decode the test-only patch, before applying it
in that isolated original checkout:

```sh
python3 -c 'import base64,gzip,hashlib,pathlib; p= gzip.decompress(base64.b64decode(pathlib.Path("baseline-test-only.patch.gz.b64").read_bytes())); assert hashlib.sha256(p).hexdigest()=="a82de4a6d6770ee68012bb9ddb894c2d7768312ff5f2b5f31f0622214cde4e60"; pathlib.Path("baseline-test-only.patch").write_bytes(p)'
```

Use `git apply` with the decoded patch path in that isolated checkout and
the same ignored native release test selector. The baseline's non-ignored
work-count test is expected to fail before the optimization; the ignored
null benchmark is expected to pass with exact images/depth.

This is an extracted receipt; it does not assert byte identity with the
original private logs or preserve the complete private environment.
Measurements are scoped to the recorded shared CPU host, not physical GPU
timing, browser frame rate, single-frame p95, or universal performance.
