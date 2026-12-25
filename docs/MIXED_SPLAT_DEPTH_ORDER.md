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
