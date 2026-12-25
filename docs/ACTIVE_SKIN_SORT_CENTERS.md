# Active joint centers for transparent sorting

R13's posed transparent-center repair exposed an interaction with
the valid zero/tiny-weight rest fallback retained by R15. The ordinary
conservative culling box unions every matrix in the palette. Using
that box as a sort center can move a wholly unchanged transparent
object even when the shifted joint has no active influence.

The mesh therefore retains a sorted, unique cache of raw u16 joint
indices from vertices that actually skin: total weight greater than
1e−5, and positive normalized slot weight. It is updated atomically
with either joint or weight stream, cleared when either is absent,
and needs no per-frame vertex scan. A bounded 8 KiB temporary bitset
deduplicates indices; the persistent maximum is 65536 u16 entries
(128 KiB), typically far fewer. The renderer applies its existing
palette index clamp to those raw IDs.

Transparent sort centers use the union of the morphed whole-mesh
box transformed by **active** joint matrices, including the rest
box when some vertices do not skin. All-zero/tiny skins and palettes
whose active matrices are identity do not request a posed center
unless a positional morph is active. Stage extraction reuses its
already-calculated culling bound when the same full palette is active;
otherwise it computes a relevant subset only for posed transparent
draws. Broad camera culling and shadow-map fits are unchanged. Mixed
skin bounds remain conservative, not an exact deformed per-vertex
box or order-independent transparency.

## R16 interaction regression

The red transparent plane is physically at z=0.25, in front of blue
at z=0.5. The baseline R13+R15 sort sometimes moves its center to 0.75
(or 1.0) due solely to inactive palette entries:

| Case | Baseline Stage and Frame center RGBA | Repaired / baked RGBA |
| --- | --- | --- |
| Whole-vertex zero fallback | 137,0,188,255 | 188,0,137,255 |
| Tiny total fallback | 137,0,188,255 | 188,0,137,255 |
| Active identity, unused translated joint | 137,0,188,255 | 188,0,137,255 |
| Active clamped index, unused translated joint | 137,0,188,255 | 188,0,137,255 |
| Active moving joint, unused opposite translation | 137,0,188,255 | 188,0,137,255 |

Ten of twelve baseline cull on/off comparisons fail; the ordinary
active-only moving control already passes. All repaired comparisons
match the full baked color/depth pictures and independently sorted
Frame. Additional controls check atomic active-index cache replacement,
clearing either stream, underflowed normalized slots, live palette
changes without edits, positional morph plus rest skin fallback, mixed
active/unweighted vertices, and unchanged opaque broad shadow bounds.
The earlier R13 crossings/ties and R15 normalized/unnormalized/zero
and invalid ingestion controls also pass.

## Bounded work measurement

On a shared cloud CPU, an explicit native optimized probe compares
one-time weight ingestion over 200,000 vertices and repeated center
queries for one active joint in a 256-joint palette. Three alternating
baseline/repaired runs, each with two warmups and eleven measured
calls, give these medians of run medians:

| Operation | Baseline | Repaired |
| --- | ---: | ---: |
| set_weights, 200,000 vertices | 0.634 ms | 1.711 ms |
| 4096 posed center queries | 143.020 ms | 0.755 ms |

The cache adds about 1.08 ms to this one-time stream update but avoids
scanning the irrelevant palette for the repeated query. The query's
old incorrect checksum was 6842368; the repaired checksum 53248 is
53248 queries at the actual center z=1. These measurements are
workload-specific, not a generic hardware speed claim, and no timing
assertion is placed in CI.

An actual-adapter test compares unsorted GPU transparent draws to baked
RGBA on both full and forced Tier 1, with rest/tiny/unused/clamped joint
controls, an active morph with inactive skin, and repeated warm palette
edits on the same draw resources. This also exercises GPU draw-order
and dynamic-upload interaction. CPU results do not substitute for the
native adapter execution.

Tests: cache coverage in `tria-geometry/tests/skin_weight_validation.rs`,
CPU `tria-render/tests/r13_r15_skin_sort_interaction.rs`, and GPU ignored
`inactive_skin_joints_and_rest_fallback_keep_transparent_gpu_order`
in `tria-wgpu/tests/r16_active_skin_sort_gpu.rs`.
