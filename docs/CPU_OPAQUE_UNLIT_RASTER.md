# Opaque untextured unlit CPU triangle specialization

The CPU triangle raster previously interpolated world position, normal,
tangent, texture coordinates and other shading-only attributes for every
accepted pixel, even when an unlit untextured material immediately returns
the material tint multiplied by the interpolated vertex color. The opaque
writer then replaces alpha with one.

The specialized branch applies only to built-in unlit triangle draws with
all six texture slots absent, no authored alpha cutoff, and no transparency
or optical transmission. It keeps clipping, face-culling, subpixel edges,
depth comparison, perspective weights, RGB multiplication association and
draw/band order unchanged. Accepted opaque fragments write the same RGB,
alpha one and depth. The generic kernel handles lit, textured, MASK (including
explicit cutoff zero), BLEND, transmission, raw and styled non-triangle
primitives. The selection pass deliberately stays on the original path.
Vertex deformation and shadow maps remain unchanged.

The actual native controls compare full RGBA and depth arrays between the
forced generic and specialized kernels and the production default, in both
one-worker and four-worker modes. They include signed varying vertex colors,
uncolored geometry, clipped perspective triangles, reflected active
skin/morph poses, depth ties, mask/blend fallback, styled sprites, 1024
glyphs, mixed lighting, and a selected unlit caster. Removing selection
changes 136 pixels and removing its shadow changes 318, demonstrating that
those controls are not empty. Twelve independent negative eligibility cases
cover each texture slot and nonopaque/lit modes.

## Actual measured scope

Two fresh optimized native processes on the same shared cloud AMD EPYC 9V74
host, one worker pinned to logical CPU 3. The prebuilt frames and framebuffers
are outside the timed region. Each sample measures the complete
`SoftwareFramebuffer` render call, including its CPU post/final conversion,
averaged over a small batch of repeated frames. Twelve alternating ABBA/BAAB
blocks provide 24 samples per route in each run. The full image and depth
controls are verified before timing, and the output digests are rechecked
after every timed batch, outside the measured interval. The two kernels
execute in the same optimized binary. Nothing is removed from the timing
sample set.

| Workload | Generic → specialized, run 1 (ms) | Run 2 (ms) | Median ratios |
|---|---:|---:|---:|
| Full fill, 320×180 | 3.389 → 2.074 | 3.295 → 2.010 | 1.63× / 1.64× |
| Full fill, 640×360 | 12.270 → 6.940 | 11.940 → 6.825 | 1.77× / 1.75× |
| Full fill, 1024×576 | 29.304 → 15.384 | 29.284 → 15.228 | 1.91× / 1.92× |
| 1024 glyphs, 640×360 | 6.766 → 3.194 | 6.849 → 3.216 | 2.12× / 2.13× |
| Mixed lit/unlit, 640×360 | 19.964 → 14.844 | 19.937 → 14.795 | 1.35× / 1.35× |
| All-generic fallback, 640×360 | 5.882 → 5.885 | 5.974 → 5.955 | 1.00× / 1.00× |

The separate matched legacy/legacy null run's median ratios were
0.972–1.019×. In the final runs, the five workloads with eligible draws won
119/120 paired blocks, while the all-generic control had essentially unchanged
median latency. The [public numeric receipt](evidence/r50-cpu-unlit/README.md)
contains all 864 timing rows, all 54 control rows, p95 **batch-average** values
and the replay script; it is not a copy of private raw logs. These results
describe a scoped CPU workload and host, not physical GPU time, browser FPS,
universal speedup, or a single-frame tail-latency guarantee.

Reproduce the exact image controls and a new native timing run using the
crate's private unit-test harness:

```sh
cargo test --release --locked --manifest-path crates/tria-render/Cargo.toml --lib \
  raster::r50_cpu_unlit_tests:: -- --nocapture --test-threads=1
cargo test --release --locked --manifest-path crates/tria-render/Cargo.toml --lib \
  raster::r50_cpu_unlit_tests::r50_cpu_unlit_full_render_paired -- \
  --ignored --exact --nocapture --test-threads=1
python3 docs/evidence/r50-cpu-unlit/verify.py
```

Use the same logical CPU affinity for a paired measurement where available;
other hosts and toolchains can produce different timing distributions.
