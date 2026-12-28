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
The represented shear, edge and ray-parameter tests, barycentrics
and shading attribute interpolation stay the same. The geometric
normal fallback retains its ordinary path; see recovery below.
The final finite-point check now uses the separately narrowed
point, so extreme representability outcomes can differ. The
world-transform wrappers keep their existing public inverse/coordinate
conversion rules; their local nearest selection uses the same widened
ordering. This change does not claim exact arithmetic at arbitrary
scales, precise transformed or deformed surface reconstruction, general
scene draw picking, or any GPU/solver performance property.

## World nearest-point residual recovery

The world-space nearest wrappers also retain the winning represented local
ray parameter until position conversion. Previously, both local layers in
the example above selected the correct nearer triangle but the world
wrapper reconstructed the point from the already rounded distance. It
returned the farther layer's coordinate even for an identity model.

The public world distance, origin and direction conversion, inverse-only
interpretation, nearest ordering and normal transformation are unchanged.
The world point still starts from the established `Ray::at(distance)` value.
A local narrowing residual is converted to world-ray units with the same
represented inverse-direction length used for distance conversion. Add
only that offset along the input world ray in f64 and narrow the point
separately, retaining the established point if the correction is not
finite and representable. Zero residual leaves the prior bits untouched.
This avoids redividing the entire high-precision parameter by an
approximate inverse scale and thereby inventing a residual in an already
correct non-dyadic example.

The scope is recovery of a represented local-parameter residual, not an
exact forward transform of the surface, a new world-distance ordering,
world all-hit traversal, scene/pose or material selection, or a guarantee
for arbitrary ill-conditioned transforms or other world rounding errors.
The local nearest and ordered all-hit APIs retain their existing behavior.

The native regression target `r81_world_ray_point` exercises all seven
world routes (brute force, borrowed/owned BVH, both precomputed matrices
and inverse-only), with identity, translated, nonuniform, reflected and
both ray-direction controls. The prior non-dyadic scale, true ties,
resolvable layers, local nearest/all-hit and invalid-transform/miss
controls remain independent. The public distance and all non-position
hit attributes are compared separately from the point.

## Geometric face-normal recovery

A static triangle contact can have a valid widened intersection even
when its authored normals cancel or are zero and the ordinary geometric
normal calculation fails. Independently normalizing two narrow sliver
edges in f32 can round them to the same direction. An edge subtraction
between finite extreme endpoints can also overflow f32 before
normalization. Either case previously returned a zero normal.

The shared mesh hit calculation first retains its existing normalized
interpolated shading normal, then the existing winding-oriented
normalized-edge f32 face normal. Only if neither succeeds, it widens the
original represented positions to f64 before subtraction, crosses the
unnormalized edges and normalizes the finite nonzero widened area before
narrowing to f32. This preserves the winding direction, not a normal
flipped against the ray. If the widened area cannot be recovered, the
existing zero fallback remains.

The correction applies to the common static-mesh nearest/all-hit
calculation (brute force and borrowed/owned BVH), and through the
existing world-nearest normal transformation. It changes neither
triangle admission and ordering nor the point, distance, barycentrics
or UV calculations. Existing successful shading and face-normal results
remain unchanged. Widened arithmetic does not guarantee exact area for
every ill-conditioned input, and this is not a general world-normal,
material, pose, rendering or physics-normal change.

The native regression target `r83_ray_hit_face_normal` exercises both
windings for a nonzero determinant sliver and finite extreme planar and
tilted triangles. Its independent reference checks original represented
geometry and the double-sided geometric intersection with Three.js
r188 `Triangle.getNormal` and `Ray.intersectTriangle`; this is not a
comparison of Three.js mesh shading-normal or world-transform policies.
Ordinary, small, authored-normal, cancellation, shared-edge, tie and
denial controls retain their prior behavior.
