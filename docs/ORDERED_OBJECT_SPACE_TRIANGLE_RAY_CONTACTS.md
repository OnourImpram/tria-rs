# Ordered object-space triangle ray contacts

Native Rust exposes all admitted triangle hits on a single static
object-space mesh through `MeshData::intersect_all(ray)` and
`MeshBvh::intersect_all(ray)`. The existing nearest-only `intersect`
methods remain available and unchanged.

For example, a mesh editing tool can inspect several layers of geometry
under the same pointer ray rather than repeatedly advancing its origin.
The returned `Vec<MeshHit>` includes the original triangle ordinal,
distance, position, barycentric weights, interpolated normal and primary
texture coordinates. Each intersecting triangle appears once. Coincident
faces and two triangles sharing a hit edge stay distinct: this is an
ordered list of triangle contacts, not a deduplicated surface or solid
entry/exit classification.

The sort compares the internal represented `f64` ray parameter, then
the original triangle ordinal on exact numeric ties. In particular,
distinct layers with the same rounded public `f32` distance need not
sort by ordinal, and the two signed zeros compare equal for ordering
while their original payload bits are retained. The position and
attributes use the existing per-triangle calculation. Empty meshes and
non-triangle topologies return an empty list.

The brute-force method visits the triangles in the original mesh. The
BVH method uses the existing ray/bounds interval calculation, visits
intersecting nodes without a nearest-hit cutoff, and sorts the admitted
hits into the same order. The all-hit slab candidate has no distance
cap, leaving the finite-distance check to the existing per-triangle
calculation. An interval entry can be above `f32::MAX`, even exactly at
the binary32 overflow midpoint, while the represented triangle weighting
rounds to a finite distance. A slab distance cap would incorrectly skip
such a candidate. The public AABB and existing nearest queries retain
their original strict slab cutoff. No rounded-to-infinity triangle hit
is returned. Result storage grows with the number of returned triangle
contacts, which cannot exceed the mesh's triangle count.

This is an object-space, double-sided, static geometry capability. It
does not apply scene/material visibility, alpha, culling, skinning, morph
pose, GPU selection or physics semantics. It introduces no distance
epsilon or geometry reconstruction and does not claim exact arithmetic
for every ill-conditioned ray or geometry.

The independent reference is restricted to Three.js r188 static indexed
geometry with identity transform and `DoubleSide`: triangle ordinal,
parameter order, position, barycentric coordinates and UV. Three.js
may orient its returned normal against the ray; Tria retains its existing
interpolated normal semantics. The admitted old scope distinguishes the
missing all-hit methods from the working ordinary old nearest and
individual triangle controls, and retains the widened R75 nearest
regression. Independent finite-rounding boundary and weighted-midpoint
fixtures preserve the old nearest/public slab behavior while requiring
both new all-hit methods to return the admitted represented triangle
contacts.
