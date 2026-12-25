# Round 21: bounded physics timing and exact work counts

**Production source:** `a00f61732ac9e15d1a9de4ec959d6a26e8d5a127` (R20).
**Fixed earlier baseline:** `901d12ac7a9452dac32eb1c88421f6aff762dd49` (before R6's inactive-pair pruning). The identical `r6_audit.rs` benchmark file was copied into the isolated baseline checkout; its contents were checked byte-for-byte before measuring. The earlier baseline release binary was retained.
**Run:** 24 December 2026, 10:28–10:30 UTC, AMD EPYC 9V74 cloud host, single test thread pinned to logical CPU 8. This was not a dedicated machine.

The purpose is to verify that the earlier broadphase improvement persists after the subsequent physics changes, and to measure a separate ordinary contact-rich fixture. No production optimization was made in R21. All wall-time results are descriptive, not timing assertions or claims about arbitrary scenes.

Raw samples, run order, work counts and executable hashes: [round21-physics-timings.txt](round21-physics-timings.txt).

## 1. Existing R6 opt-in benchmarks: pre-R6 versus R20

Serial order was baseline, R20, R20, baseline (ABBA). Each static-world median is the middle of five single-step samples after a warm-up. Each active-spread median is the middle of nine samples, each a batch of 64 fixed steps. All samples are milliseconds per step, not frame rate.

| Fixture | Bodies (static N or active N) | Baseline medians (B1 / B2) | R20 medians (R1 / R2) | Raw overlapping AABB pairs | Eligible simulation pairs / contacts |
|---|---:|---:|---:|---:|---:|
| Static spread | 500 | 0.078 / 0.054 | 0.081 / 0.089 | 0 | 0 / 0 |
| Static spread | 1,000 | 0.173 / 0.117 | 0.198 / 0.184 | 0 | 0 / 0 |
| Static spread | 2,000 | 0.270 / 0.264 | 0.362 / 0.429 | 0 | 0 / 0 |
| Static spread | 4,000 | 0.692 / 0.815 | 0.762 / 0.896 | 0 | 0 / 0 |
| Coincident static boxes | 500 | 7.094 / 4.492 | 0.085 / 0.095 | 124,750 | 0 / 0 |
| Coincident static boxes | 1,000 | 24.460 / 18.195 | 0.179 / 0.206 | 499,500 | 0 / 0 |
| Coincident static boxes | 2,000 | 106.430 / 104.151 | 0.356 / 0.449 | 1,999,000 | 0 / 0 |
| Coincident static boxes | 4,000 | 758.596 / 467.192 | 0.853 / 0.959 | 7,998,000 | 0 / 0 |
| Active spread | 1,000 | 0.241 / 0.234 | 0.234 / 0.228 | 0 | 0 / 0 |
| Active spread | 2,000 | 0.500 / 0.447 | 0.517 / 0.464 | 0 | 0 / 0 |
| Active spread | 4,000 | 1.075 / 0.943 | 0.978 / 0.970 | 0 | 0 / 0 |

The static fixtures also contain one dynamic sphere distant from the static boxes, ensuring an active body in the world. The raw candidate counts were independently measured using the public `Broadphase::candidate_pairs()` API in the R21 work-count test. All pairs in the coincident cluster are static-static, so the exact simulation-eligible count is zero. The pre-R6 path constructed all raw pairs and filtered them afterward; R20 prunes ineligible groups before pair materialization. Contacts were empty in every timed step by assertion.

For the pathological 4,000-coincident-static-box fixture, even the smaller of the observed baseline medians divided by the larger R20 median is approximately 487. That comparison is specific to this input and host; it is **not** a claim of a 487× speedup for dynamic bodies or ordinary scenes. Active-spread ranges overlapped or were close. Static-spread timings show a small extra cost in these runs, consistent with the role-aware tree preparation, but not enough evidence to recommend a new broadphase optimization from this timing alone.

## 2. Ordinary active pair/contact fixture

A new opt-in test uses two awake spheres per independent island. Both spheres have radius 0.5, mass 1, small opposing normal and tangential velocities, no damping or gravity, and the normal material defaults. The contacting layout places their centers 0.9 apart and separates islands by four units. The spread layout separates every center by three units, retaining the same body count and velocities.

For each layout and sample, the benchmark:
- Measures the public bounds-tree query (tree including pair enumeration) on independently computed post-integration AABBs. All bodies are active solids, so this is the world's same candidate-query path.
- Clones the same starting world **outside** the timer, then measures exactly one `step(1.0 / 60.0)`.
- Checks the actual candidate pairs, contact pairs, ordered body state and trigger data against a fixed reference on every run. A settling or evolving scene cannot silently change the workload.

Two runs, each nine batches of 16 measurements per case, execute 288 exact world replays per case, or 1,728 across the six cases. The measured query and step are separate operations; do not subtract one from the other to estimate isolated solver time.

| Active bodies | Layout | Candidate pairs / contacts | Query medians R1 / R2 (ms) | Step medians R1 / R2 (ms) |
|---:|---|---:|---:|---:|
| 256 | Spread | 0 / 0 | 0.018272 / 0.016504 | 0.046376 / 0.037550 |
| 256 | Contacts | 128 / 128 | 0.023762 / 0.018269 | 0.244147 / 0.193698 |
| 1,024 | Spread | 0 / 0 | 0.085514 / 0.085877 | 0.170560 / 0.174071 |
| 1,024 | Contacts | 512 / 512 | 0.132278 / 0.097474 | 1.291011 / 0.856829 |
| 2,048 | Spread | 0 / 0 | 0.190206 / 0.193895 | 0.362307 / 0.376691 |
| 2,048 | Contacts | 1,024 / 1,024 | 0.216885 / 0.212797 | 1.701426 / 1.791499 |

All candidate counts, contact counts and same-build replay checks held. The largest contacting fixture required about 1.70–1.79 ms per step in these two runs. It is a synthetic disjoint-island workload, not a game frame, dense stack, mesh-heavy world or constraint-heavy world. The larger end-to-end cost of contact processing is unsurprising; isolating a new hot path would require a separate profile and a controlled before/after change. No algorithm change is justified by these observations alone.

## Reproduce

In a pinned checkout, with the workspace lockfile and Rust toolchain:

```sh
cargo test --release -p tria-physics --locked --offline --test r6_audit -- --ignored --test-threads=1 --nocapture
cargo test --release -p tria-physics --locked --offline --test r21_performance_evidence -- --ignored --test-threads=1 --nocapture
```

To rerun the paired comparison, use a separate checkout of the fixed baseline revision, copy only the identical benchmark test file into it, build both release executables with `--no-run`, and run them in ABBA order with the same arguments above. On Linux, one may pin the resulting test executables with `taskset -c <available-cpu>`. Record the CPU, executable hashes, revision and complete per-sample output. Do not use wall time as a CI correctness threshold. The static work-count test deliberately materializes the public all-pairs result, so its 4,000-body coincident case can use substantial temporary memory; it remains opt-in.
