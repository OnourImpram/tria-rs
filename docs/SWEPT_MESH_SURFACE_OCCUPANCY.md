# Swept sphere occupancy of mesh surfaces

`PhysicsWorld::overlap_swept_sphere_mesh_surfaces_filtered(start, end,
radius, include)` is an immediate, read-only query against the current
poses of admitted physics triangle meshes. Use it to check whether the
closed volume swept by a sphere along a straight segment touches authored
terrain or walls. It complements the existing primitive swept-sphere and
static mesh-sphere query APIs, without changing them.

The radius must be finite and nonnegative. Zero sweeps a point, and equal
endpoints use the static mesh-surface query exactly. Both triangle
windings participate, including closed edges and vertices. Results contain
unique original body IDs in ascending order. The caller's predicate sees
only matching meshes, once per body, and can exclude sensors or other
application-specific bodies. Invalid input returns an empty vector without
callbacks; unrelated colliders, missing mesh references and unusable
current poses are skipped. No body, joint, trigger, contact or accumulated
simulation time is changed.

A sphere starting and ending clear of a mesh can touch its face, edge or
corner in between, even if its center ray misses. The query reuses the
prepared local triangle BVH. Its conservative lower bound can prune
definite misses, but AABB overlap alone is never sufficient. The existing
static query checks both endpoints. Interior candidates are vertex/segment
closest pairs, edge/segment closest pairs and segment/supporting-plane
intersections with feasible closed barycentric weights. For a parallel
projected path, an endpoint or boundary candidate covers its minimum.
Each accepted interior candidate has feasible rational coordinates and an
outward-enclosed squared residual that does not exceed the enclosed
radius-square lower bound. No tolerance increases the radius.

This does not fill a closed mesh shell, report time of impact, move
bodies, implement CCD, change one-sided simulated mesh contacts, or
produce response normals. Only triangles already admitted by the
physics mesh constructor are considered. The query is conservative on
the widened represented normalized pose; ill-conditioned or
unrepresentable comparisons can miss. It is not exact arithmetic for
arbitrary transforms, and no performance or full solver claim follows
from this scoped query.
