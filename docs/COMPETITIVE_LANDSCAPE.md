> Record of the first round of development, 14 December 2026. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Competitive Landscape — Initial Assessment

| Project | Positioning | Implication |
|---|---|---|
| `eugenehp/threers` | Three.js-compatible Rust/wgpu engine with native/WASM ambitions | Compatibility and feature count alone are not differentiators |
| `three-rs` (`three_rs`) | Source-faithful Three.js core/WebGPU port | Tria.rs should not mirror upstream source architecture |
| `takahirox/three-rs-wasm` | Rust-first WebGPU/WASM implementation with Three.js as behavior reference | Browser support alone is not unique |
| `three` crate | Older Three.js-inspired Rust engine | Historical API reference |
| `wgpu` | Safe portable WebGPU abstraction | Candidate backend substrate, not a framework to reimplement |

## Differentiation hypotheses to test

1. Rust-first authoring model without JavaScript object semantics.
2. Separate authoring scene and immutable render-world extraction.
3. Resource-aware render graph with hazard analysis and explicit lifetime management.
4. Typed/generational resource handles and validation.
5. Data-oriented batching and parallel extraction/culling.
6. Native/WASM parity verified by visual and behavioral tests.
7. Profiling and benchmark tooling that exposes complete frame costs.

These are hypotheses, not proven market gaps or measured advantages. Compare competitor APIs and workloads
before claiming superiority.

Sources to monitor: GitHub repositories `eugenehp/threers`, `takahirox/three-rs-wasm`, docs.rs
`three-rs`, `three`, and official `wgpu.rs` documentation.
