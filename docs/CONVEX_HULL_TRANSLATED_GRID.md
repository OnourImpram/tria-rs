# Exact represented grids for translated convex hulls

`tria_geometry::convex_hull` builds a flat-normal triangle mesh around
finite represented positions. The existing QuickHull implementation maps
positions to a uniform relative integer grid, uses exact integer orientation
predicates on that grid, and retains a tolerance when choosing which source
points should become corners.

The ordinary admission and construction are unchanged. The initial simplex
uses the larger of the relative tolerance and the estimate of absolute
`f32` rounding far from the origin. That latter estimate can reject a valid
translated solid even when every authored vertex is exactly represented:
for example a unit cube translated by `2^23` on X still has all eight
distinct binary32 corners.

There is one narrow recovery for a simplex rejected by the ordinary
tolerance. The same initial simplex must pass the existing relative
tolerance, and **every** input coordinate must map exactly to the existing
uniform 40-bit relative grid. Error-free widened subtraction verifies
that subtracting the represented minimum did not lose a low component;
the scaled relative coordinate must equal its existing integer grid
coordinate within the inclusive grid bounds. Simply rounding a small
coordinate to an integer step is not enough. If either condition fails,
the original rejection remains.

The recovered construction uses the same QuickHull traversal with the
relative tolerance, and returns original authored positions, flat normals
and sequential triangle indices. A hull previously admitted by the older
rule never uses the recovery. The relative degeneracy tolerance remains. Inputs failing that relative
test, lossy-grid, nonfinite and insufficient inputs are not newly admitted. This is not arbitrary-precision geometry, a guarantee of exact
containment beyond the retained tolerance, or a resource/complexity
guarantee for untrusted point clouds.

The focused test target `r85_convex_hull_grid_translation` includes exact
translated unit, tiny and huge cubes, a translated tetrahedron, reversed
corners with duplicate/interior input, and unchanged old ordinary
successes and typed denials. Its independent geometric oracle checks
authored vertex membership, outward support, closed opposing edges,
volume, normals, bounds and deterministic full output. The independent
Three.js r188 `ConvexGeometry` reference is restricted to these finite
positive solid charts; it does not prescribe equal face diagonals or
ordering, different engines' malformed-input decisions, or speed.
