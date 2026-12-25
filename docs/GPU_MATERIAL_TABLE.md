# Compact physical material records

Every GPU draw still has its own transform, normal matrix, skin/morph offsets,
draw ID and position in the opaque, sorted transparent, line, point, selected
or caster batches. Only the material storage row is shared within a prepared
frame. The existing shaders already fetch the row using the material index in
the draw record (on both full and WebGL2-style downlevel data-texture tiers).

The table interns the complete bitwise-packed 240-byte physical material row
and the ordered five texture binding identities. This includes all material
flags, numeric fields, receives-shadow state, UV transforms and alpha-cutoff
parameters. Identical numeric data with different actual texture bindings is
deliberately a different key. Each distinct key gets its deterministic first-seen
index; the hash map is not iterated to determine draw order. The compact table
and lookup map are frame-local and grow with distinct keys. The no-draw path
still emits a valid dummy row and draw record. Custom shader uniform streams
and flat vertex attributes retain their existing separate treatment.

This reduces duplicated GPU uniform-storage data and its upload work, not the
instance count or triangle count. It does not claim that all CPU staging
allocations become unique: draw preparation still evaluates material state in
each draw as before.

## Verification

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib shared_material_rows_are_exact_and_first_seen_for_every_draw_pass
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --test material_interning -- --ignored
```

The pure preparation regression covers all draw passes, shadow receive flags,
cutoffs, independent material Arcs, texture-binding keys, transparent order,
custom selected shapes and the empty fallback. The native GPU regression
compares full-target RGBA exactly between shared bindings and deliberately
unshared equal texture data on Vulkan 1×, 4× MSAA and forced downlevel.
The existing constant-UV mask (color/shadow/outline), shadow switches and
custom selected outlines also pass. [Native results](evidence/native_material_table_r9.json).

The actual browser resource gate measures real `GPUQueue.writeBuffer` data,
submits and fences a 4,096-instance scene, verifies total and bitwise distinct
material rows, preserves draw record bytes, and captures full screenshot raw
RGBA hashes. The pre-fix exact R8 browser [17-frame baseline](evidence/webgpu_material_table_baseline.json)
shows that static or transform-only frames upload 983,040 material bytes in
4,096 rows while containing just one unique row. One edited material remains
one row; two distinct material values need two; a receives-shadow variant needs
three. Assigning distinct textures with equal packed values needs both binding
keys (five rows with four distinct packed byte values). A cutout adds a sixth.
The scene can shrink, become empty, and regrow without changing the table's
contract.

```sh
tsc -p packages/tria-web
node scripts/verify-webgpu-material-table.cjs
node scripts/verify-webgpu-material-table.cjs --compare docs/evidence/webgpu_material_table_baseline.json
# On the isolated, already built pre-fix R8 package:
node scripts/verify-webgpu-material-table.cjs --baseline
```

Use the software Vulkan profile in [WebGPU lifecycle](WEBGPU_LIFECYCLE.md).
The baseline material uploads total 15,237,360 bytes across all 17 frames.
The compact gate expects exactly 9,120 bytes, or 38 240-byte rows in aggregate.
It also checks identical pixels (all twelve phase endpoint full RGBA hashes on
a same-profile comparison) and unchanged geometry/draw-record submissions.
The expected counts are not claimed as an actual optimized browser result
until the integrated R9 WASM is rebuilt and the gate succeeds.

## Integrated R9 actual browser result

The [integrated R9 measurement](evidence/webgpu_material_table_r9.json)
passes all 17 GPU-fenced frames on the regenerated GPU WASM, with exact source
and binary hashes recorded. Material storage uploads are now **15,237,360 to
9,120 bytes in aggregate (99.94% fewer)**. A frame with one shared material
uploads 240 bytes instead of 983,040; a distinct second material uploads 480;
a receive-shadow variant uploads 720. The separate texture binding test
uploads five rows (1,200 bytes, four different packed numerical patterns);
adding the cutout uploads six (1,440 bytes). An empty scene uploads one valid
dummy row and restores six on returning.

All twelve phase endpoint full raw image SHA-256 digests, every submitted
draw/residency statistic and every draw-record upload size exactly match the R8
baseline. This is measured GPU material-table upload reduction, not a
general hardware FPS claim.
