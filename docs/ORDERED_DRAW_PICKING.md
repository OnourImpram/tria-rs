# Ordered draw hits from a prepared frame

An editor can select geometry repeatedly along an immutable frame's ray without
editing visibility or rebuilding a picker for each deeper object. Use the
existing `Frame::picker()` to validate and prepare a current retained snapshot,
then use the new per-draw list query:

```rust,ignore
let picker = frame.picker()?;
let hits = picker.pick_draw_hits(ray);
let chosen = hits.get(selection_cycle_index);
let editable = picker.pick_draw_hits_filtered(ray, |_, draw| {
    draw.layer_mask & editable_layers != 0
});
```

Each retained draw contributes **at most one** geometric hit: its nearest
indexed triangle. The list is sorted by finite nonnegative world-ray distance,
with numeric ties ordered by the original frame draw index. Triangle ties,
world positions, UVs, double-sided geometry, morph-then-skin pose handling and
relative-origin intersection use the same existing prepared picker policy.
Different primitives of one node remain distinct draws. A transparent or
alpha-masked draw remains eligible geometrically; a caller can filter by
original index, node, material or layer. Callback invocation count and order
are unspecified.

The result is a newly allocated list. The nearest-only `pick` and
`pick_filtered` remain unchanged and allocation-free. The new query traverses
the retained bound index once, reusing the prepared triangle trees, rather than
repeating a nearest query with progressively changing exclusions. No general
speed ratio is claimed.

The picker does not recover geometry omitted at extraction; use unculled
`Stage::extract` when off-camera geometry is needed. Points, lines, sprites,
custom shader displacement, pixel coverage, material opacity and individual
triangle filtering are outside this list contract. No SDK or renderer backend
change is required.

Three.js exposes a sorted ray-intersection array through
[Raycaster](https://threejs.org/docs/pages/Raycaster.html). Tria.rs instead
defines this narrower per-draw list on its current immutable snapshot and
shared posed BVHs. It is not a claim of complete Raycaster or all-triangle
intersection parity.

The dedicated old-path fixture confirms that repeated exclusion already recovers
the same nearest-per-draw list. The separate new-API fixture checks forward and
reverse original draw order, a nearer transparent draw, two primitives of one
node, a distinct deeper face within each draw, active morph/skin shared
allocations, nontriangle/missed/behind-origin candidates, translations at
±10,000,000, numeric zero-distance ties and retained/extracted-empty snapshots.
