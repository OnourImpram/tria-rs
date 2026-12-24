# Exact constant vertex alpha at the GPU mask boundary

A MASK surface discards fragments whose alpha is **strictly below** its authored cutoff. Under perspective interpolation, the GPU can round even a mathematically constant interpolant below its authored value. At equality this caused visible holes in ordinary imported meshes with absent or constant vertex alpha. An epsilon would also admit genuinely below-cutoff fragments, so the renderer keeps the strict comparison and only bypasses interpolation where constancy is proved.

`MeshData` caches whether `COLOR_0` is absent (opaque white default) or every authored alpha has identical bits, independently of whether RGB varies. The flag updates atomically with the validated color stream; there is no per-frame vertex scan. Varying or one-ULP-different alpha streams retain ordinary perspective interpolation. In an explicit masked draw, the original vertex alpha can be passed flat because every possible provoking vertex has the same alpha. The main color fragment uses that exact authored alpha in its mask comparison; color RGB, blended alpha, varying alpha, texture filtering, and shader paths for selection, shadows, styled flat geometry and custom shaders are unchanged. This is not a general guarantee of exact interpolation for varying inputs, or for other hardware texture-sampling precision cases.

The existing 160-byte `DrawRecordV5` uses a formerly unused lane, `morph_meta.z`, as an exact numeric 0/1 flag (`w` stays reserved). No record/vertex buffer size or binding layout changes; the downlevel representation remains ten RGBA32Float texels per row and 0/1 is exactly represented. The private built-in vertex output uses one additional flat `vec2<f32>` at location 7 (18 to 20 user-defined components). This remains below the pinned wgpu WebGL2 downlevel default of 31 inter-stage components, and the full default of 60. The vertex input and locked custom shader ABI have not changed. Core tests verify the cache after color edits, the shared material/draw-record separation, 160-byte storage and exact ten-texel data-texture transport. All live shader WGSL/Naga and ES300/WebGL2 composition/budget checks passed.

## Actual software Vulkan before and after

The CPU asset reproducer's fitted camera (192×144) exposes the issue on real native GPU rendering/reading back the image, not a synthetic interpolation simulation. Seven constant-alpha configurations each test flat and tilted geometry on full 1×, full 4× MSAA and forced downlevel: absent color stream, material factor 0.5, explicit vertex alpha 1 or 0.5, opaque texture, opaque texture with 0.5 factor, and uniform RGBA8 texture alpha 128/255. All 42 equal-cutoff images previously lost pixels, irrespective of which constant source supplied alpha. The repaired images are byte-exact to the same renderer at a lower cutoff. Every one-ULP-higher cutoff still yields the blank image (the cutoff above 1 follows the fully-masked draw filter).

| Actual adapter and shape | Lower cutoff | Baseline equal cutoff | Repaired equal cutoff |
| --- | ---: | ---: | ---: |
| Vulkan full 1× and forced downlevel, flat | 2,580 | 2,423 | 2,580 |
| Vulkan full 1× and forced downlevel, tilted | 1,223 | 999 | 1,223 |
| Vulkan full 4× MSAA, flat | 2,660 | 2,508 | 2,660 |
| Vulkan full 4× MSAA, tilted | 1,291 | 1,073 | 1,291 |

Additional controls were not weakened: varying vertex and texture gradients retain coverage 13,824/6,912/0 (1×/downlevel) and 13,920/6,960/0 (4×) for the three thresholds. The clipped styled line remains exact at equality and has zero leaks at next-up. All four shadow/selection image comparisons were already exact and remain exact (lit/shade 194/67, 352 outline pixels). Mixed constant and varying meshes share a single mask material while preserving RGB gradients, and color-stream edit, clear and restoration on a warm renderer preserve the correct output. The independently repaired unpaired-skin regression also passed all 60 image comparisons in the combined run.

Evidence: [baseline](evidence/native_gpu_exact_alpha_r19_before.log) on production `78b9593` with only added fixture files; [combined repaired adapter gate](evidence/native_gpu_exact_alpha_r19_after.log) with this fix and the independent unpaired-skin fix (5/5 tests); [GPU layout/shader controls](evidence/native_gpu_exact_alpha_r19_layout.log) (30 unit + 6 composed WebGL2 shader tests); [geometry tests](evidence/native_gpu_exact_alpha_r19_geometry.log) (80 tests/docs); [GPU strict Clippy](evidence/native_gpu_exact_alpha_r19_clippy.log) and [geometry strict Clippy](evidence/native_gpu_exact_alpha_r19_geometry_clippy.log).

```sh
WGPU_BACKEND=vulkan cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --test r19_exact_alpha_gpu -- --ignored --nocapture --test-threads=1
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib --test wave0_webgl2_spike
cargo test --manifest-path crates/tria-geometry/Cargo.toml --locked
```

This evidence is from an actual llvmpipe software Vulkan adapter, not hardware timing or proof of all GPU implementations. The ES300 checks demonstrate shader lowering and resource budgets, not browser readback for this specific fixture.
