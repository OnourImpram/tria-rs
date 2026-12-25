# Untextured opaque unlit GPU fragment specialization

The built-in clustered shader handles all physical material features. Its generic unlit branch previously ran after screen derivatives, five texture-coordinate transforms, and samples of all five material maps, including dummy textures for missing slots. This is an opportunity to reduce the per-fragment work for a common unlit instanced workload without changing the rendered scene or API.

## Conservative eligibility and ordering

An existing opaque triangle batch can select the specialized fragment entry point only when every draw in its original group has:

- the effective built-in `Unlit` shading model;
- no authored alpha cutoff, alpha blending or optical transmission;
- all five material texture identity keys equal to zero;
- opaque tint and ordinary packed cutoff zero, and no packed material flags beyond unlit, double-sided and the existing receive-shadow opt-out.

An explicit `MASK(0)` differs from ordinary Opaque despite their shared packed cutoff value. It is excluded using the authored material, not the packed value alone. The proof is folded over the existing original group. A mixed eligible/ineligible group stays generic in its entirety: no additional key, splitting, regrouping, draw reordering, increased draw count, or change to strict equal-depth ties. Line, point, styled, transparent, custom, selection and shadow passes select their existing pipelines.

The two new pipeline variants (culled and double-sided) reuse the original vertex stage, draw/material/morph buffers and binding layout, color and depth formats, strict `Less` depth comparison, depth writes, MSAA, and HDR/composite/graph path. The fragment reads only the base-color material row (one data-texture texel in Tier 1) and the existing interpolated vertex color. The white fallback base texture is exactly unit RGBA, so the original color multiplication reduces to tint times vertex color. The fragment retains the generic Opaque(0) negative-alpha discard: native vertex color streams accept finite signed components. It emits alpha one just as the old generic opaque unlit branch. No material layout, vertex attribute, interstage output or public SDK field has changed.

## Test-first evidence

The exact baseline was R43 main `5eb7081541b8d589fe745fd1b38f6885406d786a`, tree `8e440065f792c6385f143c05fa6bf936a80a38f3`. Test-only commit `5bb0c5bbd5dbb1d0ade440dcb4fad682c32835fc` introduced the private native observer and selector, and the shader resource-closure witness before the product change. The baseline had no specialized draws; actual Naga inspection on both tiers showed 25 active generic fragment globals. Both expected-red tests completed their positive controls, then failed at the missing-specialization assertion (native 21 target rows, shader two tiers). This is a performance opportunity, not an old image-correctness defect.

The corrected native test ran on actual **software Vulkan**, llvmpipe (Mesa 25.0.7-2+deb13u1, LLVM 19.1.7), using Full 1×, Full 4× MSAA and forced downlevel 1×. In each mode it compared complete 81×63 resolved RGBA output and full submission/cache statistics on the same device, forcing the unchanged generic pipeline only through a test-only selector. All 19 cases per mode passed: 21 target rows selected the expected fast draw count, 36 fallback rows remained generic, and all 57 color/stat comparisons were exact. Positive probes cover strict equal-depth and farther-geometry occlusion, signed varying and constant negative vertex alpha, mirrored culling, morph plus skin, actual near clipping, selection and shadow pass, mixed lit/explicit MASK(0)/extra packed flags, every mapped slot independently, MASK, blend and transmission. Depth is observed through the occlusion/color witness, not a GPU depth-array readback assertion. The test also checks the actual adapter backend/type and that warmed cache upload counts are zero. No physical-GPU or cross-engine pixel parity claim follows from this native test.

Actual Naga IR analysis reports 25→1 active fragment globals on both tiers. Counting expressions in the selected entry and its transitive call graph (not dynamic hardware invocations), generic `fs_main` has six derivative expressions and 18 image-sample expressions; the new entry has zero of both. Tier 1 additionally goes from 21 image-load expressions to one for the base color; Full uses one storage global rather than sampled maps. The independent IR traversal probe covers nested block/branch/switch/loop calls and excludes an unreachable helper. Naga’s emitted GLSL may still contain unreachable helper text, so scanning the whole emitted string for a derivative is not a sound selected-entry criterion. Both tiers validate and the ES 3.00 lowering inventory retains its original 19 entries plus the new one.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike -- --nocapture --test-threads=1
# Set WGPU_BACKEND=vulkan and the actual installed software Vulkan ICD as appropriate.
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r44_unlit_tests::r44_unlit_opaque_specialization_preserves_exact_images_and_batches \
  -- --exact --ignored --nocapture --test-threads=1
```

Timing must be measured independently on matched, quality-equivalent, actually submitted workloads with warmed queues and identical output. Removing reachable operations is not evidence of a particular frame-time or GPU speedup; driver, vertex processing, additional passes, software adapter and initialization costs may dominate. The paired browser comparison is a separate gate, not a claim in this native correctness receipt.
