# Native ordered collider ray queries

A controller, scene inspector or editor can enumerate the colliders along a
finite ray without repeatedly querying the nearest hit and excluding bodies
already seen. Use the additive
`PhysicsWorld::raycast_all_filtered(origin, direction, max_dist, include)`:

```rust
// Given a PhysicsWorld and the caller's selected controller BodyId:
let entries = world.raycast_all_filtered(
    origin,
    direction,
    10.0,
    |id, _body| id != controller_body,
);
// entries are nearest-first, with at most one entry per collider.
```

Each entry has the existing `RaycastHit` fields and original world-local
`BodyId`. The query uses the established collider intersections for spheres,
oriented boxes, capsules, infinite planes and fixed triangle meshes. A mesh
contributes its nearest triangular surface, not each face or each
intersection. A containing solid can contribute its distance-zero entry; the
representative normal and the two-sided surface rules are the same as for
`raycast_filtered`.

The maximum distance is finite, nonnegative and inclusive, in world units;
the finite nonzero direction need not be normalized. Entries are sorted
by their internal widened distance, with the lower body ID first on exact
numeric ties, including positive and negative zero. The public distance
remains the ordinary rounded `f32`; two such fields may be equal even when
their internal order is different. A truly past-cutoff hit is not admitted by
rounding its public distance. Each entry's existing distance, point and
normal bits are preserved.

A spherical origin entry is rechecked only when its existing widened
intersection reports zero distance. The exact represented point-overlap
predicate retains true inside/on-boundary entries, including valid
zero-height capsule normals and their center fallback. If the original
represented origin is actually outside, a positive residual can recover
the first entry along an approaching ray. The original promoted position,
center and direction determine exact coefficient/approach/discriminant
signs; a negative discriminant or non-approaching ray does not become
contact by tolerance. A positive discriminant uses a stable reciprocal
widened root and the existing internal distance cutoff/order. The exact
tangent certificate remains responsible for a certified representable
tangent distance. Failed recovery never substitutes a zero entry.
This is a bounded correction of rounded false-zero entries, not a general
exact-real-arithmetic root/order promise; ordinary positive entries, the
public rounded payload, non-spherical shapes and solver/CCD are unchanged.

Sensors are excluded before the predicate, just as with the existing scalar
raycast. Use a predicate to select relevant non-sensor colliders by body ID
or role; invalid query inputs return an empty vector without invoking it.
The method reads current body poses and does not alter contacts, trigger
snapshots, bodies or the fixed-step accumulator. The existing nearest-hit
APIs and ordinary shape-intersection computations are unchanged.

This is one nearest entry per included collider, not all surfaces, exits,
sensor events, a shape cast, a new CCD solver, or a Web SDK extension. It
scans the current bodies once, uses the existing mesh query per admitted
collider, and sorts the returned entries; no timing or general performance
claim is made.

R65's separate legacy-positive and desired fixtures cover mirrored rays and
insertion order, the unit and non-unit direction contract, mixed primitives
and two-sided mesh/plane surfaces, exact inclusive cutoffs, distinct true
distances sharing one rounded public value, signed-zero numeric ties,
predicate and sensor behavior, and frozen trigger/accumulator snapshots.
