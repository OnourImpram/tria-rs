# Repeated local posed bounds in Stage extraction

A settled Stage can reuse ordinary world transforms, but skin palettes are public and may change without a counted Stage edit. Each skinned binding must therefore obtain bounds for the current pose. Repeating the same local whole-mesh bound under the same palette at every instance unnecessarily repeats every joint-box transform, even when the instances differ only in world transform.

`Stage::collect` now keeps **two stack-local MRU entries** for eligible bindings: the exact `MeshData` allocation identity and valid skin-palette index, with both skin streams present, no authored morph weights, and a palette of at least eight matrices. The stored value is the original `posed_bounds` result (`Option<Aabb>`), including an unknown extent. The per-instance `WorldBounds` transform, all original joint matrices (including inactive ones), camera and shadow decisions, painter ordering, and the active-joint-only transparent-center calculation are unchanged. No cache persists across snapshots. A primary hit reuses the entry; a secondary hit promotes it, and a miss shifts the previous primary before inserting the new exact key. Ineligible, layer/geometry-filtered or unnecessary-bound visits clear both. Entirely static or small-palette stages use their original bounds path. Nonempty morph weights, unique palettes/meshes, and independent cleared skin streams do not reuse a different pose. A cache hit is possible when the exact pose is one of the two most recent eligible keys in the current collection; no general shortcut for unshared animated geometry is implied.

## R109 native work-count proof

The isolated R109 debug and release tests preserved 108 raw color/depth and
control files byte-for-byte across old and new code. In the fixture alternating
two eligible poses across 1,024 bindings, actual posed-bounds calls fell from
1,024 to 2, and actual joint-box visits from 262,144 to 512. A live palette edit
recomputed the current two poses; seven healthy controls retained their
original results. These are deterministic scoped operation counts only, not
a timing or hardware claim.

## Historical R21 native release measurements

The exact production baseline `57779cf` and the repaired version used the same deterministic fixture. These are **CPU Stage extraction** elapsed measurements, not raster time, whole-frame performance, Three.js comparisons, GPU or hardware claims. A shared plane mesh, many world instances, and either one affine skin matrix or 256 identical matrices produce the same visible draw ordering and color/depth image. Joint zero is actually active; the other matrices remain part of the existing broad bound. Each process warms five extractions, then records nine samples in alternating mode order. Three baseline/repaired process pairs alternate order. The final comparison pins both existing release binaries to the same allowed logical CPU 8, rustc 1.100.1, shared Linux cloud host; frequency and other work (including a software-GPU browser job) are still uncontrolled. Per-mode medians across process medians, with their raw run-median ranges, are below.

| Bindings, workload | Baseline ms [range] | Repaired ms [range] | Ratio (baseline/repaired) |
| --- | ---: | ---: | ---: |
| 1, 256-matrix shared | 0.03060 [0.02407–0.03852] | 0.02541 [0.02518–0.02560] | control, no repeat |
| 64, 256-matrix shared | 1.51492 [1.38117–2.40487] | 0.02627 [0.02626–0.02766] | 57.66× |
| 512, 256-matrix shared | 11.60281 [11.32111–12.07526] | 0.06201 [0.06155–0.07332] | 187.10× |
| 1,024, 256-matrix shared | 26.96808 [23.62166–29.48417] | 0.12171 [0.11153–0.12215] | 221.57× |
| 1,024, repeated **unknown** broad extent | 25.77379 [24.26001–26.07231] | 0.13126 [0.12465–0.13268] | 196.36× |
| 1,024, unique mesh allocations | 24.28926 [23.68272–26.30754] | 23.47212 [23.04381–24.67990] | control, no reuse |
| 1,024, nonempty morph weights | 24.70035 [24.44848–26.44062] | 23.92467 [23.78107–24.16960] | control, no reuse |
| 1,024, one-matrix shared | 0.18945 [0.18717–0.20395] | 0.18302 [0.18070–0.18373] | small-palette bypass |
| 1,024, static | 0.08313 [0.08116–0.08759] | 0.07937 [0.06803–0.08523] | static bypass |

The controls show no reproducible meaningful regression in the pinned paired run. The [initial unpinned pairs](evidence/r21_shared_pose_initial_pairs.log) motivated the final static/small-palette bypass. The [final unpinned pairs](evidence/r21_shared_pose_final_unpinned_pairs.log) contain high shared-host timing noise and slower control medians, including on a bypassed one-instance workload: these are retained, not discarded or presented as reliable regression estimates. The [pinned repeated run](evidence/r21_shared_pose_final_pinned_pairs.log) is the more controlled comparison. No machine-dependent timing assertion is used in CI.

Every benchmark mode's collected world-draw and full color/depth digest remained identical across all before/after runs. Visible draws in the identical-pose workload are 1, 36, 361, and 702 respectively; the unknown bound intentionally retains all 1,024 instances (their actual geometry still clips normally). Separate deterministic tests compare shared and unshared allocations across culled and full frames, cold/settling/warm extraction, opaque and transparent materials, exact caster and shadow bounds, live palette and world edits, nonempty/cleared morph weights, different palette indices, and cached unknown extents. They keep inactive-joint conservative broad bounds instead of substituting the transparency subset. The full optimized renderer suite passed 194 tests/docs (five explicit timing probes ignored), strict scoped Clippy and formatting passed.

[Baseline correctness](evidence/r21_shared_pose_baseline_tests.log) · [Final correctness](evidence/r21_shared_pose_final_tests.log) · [Full release tests](evidence/r21_shared_pose_render_release.log) · [Strict Clippy](evidence/r21_shared_pose_clippy.log).

```sh
cargo test --release --locked -p tria-render --test r21_shared_pose_memo
cargo test --release --locked -p tria-render --test r21_shared_pose_memo -- --ignored --nocapture --test-threads=1
```
