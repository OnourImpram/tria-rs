# Scene editing, animation and picking

The crates for math, scenes, cameras, geometry, animation and rendering use only the Rust standard library and need no GPU. The example below exercises skeletal deformation and picking in the same loop.

```sh
cargo run --locked -p tria-animation --example skinned_strip
```

The [example](../crates/tria-animation/examples/skinned_strip.rs) creates a strip and two joints, captures a bind pose, plays a rotation track with a partial blend, deforms the rest vertices, and queries the resulting surface. It prints the animated upper bound and hit UV for nine sample times.

## Scene identity and edits

A `NodeId` is process-local, unique across scenes and never reused after removal. Persist a source index or application ID instead of the numeric value from `get()`. Inserting a clone copies authoring properties and assigns fresh graph links. A node's visibility flag is local. `WorldNode::visible` also includes the visibility of each ancestor.

`Scene::node_mut` returns a `NodeMut` guard. Bind it with `let mut` when retaining it across statements. This API change prevents swapping entire nodes, which could otherwise replace their IDs, parents and child lists.

| Operation | Behavior |
|---|---|
| `scene.reparent(id, Some(parent))` | Preserves local translation, rotation and scale. Appends to the new parent's child list. |
| `scene.reparent_preserving_world(id, None)` | Promotes to a root and preserves the world pose when it can be represented by a nonsingular local TRS. |
| `scene.reparent_many_preserving_world(&ids, Some(parent))` | Moves disjoint selected subtrees as one transaction, rejecting unrepresentable world poses before any edit. |
| `scene.remove_subtree(id)` | Returns retired IDs in depth-first order. Use these to retire external bindings. A rendering stage also offers `prune()`. |
| `scene.visit_world(callback)` | Visits parent before child in insertion order. Uses a stack proportional to active depth. An invalid transform can stop traversal after earlier callbacks ran. |
| `scene.world_nodes()` | Returns an owned snapshot of all transforms and inherited visibility, or an error. |
| `SceneQueryIndex::prune(&scene)` | Retires metadata for missing IDs; keeps all live nodes even if world evaluation fails. |
| `SceneSnapshot::capture(&scene)` | Copies all live authored local transforms without evaluating world transforms. |
| `Transform::from_matrix(matrix)` | Rejects projective transforms, singular axes and shear beyond the orthogonality tolerance. Reflections use a negative X scale. |

All move validation precedes mutation. Moving beneath a descendant fails. A changed parent may require a sheared local matrix to preserve world pose. In that case the preserving operation returns an error and leaves links and local transforms intact. The scene recomputes transforms when queried. A `Stage` keeps them while nothing on it changes, which `Scene::revision` and counters of its own tell.

During an editor's temporary invalid local pose or a finite local transform
whose world composition overflows, metadata pruning still follows actual
scene membership. An authored snapshot retains every live ID and its local
transform, so a failed world evaluation is not reported as a structural
removal. The existing local-transform equality used by `SceneSnapshot::diff`
is unchanged. World queries and world traversal still use their existing
transform validation and visibility rules; an authored snapshot does not
certify that a pose can be evaluated or rendered.

### Group an existing selection transactionally

For native editor grouping into an already existing parent, call
`Scene::reparent_many_preserving_world` once instead of looping over the
single-node operation. A later failing selection in a loop cannot roll
back earlier successful single moves; the batch validates all moved
subtrees before editing any links or transforms.

```rust
use tria_scene::{BatchReparentError, NodeId, Scene};

fn group_selection(
    scene: &mut Scene,
    selected: &[NodeId],
    existing_group: NodeId,
) -> Result<(), BatchReparentError> {
    scene.reparent_many_preserving_world(selected, Some(existing_group))
}
```

Selected subtrees must be disjoint; duplicate IDs, selected ancestors of
other selected roots, missing or foreign IDs, cycles and invalid
destination/move transforms are errors. Changed roots append in supplied
order. Existing children already at that destination keep their original
positions and local bits, including singular same-parent no-ops. Empty
selections are no-ops. Pass `None` to promote a selection to roots.

The batch reuses strict native TRS decomposition. It validates finite
original and staged world matrices through every changed subtree, and
rejects reconstruction differences outside a fixed represented-matrix
tolerance. Each world translation component uses
`2e-5 * max(1, abs(old), abs(new))`; each of the three basis columns uses
`2e-5` times the largest absolute component across the old/new column,
with a minimum scale of one. The validation is intentionally conservative
for materially lost coordinates and does not establish exact
real-arithmetic world preservation for arbitrary coordinates. The existing
single-node API remains unchanged. On any returned batch error, all
authoring transforms, links, IDs, order and the scene revision remain
unchanged.

The same transaction is available to both Web SDK entries as
`engine.scene.reparentManyPreservingWorld(ids, parent)`, accepting a genuine
Uint32Array or readonly NodeId array and an explicit parent ID or null. Public
numbers are resolved against that engine's live native registry before a
single transaction; no JavaScript loop or new resource ownership is involved.
The Web method rejects invalid ID shapes before conversion, and rejects a
disposed owner even if a custom array accessor disposes it while the IDs
are being read. A numerically valid retired destination is ignored on an
empty selection, matching the native no-op.

This does not create the group, clone resources, provide an undo stack,
or adapt external local animation keys, skins, physics or asset bindings.
The existing authored node identities and internal descendant locals
remain unchanged; external subsystems keep their own update contracts.

## Clips and animation layers

Create a `Track` with a target node, strictly increasing nonnegative key times, key values and an interpolation mode. A clip allows one track per node and local property. Translation and scale use vectors. Rotation uses scalar-first `Quat::new(w, x, y, z)`.

- Step changes at the next key time. Linear uses component interpolation for vectors and shortest-arc spherical interpolation for quaternions.
- Cubic spline packs an incoming tangent, value and outgoing tangent per key. The Hermite calculation scales derivatives by the interval duration in seconds. Quaternion paths interpolate components and normalize the result. A zero result fails.
- Playback can clamp, repeat, or ping-pong. The clock can run backwards. A zero-duration clip always samples its only time. Use `Clip::with_duration` to match a longer external animation channel, and `Playback::sample_time` to synchronize morph weights with transform tracks.
- `Clip::apply` stages the local edits and checks targets before committing any changes. It preserves properties that have no track.
- `Mixer::new` captures rest values for the supplied clips' channels. A sparse layer uses those values for its missing channels. Combined weights below one leave residual rest influence. Larger totals are normalized. Quaternion blending uses a normalized weighted sum with signs aligned to the largest contributor. Empty layers restore the captured rest channels.


### Reuse an authored clip on a copied hierarchy

Native `Scene::duplicate_subtree` returns the exact old-to-new `NodeId`
mapping. `Stage::duplicate_unskinned_subtree` also returns such a mapping
for its supported authoring copies. Pass it to `Clip::remap_targets` for
an independently playable native local transform clip:

```rust
use tria_animation::{Clip, Playback};
use tria_scene::{NodeId, Scene};

fn animate_copy(
    scene: &mut Scene,
    source: NodeId,
    destination_parent: NodeId,
    motion: &Clip,
) -> Result<Clip, Box<dyn std::error::Error>> {
    let mapping = scene.duplicate_subtree(source, Some(destination_parent))?;
    let motion_on_copy = motion.remap_targets(&mapping)?;
    motion.apply(scene, 0.5, Playback::Once)?;
    motion_on_copy.apply(scene, 1.5, Playback::Once)?;
    Ok(motion_on_copy)
}
```

Select a clip whose complete set of track targets belongs to the copied
hierarchy, or supply an explicit one-to-one mapping for the additional
targets. Missing or duplicate source IDs and duplicate destination IDs
return `ClipRemapError`; unused unique entries are allowed. An intentional
identity mapping must be explicit. Copying the clip preserves its name,
track order, interpolation, extended duration and exact represented key
payloads, including quaternion values and cubic tangents; it does not
reconstruct keys through constructors. The original clip is unchanged.
The retarget operation does not check whether a node is currently live;
sampling and application retain their existing validation and
transactional failure behavior. It is not a transaction encompassing
the earlier scene duplication or subsequent application calls.

This is ID rebinding, not skeletal motion retargeting, a conversion
between different rest poses, automatic root-relative/world-space
motion correction, or cloning morph, skin, physics or asset-owned
animation channels. For truly independent override playback, capture
each hierarchy's channels in its own mixer; a shared mixer retains
its existing global override weighting and rest contribution policy.
There is no inference from node names, reference transforms or hierarchy.

### Native additive local transform overlays

Capture the channels of both override and additive clips in the same mixer.
Use its existing override blend as the base, then apply sparse local motion
deltas from that captured rest pose:

```rust
use tria_animation::{Clip, Layer, Mixer, Playback};

fn animated_pose(
    mixer: &Mixer,
    locomotion: &Clip,
    posture: &Clip,
    time: f32,
) -> Result<tria_animation::Pose, tria_animation::AnimationError> {
    let base = Layer {
        clip: locomotion,
        time,
        playback: Playback::Repeat,
        weight: 1.0,
    };
    let overlay = Layer {
        clip: posture,
        time,
        playback: Playback::Once,
        weight: 0.4,
    };
    mixer.sample_with_additive(&[base], &[overlay])
}
```

`Mixer::apply_with_additive` evaluates the same result and commits it
transactionally to a scene. Unlike override weights, each additive weight
is in [0, 1], finite, and is not normalized against the other layers.
Zero-weight layers are ignored. An additive clip contributes only its
tracked properties. Translation and scale add weighted component
differences from captured rest, not from the current animated scene.
Scale offsets can include zero and negative components; they are not
multiplicative ratios. Vector sums use widened accumulation and reject a
nonfinite narrowed final value.

Rotation uses the shortest relative local quaternion from rest to the sample,
interpolated from identity by its weight, and composed on the right of the
override rotation. Multiple rotations compose in caller-supplied layer
order, so changing the order can change the result. At exactly a half-turn,
the first nonzero relative axis component is chosen positive so antipodal
representations follow the same arc. An empty additive list preserves the
existing override result; exactly neutral contributions do not renormalize or
replace it. Repeated calls use the original captured rest pose, not the last
applied frame.

These native APIs cover local translation, rotation and scale only. They
do not convert a clip against an arbitrary reference time or another clip,
add morph weights or other properties, extend to negative or extrapolated
additive weights, or change the existing SDK animation behavior. They are
not a general equivalence claim for other animation mixers.

## Skinning and geometry updates

Pass the source joint IDs and inverse bind matrices to `Skin::new`, or capture them from an authored rest pose using `Skin::bind`. The mesh-local palette is

```text
inverse(mesh world) × joint world × inverse bind
```

Apply animation to the scene before computing the palette. Use each frame's undeformed rest geometry as input. If an asset has morph targets, apply its current morph weights before skinning. Each vertex supports four joint indices and weights. Positive weights are normalized. Zero-weight slots are ignored. An invalid active index, negative weight or zero total fails.

The CPU path blends matrices per vertex. Normals use the inverse transpose of that blended transform, treating the weights as locally constant. Singular blends with nonzero normals fail explicitly. The result preserves UVs and triangle indices and recomputes bounds. It allocates a new mesh, so rebuild any spatial index for the result. There is no dual-quaternion deformation. To skin on the GPU, put the palette in `Stage::skin_palettes`, or use `Motion::sample_gpu` for an imported model. The stored mesh stays in its rest pose. Triangle picking evaluates the snapshot’s morph and skin deformation before building its spatial index; custom shader displacement is excluded.

For direct render meshes, `MeshData::with_skinning` and `set_weights` reject negative weights and nonfinite f32 per-vertex totals before changing the weight stream. This keeps the renderers' normalized convex blend and conservative posed bounds consistent. Positive finite totals, including unnormalized weights, retain existing behavior, and zero or very small totals (≤1e−5) keep the direct-render vertex in its rest pose. This rest fallback is distinct from imported glTF influences or the explicit `JointPalette::deform` path, which require positive total weight. The glTF [skinning specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins) requires nonnegative joint weights; signed morph-target weights are separate and unchanged.

For built-in live CPU/GPU rendering of an ordinary finite nonuniform affine skin blend, normals use the inverse transpose of the blended linear block (not a blend of the joint normal matrices), holding the weights locally constant. Either determinant sign is admitted by the same relative-volume threshold, and the signed determinant is retained in the calculation. Positions and tangents retain their existing deformation and interpolation. The live correction keeps the old path for represented similarities (including ordinary rigid animation, uniform scales and reflected similarities), non-affine active joints, nearly singular blends or unsafe normal magnitudes; it does not change the explicit bake API's singular-transform error. It ignores zero-weight slots and does not require the rounded normalized weight sum to equal one exactly. This is not a general varying-pose image-byte equivalence, extreme-scale or custom-shader guarantee.

An ordinary finite orientation-reversing active affine skin blend also reverses the nonzero authored tangent handedness for a meaningful, safely normalizable tangent, composing with the draw model's existing reflection parity. This uses the determinant of each vertex's represented blend (not the signs or votes of individual joints), preserving tangent XYZ, position, weights, zero/absent hands and existing inactive, nearly singular or unsafe fallbacks. The separate normal correction above does not change this handedness rule or reflected winding/culling, or promise agreement for arbitrary per-vertex varying orientation or extreme deformation.

## Geometry and interaction

`MeshData` and `tria::geometry` provide an XY plane facing +Z, a flat-shaded box and many more shapes. Cylinder, cone, capsule and sphere have +Y as their vertical axis. Primitives face outward with counter-clockwise winding. UVs increase right and down from the top left. Generated shapes have a limit of 4,194,304 vertices. Imported buffers are validated by `from_vertices`, which preserves all finite attributes, including UVs outside the unit square.

`PointerControls` takes movements of a pointer and adds inertia, limits, panning and zoom to the cursor. `TrackballControls` and `ArcballControls` have no fixed up axis. The plainer `OrbitControls` accepts yaw and pitch deltas in radians, world-unit panning and a multiplicative distance factor. Apply the resulting pose to either camera. For a pointer measured from the viewport's top left, call `screen_to_ndc(x, y, width, height)` and pass the resulting coordinates to `ray_from_ndc`. Rays originate on the near plane and are unbounded. An application that requires an exact far clip must reject hits beyond its chosen range.

Immutable camera regions are available in native Rust. Both mono camera types
return their ordinary authored view with `snapshot()`. For example,
`camera.snapshot()?.sub_view([1600, 900], [800, 0], [800, 450])?` selects
the top-right image quadrant, keeping the eye, world-to-view matrix and
near/far depth convention. Pass that snapshot's view, projection and eye to
`Stage::extract_with_camera`, and use its `ray_from_ndc` for region-relative
selection. The virtual full image uses the original camera projection and
aspect; the region does not change the camera or allocate a render target.
Cube and stereo snapshots can be cropped as well. Bounds must be nonzero and
contained, and unrepresentable f32 crop edges are rejected. The camera check
allows at most 1/1024 local NDC endpoint representation error; it is not a
physical-pixel error guarantee. Matching sub-view camera geometry does not
imply identical cross-tile shadow fitting, postprocessing, temporal effects,
screen-space effects or arbitrary rendered images.


| Query | Use |
|---|---|
| `MeshData::intersect` | One object-space query against the original triangle order. |
| `MeshBvh::intersect_world` | Repeated picks on one immutable mesh, including nonuniformly scaled instances. |
| `Frame::pick` | One world-space query across the frame. |
| `Frame::picker` | Repeated queries over a snapshot. One hierarchy indexes instance bounds and each shared mesh allocation has one triangle hierarchy. |
| `Frame::pick_filtered`, `FramePicker::pick_filtered` | Nearest geometric triangle among accepted retained draws. Select by snapshot draw index, node, layer mask or other borrowed draw metadata. |

The frame picker borrows its frame, preventing edits that could invalidate its acceleration structures. Hit tests accept both windings and ignore alpha. Lines, points, splats and particles are never hit. Queries cover the draws retained at extraction. Use `Stage::extract` with culling disabled when off-camera geometry matters. Ties prefer the earlier draw and then the smaller original triangle ordinal. A filtered query tests its predicate before triangle intersection, so rejecting a foreground helper does not hide a farther accepted draw. For example, `picker.pick_filtered(ray, |_, draw| draw.layer_mask & 0b0010 != 0)` searches an existing picker without changing visibility, rebuilding its index or renumbering draw/triangle IDs. Use a pure predicate: the prepared BVH and the one-off query need not call it for the same candidates or in the same order. This is native Rust geometric draw selection, not a distance-range, per-triangle, alpha-aware, or Web SDK filter. Prepared construction still validates all retained draws; filtering cannot include geometry removed during extraction. Masked materials use the combined texture and tint alpha for rendering. Passing fragments write opaque color and depth. When editing a draw, `Draw::set_model` keeps its inverse transpose synchronized.

### Focus the camera on current selected triangles

For a geometric world envelope of the retained indexed triangle vertices, use
`Frame::triangle_world_bounds()` or
`Frame::triangle_world_bounds_filtered(|_, draw| draw.selected)`. These native
queries validate the complete snapshot, then measure only accepted active
TriangleList draws in the existing represented CPU morph-then-skin position
policy, including affine instance transforms. Shared meshes with different
poses remain distinct; unused vertices and nonexistent corners of a local
box do not enlarge the result. Duplicate indexed references do not change it.

Extract with `cull = false` when focusing an editor camera on off-camera
selected geometry. Stage still applies its existing inherited visibility and
layer rules; a frame does not recover authoring nodes removed during extraction.
A successful empty query is `Ok(None)`. Referenced nonfinite posed positions or
unrepresentable model positions produce typed errors, never partial bounds.
The original frame remains a snapshot across later scene edits; no picking
index is built, and no caches of posed bounds need to be kept across edits.

The returned AABB can be passed to `CameraRig::frame_aabb` for ordinary
camera framing. It is a geometric envelope, not pixel coverage: transparent
triangle geometry is included, and lines, points, splats, particles, debug
geometry, shader displacement, separate shadow-only draw lists and
`caster_bounds` are excluded. The previous conservative mesh/culling and
shadow bounds and ray/pixel-picking APIs remain unchanged. This is a native
scene/render interoperability query, not a Web SDK, shader, or generalized
camera fit guarantee.

## Verification

```sh
cargo test --locked -p tria-math -p tria-scene -p tria-geometry \
  -p tria-camera -p tria-animation -p tria-render
```

Tests include a 20,001-node scene, invalid moves, signed-scale decomposition, tiny triangles, near-parallel slabs, seeded hierarchy traversal against a brute-force mesh query, animated bounds and a 64-instance frame picker. See [the differential test](NUMERICAL_VALIDATION.md) for the separate comparison against the supplied Three.js snapshot.
