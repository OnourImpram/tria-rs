# Round 22: checked native world-space physics bridge

## Reproduction and scope

The legacy `PhysicsBridge::sync_to_scene` and `sync_from_scene` copy local transforms by design. Those methods remain unchanged. For a parent translated to (10, 0, 0), rotated 90° around Z and scaled uniformly by 2, a child at local (1, 0, 0) has rendered world position (10, 2.0000002, 0). The old pull set the body to (1, 0, 0). Pushing body world position (12, 4, 0) with the old method produced rendered child position (1.9999962, 24.000004, 0). With bound parent and child targets (5, 2, 0) and (8, 4, 0) and an unbound intermediate translated by +Y, the old push rendered the child at (13, 7, 0) in both body-ID orders.

This is a legacy coordinate-space limitation, not a new regression. The additive methods `sync_to_scene_world` and `sync_from_scene_world` return a typed `BridgeSyncError` on failure. Their complete public contract and example are in `tria-physics` Rustdoc. They stage all relevant bound nodes and ancestors, process parents before descendants, and commit only after validation. They preserve local scale, do not modify scene hierarchy, and do not integrate or resize physical bodies.

The checked scope is positive authored scales and finite, nonsingular, shear-free composed TRS. Nonuniform scale is accepted where the requested orientation is actually representable; an incompatible rotation is rejected rather than silently approximated. Position and orientation checks use the documented f32 representation tolerances, not a general physical precision guarantee. For example, a desired small world position (1, 2, 0) under a parent translated to (1e8, 1e8, 0) with ordinary rotation and uniform scale can recompose to (0, 0, 0) after inverse cancellation; the checked method rejects that case without editing the scene.

## Verification

On the R22 isolated branch based on `aec740a24b3b5052c49b520601dd56599cd98909`, with the workspace toolchain:

```sh
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
RUSTDOCFLAGS="-D warnings" cargo doc -p tria-physics --locked --offline --no-deps
cargo fmt --all -- --check
git diff --check
```

**245 passed, four opt-in performance tests ignored, none failed.** The strict Clippy, generated Rustdoc, formatting and diff gates passed. All ten new public regression tests and the new executable API example passed. Selected test output:

```text
test checked_bound_ancestor_and_descendant_order_and_reparent_are_current ... ok
test aligned_nonuniform_scale_accepts_representable_world_orientation ... ok
test checked_nested_pull_and_push_use_world_pose_preserve_scale_and_wake_on_change ... ok
test checked_root_and_empty_bridge_noop_preserve_revision_and_sleep ... ok
test impossible_nonuniform_world_rotation_does_not_commit_earlier_binding ... ok
test invalid_ancestor_and_shear_fail_atomically_in_both_directions ... ok
test legacy_local_bridge_behavior_is_unchanged_for_nested_nodes ... ok
test stale_body_or_node_binding_leaves_all_valid_bindings_untouched ... ok
test unrelated_invalid_scene_branch_is_ignored_and_deep_path_is_iterative ... ok
test invalid_body_pose_and_distant_inverse_cancellation_do_not_edit_scene ... ok
test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```

The tests assert actual rendered/body world pose agreement for roots, nested transforms, both parent/child binding orders with an unbound intermediate, and reparenting. They check preserved authored scale, representable aligned nonuniform orientation, all-or-nothing rejection of invalid/singular/sheared/negative transforms, impossible orientations, stale bindings and inverse cancellation. The rejected transaction checks also verify unchanged scene revision and earlier valid bindings/body sleep state. Repeated synchronization, including quaternion sign-equivalent orientation, does not edit the scene or wake unchanged bodies. Unrelated invalid branches remain untouched, and a 128-ancestor chain verifies iterative staging.

No legacy semantics, collider geometry, physics solver, CCD, or SDK implementation changed in this round.
