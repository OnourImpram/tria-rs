# Indexed UV-chart tangent generation

The tria_geometry::compute_tangents(&mesh) API returns one object-space tangent
(tx, ty, tz, handedness) per original vertex. The input mesh, indices, authored
tangent stream, normals, UV streams and other attributes are not changed. The
returned tangent is Gram-Schmidt orthogonalized to the vertex normal, and the
bitangent convention is N.cross(T) * handedness.

Previously, the ordinary f32 UV determinant guard silently omitted valid
charts whose absolute determinant was below 1e-8 or non-finite. For example,
an orthogonal 2^-14-wide atlas chart has determinant 2^-28; a useful +X
derivative instead received the unrelated fallback -X tangent. A mirrored
chart could also lose the negative handedness. The independent actual old
debug and release tests recorded nine orientation failures (28 of 30
witness vertices in each profile) while all healthy frames, source attributes,
six original mesh admission denials, and existing torus/facade tangent controls
passed.

The original f32 path remains unchanged for vertices unaffected by a
recoverable omitted chart. On indexed triangle meshes only, a skipped chart
can trigger a widened calculation from its original represented UV and
position values, before subtraction or multiplication rounds in f32.
Admission requires a reliable nonzero determinant relative to the magnitude of
its two products, finite derivatives and two usable represented nonparallel
surface directions. This is not a fixed absolute UV area or U/V aspect-ratio
threshold. Degenerate or cancellation-prone charts are not promoted.

Only vertices touched by a newly admitted chart receive widened accumulation.
All of their admitted incident triangle derivatives are summed in original
triangle-index order, including ordinary neighboring faces, before
normalization and handedness. Ordinary faces with uncertain widened
determinants retain their original finite f32 contribution. If a previously
admitted incident contribution cannot be used, the whole affected result
retains the legacy calculation rather than inventing a partial sum.
Scale-safe widened normalization avoids overflowing squared lengths and
underflowing tangent/bitangent products. An unusable projected tangent
retains the conventional fallback. No mesh topology or public API changes.

The exact analytic witnesses cover ordinary and small atlas orientation,
mirrored/swapped axes, finite very large and anisotropic UV extents, an
offset atlas chart, a two-triangle shared quad and mixed ordinary/tiny
incident charts. The mixed shared tangent is the independently derived
(3/5, 4/5, 0, +1), not an average of per-face unit directions. Official
Three.js r188 independently matches the 46 defined used vertices across
14 selected static cases. That comparison does not include legacy unused
or degenerate fallback behavior. Corrected native runtime must pass the
unchanged fixture separately.

This is represented floating-point arithmetic, not a promise of exact
nearly-collinear UV/geometry, arbitrary accumulated cancellation, all
extreme ordinary f32 derivative/handedness cases, or full MikkTSpace
seam grouping and vertex splitting. No automatic mesh rebuild, normal
generation, authored tangent transformation, morph/skin pose, renderer,
GPU/SDK image parity, or line/point synthesis behavior is changed.
