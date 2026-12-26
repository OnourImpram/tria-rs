# Rebuild indexed base normals without losing authored streams

When editing imported or procedural indexed triangle geometry, rebuild the
base vertex normals while keeping the other authored attributes in an owned
mesh:

```rust
use tria_geometry::{MeshData, MeshError};

fn rebuild(mesh: &MeshData) -> Result<MeshData, MeshError> {
    mesh.recomputed_smooth_normals()
}
```

`MeshData::recomputed_smooth_normals()` accumulates area-weighted face cross
products in double precision in original triangle order, and then normalizes
once per vertex. It changes only base vertex normals. The original mesh is
unchanged; index and vertex order, positions, both sampling and inactive
authored UV streams, colors, skin attributes, cached metadata, bounds, and
position-only or empty morph targets are retained. A vertex with no usable
accumulated normal (for example, unused, only zero-area faces, or zero net
accumulated area) keeps its authored normal. For independent faces, use
`MeshData::expanded_indices(max_vertices)` first; this operation does not weld
vertices or infer smoothing groups.

The checked operation rejects `LineList` and `PointList` with
`MeshError::InvalidIndexCount`. It rejects a present tangent stream (even an
empty one), or nonempty normal/tangent morph deltas, with
`MeshError::InvalidPrimitive` rather than return stale dependent attributes.
It is not a tangent generator, posed-normal generator, smoothing-angle editor,
or shader displacement evaluator. Position morphs and skin weights remain
unchanged; it does not compute new normals for those deformed poses. The older
`compute_smooth_normals` free function retains its documented base-only
behavior, and `MeshData::from_positions` still uses zero for unusable generated
normals and initial UVs.

This is a native Rust authoring operation. It does not change the renderer,
WASM ABI, or existing geometry APIs. Finite represented input and the original
index order determine the result; double precision reduces scale-related
rounding, not a guarantee of mathematically exact cancellation for arbitrary
geometry. The bounded verification compares the ordinary used indexed and
expanded face normals against Three.js r188's public normal computation;
unused-vertex and dependent-stream policies deliberately differ.
