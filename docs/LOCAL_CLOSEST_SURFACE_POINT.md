# Local closest-point queries on triangle geometry

Use `MeshData::closest_surface_point(point, max_distance)` for a one-off
mesh-local nearest-surface query. For repeated editor snapping, brush placement,
or proximity tests against one immutable mesh, construct a `MeshBvh` and call
its matching `closest_surface_point` method.

Both return an optional `MeshClosestPoint` with the original triangle ordinal,
closest mesh-local position, Euclidean distance, and barycentric weights in
the triangle's original index order. Equal widened distances prefer the lower
original triangle ordinal. Winding and back-face orientation do not affect the
closed geometric surface. Degenerate triangles can represent segments or
points; in a non-unique barycentric case, the stable AB, BC, CA boundary order
selects a representative. An already-certified zero keeps its original
representative when the optional recovery below could also certify another
boundary.

The maximum distance is finite, nonnegative, inclusive, and in the same local
units as the mesh. Zero can select an exactly represented point on the surface.
The implementation widens represented f32 input geometry to f64 for projection
and analytic segment/plane squared-distance comparison before narrowing the
result. A zero separation is admitted only with an exact arithmetic
certificate; numerically unresolved zero or inconsistent candidates are
rejected, not admitted by a tolerance.

R86 recovers a narrow class of zero-distance candidates when the ordinary
certificate cannot resolve small subtraction residuals in finite represented
f32 coordinates. If no existing zero candidate in that triangle is certified,
a bounded error-free expansion can verify exact closed segment membership, or
nondegenerate face membership using projected edge signs and a coplanarity
determinant. It admits only candidates already calculated as zero with valid
widened weights. Off-plane, off-segment and outside-face points remain denied;
the original approximate barycentric weights and inclusive cutoff are retained.
This is not a general exact projection or exact barycentric solver.

The BVH uses
conservative point-to-AABB lower bounds to skip farther partitions and does not
reorder triangle IDs. Empty or non-triangle meshes, invalid queries and
unrepresentable results return no hit. Unused vertices are not queried.

This is a static signed-winding-independent geometric query, not a signed
distance field, renderer visibility/alpha test, world-space/nonuniform-model
metric, skinned/morphed pose query, collision response or Web SDK API. Floating
point projection and barycentric reconstruction remain approximate for extreme
or ill-conditioned input, including cases for which no zero candidate was
computed. No universal exact arithmetic or performance claim is made. Existing ray, frustum, and picking contracts are unchanged.

The R63 native fixtures compare the direct and accelerated methods across all
six ordinary triangle windings, analytic face/edge/vertex cases, inclusive and
one-ULP cutoff boundaries, branched ties, degenerate triangles, unsupported
topologies, unused vertices, finite dyadic scale/translation controls, and
separate rational exact-zero face/segment and positive adjacent-ULP controls.
The independent common-case reference runs the genuine pinned official
Three.js r188 `Triangle.closestPointToPoint` and `getBarycoord` on 13 ordinary
nondegenerate triangles. It does not compare the BVH, degenerate policy or
world-space mesh APIs. R86 adds represented-coordinate residual controls at
large finite coordinate ratios, signed-zero cutoffs, reversed indices, a real
BVH tie, transformed and baked world inputs, exact adjacent misses and prior
closed-point/positive-cutoff behavior. Its six pinned official r188 projections
are ordinary common cases; the extreme membership oracle is independent exact
geometry, not a claim of official extreme-range parity.


## One-off world metric for static rest geometry

Use `MeshData::closest_surface_point_world(point, max_distance, model)` when
the query and cutoff belong to world space, for example an editor's snapping
brush against a transformed static object. Inverse-transforming a query and
asking for the closest local triangle is not an equivalent Euclidean metric
under nonuniform scale or shear. The world method returns a distinct
`MeshWorldClosestPoint` with world position and distance, original triangle
ordinal and original-order barycentric weights.

The supplied model must be a finite affine `Mat4`. Each referenced rest
vertex is transformed into the represented f32 world coordinates using
`Mat4::transform_point`. Every referenced vertex must be representable before
any triangle is considered; an unrepresentable later vertex cannot be hidden
by an earlier hit. Unused vertices do not enter the query. Nonuniform scale,
reflection, shear and singular affine transforms are admitted; the closed
surface may degenerate to a segment or a point. The same widened distance,
strict inclusive cutoff, zero-separation certificate, lower triangle ordinal
tie and stable AB/BC/CA boundary rule operate on these transformed positions.
No intermediate world mesh is allocated, and source attributes remain untouched.

This is a one-off linear scan with a referenced-vertex preflight, not a
world-space BVH or an accelerated posed-mesh query. The metric is on the
represented transformed triangle positions, not ideal real-valued affine
coordinates. Ill-conditioned projection and rounded result limitations from
the local query still apply. No skin/morph evaluation, render visibility,
collision response or Web bridge is implied. The same bounded R86 recovery
applies to represented transformed coordinates and does not change how the
world transform or BVH bounds are evaluated.
