# Robust static mesh outlines

`MeshData::wireframe()` and `MeshData::edges(angle)` produce line-list geometry
from admitted indexed rest triangle faces. Both identify shared edges by
geometric position, not a vertex's authored normal, UV, or other attributes.
The first admitted occurrence supplies the two output endpoint positions;
edge order is deterministic. Signed zero does not split a geometric key.
Exactly two incident admitted faces use the existing sharpness comparison
for `edges`; open and nonmanifold edges remain visible.

The ordinary f32 face-normal calculation is unchanged. Only if it cannot
produce a normalized direction is the represented position cross recomputed
and normalized in f64. Widening takes place before the position differences
and products. A finite triangle whose f32 cross underflows, overflows or loses
a cancellation residual can therefore still contribute its edges. A face
without a usable normal after the retry remains omitted; the operation is
not a general exact-arithmetic predicate for arbitrarily ill-conditioned
triangles. The edge-angle threshold and successful ordinary face normals
are unchanged.

For example, take two coplanar triangles on the four points
`A=(0,0,0)`, `B=(8192,8191,0)`, `C=(8193,8192,0)`, `D=(1,1,0)`
with indices `[0,1,2, 0,2,3]`. Both represented triangles have a positive
Z cross of magnitude one, but the first f32 product difference rounds to
zero. The old extractor misses two borders and exposes the shared diagonal.
With the retry, `wireframe` emits AB, BC, CA, CD, DA; `edges(0.02)` emits
AB, BC, CD, DA. Uniform dyadic scales (2^{-80}) and (2^{80}) show the
underflow and overflow cases without changing the represented topology.
Perpendicular faces at those scales independently exercise crease selection.

The output contains the existing line geometry attributes, not a copy of
surface attributes. The source mesh is not modified. This is a static
geometry operation, not a deformed-pose outline, a physics mesh-contact
admission change, or a renderer/GPU algorithm.
