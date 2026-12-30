//! Geometric primitives and spatial queries for Tria.rs.
//!
//! Primitives face outward with counter-clockwise winding. UV values start
//! at the top-left of a face and increase right and down. Shape dimensions
//! use application units and angles use radians.

mod aabb;
mod advanced;
mod bvh;
mod compatible_merge;
mod extrude;
mod formats;
mod frustum;
mod mesh;
mod pcd;
mod polygon;
mod primitives;
mod procedural_v5;
mod ray;
mod shapes;
mod tangent;
mod tools;
mod vox;
mod vtk;
mod xyz;

pub use aabb::Aabb;
pub use advanced::{
    SampleCurve3, capsule, compute_smooth_normals, cone, icosahedron, lathe, merge_meshes, torus,
    torus_knot, tube_along_curve,
};
pub use bvh::{BoundsBvh, MeshBvh, MeshClosestPoint, MeshHit, MeshWorldClosestPoint};
pub use compatible_merge::merge_meshes_compatible;
pub use extrude::{Bevel, ExtrudeOptions, extrude_along_curve, extrude_with};
pub use formats::{
    MeshFileError, PlyImportLimits, parse_ply, parse_ply_with_limits, parse_stl, to_obj,
    to_obj_bounded, to_ply, to_ply_bounded, to_ply_edges_bounded, to_stl, to_stl_bounded,
    to_stl_magics_bounded,
};
pub use frustum::Frustum;
pub use mesh::{MeshData, MeshError, MorphTarget, Topology, Vertex};
pub use pcd::{parse_pcd, to_pcd_bounded};
pub use polygon::{extrude_polygon, extrude_shape, shape, triangulate};
pub use primitives::{CylinderOptions, SphereOptions, cylinder, sphere};
pub use procedural_v5::{fbm_heightmap, surface_nets_sdf, terrain_from_heightmap};
pub use ray::{Ray, RayHit, RayTriangleHit};
pub use shapes::{Solid, disc, polyhedron, ring, rounded_box};
pub use tangent::compute_tangents;
pub use tools::convex_hull;
pub use vox::parse_vox;
pub use vtk::parse_vtk;
pub use xyz::parse_xyz;
