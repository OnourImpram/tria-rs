# Absolute camera jitter

`Frame::apply_subpixel_jitter([dx, dy])` sets an absolute NDC offset on
the GPU presentation camera. Repeating the same offset does not compound
it; setting zero restores the original camera. CPU reference rasterization,
single and prepared pixel picking, culling, shadow fitting, and temporal
camera history remain unjittered.

An identity view is valid for a perspective or orthographic camera at the
world origin. A combined-only `Frame::new` has no separately known camera
projection; its projection accessor retains the identity sentinel even while
jittered, preserving the directional shadow and clustered-light fallback.

To preserve public struct construction compatibility, the
`unjittered_projection` storage field holds the original combined matrix
while combined-only jitter is active. Use the unjittered matrix accessors,
not the raw storage field. Reset jitter before directly editing public
camera fields. Invalid/nonfinite updates and the synthetic separate-camera
identity marker collision are rejected atomically.

## R8 regression

On the 64×64 deterministic test fixture, baseline `0798930` changed CPU
reference pixels and picking despite the documented unjittered contract.
The repaired implementation has the following paired results:

| Camera | Baseline changed CPU pixels | Repaired changed CPU pixels |
| --- | ---: | ---: |
| Translated perspective | 0 | 0 |
| Identity-view perspective | 58 | 0 |
| Identity-view orthographic | 36 | 0 |
| Combined-only perspective | 58 | 0 |

The baseline center pick for origin perspective moved from world x=0.020127
to -0.012076, changing triangle identity. Repaired single and prepared picks,
color/depth, saved camera history, replacement offsets, and reset matrices
match exactly. GPU preparation unit tests also retain original CSM and
cluster inputs, and an ignored readback test verifies a visible jittered
image and exact replacement/reset on actual software Vulkan (1× and Tier1).

Tests: `tria-render/tests/r8_jitter_audit.rs`, GPU scene unit
`absolute_jitter_keeps_gpu_shadow_and_cluster_camera_inputs_unjittered`,
and ignored readback
`explicit_jitter_replaces_and_resets_gpu_pixels_for_origin_and_combined_cameras`.
