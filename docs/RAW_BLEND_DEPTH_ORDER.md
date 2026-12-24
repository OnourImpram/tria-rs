# Standard raw BLEND line/point depth and ordering (R32 correction)

This change addresses the explicitly excluded translucent raw-primitives
scope of [R26](CPU_LINE_DEPTH_POLICY.md). Standard unstyled LineList and
PointList material alpha coverage follows the same depth-write and
center-sort convention as ordinary transparent geometry. It does not
introduce general order-independent transparency, custom/splat intermix
sorting, new optical-transmission shading, or identical CPU/GPU line
coverage.

## Observed R32 baseline

Exact R31 tested through the R32 test-only baseline, actual hosted run
51632110293, renderer job 159593707315. Original wrapper concluded
failure due solely to classifier enum shorthand (Full/Tier1 vs native
WebGpuFull/WebGl2Downlevel); independently replayed label-only
reclassification of unchanged raw logs validated both exact contract
panics and all positive controls. See the [shared guarded-baseline
evidence](evidence/r32-guarded-baselines/) for the original failure,
separate offline label-only correction, and raw receipts. No baseline
rerun or duplicated original archive here.

- CPU explicit BLEND alpha .999 incorrectly wrote scene depth and hid
  later depth-tested debug on 38 line pixels and one point pixel; at
  alpha1, 49 line pixels and one point. Alpha0/.5 left CPU depth clear,
  CPU ordering controls were exact.
- Actual native llvmpipe CPU Vulkan (Mesa 25.2.8, Rgba16Float), Full1x,
  Full4x and forced downlevel1x: every tested BLEND alpha wrote the raw
  depth that blocks later diagnostic color. At **zero alpha**, color
  contribution was exactly zero but 48 line / 1 point differences
  (Full1x and downlevel1x) and 49 line / 1 point (Full4x) showed invisible
  occlusion. Positive Opaque, MASK(0), rejected MASK and opaque-blocker
  controls passed.
- Near raw red BLEND(.5) before farther blue triangle BLEND(.5) lost the
  far blue on the raw footprint: observed center [187,0,0,255], versus
  exact same-device opaque-precomposed far-blue reference
  [187,0,137,255]. Complete-image diffs were 48/1 or 49/1 (line/point)
  and unchanged on reversed input declarations. Swapped far-raw / near
  triangle controls passed. Merely removing depth writes without
  correcting ordering would still compose in the wrong order.

## Narrow correction in this source

CPU raw mesh primitives use a material-selected strict Less policy:
Opaque and surviving MASK write depth, standard alpha_blended draws
never do, regardless of the sampled alpha. The point path shares this
policy. Debug LessEqual/Always never writes, and raw DDA sampling,
clipping, color/alpha interpolation and exact MASK behavior are
unchanged. Raw optical-transmission-only materials retain the existing
opaque coverage because raw primitive shading does not model transmission.

GPU ordinary raw BLEND uses separate depth-test/no-write LineList and
PointList pipelines, using the existing vertex and primitive fragment
shader and unchanged material/vertex ABI. Only alpha_blended raw draws
join the existing stable center-distance sorted standard blended list;
pipeline selection includes topology and switches correctly to/from flat
styled primitives. Opaque/MASK raw grouping, per-segment alternate MASK
buffer, selected/caster records, original IDs, Tier1 draw offsets, material
interning and weak source-cache ownership remain unchanged. Individual
transparent raw draws may require more submissions than their former
opaque grouping; no performance gain or general order-independent
transparency claim.

The pre-existing center-based transparency order is approximate and does
not solve interpenetrating geometry. This correction does not combine
custom shader or Gaussian/particle transparency into a new common sort,
or change fractional DDA duplicate-sample coverage.

## Scoped verification requirements

Keep the original two baseline tests and all their exact assertions.
Add pure Prepared ordering/tie/marker/selection controls and real
same-source Opaque→BLEND→MASK→BLEND→MASK cache controls. The latter
checks exact images, base upload once, no BLEND re-upload, one first
alternate MASK upload, reuse and final retirement on Full1x/Full4x/
downlevel1x. Original R26/R27/R29/R31 Opaque/MASK/pose and shader
controls must remain green, with strict current toolchain formatting and
all-target/all-feature Clippy. At the time this correction source was
prepared, **corrected execution remains pending**; do not infer green
from source implementation or the actual baseline. Required native
runtime receipts and exact corrected source/artifact lineage will be
attached separately; no baseline archive duplication.
