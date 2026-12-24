# Do not upload resources for fully masked draws (R25)

For glTF MASK with an authored alpha cutoff above one, `Material::fully_masked()` is already the portable renderer's proof that the entire draw produces no color, shadow or selection output. `Prepared::new` skips the draw (also before creating any custom shader records). Before R25, `Cache::update` independently traversed source draws and shadow casters, filtering only excluded layers and empty meshes. It therefore allocated mesh buffers/morph storage and textures for draws that no GPU pass could reference. A GPU limit on one invisible resource could reject otherwise valid visible content.

The cache upload traversal now applies the same fully-masked predicate as preparation, in addition to its existing checks. This is a **per-draw** skip, not a resource-wide exclusion or a new eviction policy. A visible draw sharing a mesh or texture still uploads/uses it normally. A previously visible resource still owned by a scene or retained frame can stay resident while masked, as before; the existing Weak-based retirement removes it after its final owner is dropped. The frame's portable material, attachment and shader-source validation still runs before upload. Revealing at a valid cutoff performs actual required uploads and enforces the same real device limits. Neither the authored resource/shader data nor alpha, CSM, selection, custom shader ABI, layer semantics or shader thresholds were changed.

## Actual constrained-device baseline and correction

Production baseline source `aaa061c7695240720b9e6cb0644c2538612a02b3` (same native production source as the generated R24 artifact `ec7168f`). A real software Vulkan adapter was selected with an explicit lavapipe ICD: llvmpipe Mesa 25.0.7-2+deb13u1, LLVM 19.1.7. Both WebGpuFull and explicitly forced WebGl2Downlevel modes requested `max_storage_buffer_binding_size = 49152` and `max_buffer_size = 131072` and asserted the actual device's returned limits. All comparisons use actual 64×64 native RGBA readback, not analytical pixels or physical GPU memory estimates.

| Control (both capability tiers) | Before | After |
| --- | --- | --- |
| Warm frame adds independent fully masked built-in mesh/texture | 1 mesh + 1 texture upload; 2 + 2 resident | 0 + 0 uploads; 1 + 1 resident |
| Reveal independent resource at cutoff 1 | 0 + 0 uploads (already wrongly uploaded while masked) | 1 + 1 uploads at actual reveal |
| Clear cache and render masked frame | 2 + 2 uploads; 2 + 2 resident | 1 + 1 uploads; 1 + 1 resident |
| Warm fully masked custom mesh/texture; reveal valid shader | 1 + 1 hidden; 0 + 0 reveal | 0 + 0 hidden; 1 + 1 reveal |
| Valid sphere, 205,920-byte vertex payload, masked in visible list / caster list / both | All six tier×placement cases reject `BufferTooLarge { size: 205920, max: 131072 }` | All six render the exact green-peer frame, no hidden uploads |
| Same oversized sphere revealed at cutoff 1 | Correct typed rejection | Same correct typed rejection, next valid frame exact |

The built-in control includes independent selected/caster masked resources and an earlier masked draw sharing the exact visible peer's mesh and texture; the complete image and color/shadow counts are unchanged. The reveal contains actual positive red and green pixels and is byte-exact after cache clear. Remasking resident resources does not evict still-live sources; releasing every owning frame returns resident counts to the visible mesh and texture only, with no extra uploads. The custom control confirms a never-submitted shader with malformed **nonempty** WGSL remains uncompiled in both implementations, while a missing handle or empty source still produces typed portable frame errors. Revealing a replacement valid shader actually compiles one pipeline and samples the red texture; old masked snapshots and cold/warm images remain exact. No claim is made that malformed WGSL is valid for visible rendering.

The same three corrected regression functions first failed on the original production source, collecting both tiers before the assertions, then passed after the single predicate change (3/3, 8.98 seconds). The original R17 real readback mask/shadow gate also passed (1/1). Ordinary GPU library checks: 33 passed, 11 adapter-gated tests ignored in that ordinary run (the new three ran separately on actual devices). Strict GPU all-targets Clippy passed. No browser, physical GPU throughput, whole-cache memory, or generated WASM claim is made by this scoped test.

## Reproduce

Select an actual native Vulkan adapter, or set `WGPU_BACKEND=vulkan` and `VK_ICD_FILENAMES` to a local lavapipe ICD for the measured software path. The real adapter and requested/actual limits are printed in the tests.

```sh
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib fully_masked_ -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --test readback fully_masked_draws_leave_gpu_color_and_shadow_passes_unchanged \
  -- --ignored --nocapture --test-threads=1
cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib
cargo clippy --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
  --all-targets -- -D warnings
```

The test-only additions to `gpu.rs` can be applied to the pinned baseline without the `cache.rs` predicate to reproduce the expected red run. The [before log](evidence/native_gpu_masked_resource_upload_r25_before.log) and [after log](evidence/native_gpu_masked_resource_upload_r25_after.log) retain actual results with workspace-local prefixes normalized, along with [R17 control](evidence/native_gpu_masked_resource_upload_r25_r17.log), [library tests](evidence/native_gpu_masked_resource_upload_r25_lib.log), and [strict Clippy](evidence/native_gpu_masked_resource_upload_r25_clippy.log).
