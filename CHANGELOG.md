# Changelog

## [Unreleased]

### Fixed
- Culling changed the picture: objects outside the view lost their shadows, and skinned and morphed meshes were culled by their rest pose. `Frame::shadow_casters` now holds casters outside the view.
- `torus` and `tube_along_curve` faced inward, so renderers showed their inside.
- The web SDK ignored, clamped or replaced wrong values, such as a sun without a direction, unknown node ids, NaN and splat data of the wrong length. They throw an `Error` at the call that names the value.
- `importSceneJson` stretched the picture if the file had another aspect ratio, and splats kept their old size in pixels after `resize`.
- A browser that has WebGPU without a usable device spoiled the canvas for WebGL2. `Presenter` opens the device before it touches the canvas.
- `merge_meshes` dropped topology, colors, second UVs, tangents and skin weights without an error.
- Shadows moved with culling for orthographic cameras and frames from `Stage::frame`. `Frame::caster_bounds` holds the box to fit the shadow map to.
- The CPU renderer could leave a one pixel hole on the edge between two triangles.
- The CPU and the GPU renderer agree on normal maps without tangents, on reflections of an environment and on toon surfaces under area lights, which were not banded.

### Added
- `@tria-rs/web/gpu` draws a `TriaEngine` on a canvas: `GpuRenderer.create(canvas)` with WebGPU or WebGL2, `render`, `resize`, `free`, errors with a `code`, and recovery from a lost device or context. It is a second WebAssembly module, `@tria-rs/web` stays CPU only.
- `scripts/web_sources.py --build` rebuilds both modules of the web package.
- `tria` command: `new`, `schema`, `check`, `render` and `export` work on JSON scenes without a GPU or window. `AGENTS.md` is a tested guide for coding agents.
- Scene files need only `nodes`. Unknown fields and wrong types are errors with the full path and a suggestion, and `docs/scene.schema.json` describes every field.
- `tria::inspect` reports what the camera sees and why a node is missing. Errors name the field, its value and what is accepted, and have a stable `code()`.
- `tria::export::GlbExport`, `to_stl`, `parse_stl`, `to_ply`, `parse_ply`, `to_obj`, `encode_png`, `SoftwareFramebuffer::{to_png, write_png, compare, checksum}`.
- `PointerControls` with inertia, zoom to the cursor, ground panning, limits and auto-rotation, and `TrackballControls`.
- `EnvironmentCube`, `split_sum_table` and `EnvironmentMap::sample`, the environment lighting tables of both renderers, `Scene::revision` and `Frame::shadow_bounds`.
- `triangulate`, `shape`, `extrude_shape`, `polyhedron`, `disc`, `ring`, `rounded_box`, `convex_hull`, `MeshData::{welded, transformed, edges, wireframe}`, `Mat4 * Mat4`.

### Changed
- The web package throws `Error` objects, not strings, and `exportPng` needs a CPU render at the current size.
- `Stage::extract` and the CPU renderer are faster, see the commits for numbers. The CPU renderer uses all cores and gives the same bytes as before.
- **Breaking:** `tria_wgpu::Options::shadow_size` and `shadowMapSize` of `GpuRenderer` default to 0, so that the GPU draws the same picture as the CPU. Sun shadows come from `Stage::csm` or `enableCsm()`.
- `Stage::frame` reuses world matrices while the stage stands still.
- HDR maps, splats and particles are shared between stage and frames through `SharedBuffer`. Change them with `to_mut()`.
- `extrude_polygon` accepts concave contours and needs fewer cap triangles.

### Removed
- `Stage::octree_enabled`, which nothing read.

## [1.0.0] - 2026-12-21

### Added
- **Unified v1.0.0 Frame & Asset Contracts**: Extended `MeshData` (`Topology::{TriangleList, LineList, PointList}`, tangents, `uv1`, vertex colors, joints/weights, morph targets), `Texture` (`ColorSpace::{Srgb, Linear}`, mipmaps), `Material` (5 PBR maps, UV transforms, clearcoat, sheen, iridescence, IOR, transmission, `ShadingModel::CustomShader`), `IblData` (SH9 + equirectangular HDR), `CsmSettings`, `PostProcessConfig`, `SkinPalette`, `ParticleBatch`, `SplatBatch`, and `DebugLineBatch`.
- **7-Pass `tria-wgpu` Renderer & CPU Parity**: Real `CompiledGraph` + `TransientPool` physically aliasing `ssao_raw` and `bloom_mip_0`, 128×128 GGX split-sum BRDF LUT + 6-mip prefiltered IBL (`ibl.rs`), texel-snapped 4-cascade CSM (`tria-shadows`), Clustered Forward+ (`64`–`128` lights), GPU skinning/morphs, custom shader pipeline cache (all 7 `tria-shader` presets + `SampleTexture2D`), anisotropic EWA 3DGS splats, billboard particles, HDR SSAO/Bloom/ACES/AgX/Reinhard/FXAA. Verified on RTX 5080 **Vulkan and DX12** (`27/27` tests each, `PSNR 60.79 dB`, `SSIM 1.0000`, `MAE 0.05`, `max_diff=3` vs upgraded `SoftwareFramebuffer`).
- **Asset & Motion Pipeline (`tria-assets`, `tria-animation`)**: Default-on pure-Rust Draco decoding (`draco-core 2.6.0`, `forbid(unsafe_code)`), opt-in `--features ktx2` (`ktx-rs 4.4.4`, `deny(unsafe_code)`), `EXT_meshopt_compression`, `EXT_texture_webp`, `KHR_mesh_quantization`, `KHR_texture_transform`, `EXT_mesh_gpu_instancing`, `LINES`/`POINTS` topologies, HDR/TGA decoding, glTF §5.8 normalized integer animation outputs, `allow_duplicate_key_times` option, and image-dedup texture caching (`kira.glb`). Three.js 72-asset corpus reaches **`65/72` strict / `67/72` `allow_dup`** (default `draco`) and **`68/72` strict / `70/72` `allow_dup`** (`draco+ktx2`), **`43/47` GLBs**.
- **6-DOF Physics, Anisotropic 3DGS, QEM LOD, Spatial Audio & Extras (`tria-physics`, `tria-splats`, `tria-lod`, `tria-particles`, `tria-audio`, `tria-extras`)**: 15-axis OBB-OBB SAT with Sutherland-Hodgman face clipping, capsules, sleep/wake, `raycast()`, `PhysicsBridge`; exact 2D EWA Jacobian + eigenvalue 3-sigma splats + binary LE `.ply` SH deg 1–3; `f64` Garland-Heckbert QEM simplification + `Octree` frustum culling; `fountain`/`galaxy` particles + 100k stress preset; new pure-Rust `tria-audio` 3D mixer (azimuth pan, Woodworth ITD, Doppler, `tanh` limiter); new `tria-extras` line helpers and `Stage` adapters.
- **Shader DAG, App Builder, Deterministic JSON & Web SDK (`tria-shader`, `tria`, `tria-wasm`, `packages/tria-web`)**: Expanded DAG (`SimplexNoise3D`, `Voronoi2D`, `SampleTexture2D`, vertex displacement, 7 presets, `naga 24` validated), `SceneBuilder` (`tria::app`), zero-dep canonical RFC 8259 JSON (`tria::serialize`), stateful `TriaEngine` WASM module (`527,364` B, `+simd128`), and `@tria-rs/web` TypeScript SDK + `bench_runner.mjs`.
- **Real 10-Scene Offline Studio & Native Viewer**: Single-file `dist/Tria-Studio.html` (`6,023,215` B, SHA-256 `e5a0fe95e4259cc709cfe329d13bc57f7f0eadef6d92cd139b2be27caaf044e3`) running real Rust/WASM `WebGPU · 4× MSAA` (verified on RTX 5080 Blackwell Chrome 159: `197.0 FPS` / `0.5 ms`, `10/10` scenes, `0` console/page/HTTP errors) and CPU fallback, plus upgraded 10-scene native `viewer.rs`.
- **Verification & Anti-Facade Tooling**: Added strict `scripts/wiring_gate.py` + `scripts/test_wiring_gate.py`, `docs/VALIDATION_REPORT.md`, `docs/THREEJS_V1_BENCHMARK_REPORT.md`, paired 5-trial benchmarks (`docs/evidence/v1_paired_bench.json`), and 72-asset sweep (`docs/evidence/v1_corpus_sweep.json`).

### Changed
- Bumped all 4 workspaces (`18` crates + `apps/studio`) to `1.0.0`, switched `rust-toolchain.toml` to `stable` with `wasm32-unknown-unknown`, and removed offline `.cargo/config.toml` redirect.
- Removed obsolete duplicate shader/HTML facades (`apps/studio/index_v4.html`, `apps/studio/index_v5.html`, `crates/tria-wgpu/src/{forward,present}.wgsl`, `crates/tria-wgpu/shaders/pbr_v4.wgsl`).

### Fixed
- Resolved all remaining Rust 1.97.1 `clippy -D warnings` lints (`tria-math/src/mat3.rs`, `tria-geometry/src/{advanced,procedural_v5}.rs`, `tria-audio/src/lib.rs`) and `rustdoc -D warnings` private intra-doc links (`tria/src/{import,serialize}.rs`).

## [0.5.0] - 2026-12-21

### Added
- **`tria-shadows` (new crate)**: 4-cascade Cascaded Shadow Maps (PSSM splits, texel-snapped light frustums eliminating shadow swimming, deterministic CPU 3x3 PCF shadow rasterizer).
- **`tria-physics` (new crate)**: Deterministic, `unsafe`-free 3D rigid-body physics engine (`SpatialHash3D` broadphase, Sphere/Box/Plane narrowphase manifolds, sequential impulse solver, Coulomb friction, Baumgarte stabilization).
- **`tria-splats` (new crate)**: 3D Gaussian Splatting engine (`GaussianSplat`, 3D covariance, 2D EWA Jacobian projection, deterministic back-to-front depth sorting, bounded ASCII `.ply` loader).
- **`tria-lod` (new crate)**: Mesh vertex-clustering simplification (`simplify_mesh_grid`), hysteresis `LodGroup`, hierarchical 3D `Octree`, and frustum-culled `InstancedBatch`.
- **`tria-render` v0.5 upgrades**: Clustered Forward+ 3D froxel `ClusterGrid` light assignment + `PhysicalMaterialV5` with EON (Energy-Preserving Oren-Nayar) rough diffuse, Charlie sheen, thin-film iridescence, and transmission/IOR.
- **`tria-animation` v0.5 upgrades**: Analytical Two-Bone IK (`solve_two_bone_ik`), multi-joint `solve_fabrik`, `BlendTree1D`, and `SpringDamper3` secondary motion.
- **`tria-geometry` v0.5 upgrades**: Deterministic `fbm_heightmap`, `terrain_from_heightmap`, 2D `extrude_polygon`, and `surface_nets_sdf` implicit isosurface mesher.
- **`tria-wgpu` v0.5 WGSL shaders**: Added `csm_shadow_v5.wgsl`, `gaussian_splat_v5.wgsl`, `clustered_pbr_v5.wgsl`, and 16-byte aligned `CsmUniformV5`/`PhysicalMaterialUniformV5` — all verified with `naga 24`.
- **Tria Studio v0.5 (`apps/studio/index_v5.html`)**: 100% offline 8-scene interactive 3D studio including Gaussian Splats, live Rigid-Body Physics sandbox, SDF Terrain, CSM, EON PBR, Shader Graph, Particles, and OBJ/PLY loader.

## [0.4.0] - 2026-12-21
- Added `tria-shader`, `tria-particles`, expanded `tria-math`, `tria-geometry`, `tria-camera`, `tria-render`, `tria-scene`, `tria-assets`, and `tria-wgpu` v0.4 shaders.
