# Reflected static single-sided triangle faces

The CPU triangle rasterizer and its direct/prepared geometric pixel
pickers, together with native GPU ordinary built-in opaque/MASK color
draws, preserve authored single-sided face orientation under a validated
static affine model reflection. A represented, finite negative
determinant must agree with a conservative promoted sign test. A
negative determinant reverses the expected screen winding rather than
making an otherwise single-sided surface two-sided.

The original CPU snapped coverage and corner canonicalization,
perspective interpolation, depth test, draw/index identities and pixel
picker order remain unchanged. On GPU the same original material and
geometry groups, instance rows and shadow ranges remain authoritative.
A legacy group containing both eligible reflected and excluded or
authored double-sided instances is split only into contiguous **color**
runs, in original group order. The ordinary, untextured unlit and
static unlit color pipelines select the corresponding clockwise
front-face state; warm static command reuse also binds the selected
pipeline mode and exact instance range. Extra color commands in a mixed
group do not split its CSM/other caster range.

This is intentionally not a general posed or custom-material culling
change. Double-sided, selected, skin-associated, morph-weighted,
transparent/optical and custom shader draws keep their earlier reflection
behavior. Unproved, overflowing or numerically uncertain determinant
signs also retain the earlier path. No changes to raw lines/points,
styled flat primitives, geometric world-ray queries, shadow culling
policy, or alpha sampling. The Web SDK API has not been extended.

## Focused native scope

The frozen R68 tests use explicit baked world vertices and authored
triangle-index reversal as the independent reference. The CPU fixture
covers workers 1/4, complete RGBA/depth, geometric direct/prepared
picks, mirrored front/rear and two-axis/nonuniform controls plus MASK,
selected, blend and posed legacy controls. The GPU fixtures cover native
Full 1x/4x and forced downlevel 1x, complete RGBA, live 128-mesh warm
commands and same-mesh/material parity changes. A separate corrected
control exercises mixed legacy-group ordering with equal-depth
overlap, one nonempty shadow group and distinct color command runs.

These are finite represented fixture scenes, not a claim about
arbitrary camera transforms, browser hardware, posed culling, physical
GPU throughput, or universal Three.js parity.
