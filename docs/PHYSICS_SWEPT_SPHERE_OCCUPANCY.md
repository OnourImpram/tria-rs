# Swept sphere/primitive occupancy

Use the native read-only `PhysicsWorld::overlap_swept_sphere_primitives_filtered`
when planning a finite straight move for a spherical controller or editing
proxy, without inserting a collider, stepping the world or inspecting only
its start and end positions:

```rust
let occupied = world.overlap_swept_sphere_primitives_filtered(
    start,
    end,
    controller_radius,
    |id, body| id != controller_body && !body.is_sensor,
);
```

This considers the **closed** swept sphere volume against the current closed
sphere, oriented box and capsule geometries. The finite nonnegative radius
is inclusive. Radius zero sweeps a point; an exact zero-length segment uses
[the existing static query](PHYSICS_PRIMITIVE_OVERLAP.md) exactly, including
its represented spherical extreme-boundary fallback. Results are unique
original world-local `BodyId` values in ascending order. A predicate is
called only for a usable overlapping supported primitive; sleeping, dynamic,
static, kinematic and sensor bodies may be selected or excluded by it.
Invalid inputs return an empty list without predicate calls. Unsupported or
unusable geometry, infinite planes and static triangle meshes are skipped.
Neither body state, the accumulated time, nor existing contact and trigger
snapshots are changed. Current poses are read directly, without a broadphase
cache or a simulation substep.

This is more than a center ray or a conservative inflated AABB test. For
example, a sphere of radius 1/2 moving from (-3, 5/4, 5/4) to (3, 5/4, 5/4)
intersects a unit-half-extent box around the origin, although both endpoint
sphere tests and the center ray miss. Its minimum squared separation to the
solid box is 1/8, less than the squared radius 1/4. At y=z=11/8 instead, the
clearance squared is 9/32, so the equally inflated AABB would falsely admit
that path.

The implementation keeps the static endpoint tests. For its interior
search it uses a point core for a sphere, an axis-aligned local solid core
for an oriented box, and a closed local segment core for a capsule, with
the corresponding dilated radius. Squared exterior distance to such a
core is piecewise quadratic along a straight segment. At most six slab
crossings and the endpoints bound a finite candidate search. Stationary
candidates use a rational parameter; the candidate center and radius are
compared at the same scale before division. Exact representable dyadic
operations retain closed tangency, including non-dyadic rational parameters.
Outward-rounded widened intervals reject uncertain candidate comparisons
rather than expanding a radius by an epsilon. Rotated geometry uses the
represented normalized quaternion convention of the static query. This
is not an exact real arithmetic guarantee for all extreme or ill-conditioned
paths or transforms; a mathematically touching boundary can be rejected
when a candidate cannot be reliably represented or certified.

This query does not return first-hit time, contact point or normal, a
separating vector or an event sequence. It is not a continuous collision
response, shape-cast or CCD solver, and it does not change existing static
queries, raycasts, stepping, or Web SDK APIs. The R68 tests exercise closed
and adjacent-ULP cases, a rational interior tangent, midpoint and reversed
ordinary paths, cyclic rotated and translated bodies, invalid geometry,
filtered roles and immutable stepped snapshots, and exact zero-length
static controls.
