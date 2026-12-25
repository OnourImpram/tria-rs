# Transparent draw ordering with animated geometry

Transparent draws are ordered back-to-front by a conservative world
bounding center. When an active positional morph or a skin palette moves
the vertices, use the **posed** bounding center, not the rest center.
Stage extraction reuses the unexpanded bounds it already obtains for
culling, or obtains them only when a posed transparent draw would not
otherwise have bounds. Frame sorting and GPU blended draw preparation
use the same posed-center calculation from the frame. There is no GPU
vertex readback or per-vertex deformation pass for sorting.

The rest/opaque sort path, filtering and stable input-order tie break
remain unchanged. A zero positional morph weight, normal-only morph, or
opaque draw does not request a posed sort center. An unknown/nonfinite
pose center falls back to the existing rest sort. Skin sort bounds use
only the cached joints which actually deform vertices, plus the rest
box where vertices use the zero/tiny-weight fallback. If all active
transforms are identity, skinning alone does not request any posed
sort center. The active joint-transformed whole-mesh boxes remain
conservative rather than tight per-weighted-vertex bounds; ordinary
culling and shadow fitting retain their broader existing bounds. This remains a per-draw
center-distance heuristic; intersecting transparent triangles, cyclic
occlusion, and order-independent transparency are not solved here.

## R13 deterministic evidence

The 64×64 regression uses red and blue planes with linear alpha 0.5 over
black, both covering the central pixel. Blue remains at depth 0.5; red's
position changes without changing its object transform.

| Red pose / expected paint order | Baseline central RGBA | Repaired / baked central RGBA |
| --- | --- | --- |
| 0.75 → 0.25, blue then red | 137,0,188,255 | 188,0,137,255 |
| 0.25 → 0.75, red then blue | 188,0,137,255 | 137,0,188,255 |
| 0.25 → 0.5, tied with red inserted first | 188,0,137,255 | 137,0,188,255 |

These analytically expected blends are reproduced independently
by static baked geometry. Morph deformation and one-joint skin
deformation each fail the baseline in both crossing directions,
with culling either enabled or disabled; the tie also failed when
red was inserted first. The baseline has 20 failed comparisons of
72 combinations. Repaired Stage and explicit Frame order, full CPU
color/depth images, culling toggles, and layer-mask controls all match
the baked reference. Repeated changes to public skin palettes and
morph weights reorder already-extracted/settled stages correctly.

An adapter-required fixture independently supplies **unsorted** direct
frames to GPU preparation and compares exact morphed/skinned versus
baked RGBA bytes, both directions and both insertion orders, equal-depth
ties, zero motion and individual layer masks on full and forced Tier 1.
The test asserts nonblank and top-layer color controls. This GPU result
must be verified on an adapter separately from the CPU suite.

Tests: `tria-render/tests/r13_transparent_pose_sort.rs`; GPU ignored
`transparent_gpu_morph_and_skin_crossings_match_baked_and_keep_tie_order`
in `tria-wgpu/tests/r13_transparent_pose_gpu.rs`.
