# Morph weight parity

Every finite, nonzero morph target weight is applied to its authored
position, normal and tangent deltas. Exact zero skips the deformation.
Absolute weight alone cannot determine whether a displacement is
negligible, because delta magnitudes are not bounded to unit size.
This is the same policy used by the geometry's conservative morph
bounds; CPU reference rasterization, both ray/pixel picking paths,
shadow casters, and GPU color and shadow passes must agree.

## R9 deterministic regression

A 64×64 fixture uses a triangle at the center of the identity clip
volume, or a triangle displaced by two world units outside it. With
weight ±5e−7 and delta 4,000,000, or weight ±1e−6 and delta 2,000,000, the
mathematical displacement is ±2. The reference is a triangle baked at
that final position.

| Case | Baseline covered pixels (culled / full / baked) | Repaired |
| --- | --- | --- |
| Outgoing, each of 4 small weights | 0 / 128 / 0 | 0 / 0 / 0 |
| Incoming, each of 4 small weights | 0 / 0 / 128 | 128 / 128 / 128 |
| Zero and ordinary 0.5 weight | exact | exact |

The original implementation retained the mathematically morphed
bounds but incorrectly skipped deformation at or below 1e−6. In the
outgoing case, disabling culling appeared to restore a triangle that
should be outside the view; incoming geometry disappeared despite
a correctly visible bound. The repaired CPU color, depth, ray picking,
single/prepared pixel picking, and shadow-only caster images match the
corresponding baked reference. Unit tests check the normal and tangent
delta streams and tangent handedness.

An adapter-required fixture compares dynamic versus baked lit,
normal-mapped and shadow-only images using both full and forced
Tier 1 GPU paths, including zero, ordinary, positive/negative
small and boundary weights. It retains strict byte equality and
nontrivial color/shadow controls (not a telemetry-only gate).

Tests: `tria-render/tests/r9_morph_weight_audit.rs`, CPU raster unit
`small_nonzero_morph_weights_deform_position_normal_and_tangent`,
GPU ignored test
`small_nonzero_morphs_match_baked_color_normal_tangent_and_shadow`.
