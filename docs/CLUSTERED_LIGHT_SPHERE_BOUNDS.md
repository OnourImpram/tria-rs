# Conservative perspective light-cluster XY bounds

A point light or spot light's range sphere projects asymmetrically when its center is
away from the optical axis. The previous cluster assignment used the projected
center plus a radius based only on focal length and the sphere's nearest view
depth. That can omit outer screen tiles containing receivers strictly within range:
a wide 16:9 fixture has legacy maximum NDC X of 0.868750, exact tangent maximum
of 0.962036, and receiver minimum of 0.905680. The receiver is in the last of 16 X
tiles and every test point is at least 0.072963 world units inside the sphere.

For a standard right-handed perspective projection (including off-axis terms)
and affine view, the correction computes the extrema of the represented clip-row
ratio over a world-space sphere in f64. With sphere parameter |u| ≤ 1, the ratio
is (A+a·u)/(B+b·u). Write the ratio as t0+y, where t0=A/B, q=b/B,
and v=a/B−t0q. At the tangent, y²=|v−yq|². The two roots bound the
whole sphere when its denominator is positive. The implementation expands
those bounds outward for represented f32 row and tile-rounding uncertainty,
uses the whole XY grid when the tangent calculation is unsafe, and takes the
union with the historical discrete tile rectangle rather than removing any
previously included cells. Depth-slice assignment, near-plane handling, light
ordinal order, range and cone attenuation, and GPU data layout remain unchanged.
Noncanonical projections retain the prior policy.

## Reproduction

From a checkout with the R48 fixture, using the repository toolchain:

```sh
cargo test --locked --manifest-path crates/tria-render/Cargo.toml --lib clustered::tests
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r48_cluster_sphere_bounds \
  r48_cluster_sphere_membership_covers_valid_off_axis_receiver -- \
  --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r48_cluster_sphere_bounds \
  r48_clustered_punctual_lighting_matches_all_lights_at_off_axis_receiver -- \
  --ignored --exact --nocapture --test-threads=1
```

Actual isolated native testing used Rust 1.101.0 and Mesa 25.0.7 llvmpipe
(Vulkan, CPU device) at full 1×/4× MSAA and downlevel 1×. The test asserts
complete RGBA equality against a same-device all-lights reference with exactly
the same view-projection matrix, and checks that genuinely lit receivers differ
from the no-light image. On the baseline all four analytic targets were omitted,
and all 12 target images instead equaled the no-light image: center
[53, 0, 0, 255], versus [53, 176, 0, 255] with all lights. After correction all
four analytic targets are included, and all 12 target images equal their
all-lights reference. All five analytic and 18 GPU positive controls pass in
both runs, including central and previously covered lights, near-camera,
out-of-range and orthographic/unclustered fallback. The separate geometry
checks cover rotated/asymmetric views, a visible sphere with an offscreen
center, preservation of historical tile cells, noncanonical fallback, and
uncertain denominator/overflow handling.

These are scoped analytic and real software Vulkan checks, not cross-adapter
image parity, physical GPU performance, a browser test, or a guarantee for
arbitrary projective cameras. This change addresses XY bounds; it does not
redesign Z slicing, camera jitter, light-capacity limits, or clustered shading.
