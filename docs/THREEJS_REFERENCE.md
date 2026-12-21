# Capability comparison

Reference input is the supplied Three.js source tree, package 0.187.0, revision 188dev. See the [source inventory](THREEJS_SOURCE_AUDIT.md) and [exact file counts](evidence/three.json). Each row describes the implemented subset and limits. The API uses Rust types and does not execute Three.js applications.

| Three.js reference area | Working Tria.rs path | Current boundary |
|---|---|---|
| Math and transforms | Vec3, quaternion, matrices, projection, inverse, TRS decomposition, normal transforms | No general curve, path or full color-management toolkit |
| Object3D, Scene | Opaque IDs, ordered tree, world/local reparenting, subtree removal, inherited visibility | No layers, event dispatcher, arbitrary metadata serialization or general ECS |
| PerspectiveCamera, OrthographicCamera | Projection, orbit, dolly, pan, view rays, NDC conversion | No stereo, film offset or XR session |
| BufferGeometry | Indexed triangles, positions, normals, primary UVs, cuboid, plane, torus, UV sphere, cone, cylinder | No general arbitrary vertex attribute layout, points or line renderer |
| Raycaster and interaction | Two-level bounds and mesh BVHs, direct picking, hit UV and position, pointer and keyboard interaction | Double-sided geometric hits ignore fragment alpha |
| WebGPURenderer | Native wgpu, canvas, window, texture, readback, MSAA, sRGB transfer and resize handling | No WebGL backend. Studio can choose CPU Wasm |
| Lights and shadows | Directional light, ambient fill, one fitted PCF shadow map on GPU | No point, spot, IBL, clustered or cascaded shadows |
| Materials | Unlit and direct GGX metallic/roughness shading, emissive, alpha mask, sorted blend | Scalar factors plus base color. No transmission, clearcoat, anisotropy, tangent-space normal map or full physical material |
| Textures | PNG, JPEG, WebP, embedded images, bilinear filtering, per-axis wrap, selected glTF UV transform | No mip generation, KTX2, AVIF, TGA or HDR environment sampling |
| Shader programming | WGSL programs checked by Naga and exercised through wgpu | No TSL, general node compiler or custom material shader ABI |
| AnimationMixer, SkinnedMesh | Bound clips, rest-pose blending, four influences, skin palettes, morph targets, TRS and weight playback | CPU deformation, no GPU skinning. Studio plays the first animation |
| glTF and OBJ loaders | GLB, JSON glTF, Wavefront OBJ and MTL, explicit resolver, supported instancing and texture extensions | No Draco or meshopt decompression. See [per-file results](ASSET_CORPUS.md) |
| InstancedMesh and scheduling | Shared static payloads, instanced scene draws, sorted transparent draws, pass hazards, interval-based scratch plan | No GPU-driven indirect command generation or physical transient texture allocator |
| EffectComposer | CPU exposure, bloom, vignette and monochrome, GPU final color transfer | No interchangeable GPU post-processing chain, SSAO or temporal AA |
| Parallel work | Scoped native CPU batch jobs over disjoint targets, GPU rasterization and shading | No general compute graph or browser thread pool |
| Developer workflow | Standalone Studio, original generated models, interactive native window, inspection CLI, validation and distribution scripts | No visual scene editor, remote package publication or plugin registry |
| Audio and XR | No implementation | Outside the validated surface |

The [numerical comparison](NUMERICAL_VALIDATION.md) measures particular mathematical operations. The [benchmarks](BENCHMARK_PROTOCOL.md) measure CPU traversal and Tria rendering paths. Neither establishes feature parity or general performance superiority.
