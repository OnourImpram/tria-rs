# Native geometric frustum selection

Use `tria_geometry::Frustum` and `MeshBvh` for native rectangle or volume
selection that needs triangle geometry rather than only conservative object
bounds. A frustum is created from a view-projection matrix using Tria's
right-handed WebGPU clip convention (X/Y from −W to +W, Z from 0 to W).

- `Frustum::intersects_aabb(bounds)` remains the existing conservative
  six-plane box test: corner false positives are possible.
- `Frustum::intersects_triangle([a, b, c])` considers the closed convex hull of
  the actual triangle. It finds crossings even without a contained vertex,
  rejects disjoint corner geometry that has overlapping bounds, and includes
  boundary touches and degenerate segments or points. Nonfinite input is
  rejected. It clips in f64 to the six stored half-spaces with a small
  outward arithmetic allowance; cases near numerical uncertainty are
  deliberately conservative rather than exact for arbitrary coordinate
  scales. Decisive separation on any of the six plane bounds is checked
  before a clipping-arithmetic uncertainty fallback, using the same
  conservative candidate allowance as the hierarchy.
- `MeshBvh::triangles_in_frustum(frustum)` traverses the prebuilt index and
  returns intersecting original triangle ordinals in ascending order.
  A subtree whose whole bounds have finite, strictly positive lower support
  beyond the wider traversal allowance on all six planes contributes its
  original triangle IDs directly, without testing every triangle. This proof
  uses the full box's widened term magnitude and the same represented plane
  arithmetic as the narrow phase. Boundary, cancellation and other uncertain
  cases retain the existing conservative upper-support checks and actual
  triangle clipping; one separating plane is still decisive even when another
  plane cannot prove strict containment. An uncertain retained triangle is
  not omitted just because the legacy AABB test would reject its box. Empty,
  line and point meshes return no triangle indices. The region query allocates
  its index result and traversal storage; the existing allocation-free
  nearest-ray query is unchanged.

For geometry stored in mesh-local coordinates, compose the camera's existing
world-to-clip matrix with that mesh's model matrix to obtain a local frustum.
Use the same immutable mesh BVH for repeated queries; rebuild after changes
to the queried geometry.

```rust
use tria_geometry::{Frustum, MeshBvh};
use tria_math::Mat4;

fn region_triangles(
    tree: &MeshBvh<'_>,
    world_to_clip: Mat4,
    local_to_world: Mat4,
) -> Option<Vec<usize>> {
    let local_to_clip = world_to_clip.mul_mat4(local_to_world);
    let region = Frustum::from_view_projection(local_to_clip)?;
    Some(tree.triangles_in_frustum(region))
}
```

A sub-view or orthographic/perspective projection defines the query volume.
Invalid/noninvertible projection composition is reported by
`Frustum::from_view_projection`, rather than pretending an invalid view was
a valid empty selection. This is a geometric query, not a raster pick, hidden
surface test, alpha mask test, back-face culling policy, or automatic scene
pose deformation. To select posed geometry, supply a tree built for that
pose. No per-pixel, all-coordinate-scale, throughput or browser SDK guarantee
is implied.

The `r45_frustum_triangle_selection` tests independently solve triangle/volume
overlap as rational half-plane feasibility on a barycentric simplex, including
off-axis perspective and affine coordinate-space cases. They also verify
closed boundary behavior, original-index ordering and the narrow/BVH
uncertainty guard. The existing point and conservative AABB APIs retain
their prior semantics.

The R100 subtree path preserves closed triangle-hull semantics and sorted
original ordinals, including coincident geometry. It neither changes
`Frustum::intersects_triangle` nor assumes that every overlapping AABB contains
an intersecting triangle. The frozen subtree regression covers contained,
mixed, reflected/sheared and perspective grids, uncertainty, tangency, corner
false positives and empty topology; its work counters count actual hierarchy
classifications and triangle clipping calls, not elapsed time. Additional
controls compare exact ID ranges against descendant leaf traversal for uneven
partitions and verify strictly contained degenerate point/segment hulls.
