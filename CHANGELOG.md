# Changelog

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
