# Expand indexed mesh corners

An indexed mesh may share positions and vertex attributes between neighboring
faces. This is efficient, but a per-face vertex-attribute edit needs independent
vertices for shared corners. `MeshData::expanded_indices(max_vertices)` returns an
owned copy with one vertex per original index occurrence, preserving the order of
triangles, lines, or points. It keeps Tria's indexed representation: the new
indices are sequential, not an absent index buffer.

For example, an indexed two-triangle patch with six index occurrences can assign
a separate color to every triangle corner, without changing the source mesh:

```rust
use tria_geometry::{MeshData, MeshError};

fn color_patch(mesh: &MeshData) -> Result<MeshData, MeshError> {
    let mut expanded = mesh.expanded_indices(6)?;
    let mut colors = Vec::with_capacity(expanded.vertices().len());
    for corner in 0..expanded.vertices().len() {
        let red = corner < 3;
        colors.push(if red { [1.0, 0.0, 0.0, 1.0] } else { [0.0, 1.0, 0.0, 1.0] });
    }
    expanded.set_colors(Some(colors))?;
    Ok(expanded)
}
```

The copy preserves every represented vertex value (including normals and UV0),
present tangents, UV1, source UV0, color, joint indices, weights, and position,
normal and tangent morph-delta streams. Named morph targets, absent optional
streams and empty morph streams retain their meaning. Repeated indices duplicate
their vertex and attribute values exactly. Bounds, active joints, skin-weight
classification, constant-alpha metadata and morph extents are rebuilt for the
copied vertices, so arbitrary unused source vertices intentionally do not
contribute to the result. Empty index streams remain valid.

The caller must choose a maximum number of output vertices. The method checks the
index count against this budget and the `u32` count limit before allocating either
the corner map or output indices. It returns `MeshError::TooManyVertices` for
either limit. This is not an exact byte or allocator budget; the copies of every
present stream and validation metadata consume memory too. No automatic welding,
normal/tangent generation, scene-resource replacement, animation retargeting, or
material-group conversion is performed.

The R59 native fixtures include an independent explicit-copy oracle and a
per-face color edit rendered by the CPU, checked against separate triangles and
unchanged picking. A second fixture covers morph-then-skin pose, bounds, and
triangle ordinals. The rich vertex words can also be compared to the genuine
Three.js r188 `BufferGeometry.toNonIndexed()` reference on the shared triangle
case. The representation is intentionally different; this is a bounded
corner-copy equivalence, not a general BufferGeometry API or performance claim.
