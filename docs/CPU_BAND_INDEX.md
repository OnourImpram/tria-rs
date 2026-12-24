# CPU raster band index

The CPU reference renderer divides the framebuffer into full-width row strips
(about four jobs per worker). Before this change a draw that crossed all
strips visited every source triangle in every strip, including triangles
that could not reach those rows. At eight workers and 32 strips the dense
workload below visited 4,194,304 source triangles, although the mesh only
contained 131,072.

The optional index runs one exact clipping, face-culling, subpixel-snap and
raster-bounds pass for each eligible projected draw, indexing the **original
primitive ordinal** into the strips it can touch. It does not change the
inner rasterizer or the primitive's clipping, depth test, UV/shading, blend,
or paint order. A band merges its ordered local list and the ordered list of
large primitives. Thus full-screen transparency is not reordered. It also
works with viewport-expanded styled line/sprite triangles and the selected
geometry mask pass. Native one-pixel line/point and debug paths are unchanged.

The index is optional: one worker, fewer than 1,024 triangles, fewer than four
overlapping bands, allocation or budget failure, or an estimated scan reduction
below 25% use the direct traversal. A triangle touching more than eight bands
or all of its draw's bands has one fallback reference instead of widespread
replication. At most 1,048,576 logical auxiliary references and 16,384 logical
band cells are retained across each vertex batch or mask pass. The index
contains integer primitive ordinals, not copies of shaded vertices or frame
attachments. As with any spatial acceleration, worst-case fullscreen overlap
does not promise a speedup; unhelpful indices are discarded.

## Native release measurements

Pinned R6 baseline: `67ed0383b32814d292a14ab56deac7a0f94eae00`.
Same opt-in 512×512 unlit workload and release settings before and after,
Rust 1.100.1, x86_64-unknown-linux-gnu. The executor showed an AMD EPYC 9V74
and nine visible logical CPUs with concurrent development jobs. This is a
shared-host CPU raster measurement, **not** an estimate of speed on other
hardware, complex shaded scenes, browser WebGPU, or Three.js.

Compile `crates/tria-render/tests/r7_band_workload.rs` on both source versions
(the exact same test file), using independent build targets:

```sh
cargo test --release --locked -p tria-render --test r7_band_workload --no-run
python3 scripts/compare_band_workloads.py /path/to/baseline/EXE /path/to/optimized/EXE
```

The runner alternates ABBA and BAAB blocks. Each process warms its configuration,
times five renders, and checks the exact RGBA8 and f32 depth-bit digest outside
the timed region. It can filter workload and worker count or use identical
Linux CPU affinity for paired runs. No timing assertion runs in CI. Full raw
samples, binary SHA-256 digests, host provenance, output digests and exact
index counts are in [the native measurement record](evidence/r7_cpu_band_native.json).

The primary ABBA medians (10 timed samples/version, milliseconds):

| Workload | Workers | Baseline | Indexed version | Ratio |
|---|---:|---:|---:|---:|
| Dense, 131,072 triangles | 2 | 82.366 | 49.079 | 1.68× |
| Dense | 4 | 93.329 | 22.600 | 4.13× |
| Dense | 8 | 185.091 | 32.508 | 5.69× |
| Clipped, 131,072 triangles | 2 | 141.971 | 48.138 | 2.95× |
| Clipped | 4 | 153.854 | 41.177 | 3.74× |
| Clipped | 8 | 245.550 | 45.137 | 5.44× |

Every result preserved identical pixels and f32 depth bits, including all
one-worker, sparse, and light-quad controls. Exact work-count tests (one-time
construction scan included):

| Workload | Workers | Old source visits | New total source visits | Reduction |
|---|---:|---:|---:|---:|
| Dense | 2 | 1,048,576 | 262,144 | 75.00% |
| Dense | 4 | 2,097,152 | 262,144 | 87.50% |
| Dense | 8 | 4,194,304 | 262,144 | 93.75% |
| Clipped | 2 | 1,048,576 | 177,432 | 83.08% |
| Clipped | 4 | 2,097,152 | 178,896 | 91.47% |
| Clipped | 8 | 4,194,304 | 182,312 | 95.65% |

Controls deliberately bypass the index. Shared-host timings varied even for
the unchanged one-worker path. The initial clipped one-worker ABBA median
was 49.049→75.619 ms, with a high-load optimized run; a larger 40-sample-per-
version CPU-8-affinity alternating recheck gave 40.190→43.978 ms (+9.4%),
with overlapping ranges. Sparse, 64 draws/8,192 triangles, rechecked on
identical CPU 0–7 affinity with 30 samples/version: 5.506→6.202 ms (+12.6%)
at two workers, 4.241→4.358 ms (+2.8%) at four, and 4.010→4.186 ms (+4.4%)
at eight. Their sample ranges overlap; timings do not establish universal
non-regression. The low-poly single full-screen quad skipped the index and
did not show a slower median in the primary run. The structural bypass and
exact scan reduction are deterministic, whereas elapsed times are not.

Output digests (coverage; RGBA8 FNV-1a; f32 depth-bit FNV-1a):

- Dense and light quad: 262,144; `9caa468206a22325`; `48630e1e18722325`.
- Clipped: 175,104; `e5124d8820e57b25`; `24374b1590812a21`.
- Sparse: 147,456; `333bf2dd72a5a325`; `d59715966b722325`.

Regular tests include actual large-fallback/cell interleaving of translucent
primitive colors; perspective triangles cut through the eye/near planes
with alpha cutouts and selected geometry; large styled sprite and dashed
stroke batches; budget and low-poly/fullscreen bypasses; odd and very thin
viewports. Worker budgets 0, 2, 4, 8 and 17 produce identical RGBA8 and f32
depth bits to the one-worker unindexed reference.
