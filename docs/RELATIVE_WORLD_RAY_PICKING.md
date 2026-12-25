# Relative origins for affine world-ray picking

A finite transformed triangle can visibly cover the queried pixel while the
one-off and prepared geometric ray queries miss it. The previous world-to-local
ray transform applied the complete rounded f32 inverse matrix to the world
origin. Its linear product and inverse translation can be large with opposing
signs, so cancellation can move the local ray off the triangle. For example,
a represented X translation of 10,000,000 and X scale of 3 map the exact model
origin to local X=0.25 rather than zero. With a local triangle spanning X±0.2,
the forward-transformed world triangle still spans 9,999,999–10,000,001 and
contains the center ray; the rounded inverse incorrectly misses it.

World queries now subtract the original model translation in widened precision,
then apply the existing inverse linear basis. If a relative subtraction loses
a residual or a row nearly cancels, a fixed six-term error-free expansion
accumulates the exact products of represented f32 inverse coefficients and
origin/translation components before narrowing the local coordinate. This
retains small residuals in the scoped severe-cancellation controls. The existing
direction transform, distance conversion, returned world position, inverse
transpose normal, triangle traversal and hit tie rules are unchanged.

`MeshData::intersect_world` and `MeshBvh::intersect_world` use the original
affine model. The prepared `FramePicker` reuses its validated inverse via
`MeshBvh::intersect_with_world_inverse`, retaining the original translation
without recomputing an inverse per candidate. The previous inverse-only method
`intersect_with_inverse` still interprets the supplied rounded matrix as is.
The caller of the new method must provide the inverse of its supplied model.

## Reproduction

```sh
cargo test --locked --manifest-path crates/tria-render/Cargo.toml \
  --test r49_relative_ray_origin \
  r49_relative_ray_origin_matches_independent_baked_triangle_and_viewport -- \
  --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-geometry/Cargo.toml --lib bvh::tests -- --nocapture
```

Actual native Rust 1.101.0 testing uses four finite visible witnesses: positive
and negative 10,000,000 translations with scale 3, and positive and negative
1,000,000 translations with nonzero relative ray origins and represented
scale 0.1. Independent rounded world-vertex geometry and an analytic interior
barycentric oracle verify hit position, distance 5, UV (0.5,0.5), barycentrics
(0.25,0.25,0.5), and world normal +Z. The live and baked CPU images and depth
arrays are exactly equal; the center pixel and both viewport-picker paths
already hit the correct position. All six geometric query routes
(mesh, mesh BVH, frame, prepared frame and both filtered variants) omit all
four witnesses on the baseline. After correction all 24 target query results
match the exact oracle, alongside 30 unchanged positive query results (five
controls). The valid misses and filter-rejection controls pass in both runs.

The offset witnesses use a dyadic local half-width of 0.625 so that the
barycentric oracle also matches represented local geometry exactly. An initial
0.6 half-width diagnostic restored hits but had one-ULP UV differences from
the independently rounded symmetric baked triangle; this was a fixture
precision issue, not a remaining missed hit. The dyadic fixture reproduced
the original omission before the correction and exact attributes afterwards.

Separate native private tests exercise both subtraction and row-sum cancellation
at H=2^56, including preservation of a prior ideal affine mesh hit. They verify
numeric residuals, not that an extreme transformed triangle stays visible after
f32 forward rounding. The existing inverse-only route and finite-origin checks
are also covered. These are native geometric and software raster tests, not a
GPU or browser performance claim, a general guarantee for arbitrary extreme
worlds, or a change to viewport picking, BVH bounds or matrix invertibility.
