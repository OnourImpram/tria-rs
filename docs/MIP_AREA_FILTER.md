# Odd-size mipmap area filtering

Generated RGBA mip levels use the GPU-compatible floor-halved dimensions
`max(1, previous_dimension / 2)`. For an odd source dimension greater than
one, every destination texel integrates its proportional box footprint over
the source. Integer overlap endpoints are used so the last row/column is
never omitted, including very wide texture dimensions. Each axis intersects
at most three texels (nine taps total). The cached horizontal footprints are
restricted to at most 4096 columns, or 192 KiB on a 64-bit target; larger or
single-row outputs and failed reservations use the identical calculation on
demand. The existing even/singleton 2×2 arithmetic remains unchanged.

RGB is averaged in linear light and encoded in the texture's declared
color space. Alpha is averaged independently in the existing straight-RGBA
convention. This change neither premultiplies texels nor changes sampler
settings, level-zero sampling, GPU block-compressed mips, or texture
allocation ownership.

## R10 regression evidence

| Source | Baseline terminal mip RGBA | Area-correct RGBA |
| --- | --- | --- |
| 3×1 / 1×3 linear | 0,0,0,192 | 85,85,85,128 |
| 3×1 / 1×3 sRGB | 0,0,0,192 | 156,156,156,128 |
| 3×5 linear edge/middle fixture | 30,75,0,63 | 100,108,119,100 |

The 3-texel fixture uses opaque black, half-alpha black and zero-alpha white
to also test independent alpha averaging. The 3×5 fixture independently
constructs fractional-footprint expected bytes and a transposed control.
Nonuniform even power-of-two examples keep exact earlier mip bytes. A
whole-source f64 overlap oracle exercises all 121 source sizes 1–11 in both
dimensions, allowing only half-byte rounding differences of one encoded
byte against the f32 path. Widths 8193 and 8195 verify the final column on
both sides of the footprint-cache boundary.

The optional native timing workload uses deterministic sRGB byte data,
two warmups and eleven measured calls per run, hashing every mip. On the
shared cloud host, three interleaved baseline/corrected no-cache rounds
had median-of-run-medians of 16.88/21.40 ms for 1023×1025 and
2.115/2.344 ms for 513×257. Four subsequent alternating cached/on-demand
area rounds measured 27.64/31.28 ms and 3.459/3.709 ms, respectively, with
identical corrected hashes. These runs were on a contended host; compare
within the stated pairs, not across experiments. They indicate the extra
cost of including omitted texels and a bounded cache benefit, not a
general performance claim. The 1024² chain hash remained
`6cb403ba81242920` in every run; the corrected odd chain hashes were
`98c281a32be87413` and `0b2b9adde1deaadb` in both area implementations.

The adapter-required test exercises both automatically generated and
explicit mip pyramids on full and forced Tier 1 GPU paths, minifying
3×1, 1×3 and an even control in both color spaces with a very large UV
footprint and comparing the actual pixels to 1×1 references. This is
an additional native adapter gate; the CPU test does not substitute
for that execution.

Tests: `tria-render/tests/r10_mip_area.rs`; GPU ignored
`odd_texture_edges_contribute_to_generated_gpu_minification` in
`tria-wgpu/tests/r10_mip_gpu.rs`.
