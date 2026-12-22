# Three.js source audit

> Record of the first look at three.js 0.187.0, 14 December 2026. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

## Snapshot identity

- Source: user-uploaded GitHub ZIP (`three.js-dev(1).zip`)
- `package.json` version: `0.187.0`
- `src/constants.js` revision: `188dev`
- Repository declared by package metadata: `https://github.com/mrdoob/three.js`
- ZIP integrity: verified (`zipfile.testzip()` returned no corrupt member)
- ZIP SHA-256: `a0c306829305cd4a2a38dea1e9befb10a5f95314274250894680e3f3005053a7`
- Source JavaScript files under `src/`: 759 total
- First-level source directories: 16, containing 751 JS files
- Root-level source entry modules: 8 (`Three.Core.js`, `Three.Legacy.js`, `Three.Nodes.js`, `Three.TSL.js`, `Three.WebGPU.js`, `Three.js`, `constants.js`, `utils.js`)

The package version and source revision marker are not identical: package metadata says 0.187.0 while
`REVISION` is `188dev`. Record both; do not casually label this snapshot simply "r187".

## Source-domain inventory

Counts are `.js` files recursively under each first-level `src/` domain. Byte counts are the sum of
those files' uncompressed source sizes. The 16 directory rows total 751 files; eight additional
entry modules live directly under `src/`, bringing the complete source total to 759.

| Domain | JS files | Source bytes | Initial design mapping |
|---|---:|---:|---|
| animation | 14 | 123,283 | `tria-animation` planned |
| audio | 5 | 29,846 | optional `tria-audio` integration |
| cameras | 6 | 32,837 | `tria-camera` initial |
| core | 18 | 173,731 | core IDs, events, attributes, object lifecycle |
| extras | 25 | 142,212 | examples/utilities; evaluate individually |
| geometries | 22 | 110,457 | `tria-geometry` initial subset |
| helpers | 13 | 48,844 | `tria-extras` planned |
| lights | 14 | 34,900 | lighting system planned |
| loaders | 19 | 111,213 | `tria-assets` planned; glTF first |
| materials | 39 | 319,297 | material/PBR system planned |
| math | 29 | 339,429 | `tria-math` initial subset |
| nodes | 222 | 1,240,457 | shader/TSL graph; substantial future subsystem |
| objects | 14 | 129,969 | mesh/line/points/instancing and related objects |
| renderers | 291 | 1,864,775 | `tria-render` + `tria-wgpu` planned |
| scenes | 3 | 8,161 | `tria-scene` initial |
| textures | 17 | 61,475 | texture/resource system planned |

The largest complexity centers are renderers (291 files), nodes (222), materials (39), math (29),
geometries (22), loaders (19), core (18), textures (17) and animation (14). A file count is a rough
complexity signal, not a feature-equivalence score.

## Architectural observations from source

### Renderer split

`src/renderers/webgpu/WebGPURenderer.js` is a thin concrete frontend over the shared
`src/renderers/common/Renderer.js`. It chooses `WebGPUBackend` by default and can fall back to
`WebGLBackend`; the common renderer owns substantial orchestration and initializes asynchronously.
The backend abstraction exposes lifecycle hooks such as `init`, `beginRender`, `finishRender`,
`beginCompute` and `finishCompute`. The WebGPU backend contains adapter/device-facing implementation.

**Tria.rs implication:** preserve a strict distinction between framework-level frame orchestration,
render graph compilation, and backend-specific command encoding. Do not put scene traversal, sorting,
material semantics and wgpu object creation into one monolithic renderer type. Unlike Three.js, Tria.rs
can use Rust's static types and ownership to make these boundaries explicit.

### Scene graph and object lifecycle

`src/core/Object3D.js` is much broader than a parent/child tree. It includes IDs, names, layers, event
dispatch, local/world matrices, quaternion/Euler synchronization, visibility, traversal, ancestor
queries, world-space accessors, raycast hooks, attach/reparent behavior, copy/clone and serialization.
It also uses scratch objects and avoids per-frame allocations in hot paths.

**Tria.rs implication:** the round 1 `Node`/`Scene` is intentionally a minimal base, not a parity
implementation. Missing semantics include remove/reparent/attach, stable generational identity,
world-matrix dirty propagation, layers, events, traversal variants, user data, cloning and serialization.
Implement only the semantics that fit a Rust-native API, but document intentional omissions.

### Geometry and GPU attributes

`BufferAttribute` represents typed attribute arrays, item size, normalization, update ranges, usage,
versioning, component access and disposal. `BufferGeometry` owns indexed/non-indexed geometry, named
attributes, groups, bounds, draw ranges, morph attributes and disposal lifecycle.

**Tria.rs implication:** a `Vec<Vertex>` convenience type alone is insufficient for real workloads.
The long-term geometry model needs separate typed vertex streams, index formats, interleaved/packed
attributes, dirty ranges, bounds, morph targets and explicit CPU/GPU residency. Keep ergonomic builders
on top of a data-oriented storage representation.

### Materials and shader graph

The material hierarchy includes many render-state fields and specialized material types. The `nodes/`
domain has 222 files and provides the TSL/node-based shader system. Shader generation is a major
subsystem, not a small material helper.

**Tria.rs implication:** do not attempt a full TSL clone during the first renderer milestone. Start with
WGSL shader modules and a small typed material model; later add composable shader nodes with explicit
type checking, resource binding validation and pipeline-cache keys.

### Animation, loading and extras

Animation is a separate subsystem with clips, actions, tracks, interpolants, property binding and
mixing. Loaders include distinct format-specific paths. Extras and helpers contain a broad mix of
optional functionality.

**Tria.rs implication:** keep animation and asset loading as independent crates. Prioritize glTF 2.0
(scene, mesh, material, texture, skin and animation) as the first integrated asset path. Add helpers and
optional audio/XR integrations after the renderer and resource lifecycle stabilize.

