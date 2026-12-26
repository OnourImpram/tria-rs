# Canonical orthographic volumetric froxel geometry

The volumetric Full-tier pass integrates directional scattering and height
attenuation using logarithmic axial view-depth slices. Previously every
froxel column used the camera eye and a normalized vector toward the
unprojected far plane, even under an ordinary orthographic camera. A
compensated orthographic camera translation could therefore change fog
despite the exact same world-to-clip projection.

For separately represented canonical rigid right-handed orthographic
views, the changed compute path uses a single parallel world direction
and a distinct unprojected column origin at axial view depth zero. These
origins are reconstructed from the existing inverse view-projection and
inverse projection. Perspective, combined-only and noncanonical matrices
retain the previous eye-relative path. The downlevel Exp2 fallback is
unchanged. The private advanced uniform keeps its 448-byte layout; the
previously unused third history flag is a per-frame orthographic froxel
classification, independent of SSR and the two temporal validity flags.
The logarithmic slice near/far policy, compositing, and temporal validity
and blending policy are unchanged.

## Scoped test-first witness

The exact old native software Vulkan baseline (R62 test-only source
`5869081a3e00c7a9fe4f89b819024161801bd127`) produced six guarded failures
in Full1 and Full4, with all 85 complete 128×128 RGBA buffers and healthy
forced-downlevel controls. With the same world projection, the two
signed X directional lights produced reversed left/right red sums of
1196 and 2216 across 16 pixels per probe. The independently modeled
below-ground white plate transmittance was 117 sRGB, but moving the eye
upward while compensating the orthographic bounds produced 166 sRGB.
Every pixel in each of the six same-world image pairs differed. The
same genuine fixture requires exact whole-image equality for the
corrected camera pairs and retains disabled, zero-density, isotropic,
cold-repeat, perspective, noncanonical and explicit downlevel fallback
controls.

The native ignored selector is
`actual_orthographic_froxel_parallel_directions_and_world_origins` in
`crates/tria-wgpu/tests/r62_orthographic_froxel.rs`. Its independent raw
classifier is `scripts/verify-r62-orthographic-froxel.py`. The correction
does not claim arbitrary projection, near/far policy, reprojection
correctness, browser/physical GPU equivalence, or a performance gain.
