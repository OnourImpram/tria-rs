# Native closed mesh-surface sphere occupancy

`PhysicsWorld::overlap_sphere_mesh_surfaces_filtered(center, radius, include)`
is an immediate read-only query for current physics triangle mesh colliders.
It complements the distinct primitive sphere and swept-sphere queries, which
deliberately exclude meshes.

```rust
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::PhysicsWorld;

let mut world = PhysicsWorld::new(Vec3::ZERO);
let floor = MeshData::from_positions(
    vec![Vec3::ZERO, Vec3::X * 4.0, Vec3::Y * 3.0],
    vec![0, 1, 2],
).unwrap();
let mesh = world.add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY).unwrap();

// Center (3, 2, 0) is exactly one unit from the hypotenuse.
let found = world.overlap_sphere_mesh_surfaces_filtered(
    Vec3::new(3.0, 2.0, 0.0), 1.0, |_, _| true,
);
assert_eq!(found, vec![mesh]);
```

## Scope and ordering

- A sphere intersects an admitted triangle surface if it reaches its closed
  face, edge or vertex. Both windings are considered. A zero radius is a
  point query; signed zero is a valid radius.
- This is not the filled interior of a closed mesh. A sphere wholly inside
  a cube without touching its shell does not match. A sphere that touches
  the shell from either side does.
- Results are unique ascending existing world-local body IDs. The predicate
  runs once per overlapping usable body, including sensors, sleeping, fixed
  and kinematic bodies. Returning false excludes that body only.
- Current finite poses are used, including direct pose edits, with the
  represented normalized quaternion. Other shapes, invalid queries,
  missing mesh IDs and unusable poses are skipped. A malformed query
  returns an empty result without calling the predicate. This reads the
  collider's own admitted triangles, not rendering vertices or mesh solid
  interiors; faces excluded during physics admission (including the tested
  zero-area faces) and unused source vertices do not contribute.
- No change to existing one-sided contacts, raycasts, primitive overlap,
  swept primitive occupancy, body state, contact/trigger snapshots or time.
  Not a shape cast, CCD, time of impact, contact generator, solver operation,
  or dynamic mesh simulation.

## Numerical and traversal scope

The query reuses the collider's prepared local triangle BVH. A conservative
AABB clearance bound may discard a branch. Individual closed-triangle
candidates are considered on vertices, edges and the projected face; their
nonnegative rational weights and scaled residuals are certified with
outward arithmetic. This avoids treating a rounded projected point as
zero-separation or slightly expanding the sphere at the cutoff. It also
avoids accumulating an unbounded scratch list of triangle candidates.
Acceptance is based on a certified represented feasible witness in the
normalized local pose. Ill-conditioned or unrepresentable candidates may
be rejected. This is not exact real-number geometry for arbitrary rotations
or magnitudes, and no universal runtime or hardware performance is claimed.

The intended conformance tests cover ordinary face/edge/corner and exact
rational tangencies, adjacent misses, strict zero radius, duplicate-triangle
deduplication, shell versus solid behavior, represented scaled quaternion
poses, body filtering, and unchanged prior simulation snapshots. Their
genuine native old-baseline proof preserves the existing APIs; corrected
runtime must be established by the dedicated native gates.
