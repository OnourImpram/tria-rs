# Mixing raw and projected Gaussian splat batches

Raw perspective Gaussian splats and preprojected EWA ellipses must
share one painter-order coordinate: positive view-space distance along
the camera's forward axis. This is already the projected-record contract
(`SplatRecord.position[2]`) and the GPU implementation. The CPU reference
now uses the transformed raw splat's true view depth for the same global
back-to-front stable sort.

NDC z remains the coordinate for opaque geometry depth testing; it is
not compared against view-space distances for sorting. The existing
minimum radius-projection depth of 0.05 is retained only for numerical
radius stability, not applied to the ordering key. Combined/nonperspective
NDC fallback, existing raw CPU circular approximation, actual GPU EWA
geometry, alpha blending, and opacity/viewport clipping behavior
are unchanged.

## R14 deterministic evidence

The fixture places overlapping isotropic red and blue Gaussians of
opacity 0.5 at two camera distances. It constructs equivalent all-raw
and all-projected reference pictures and compares the entire 64×64
image. The raw records are positioned via model transforms; both an
origin camera and a translated camera are exercised.

| Near/far records | Baseline mixed center RGBA | Repaired / same-representation RGBA |
| --- | --- | --- |
| Near red projected d=2, far blue raw d=4 | 137,0,187,255 | 187,0,137,255 |
| Near blue projected d=2, far red raw d=4 | 187,0,137,255 | 137,0,187,255 |

The original mixed sort failed 12 of 24 comparisons, including equal-depth
cases where batch insertion order is the stable tie break. All 24 repaired
full-image comparisons are byte-exact. An opaque green plane between
the two splats still hides the far blue splat and lets near red blend.
The combined identity-projection NDC fallback remains exact. A private
unit test also ensures distinct view depths below the existing raw
radius clamp keep their correct ordering without changing radius.

No GPU source change is needed. A separate adapter-required test uses
the existing EWA projector to construct equivalent all-raw and
all-projected references, and checks actual mixed readbacks on full and
forced Tier 1 paths, both camera positions, both insertion orders,
equal-depth ties and opaque-depth controls. CPU verification does not
substitute for this GPU execution.

Tests: `tria-render/tests/r14_mixed_splats.rs`, CPU unit
`perspective_splat_sort_depth_is_not_the_radius_clamp`, and GPU ignored
`mixed_raw_projected_splats_use_the_same_depth_order_on_gpu`.

## Native single raw perspective batch preparation

The native GPU preparation path can emit the final packed splat records
directly when exactly one nonempty raw batch uses a finite affine model
and the existing ordinary positive-rigid, unjittered symmetric perspective
camera proof succeeds. Empty batch sentinels do not count as contributors.
The local EWA projector still evaluates and sorts the same raw splats by
descending true view depth and source ordinal. With no other contributing
batch, another stable sort on the same depth key cannot change that order.
The direct route therefore skips the combined depth/record tuple staging
and its global comparator, while retaining the same 48-byte records.

Multiple nonempty batches, preprojected or mixed input, orthographic,
off-axis, custom, combined-only or jittered cameras, and a non-affine or
unknown model retain the existing global sorting path. The Web route, the
CPU reference, shaders, GPU buffers, and drawing/opacity/depth behavior
are unchanged. This is preparation work reduction, not a hardware timing,
physical memory, or allocator savings claim.

The native adapter-required R80 fixture observes the actual legacy global
sort and comparator and the final packed rows, checks the 65,536-splat
authored permutation with 62,464 surviving records, and uses complete
packed and RGBA comparisons across full 1x, full 4x and forced Tier 1.
The legacy and corrected actual evidence must be evaluated separately
on the software Vulkan gate; this is not a discrete-GPU benchmark.
