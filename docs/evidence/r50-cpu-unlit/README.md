# R50 CPU unlit raster measurement receipt

This is a public-safe numeric extraction of actual scoped native measurements.
It contains every timed sample from the fresh recovered legacy/legacy null
run and the two final production-enabled paired runs (864 rows); no outlier
was removed. The original private raw logs were independently checked before
extraction. Their byte counts and hashes are in `source-map.json` and
`summary.json`; this directory is **not** a byte-identical copy of those logs.

- `timings.csv`: per-frame average nanoseconds for each timed batch, by
  phase, workload, block, slot, route and repetition count.
- `controls.csv`: 54 actual recorded coverage and RGBA/depth digest rows.
  The native tests assert full same-run RGBA and depth equality. These
  extracted digests bind cross-run recorded image results, not archived pixels.
- `summary.json`: independent calculation from the complete raw logs.
- `source-map.json`: exact measured source blobs, toolchain, surfaced CPU
  and executable digests. The local source rehearsal identifier is not a
  public release ref.
- `verify.py`: standard-library replay of the exact numeric inventory, all
  medians, p95 batch-average latencies, paired-block summaries and controls.
- `SHA256SUMS`: checksums of the public files.

Run `python3 docs/evidence/r50-cpu-unlit/verify.py` from the repository root.
To reproduce a new actual measurement, use the native release test command
in [CPU_OPAQUE_UNLIT_RASTER.md](../../CPU_OPAQUE_UNLIT_RASTER.md).
The null run's route names are labels for two identical legacy kernels; they
do not mean the optimization was enabled. The final runs use both code paths
in one binary, with the public renderer default also checked against both
explicit routes. Source restoration and a fresh actual replay were required
after an executor reset; earlier prototype timing files are not included or
represented as retained raw data.

Shared cloud AMD EPYC 9V74 CPU, one worker pinned to logical CPU 3, Rust 1.101.0
release profile. These are scoped host measurements, not hardware GPU timing,
browser frame rate, worst-case latency, or universal performance guarantees.
