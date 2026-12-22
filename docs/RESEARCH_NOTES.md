> Record of the first round of development, 14 December 2026. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Research Notes and Provenance

## Three.js source snapshot supplied by the user

The later `three.js-dev(1).zip` upload was verified as a valid complete archive: CRC test passed,
6,502 entries. Its SHA-256 matches the earlier `three.js-dev.zip` path in the current runtime, so both
currently resolve to identical bytes. This verified snapshot is the source used for the audit in
`THREEJS_SOURCE_AUDIT.md`.

The valid archive's package metadata reports version `0.187.0`, while `src/constants.js` reports
revision `188dev`. It contains 759 JavaScript source files under `src/`.

## Rust Anything archive

`rust-anything-main(2).zip` is readable. Inspected:
- `docs/examples/three-rs/README.md`, `batch.mjs`, `sweep.mjs` and `trials.csv`;
- `docs/audit/README.md` and selected audit notes;
- `docs/batch-2026-12/README.md`.

### Archived Three-rs benchmark

The archived experiment reports measurements dated 13 December 2026 on Apple M4, 16 GiB,
macOS 27.3 arm64, Rust 1.100.0 and Node 24.22.3. It used Three-rs commit
`6b2b96501e5bd5c6db78f831cb86102bdad4530c` and Three.js commit
`5f610f516730eb11e0166d9fc21dfc34538dcdeb`.

For a 600-curve workload, a custom packed N-API call reported median 80.28 ns/curve versus
107.64 ns/curve for Three.js; one-call-per-curve Node/Rust paths were slower (148.26 and
163.39 ns/curve). The first tested batch size meeting that experiment's stated win rule was
50 curves/call. These measurements concern a particular math workload and machine, not an
end-to-end renderer or browser WASM workload. Tria.rs has not independently reproduced them.

### Engineering implication

Avoid per-object JS/WASM calls in hot paths. Measure packing, transfer, CPU frame work, GPU
completion and end-to-end frame time. Never extrapolate this microbenchmark to claim that Tria.rs
will outperform Three.js.

## Competitive research

The public landscape includes Rust/Three.js compatibility projects, source-faithful ports and
Rust-first WebGPU/WASM efforts. A generic "Three.js but Rust" positioning is not differentiated.
Tria.rs must prove an independent architecture and meaningful advantages with reproducible tests.

Sources to monitor:
- https://github.com/eugenehp/threers
- https://docs.rs/threers/latest/threers/
- https://docs.rs/three-rs/latest/three_rs/
- https://github.com/takahirox/three-rs-wasm
- https://docs.rs/three/latest/three/
- https://wgpu.rs/

## Provenance boundary

The new Three.js source archive and Rust Anything archive were inspected directly. No third-party
source code has been copied into Tria.rs. The Three.js source is MIT licensed; Tria.rs only records
architecture observations and capability mappings in this audit.
