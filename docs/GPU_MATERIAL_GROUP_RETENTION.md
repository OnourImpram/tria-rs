# Bound inactive material bind-group retention

The five-slot PBR/material group uses the ordered texture identities as its key.
R7 eliminated global group invalidation on a retired texture: only groups that
refer to that texture are removed. That optimization is still in effect. But a
fixed texture pool can form a combinatorial number of historical bindings even
when only a small set appears in each frame.

The five-slot cache now retains **all current-frame groups plus at most 256
inactive groups**. This is an entry-count budget, not a limit on active instances,
textures, material combinations, rendering passes, or physical GPU memory. The
prepared color, line, point, flat, off-camera caster and selected-outline batches
mark their groups before the old inactive entries are pruned. A key used in
multiple passes is counted once. Single-texture, custom-material and post-pass
caches keep their existing separate policies.

Oldest inactive groups are removed first, with a deterministic key tie-break.
The epoch rollover resets old stamps and continues marking the active set. The
steady path touches only the groups already requested by draws and does not scan
or sort all entries unless the inactive budget is exceeded; selection identifies
the oldest excess keys without a full sort. A disproportionately large historical
hash allocation can shrink after a large scene is removed. A dropped source
texture still retires all dependent groups immediately, before reuse of an Arc
address. Explicit cache clear releases all cached groups and resets the epoch.

A long-running dynamic material with many rare combinations no longer retains
all of them. The tradeoff is recreation when a cold combination is revisited;
small or static scenes still reuse all their active bindings, and their inactive
working set can remain warm within the budget.

## Evidence before the patch

[Actual R10 baseline](evidence/webgpu_material_group_retention_baseline.json) uses
Chromium 156.0.8078.79 software Vulkan WebGPU, exact final generated artifact
`b2c810e`. The script instruments native `GPUDevice.createBindGroup`, stores only
`WeakRef`s to the resulting five-slot bind-group wrappers, fences every submitted
frame, and forces GC across tasks at sampled checkpoints. A raw same-device
control created 64 native bind groups: after GC, the sole deliberately strongly
held group survived and the other 63 did not. This establishes **wrapper
reachability**, not physical driver allocations or hardware frame-rate behavior.

The fixture has 64 base-color and 64 matcap textures, 64 visible meshes sharing
one geometry, and 64 cyclic rotations of the texture pairs. Every frame uses all
128 textures and 64 distinct groups; only the initial frame uploads textures.
Pixels are verified at all 64 geometry centers every frame: red identifies the
base texture, green identifies the matcap texture. The full visible screenshot
RGBA digest is recorded at each of 68 fenced frames (rotations, two revisits,
resize, texture replacement).

| Checkpoint | Reachable five-slot wrappers on R10 | R11 gate expected |
| --- | ---: | ---: |
| First rotation | 64 | 64 |
| 8 rotations | 512 | 320 |
| 16 rotations | 1,024 | 320 |
| 32 rotations | 2,048 | 320 |
| 64 rotations | 4,096 | 320 |
| Revisit first rotation | 4,096, 0 new | 320, 64 new |
| Revisit recent rotation | 4,096, 0 new | 320, 0 new |
| Resize | 4,096 | 320 |
| Replace one base texture | 4,033 | 316 |
| Renderer free | 0 | 0 |

The old source binds every historical combination while the component textures
stay resident. The first and last rotations are revisited with identical image
hashes. Replacing one base texture releases exactly its 64 obsolete combinations
and creates one new group. The final `renderer.free()` releases all 4,097 created
five-slot wrappers and the raw GC control. That is positive evidence of unbounded
history relative to active workload, not evidence of unreleased device memory
following disposal.

## Verification

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib material_groups::tests
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib cache::residency_tests -- --ignored
cargo clippy --manifest-path crates/tria-wgpu/Cargo.toml --lib --tests -- -D warnings
```

Deterministic pure tests cover an active set larger than the cap, duplicate pass
requests, oldest-inactive eviction, cold and warm revisits, empty frames,
rollover, cache clear, and dead textures in each of the five slots. Native actual
Vulkan tests cover both full and forced-downlevel tiers, a real 289-group active
set that exceeds the inactive budget, group identity reuse and precise retirement,
and exact full RGBA comparisons against a cache-cleared renderer across a
churning and revisited multi-map scene. Existing R7 actual retirement and resize
pixel regressions remain part of the gate. [Native results and strict Clippy](evidence/native_material_group_retention_r11.json) pass.

```sh
# Compile the TypeScript package and use an already regenerated R11 GPU WASM.
# See WEBGPU_LIFECYCLE.md for the software Vulkan profile and CHROME_BIN.
node scripts/verify-webgpu-material-group-retention.cjs --compare docs/evidence/webgpu_material_group_retention_baseline.json
# Generate baseline against an isolated pre-R11 package:
TRIA_PACKAGE_DIR=/path/to/r10/packages/tria-web node scripts/verify-webgpu-material-group-retention.cjs --baseline
```

The optimized gate requires the native WeakRef control, at most 320 reachable
wrappers for 64 active combinations, exact expected cold and warm revisit
creation counts, precise texture retirement, all texture uploads and draw stats,
matching complete screenshots and accurate per-material pixels. All native
wrappers must become unreachable after disposal. The **expected** optimized
counts are not actual browser results until this gate runs on regenerated R11
WASM.

### Actual regenerated R11 browser results

The [final R11 artifact](evidence/webgpu_material_group_retention_r11.json), exact
source/generated revision `111544b`, passed all 68 actual fenced Chromium
software Vulkan WebGPU frames. Every full visible RGBA screenshot digest, draw
statistic and texture upload count matched the R10 baseline; all 4,352
independent base/matcap center-pixel checks passed. The maximum reachable
five-slot bind-group wrappers fell from **4,096 to 320 (92.1875%)**, including
revisits and resize, exactly as predeclared. Cold revisit created 64 groups;
recent revisit created none. Retiring one texture dropped its five retained
combinations and created one replacement, leaving 316 reachable wrappers. All
4,161 created wrappers and the raw GC control were unreachable after disposal.

Total group creations increased by 64 on the cold revisit, from 4,097 to 4,161;
this is the expected bounded-cache tradeoff. Texture uploads did not increase.
The result is a measured reduction in reachable browser resource wrappers, not
a physical-driver byte or FPS estimate.
