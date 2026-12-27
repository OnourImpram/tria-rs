# Widened object-space ray hits

The native `Ray::intersect_triangle`, `MeshData::intersect` and
`MeshBvh::intersect` queries retain the widened ray parameter from the
existing double-sided triangle test. A mesh selects the nearest internal
parameter before narrowing the public `MeshHit::distance` to `f32`.
Equal internal parameters still prefer the lower original triangle
ordinal, including duplicate or oppositely wound triangles.

This matters for thin layers at a distance. For example, an axis ray from
`(0, 0, 1024)` toward negative Z meets horizontal layers at Z=1 and
Z=1+1/65536. Their respective exact parameters are 1023 and
67043327/65536. Both round to the same public `f32` distance (1023).
The nearer triangle must nevertheless provide the result, including its
original ordinal, interpolated attributes and position. Direct and mesh
object-space hit points use the internal parameter before narrowing, so
`Ray::at(hit.distance)` need not reconstruct the same position.

The private balanced mesh-BVH traversal keeps widened slab entries and
hit parameters, remains allocation-free, and retains the existing
conservative branch-pruning allowance. That allowance does not change
triangle admission, enlarge the ray, or create a distance tie. The
caller-supplied public `BoundsBvh::nearest` callback remains f32-valued.

No public type, distance width, or triangle intersection epsilon changes.
The represented shear, edge and ray-parameter tests, barycentrics,
shading attribute interpolation and fallback normal policy stay the
same. The final finite-point check now uses the separately narrowed
point, so extreme representability outcomes can differ. The
world-transform wrappers keep their existing public inverse/coordinate
conversion rules; their local nearest selection uses the same widened
ordering. This change does not claim exact arithmetic at arbitrary
scales, precise transformed or deformed surface reconstruction, general
scene draw picking, or any GPU/solver performance property.
