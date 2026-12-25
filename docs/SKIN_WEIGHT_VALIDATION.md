# Core render skin-weight validity

Linear blend skinning and its conservative posed bounds use normalized
nonnegative joint weights. This is consistent with the Khronos
[glTF 2.0 skinning contract](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins),
the core and Draco glTF importers, and the existing animation
`Influences` contract. Direct render meshes now enforce nonnegative
finite components with a finite f32 per-vertex total. Malformed stream
lengths and nonfinite components keep their existing error variants.
Negative weights and a nonfinite total of individually finite weights
fail with `MeshError::InvalidSkinWeights`, before changing the original
weight stream or cached fully-weighted flag. Revalidation uses the same
check.

The existing renderer policy for all-zero or tiny positive total (at or
below 1e−5) is preserved: the vertex stays in the rest pose. Positive
finite totals need not already be normalized. Negative morph weights
are not skin weights and remain allowed.

## R15 baseline and repair

A 64×64 identity-clip fixture has two joint translations x=2 and x=4.
A skin with signed weights [2,-1,0,0] has a total of one and its
extrapolated center remains visible at x=0. The original convex joint-box
union is outside the view. Similarly, two maximal finite f32 weights
overflow their total in direct renderer arithmetic.

| Weight vector | Baseline full coverage | Baseline culled coverage | Repaired |
| --- | ---: | ---: | --- |
| [2,-1,0,0] | 1024 | 0 | named geometry rejection |
| [MAX,MAX,0,0] | 1024 | 0 | named geometry rejection |

Both invalid streams passed geometry/frame validation before the repair,
and both lost their actual center picks when the shared extraction path
culled the draw. These are invalid inputs, not glTF-valid animation or
supported signed skin extrapolation.

Valid normalized [0.5,0.5,0,0], unnormalized [2,2,0,0], one maximal
finite weight, all-zero and tiny-positive totals remain exact to
baked plane controls for full CPU color/depth, one-off/prepared ray and
pixel picks, and culling enabled/disabled. Geometry tests verify that
rejected edits leave entire meshes unchanged, including late invalid
vertices after a zero-weight vertex; the private revalidation path also
rejects invalid streams. The 3000-seed hostile GLB exporter fuzz test
counts only the explicitly correct named earlier rejection and keeps
its prior invalid-export and successful write/read coverage requirements.
The verified run classified 1900 named export rejections, 1048 valid
write/read round trips, and 52 named ingestion rejections (3000 seeds).

Tests: `tria-geometry/tests/skin_weight_validation.rs`,
unit `revalidation_checks_skinning_weight_domain`,
`tria-render/tests/r15_skin_weight_audit.rs`,
and `tria/tests/glb_round_trip.rs` hostile case gate.
