# Compressed texture mip and encoding contract

A compressed texture carries GPU-ready BC7 RGBA, ETC2 RGBA8 or ASTC 4×4
blocks. Its base dimensions must remain nonzero multiples of a block;
the logical dimensions of subsequent levels are floor-halved (minimum 1).
Each level contains the number of physical blocks needed to cover those
logical texels. Partial chains are valid, as are full chains ending in a
single logical 1×1 mip (one physical block). A chain cannot continue past
that level.

The core validates the theoretical extent limit
`floor(log2(max(width,height))) + 1`. It does not hardcode the native
backend's hardware limits into an asset. The native renderer checks the
device's per-axis extent limit before upload; adapter compression feature
availability remains separate from CPU resource validity. With pinned
wgpu 24.0.5, `wgpu-core` validates compressed base block alignment and
mip counts in `device/resource.rs`, using the `wgpu-types` 24.0.0
`Extent3d::max_mips(TextureDimension::D2)` calculation as part of its
backend limit. Its transfer validation uses physical block-padded mip
extents for sub-block final levels.

`Texture::with_color_space` reinterprets existing RGB codes, rather than
converting to different pixel values. For compressed data it switches to
the corresponding compressed format tag while retaining all block bytes
and sampling metadata. The three supported families all have a same-layout
linear/sRGB pair. This matches the pinned wgpu-types
`add_srgb_suffix`/`remove_srgb_suffix` mapping, and wgpu-core's format
view compatibility check comparing the suffix-removed format. The match
is exhaustive, so adding an unpaired format in future requires explicitly
choosing a new policy. CPU decoding and GPU transcoding are not added.

## R12 deterministic evidence

The baseline accepted all 24 extra-terminal descriptors in six formats
across four block-aligned base sizes, including 4×4 (four levels instead of
three) and 12×20 NPOT (six levels instead of five). It also left all six
opposite-color-space requests tagged with the original compressed GPU
format, despite changing the exposed color metadata. Both regressions are
now rejected/repaired. Tests preserve:

- valid one-level partial, truncated-partial and full logical mip chains;
- NPOT block-aligned dimensions and sub-block terminal levels;
- existing rejection of zero/unaligned compressed base sizes and malformed
  block lengths;
- the core's theoretical level count independently of a device (including
  a large abstract 17-level chain);
- the exact block contents **and buffer addresses** across all six
  color-space reinterpretations and round trips, filter and address modes.

An actual-adapter regression uses legal solid-color BC7 mode-6, ETC2
individual-mode RGB/EAC alpha and ASTC LDR constant blocks. It creates a
12×20 full chain with a terminal color different from every other level,
minifies it at a large UV footprint, compares the actual sampled color
to a separate 4×4 compressed reference, and compares reciprocal linear/
sRGB reinterpreted images to native format constructors. It requires the
specific negotiated compression feature. For unavailable hardware it verifies
both encodings against independently constructed RGBA8 white fallback
references; this is not compressed decoder evidence. The adapter gate requires
exactly six distinct tier/family outcome records and keeps required GPU
`NOT RUN` failures separate. CPU proof and fallback controls do not substitute
for actual sampling on a supported adapter/format.

Tests: `tria-render/tests/r12_compressed_texture.rs`; adapter-required
`compressed_npot_full_chain_and_srgb_reinterpretation_match_actual_gpu_sampling`
in `tria-wgpu/tests/r12_compressed_texture_gpu.rs`.
