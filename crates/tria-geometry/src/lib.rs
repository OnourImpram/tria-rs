//! Geometric primitives and spatial queries for Tria.rs.
//!
//! Primitives face outward with counter-clockwise winding. UV values start
//! at the top-left of a face and increase right and down. Shape dimensions
//! use application units and angles use radians.

mod aabb;
mod advanced;
mod bvh;
mod frustum;
mod mesh;
mod primitives;
mod procedural_v5;
mod ray;
mod tangent;

pub use aabb::Aabb;
pub use advanced::{
    SampleCurve3, capsule, compute_smooth_normals, cone, icosahedron, lathe, merge_meshes, torus,
    torus_knot, tube_along_curve,
};
pub use bvh::{BoundsBvh, MeshBvh, MeshHit};
pub use frustum::Frustum;
pub use mesh::{MeshData, MeshError, MorphTarget, Topology, Vertex};
pub use procedural_v5::{extrude_polygon, fbm_heightmap, surface_nets_sdf, terrain_from_heightmap};
pub use ray::{Ray, RayHit, RayTriangleHit};
pub use tangent::compute_tangents;
