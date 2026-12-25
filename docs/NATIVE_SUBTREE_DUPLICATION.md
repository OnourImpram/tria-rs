# Duplicate an authored native subtree

An editor can make independent, movable copies of an ordinary multi-part prop without rebuilding every geometry or walking the hierarchy by hand.

```rust
use tria::prelude::*;
use tria::render::SubtreeCloneError;

fn duplicate_prop(stage: &mut Stage, source: NodeId) -> Result<NodeId, SubtreeCloneError> {
    let parent = stage.scene.node(source).and_then(|node| node.parent());
    let mapping = stage.duplicate_unskinned_subtree(source, parent)?;
    // First pair is the copied root. The vector maps every original to its new ID.
    let copy = mapping[0].1;
    stage.scene.node_mut(copy).expect("new node").transform_mut()
        .set_translation(Vec3::new(2.0, 0.0, 0.0));
    Ok(copy)
}
```

`Scene::duplicate_subtree` copies the authored node tree only. `Stage::duplicate_unskinned_subtree` additionally copies ordered primitive bindings, per-binding layer masks, authored shadow settings and independent morph-weight vectors. Meshes, materials and effective custom shaders retain their **existing handles** in this Stage. Editing or replacing a shared material or mesh therefore affects all users of its handle in later Frames. Old Frames remain immutable; copying and removing a subtree does not allocate or retire geometry, textures, or materials.

Both operations return fresh original-to-new `NodeId` pairs in stable depth-first preorder. Pass `None` to append a new root, or an existing parent to append a child. Local TRS (including signed/zero scale), names, own visibility and child order are retained. This is not a preserve-world operation under a different parent. If the destination is within the source tree, only the original pre-operation subtree is copied once, without a cycle or recursive growth. A separate `Scene::reparent_preserving_world` is available when a representable non-singular TRS is required.

This is an **unskinned authoring operation**, not a whole-model or rig clone. Any skin-index binding in the source, even an invisible one, is rejected before mutation. Ordinary meshes with dormant bone attributes but no assigned skin palette remain unskinned. The Stage cannot observe or remap external animation tracks/mixers, skeleton references, physics, camera/light/audio attachments or caller metadata keyed by NodeId. Use the returned ID mapping for explicit ownership decisions. Explicit node selection and temporal history are not copied; selection and visibility inherited from destination ancestors still apply. New nodes start with their current model as their previous model.

A missing source or destination, nonrepresentable composed destination transform, stale mesh/material/effective shader, nonfinite morph weights or unsupported skin binding returns a typed error without changing the hierarchy, Stage revision state or resource stores. The typed Scene error for exhausted IDs is also preflighted before linking. This does not validate every unrelated frame or material setting, or promise recovery from a global allocation failure.

The native integration witnesses exercise newly allocated IDs, local/world transforms, iterative copying, failed transactions, independent pose/selection/history, shared resource replacement, CPU raster output, direct and prepared ray/pixel picking, and retained old snapshots. This authoring API is independent of renderer backend; native CPU/picking tests are not evidence of identical physical-GPU images, a Web SDK clone API, or cloning performance. No general Three.js `SkeletonUtils` parity is claimed.
