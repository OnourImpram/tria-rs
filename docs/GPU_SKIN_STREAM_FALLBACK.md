# Unpaired skin stream rest fallback

`MeshData::set_joints` and `set_weights` independently replace or clear validated vertex streams. During an edit a mesh may therefore carry only one stream. CPU deformation, posed bounds and geometric picking all require both streams before applying a skin palette. Native and downlevel GPU draws now use the same condition: the per-draw skin offset and count remain zero unless both streams are present. The shared palette itself is not removed, and restoring the missing stream re-enables skinning on that draw. No weights or joints are invented, and valid paired meshes, morphing, and rest fallback thresholds retain their previous semantics.

## Actual adapter evidence

The exact integrated production baseline `78b9593` with only the added test fixture reproduced six mismatches among 48 comparisons on software Vulkan (llvmpipe), full-tier 1× and forced downlevel. Every discrepancy occurred after removing `JOINTS_0` while retaining positive `WEIGHTS_0`: previously the default GPU joint indices erroneously selected palette joint zero. The other stream-removal and restoration cases matched the CPU baked reference.

| Control (both GPU tiers) | Before | After |
| --- | --- | --- |
| Removed joints, opaque wall, culling on/off | Center blue `[0,0,255,255]`, should be blended `[187,0,187,255]`; 1,024 pixels differ in each of four comparisons | Exact to baked reference |
| Removed joints, unculled offscreen rest mesh | Center red `[187,0,0,255]`, should be black; 1,024 pixels differ in each of two comparisons | Exact to baked reference |
| Remaining 42 paired, missing-weight/both, restored or culled cases | Exact | Exact |
| Live shared palette changes and repeated stream reattachment/clear | Added regression | 12/12 readbacks exact to independent baked references; each change moves actual pixels |

See the raw [before](evidence/native_gpu_unpaired_skin_r18_before.log), [after](evidence/native_gpu_unpaired_skin_r18_after.log), and [strict Clippy](evidence/native_gpu_unpaired_skin_r18_clippy.log) logs. To reproduce the repaired case:

```sh
WGPU_BACKEND=vulkan cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --test r18_unpaired_skin_streams_gpu -- --ignored --nocapture --test-threads=1
```

The test also checks each extracted CPU framebuffer against its own baked geometry and verifies visible center pixels, so an all-black image or silently ignored geometry cannot pass. This native software-renderer evidence does not assert physical GPU timing or coverage of untested adapters.
