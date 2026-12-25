# Tria.rs architecture

A scene owns topology. A stage owns the scene, stores and attachment bindings. A frame owns a snapshot of the camera, lighting and draws. The backends can release, cache or schedule their own resources without holding mutable scene references.

## Packages

| Package | Responsibility |
|---|---|
| tria-math | Vectors, quaternions, matrices, curves, colors |
| tria-scene | Node identity, local TRS, hierarchy edits, world transforms and visibility |
| tria-camera | Cameras, screen coordinates, view rays and controls |
| tria-geometry | Mesh validation, shapes, extrusion, hulls, bounds, ray intersections, BVHs, STL, PLY and OBJ |
| tria-animation | Tracks, mixer, skins, inverse kinematics, springs |
| tria-assets | Bounded in-memory loaders, optional sidecar resolution, materials and animation channels |
| tria-render | Typed resource stores, stage, frame, lights, CPU rendering, picking, image effects and pass planning |
| tria-shadows, tria-shader, tria-splats, tria-particles, tria-lod | Cascades, shader graphs, Gaussian splats, particles, simplification and level of detail |
| tria-physics, tria-audio, tria-text | Rigid bodies and joints, 3D sound mixing, text as geometry |
| tria-extras | Drag controls, transform gizmo, undo, debug lines, bridges from physics and particles to a stage |
| tria | Facade, scene files, `inspect`, GLB export, the `tria` command and its MCP server |
| tria-wgpu | Device and surface ownership, pipelines, WGSL, instancing and native readback |
| tria-wasm, packages/tria-web | The JavaScript package |
| apps/studio, apps/showcase-game | Demo in one HTML file, and a small game |

`tria-wgpu`, `tria-wasm` and the two applications are workspaces with lockfiles of their own, which keeps platform packages out of the core. All workspaces use the same local crates. A program can use either renderer or both.

## Coordinate and image contract

Matrices multiply column vectors. A local matrix is T × R × S. Parents multiply on the left. A camera looks down its local negative Z axis in a right-handed Y-up world. WebGPU clip depth is zero to one. Public screen coordinates and texture rows start at the upper left. World transforms can be nonuniform and can include inherited shear. A TRS edit that would require storing shear fails.

Author colors, light energy and emissive values are linear. RGBA8 base images use sRGB RGB and linear alpha. Textures specify wrapping independently for U and V. A mask compares combined alpha to the cutoff. Surviving fragments write full coverage. Blended draws use source-over with depth testing and no depth writes. Depth ordering by center is approximate for interpenetrating geometry. The CPU path quantizes after each draw and is the single-sample reference.

## Scene to display

1. Import a source through a resolver or construct a stage. Mesh handles are typed. Slot generations and per-store identities prevent wrong-store access and reuse of retired handles.
2. For a bound animation, sample the transform clip, apply authored morph deltas and finally deform with mesh-local joint transforms. Vertex outputs are staged until all pending shapes are valid. On failure the changed transforms roll back. The mixer and joint API also support custom sampling.
3. Extract visible nodes with `Stage::extract_with_camera`, or with `Stage::frame` when you have only a combined matrix. Culling uses transformed local bounds. Objects outside the view whose shadow can fall into it are kept in `Frame::shadow_casters`. Draws are sorted. A stage that does not change keeps its world matrices from one frame to the next. A frame retains each payload through an Arc. Use `Draw::set_model` to edit a snapshot safely. Remove retired bindings with `Stage::prune`.
4. A single click can use `frame.pick`. Repeated queries use `frame.picker()` and reuse the triangle BVH for each common allocation. A picker borrows its frame and owns any temporary posed triangle geometry; identical mesh/pose instances share that BVH. Rebuild the index after the pose changes. Selection is geometric and includes transparent texels.
5. Render to a software framebuffer, a caller-owned GPU texture, a window, a browser canvas or native readback. Both renderers take the frame alone. GPU caches key shared data by allocation and retire expired owners. Opaque and masked instances can batch material factors when geometry and texture agree. Presenting to plain unorm targets uses a linear intermediate and an sRGB transfer pass.
6. For independent CPU cameras or poses, call `render_batch(&frames, &mut surfaces, workers)`. Targets stay in order. The API caps native worker creation at the lower of available parallelism and 32. Wasm executes serially. The caller owns the framebuffers and can reuse them across batches. Apply a reusable `EffectChain` after rendering.

## Resource scheduling

Pass declarations express explicit dependencies and read, write or read-modify-write access. Compilation infers insertion-order RAW, WAR and WAW hazards. Index plus declaration identity prevents aliasing between different graphs, including divergent clones. Forward dependencies can be added after declaration. Ready nodes are ordered deterministically by insertion index. Cycles report the blocked pass names.

A persistent resource can be read at entry. A transient must first be written. Its inclusive live interval is computed in compiled order. Only disjoint intervals with the same caller-supplied descriptor class can share an allocation slot. A single physical texture per slot is valid only if the caller encodes all compatibility constraints in the class and executes sequentially. The GPU renderer builds this graph for every combination of enabled passes, runs the passes in its order and makes one real texture for each slot. wgpu performs backend synchronization.

## Boundaries

The code forbids unsafe Rust in project crates. This lint does not extend to dependencies. Parsed data and rendered data have distinct limits. Importing image metadata or animation curves does not imply support for every visual effect. Studio applies a separate file, primitive and triangle budget. A hostile workload can still demand substantial memory or computation. See [security guidance](../SECURITY.md), [asset limits](ASSETS.md), [the comparison with three.js](THREEJS_REFERENCE.md).
