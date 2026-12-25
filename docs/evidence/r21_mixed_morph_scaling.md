# R21: bounded mixed-morph allocation and timing probe

This test-only round measures R20's existing behavior; it adds no new
format or rendering semantics.

## Fixture

One original indexed grid primitive is static and one three-vertex triangle
has sixteen POSITION morph slots. The first weight alone animates from
zero to one. In the omitted representation the grid has no targets. In
the published legacy representation all its slots reference a single
implicitly zero VEC3 POSITION accessor. These represent the same pose;
the legacy encoding does not add BIN payload. The two variants have
the following independently generated exact source sizes:

| Grid | Static vertices | Total triangles | Omitted GLB | Explicit-zero GLB | Identical BIN |
|---|---:|---:|---:|---:|---:|
| 64×64 | 4,225 | 8,193 | 152,992 | 153,320 | 150,760 |
| 128×128 | 16,641 | 32,769 | 598,436 | 598,768 | 596,200 |

The standalone fixture generator was compiled without workspace
dependencies, and the independently parsed JSON target counts are [0,16]
and [16,16]. Before R20, the integrated inspector accepted both explicit
legacy sources, reported the listed vertex/triangle counts and two
morphed primitives, and rejected both omitted sources as inconsistent
target counts.

## Exact accounting

At both scales the dynamic triangle consumes 48 morph-vertex samples,
2 input times and 32 scalar output values (82 total). The legacy static
target groups additionally declare sixteen times their grid vertex count.
These counts are the existing importer's accounting, not decoded
geometry triangles, process memory, or GPU upload limits.

| Grid | Omitted samples | Legacy samples | Additional legacy samples |
|---|---:|---:|---:|
| 64×64 | 82 | 67,682 | 67,600 |
| 128×128 | 82 | 266,338 | 266,256 |

The source-bound implementation retains a position-delta array in
`Primitive::morph_targets` and an independent position-delta array in
`MeshData::morph_targets`, each three f32 values per retained vertex.
The GPU-rest CPU stage mesh carries one such geometry array. Thus the
expected POSITION-delta *payload* (not total asset memory, allocation
capacity, RSS, Motion source snapshots, or GPU residency) is:

| Grid | Omitted source payload | Legacy source payload | Omitted stage-rest payload | Legacy stage-rest payload |
|---|---:|---:|---:|---:|
| 64×64 | 1,152 | 1,623,552 | 576 | 811,776 |
| 128×128 | 1,152 | 6,391,296 | 576 | 3,195,648 |

The deterministic test verifies the declared sample bound exactly,
including rejection one sample below; enumerates unique actual POSITION
stream allocations by pointer and slice byte size; checks that the
truly static draw is never replaced by CPU/GPU-rest motion; and compares
every color and depth value at t=0, .5, 1 in the CPU reference renderer.
It uses the software reference both for baked and GPU-rest poses, not a
native GPU adapter.

## Reproduction

```sh
cargo test --locked --release -p tria --no-default-features --features assets \
  --test r21_mixed_morph_scaling -- --nocapture
cargo test --locked --release -p tria --no-default-features --features assets \
  --test r21_mixed_morph_scaling scale_mixed_morph_omission -- --ignored --nocapture
```

The second command is an opt-in timing benchmark. For each scale it warms
both variants, then measures seven alternating runs in the same process.
Each timed run creates a new Asset and stage, samples the CPU pose and
switches to GPU-rest state. It prints raw and median microseconds separately
for parsing, stage creation, CPU sample and GPU-rest switch. This fixture
does not establish a generic release speedup or total process-memory ratio.

## Verified R21 result

The release deterministic test passed. The explicitly run benchmark also
passed, including the 128×128 storage, exact budget and semantic
assertions. The actual unique-slice byte counts and sample boundaries
matched both predicted tables exactly. At the larger scale the omitted
source retained 1,152 versus 6,391,296 POSITION-delta payload bytes, and
the live GPU-rest CPU stage held 576 versus 3,195,648. Every tested
baked/rest color and depth value matched its padded reference.

Seven alternating release measurements yielded these medians (µs):

| Grid | Representation | Parse | Stage creation | CPU sample | GPU-rest switch |
|---|---|---:|---:|---:|---:|
| 64×64 | Omitted | 311 | 14 | 1 | 2 |
| 64×64 | Published padded | 565 | 313 | 217 | 38 |
| 128×128 | Omitted | 1,109 | 91 | 1 | 3 |
| 128×128 | Published padded | 3,335 | 6,405 | 1,173 | 1,379 |

[All raw observations](r21_mixed_morph_timing.json) are retained.
The run was coordinated after the separate renderer's build and timing
window; it remained a shared nine-logical-CPU host with load averages
6.83/6.47/5.89. Host/allocator effects and microsecond quantization
matter, particularly in the omitted sample/switch measurements. No
latency ratio is claimed for those near-resolution values. These are
specific to the bounded synthetic fixture, not a general performance
claim or a GPU hardware measurement.

Both test runs used exact R20 production source. No code outside the new
test and evidence files changed; rustfmt check passed.
