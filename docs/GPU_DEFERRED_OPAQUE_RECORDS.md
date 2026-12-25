# Deferred opaque draw-record packing

`Prepared` batches ordinary opaque triangle instances by their original mesh,
texture and state key. Previously each temporary per-group item held a complete
160-byte `DrawRecordV5` before that same record was copied to the final draw
stream. The source `Draw` already owns the exact model and normal matrices.

The temporary item now holds only the borrowed draw, traversal-dependent
skin/morph offsets and flags, and the existing selection index. The final
record is packed while flattening the original group. A selected draw reuses
its already packed selection record; only the color copy's material index is
assigned. Grouping, ordering, material interning, validation, selection,
shadows, skinning, morphing and the 160-byte GPU record layout remain unchanged.
Transparent, styled/flat, raw line/point, caster-only and custom draw paths
retain their existing packing and ordering.

## Exact observed storage and output

On the x86-64 native test build, `size_of` of the actual temporary opaque item
changed from 184 to 56 bytes. In the 256/1,024-instance parent-motion fixture,
the observed vector capacities exactly match those counts:

| Instances | Previous retained slot bytes | Deferred slot bytes |
|---:|---:|---:|
| 256 | 47,104 | 14,336 |
| 1,024 | 188,416 | 57,344 |

This is a 69.6% reduction in these **temporary opaque vector slot bytes**, not
a claim about process RSS or GPU memory, upload size, frame time or browser
FPS. Other temporary data and the final GPU draw-record stream are excluded.
Across 26 preparation cases, actual vector-capacity bytes summed to
2,135,872 before and 650,048 after; count and capacity were unchanged.

The same instrumented test failed only its final temporary-storage assertion
before the product change and passed afterwards. All 26 serialized prepared
outputs were byte-identical, including model/normal records, material rows,
skin/morph arrays, original batch order/ranges, lights, CSM and stats. Controls
include mixed/reversed materials, selected and posed draws, zero/one instance,
masked/filtered entries, and off-camera casters. On actual native Vulkan
llvmpipe software rendering, all 30 case images and corresponding warm GPU
statistics were byte-identical across the old and new implementation.
The modes were Full at one/four samples and forced WebGL2-downlevel at one
sample on the same Vulkan adapter. This is not a browser WebGL2 or physical
GPU assertion. Active pose, selection, blend and real shadow-draw controls
remained admitted. The ordinary 256/1,024 draw stream still uses one color
draw for its shared geometry and material-compatible group.

## Reproduce

From the repository root, with the project's locked native dependencies:

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  r53_deferred_opaque_records_exact_storage -- --nocapture --test-threads=1

# Point VK_ICD_FILENAMES at a known software Vulkan ICD (e.g. Mesa lavapipe).
WGPU_BACKEND=vulkan cargo test --locked \
  --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  r53_deferred_opaque_same_backend_images -- --ignored --nocapture --test-threads=1
```

Set `TRIA_R53_DEFERRED_EVIDENCE` to a dedicated directory to retain raw prepared
records, canonical group relationships, native RGBA and stats. The test
instrumentation is `cfg(test)` only. An ignored observational host-preparation
sample (`r53_deferred_opaque_host_preparation_samples`) reports all measured
samples with warmups, but imposes no timing threshold and cannot substitute for
a same-host release browser comparison.

With separate `baseline` and `corrected` capture directories and matching
`baseline-prep.log`, `baseline-gpu.log`, `corrected-prep.log`,
`corrected-gpu.log` and corresponding `.exit` files in a parent evidence
directory, `python scripts/verify-r53-deferred-records.py EVIDENCE_DIR
--negative-controls` independently checks the exact old/new row counts,
statuses, serialized bytes, images, stats, and rejection of corrupted raw
controls. It does not execute a renderer or require additional dependencies.
