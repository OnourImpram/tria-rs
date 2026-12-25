# CPU punctual-light preparation and exact range rejection

The CPU reference raster previously attempted a point/spot direction
normalization for every local light at every lit fragment, including lights
whose finite radial attenuation window was already zero. A spotlight also
normalized its unchanged authored direction and evaluated its two cone cosines
again at each fragment.

The new path uses the **same represented distance** as the old evaluator.
Only a finite distance at or beyond a positive finite range proves the
radial window is zero. It skips that light without changing the order of the
remaining lights or their original shadow-map indices. Nonfinite or otherwise
unproven range/distance inputs stay on the original path. The frame-local
spot-cone table stores the original direction and cosine computations once
per source light, for supported finite inputs only. The per-fragment
attenuation keeps the original subtraction, division, clamp, cosine
threshold and multiplication association. The public spotlight evaluator
and GPU shader/lighting policy are unchanged. This is not a new spatial
light index, approximate light cutoff or change to the attenuation model.

## Exact controls

The test-first 64×48 fully covered surface has nine points and nine spots,
one of each inside range. Its actual counted work changed from 27,648 point
normalization attempts, 27,648 spot normalization attempts and 27,648 cone
setups to 3,072, 3,072 and 9 respectively. The full RGBA and depth arrays
match the legacy path. The old path failed this work-count assertion before
the optimization.

Fourteen additional full-frame controls compare the legacy path, optimized
path, and production default exactly with one and four workers. They include
sparse and dense lighting, no/few lights, toon and blended geometry, and
unusual range/direction/angle inputs. The shadow-index control puts each
active light after an inactive source and verifies that removing the actual
shadows changes 2,711 pixels without changing depth. Separate reference
checks cover 1,440 public spotlight attenuation cases and 99 radial plus 174
prepared-spot cases, including represented range boundaries and nonfinite
fallback. NaNs are compared as NaNs in the public reference check; the
prepared finite values are compared by their f32 bits.

## Actual measured scope

One AMD EPYC 9V74 shared cloud host, Rust 1.101.0 optimized native binaries,
one render worker pinned to logical CPU 3 (each actual process affinity was
recorded). A legacy/legacy null process and two fresh legacy/optimized
processes ran seven prebuilt scene/size workloads. The optimized-process
comparison runs both routes in the same binary. Twelve alternating
ABBA/BAAB blocks give 24 samples per route/workload/process. The timed region
is the complete CPU `SoftwareFramebuffer` render into a preallocated
framebuffer, including its ordinary post/final conversion; frame creation,
initial framebuffer creation, warmup and digest rechecks are outside timing.
Samples are per-call averages for batches of one or two frames. All 1,008
actual samples are retained; non-timing controls compare complete same-run
images/depth, and every timed batch checks those reference digests.

| Workload (total / in range) | Legacy → optimized, run 1 (ms) | Run 2 (ms) | Median ratios |
|---|---:|---:|---:|
| 128 points / 4, 320×180 | 117.469 → 48.746 | 106.358 → 45.717 | 2.41× / 2.33× |
| 128 spots / 4, 320×180 | 251.887 → 68.255 | 252.261 → 68.120 | 3.69× / 3.70× |
| 64 points + 64 spots / 4 + 4, 320×180 | 197.372 → 74.877 | 187.359 → 73.969 | 2.64× / 2.53× |
| 64 points + 64 spots / 4 + 4, 480×270 | 425.897 → 162.812 | 423.688 → 163.307 | 2.62× / 2.59× |
| 16 points + 16 spots / all, 192×144 | 59.452 → 62.546 | 57.820 → 61.506 | 0.95× / 0.94× |
| One point + one spot / both, 320×180 | 13.619 → 14.555 | 13.517 → 13.950 | 0.94× / 0.97× |
| No local lights, 320×180 | 5.742 → 5.903 | 5.868 → 5.957 | 0.97× / 0.99× |

Ratios divide legacy by optimized median latency: values below one are
slower. All 96 sparse paired blocks favored the optimized route. Dense,
few, and no-light controls have modestly slower observed optimized medians;
the separate legacy/legacy null median ratios ranged from 0.952 to 1.021×.
Thus the sparse benefit is clear on this workload while some control
differences overlap ordinary host variance. There is no assertion that
dense/few/empty scenes improve, no universal speedup claim, and no
physical-GPU, browser-FPS or Three.js performance comparison.

The [numeric receipt](evidence/r53-cpu-local-lights/README.md) contains all
samples and recorded image/depth control digests, the complete independent
summary including p95 **batch-average** latency, and a standard-library
replay. The extracted receipt is not a pixel archive or a copy of the
private raw logs.

To reproduce a new measurement and the native correctness controls:

```sh
cargo test --release --locked --manifest-path crates/tria-render/Cargo.toml --lib \
  raster::r53_local_light_tests:: -- --nocapture --test-threads=1
cargo test --release --locked --manifest-path crates/tria-render/Cargo.toml --lib \
  raster::r53_local_light_tests::r53_local_light_full_render_paired -- \
  --ignored --exact --nocapture --test-threads=1
python3 docs/evidence/r53-cpu-local-lights/verify.py
```

Apply an equivalent logical CPU affinity to both routes where available.
The native benchmark performs its own image/depth controls before timing;
different hosts and toolchains can produce different timing distributions.
