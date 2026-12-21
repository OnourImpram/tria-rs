# Tria.rs architecture

A scene owns topology. A stage owns the scene, stores and attachment bindings. A frame owns a snapshot of the camera, lighting and draws. The backends can release, cache or schedule their own resources without holding mutable scene references.

## Packages

| Package | Responsibility |
|---|---|
| tria-math | Vec3, unit quaternion operations, column-major Mat4, affine and projective inversion |
| tria-scene | Node identity, local TRS, hierarchy edits, world transforms and visibility |
| tria-camera | Perspective and orthographic cameras, screen coordinates, view rays and orbit controls |
| tria-geometry | Indexed mesh validation, procedural shapes, bounds, ray intersections and BVHs |
| tria-animation | Step, linear and cubic spline tracks, mixer, pose commit, palettes and CPU deformation |
| tria-assets | Bounded in-memory loaders, optional sidecar resolution, materials and animation channels |
| tria-render | Typed resource stores, stage, frame, CPU rendering, picking, image effects and pass planning |
| tria | Facade, scene instantiation, image decode and imported motion binding |
| tria-wgpu | Device and surface ownership, pipelines, buffers, WGSL, shadows, instancing and native readback |
| tria-studio | Shared gallery, browser bridge and native comparison harness |

The first eight packages share the root lockfile. The GPU library and Studio have independent lockfiles to isolate platform dependencies. Each workspace uses the same local path dependencies for shared types. A consumer can choose either rendering path or use both.

## Coordinate and image contract

Matrices multiply column vectors. A local matrix is T × R × S. Parents multiply on the left. A camera looks down its local negative Z axis in a right-handed Y-up world. WebGPU clip depth is zero to one. Public screen coordinates and texture rows start at the upper left. World transforms can be nonuniform and can include inherited shear. A TRS edit that would require storing shear fails.

Author colors, light energy and emissive values are linear. RGBA8 base images use sRGB RGB and linear alpha. Textures specify wrapping independently for U and V. A mask compares combined alpha to the cutoff. Surviving fragments write full coverage. Blended draws use source-over with depth testing and no depth writes. Depth ordering by center is approximate for interpenetrating geometry. The CPU path quantizes after each draw and is the single-sample reference.

## Scene to display

1. Import a source through a resolver or construct a stage. Mesh handles are typed. Slot generations and per-store identities prevent wrong-store access and reuse of retired handles.
2. For a bound animation, sample the transform clip, apply authored morph deltas and finally deform with mesh-local joint transforms. Vertex outputs are staged until all pending shapes are valid. On failure the changed transforms roll back. The mixer and joint API also support custom sampling.
3. Extract visible nodes using `Stage::frame` or preserve out-of-frustum casters using `Stage::extract(vp, eye, false)`. Cull using transformed local bounds, compute the normal matrix and sort the draws. A frame retains each payload through an Arc. Use `Draw::set_model` to edit a snapshot safely. Remove retired bindings with `Stage::prune`.
4. A single click can use `frame.pick`. Repeated queries use `frame.picker()` and reuse the triangle BVH for each common allocation. A picker borrows its frame. Rebuild the index after the pose changes. Selection is geometric and includes transparent texels.
5. Render to a software framebuffer, a caller-owned GPU texture, a window, a browser canvas or native readback. GPU caches key shared data by allocation and retire expired owners. Opaque and masked instances can batch material factors when geometry and texture agree. Presenting to plain unorm targets uses a linear intermediate and an sRGB transfer pass.
6. For independent CPU cameras or poses, call `render_batch(&frames, &mut surfaces, workers)`. Targets stay in order. The API caps native worker creation at the lower of available parallelism and 32. Wasm executes serially. The caller owns the framebuffers and can reuse them across batches. Apply a reusable `EffectChain` after rendering.

## Resource scheduling

Pass declarations express explicit dependencies and read, write or read-modify-write access. Compilation infers insertion-order RAW, WAR and WAW hazards. Index plus declaration identity prevents aliasing between different graphs, including divergent clones. Forward dependencies can be added after declaration. Ready nodes are ordered deterministically by insertion index. Cycles report the blocked pass names.

A persistent resource can be read at entry. A transient must first be written. Its inclusive live interval is computed in compiled order. Only disjoint intervals with the same caller-supplied descriptor class can share an allocation slot. A single physical texture per slot is valid only if the caller encodes all compatibility constraints in the class and executes sequentially. The plan reports logical slots. The built-in GPU renderer manages real attachments directly and consumes its own ordered shadow and forward passes. wgpu performs backend synchronization.

## Boundaries

The code forbids unsafe Rust in project crates. This lint does not extend to dependencies. Parsed data and rendered data have distinct limits. Importing image metadata or animation curves does not imply support for every visual effect. Studio applies a separate file, primitive and triangle budget. A hostile workload can still demand substantial memory or computation. See [security guidance](../SECURITY.md), [asset limits](ASSETS.md), [reference matrix](THREEJS_REFERENCE.md) and [validation](VALIDATION_REPORT.md).
