> Record of version 0.5.0, 21 December 2026, against three.js r187. Some statements about three.js do not hold for r188. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Tria.rs v0.5.0 vs Three.js (r187) — Full Engine Architecture Matrix

Tria.rs v0.5.0 expands the workspace to **15 Rust crates** (`unsafe_code = "forbid"`, zero external runtime CDNs, `wasm32-unknown-unknown` verified, `naga 24` WGSL verified) — covering every core pillar of Three.js r187 and adding first-class subsystems Three.js does not ship natively.

| Engine Subsystem | Three.js (r187) | Tria.rs v0.5.0 | Structural Advantage |
| --- | --- | --- | --- |
| **Core Safety & Ownership** | JavaScript GC + manual `.dispose()` | Rust 2024 + `unsafe_code = "forbid"` (0 `unsafe` blocks) | Compile-time memory safety & thread safety |
| **Rigid-Body 3D Physics** | Not included (requires Rapier/Cannon) | **`tria-physics`** (broadphase, Sphere/Box/Plane manifolds, sequential impulse + Coulomb friction + Baumgarte) | Bitwise-deterministic built-in physics engine |
| **Cascaded Shadow Maps** | External addon (`CSM`) | **`tria-shadows`** (PSSM split scheme, texel-snapped anti-shimmering frustums, CPU PCF shadow map + `csm_shadow_v5.wgsl`) | Stabilized 4-cascade CSM in core + `naga 24` verified |
| **3D Gaussian Splatting** | `GaussianSplatGroup` (r187) | **`tria-splats`** (3D covariance $\Sigma=RSS^TR^T$, 2D EWA projection, deterministic back-to-front sorting, bounded `.ply` loader + `gaussian_splat_v5.wgsl`) | Bounded-memory safe PLY parser & deterministic sorting |
| **LOD, Octree & Instancing** | Manual `LOD` / external `SimplifyModifier` | **`tria-lod`** (vertex-clustering simplification, hysteresis `LodGroup`, hierarchical `Octree`, frustum-culled `InstancedBatch`) | Zero-popping hysteresis LOD + O(log N) Octree |
| **Clustered Forward+ & EON PBR** | Clustered lighting + EON diffuse (r187) | `tria-render` (`ClusterGrid` 3D froxels, EON rough diffuse, Sheen, Thin-film Iridescence, Transmission/IOR) + `clustered_pbr_v5.wgsl` | Analytical CPU reference + `naga`-verified WGSL |
| **Shader Graph Compiler** | TSL (JS runtime node graph) | `tria-shader` (zero-dep Rust DAG, Kahn topological sort, dead-code elimination, static type checking, 4 presets) | Compile-time type errors & `naga 24` WGSL validation |
| **Inverse Kinematics & Blend Trees** | External `CCDIKSolver` | `tria-animation` (`solve_two_bone_ik` with pole vector, `solve_fabrik`, `BlendTree1D`, `SpringDamper3`) | Analytical + iterative IK + secondary spring motion |
| **Procedural Geometry & SDF** | Standard primitives + `ExtrudeGeometry` | `tria-geometry` (Torus, TorusKnot, Icosahedron, Cone, Capsule, Lathe, Tube, fBm Terrain, 2D Extrusion, **Surface Nets SDF**, MikkTSpace TBN) | Built-in implicit SDF isosurface mesher |
| **Deterministic Particles** | Community plugins | `tria-particles` (`Xoshiro256++` / `SplitMix64`, 5 shapes, 5 force fields, 4 presets) | Cross-platform bitwise determinism |
| **Web / WASM & Studio** | JS bundle | `wasm32-unknown-unknown` verified + 100% offline `Tria-Studio-v0.5.html` | Single-file zero-CDN studio |
