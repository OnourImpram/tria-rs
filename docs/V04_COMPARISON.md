> Record of version 0.4.0, 21 December 2026, against three.js r187. Some statements about three.js do not hold for r188. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Tria.rs v0.4.0 vs Three.js (r187) — Technical Architecture Comparison

Tria.rs v0.4.0 is a Rust-native, `unsafe_code = "forbid"`, zero-external-CDN 3D graphics engine designed to match and surpass Three.js in safety, determinism, compile-time shader validation, and offline reproducibility.

## Capability Matrix

| Subsystem | Three.js (r187) | Tria.rs v0.4.0 | Tria.rs Advantage |
| --- | --- | --- | --- |
| **Memory & Thread Safety** | JavaScript GC + manual `.dispose()` | Rust 2024 + `unsafe_code = "forbid"` across all crates | Zero UB, zero memory leaks, deterministic ownership |
| **Math Foundation** | `Vector2/3/4`, `Matrix3/4`, `Quaternion`, `Euler`, `Color`, `CatmullRomCurve3`, `Plane`, `Sphere` | `tria-math`: `Vec2/3/4`, `Mat3/4`, `Quat`, `Euler` (6 orders), `Color` (sRGB/Linear/HSL/ACES/AgX), `CatmullRomCurve3`, `CubicBezierCurve3`, `Plane`, `BoundingSphere` | Explicit `MathError` validation, zero NaN propagation |
| **Procedural Geometry & TBN** | Box, Sphere, Torus, TorusKnot, Cone, Capsule, Lathe, Tube, BufferGeometryUtils | `tria-geometry`: Plane, Cuboid, UV Sphere, Cylinder, Torus, TorusKnot, Icosahedron, Cone, Capsule, Lathe, `tube_along_curve`, `merge_meshes`, `compute_smooth_normals`, MikkTSpace-compatible `compute_tangents` | Validated outward winding, non-finite rejection, integrated `MeshBvh` |
| **Shader Authoring** | TSL (JS runtime node graph with API churn) | `tria-shader`: Zero-dep Rust DAG compiler with Kahn topological sort, dead-code elimination, static type checking, WGSL codegen + 4 presets (`hologram`, `marble`, `toon`, `water`) | Compile-time type errors + verified `naga 24` WGSL validation |
| **Particle Simulation** | Community plugins / ad-hoc `Points` | `tria-particles`: `Xoshiro256++` / `SplitMix64` PRNG, 5 emitter shapes, 5 force fields, 4 presets (`fire`, `smoke`, `sparks`, `snow`), hard `max_particles` bound | Bitwise cross-platform determinism for identical seeds |
| **Lighting, IBL & Post-FX** | Directional/Point/Spot/Hemisphere, PMREM, Fog, EffectComposer | `tria-render` + `tria-wgpu`: `LightingRig` (Sun, Point, Spot, Hemisphere, 9-band SH `EnvironmentLighting`, Linear/Exp/Exp2 `Fog`), Cook-Torrance GGX + Clearcoat, ACES/AgX/Reinhard, Chromatic Aberration, FXAA-lite | Decoupled immutable `Frame` snapshot + CPU reference rasterizer + WebGPU WGSL shaders |
| **Scene & Camera** | `Object3D` layers, `OrbitControls`, `FlyControls` | `tria-scene` (`LayerMask`, `NodeMetadata`, `SceneQueryIndex`, `SceneSnapshot`, `SceneDiff`) + `tria-camera` (`OrbitControls`, `FlyControls`, `CameraShake`, `CameraRig::frame_aabb`) | Atomic transform updates, structural diffing, cycle-proof hierarchy |
| **Asset Pipeline** | `GLTFLoader` / `OBJLoader` | `tria-assets`: Bounded in-memory OBJ/glTF 2.0/GLB + `GltfExtensionReport` (`KHR_lights_punctual`, `KHR_texture_transform`, `KHR_materials_clearcoat/ior/emissive_strength/unlit`, `KHR_mesh_quantization`) | Explicit byte/vertex/pixel budgets; zero implicit network or disk I/O |
| **Web / WASM & Studio** | Browser JS bundle | `wasm32-unknown-unknown` verified workspace + 100% offline `Tria-Studio-v0.4.html` (WebGL2 + Canvas2D fallback) | Zero CDN dependencies, single-file portable studio |
