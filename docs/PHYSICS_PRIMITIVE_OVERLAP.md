# Immediate sphere/primitive overlap queries

Use `PhysicsWorld::overlap_sphere_primitives_filtered(center, radius, include)`
to inspect nearby rigid bodies without stepping the world or temporarily
inserting a sensor. A controller can use this for a bounded occupancy or
proximity query that includes only the bodies relevant to the application.

The static geometric query considers the closed volume of spheres, oriented
boxes and capsules in their current world poses. It returns unique original
world-local `BodyId` values in ascending order. A finite nonnegative radius
is inclusive, and zero asks whether a point is on or inside a supported solid.
Static, dynamic, sleeping, kinematic and sensor bodies can all be included.
The predicate is evaluated only on valid overlapping supported primitives;
it should not depend on evaluation count.

For example, given a world and a caller's controller body ID:

```rust
let nearby = world.overlap_sphere_primitives_filtered(
    controller_center,
    1.0,
    |id, body| id != controller_body && !body.is_sensor,
);
```

Unlike `RigidBody::world_aabb`, the test uses the closed primitive geometry,
not merely the enclosing axis-aligned box. Sphere and exact zero-height
capsule comparisons use widened distance arithmetic with a bounded
error-free polynomial-sign fallback near the represented-input boundary.
This fallback does not enlarge the accepted radius by a tolerance.
Oriented boxes and positive-height capsules evaluate widened local distance
using the represented normalized quaternion. They do not provide universal
exact real arithmetic for ill-conditioned or extreme rotated geometry.

Invalid query values have no matches and never invoke the predicate. Bodies
with unusable relevant geometry are skipped. The method deliberately excludes
infinite planes and static triangle meshes. It linearly inspects current body
poses; no cached broadphase is consulted or rebuilt. The method is not a swept
shape cast, general collision or CCD solver, event stream, or Web SDK entry
point. It does not change body state or the most recent contacts and trigger
overlap snapshots. Existing raycast and stepping contracts remain unchanged.

R64's independent frozen legacy and desired cases cover closed-volume point
and tangent queries, one-ULP misses, conservative AABB false positives,
cyclic-axis and oblique rotations, insertion and translated controls,
sensor/kinematic/sleeping roles, immediate pose edits, invalid values, and
an actual old trigger snapshot. Separate represented extreme spherical
controls distinguish true tangency from axial and orthogonal separation
residuals that would round away in a naive widened squared comparison.
