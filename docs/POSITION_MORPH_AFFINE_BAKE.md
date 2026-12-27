# Affine bake with position morphs

For local geometry authoring, native Rust offers
`MeshData::transformed_with_position_morphs(matrix)`. It creates a new mesh
in the requested affine coordinate system while retaining position-only morph
targets. For example, an editor can change the local scale or basis of an
unskinned blendshape mesh without discarding its named shape keys.

The distinction is important. For an affine transform `p -> L p + t`, base
positions get both the linear part and the translation; each morph position
delta gets only `L d`. Translation is never added to a delta, so applying a
morph weight does not translate the mesh a second time.

The method shares the existing base attribute handling of `MeshData::transformed`:
normal inverse transpose and normalization, tangent transformation and
normalization, reflected triangle winding and tangent handedness. Both bake
methods determine reflection from the represented affine basis in widened
`f64`, using the same determinant arithmetic as inverse admission. This
avoids losing the sign of an admitted tiny, anisotropic or large basis to
`f32` determinant underflow or overflow. Vertex
order, raw line/point indices, UV streams (including retained source UV0),
colors, target order and names, and present empty optional streams survive.
Bounds and conservative morph extents are reconstructed from the resulting
streams. No source data is mutated.

This is deliberately a small native authoring API, not a skeletal or general
morph retargeter. Any present joint or weight stream is rejected, even an
unpaired or empty stream; any non-empty normal or tangent morph delta stream
is also rejected, including all-zero values. Named targets with empty
position/normal/tangent streams are valid and retained. It does not generate
new pose-dependent normals or tangents. Non-affine, nonfinite and singular
matrices, nonfinite transformed base positions and nonfinite transformed
position deltas are rejected. Base normal/tangent handling and finite
precision limits follow the existing base transform. An arbitrary order of
floating-point morph blending and matrix multiplication is not promised to
commute bit-for-bit.

The earlier `MeshData::transformed` remains unchanged in contract: it rejects
all present morph targets, including a named empty target. No Web SDK or GPU
ABI change is implied by the new method.

The R61 tests use independently specified dyadic positions and position
deltas for positive-scale shear and its reflected variant, named empty
targets, optional attribute preservation, raw topology order, four signed
weight states, and explicit rejection/source-preservation cases. The CPU
fixture compares a manually baked mesh, the existing object transform and
the new operation at the same four poses, including complete RGBA/depth,
worker consistency, tight posed bounds and geometric picking. The external
Three.js r188 reference is limited to ordinary represented base
`Matrix4` and explicit linear position-delta `Matrix3` arithmetic; it does
not assert that Three.js applies its geometry matrix utility to morph
attributes, or that the two engines have general morph/renderer parity.

The R77 native regression covers reflected and positive ordinary, tiny,
anisotropic and large orthogonal bases, for both bake methods and triangle,
line and point topology. Independent represented-coordinate checks verify
outward triangle winding and tangent handedness; other attributes, bounds,
atomic rejection and earlier R61 behavior are retained. The R77 Three.js
r188 reference checks the determinant and static position/normal/tangent
direction only. It does not compare Tria's winding/hand or morph policy.
