# Measure this checkout's WebAssembly kernels

Run from the source root with Node 22.18 or later and the checked-in WASM modules. No browser, GPU, third-party archive, compiler or network is required.

```sh
node scripts/benchmark-web.mjs
# Quick contract check; CI runs this without asserting performance.
node scripts/benchmark-web.mjs --passes 10 --warmup 5 --trials 2 --out dist/benchmark-web-smoke.json
```

The default run performs 20 warm-up passes and 5 trials of 100 measured passes per workload, in one process. Increase `--passes` on a dedicated machine; retain the raw samples, source revision, SHA-256 of the harness and actual WASM/JS files, and host/Node details contained in the JSON report. The fixed-pass protocol does not rely on duration-based early exits. Results count the actual kernel work and consume finite checksums. The preflight tests all 600 identity curves and all 1,800 cubic output coordinates against expected results, a 10,000-node flat checksum, deterministic seeded hierarchical traversal, and actual 160,000-float instance readback. Particle output must be finite and positive, and its state advances over successive steps.

| Kernel | Items/pass | Work measured |
|---|---:|---|
| CSS curve inversion | 600 | preallocated packed f64 inputs, adapter copy, borrowed output |
| Cubic Bezier 3D | 600 | preallocated packed f64 inputs, adapter copy, borrowed output |
| Flat scene traversal | 10,000 | resident scene world transforms and checksum |
| Hierarchical scene traversal | 10,000 | seeded resident hierarchy world transforms and checksum |
| Instance matrix update | 10,000 | matrix generation plus copying 160,000 floats into JS |
| Particle integration kernel | 100,000 | resident SoA gravity, drag and ground bounce, **not** the full engine particle system |

Each trial records elapsed nanoseconds, actual passes, checksum sum and last checksum; median/min/max per-pass timings are reported with median per-item timing. This is a single-engine benchmark of six work kernels, not a renderer comparison, interactive FPS estimate, native physics evaluation, or speedup claim. The historical [2026 paired report](THREEJS_V1_BENCHMARK_REPORT.md) used different input preparation and machines. Do not infer new speedups by juxtaposing results.

If the hash-pinned original Three.js archive is available, the separately documented [native traversal comparison](BENCHMARK_PROTOCOL.md) can be run with `python3 scripts/benchmark.py /path/to/three.js-dev.zip`. It pairs a native Rust traversal and Three.js API, not these WASM kernels. No comparator is silently downloaded or synthesized.

[Observed R6 kernel samples](evidence/r6_web_benchmark.json) are an example of the single-engine report, measured on a shared runner without reserved CPU frequency or load control. Not a performance threshold.
