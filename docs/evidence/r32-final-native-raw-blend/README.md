# R32 bound native raw BLEND named evidence

Actual successful exact final native witness, separate from the full mandatory aggregate platform/distribution run.

- Tested source `192e8e306df2a4d963b7bf609ad126c648b54b9c`, tree `16434b943721271697573126157a31fe11f302b4`.
- Workflow-only helper `0138cc10ab99b62ec05b26c5b377c0914317639c`, detached exact source verified, clean tracked workspace and five renderer source/fixture pins.
- [Actual run 51639398181, job 159618090796](https://github.com/OnourImpram/tria-rs/actions/runs/51639398181/job/159618090796), original conclusion **success**. Original artifact 17789976368, 7,340 bytes, SHA-256 `7e19e69be48ca6c59d0a0a895301285d60f99353dbf7c8e0ed9231d8cf338b11`.

All three named tests executed and passed (each 1 passed, 0 failed, 0 ignored, command RC0):

| Test | Actual exact witness |
| --- | --- |
| cpu_raw_blend_depth_and_order | 2 control, 8 depth, 4 order rows |
| gpu_raw_blend_depth_and_order | 6 control, 24 depth, 12 order rows across Full1x, Full4x MSAA, Tier1 1x |
| gpu_raw_blend_original_buffer_reused_across_mask | 3 exact cache lifecycle rows across same modes |

Actual GPU and cache adapter markers verify software Vulkan **CPU device** llvmpipe (LLVM 20.1.2, Mesa 25.2.8-0ubuntu0.24.04.5), Rgba16Float. Native CPU line overlap 49, point 1. Actual software Vulkan line overlap 48, 49, 48 per mode, point 1. Alpha zero invisible and no depth write for either topology; all four BLEND alpha depth controls exact, opaque/MASK blocker controls exact. Near/far compositing and reversed insertion match same-backend references with zero full-image difference; CPU center [188,0,137,255], software Vulkan [187,0,137,255]. Cache opaque=1, blend=0, mask=1, blend_again=0, mask_again=0, retired=0, exact_rgba=true.

The original ZIP is preserved byte-for-byte. Its nine unique portable members have verified CRC and individual SHA-256/length recorded in the independent manifest. All 65 diagnostic marker lines (14 CPU, 45 GPU, 6 cache including adapter rows) match the corresponding actual hosted stdout and the original scoped actual run on the same driver version, in sequence. Independent replay of the exact immutable archive log guard returns RC0 with byte-identical guard stdout and receipt/status JSON; this is parser-only, **not an additional renderer run**.

Earlier scoped expected-red and corrected receipts remain separate in `../r32-guarded-baselines/` and `../r32-raw-blend-corrected/`. The first scoped corrected runtime was successful but its original wrapper failed on selected-fixture/format, then the follow-up wrapper failed on a multiline classifier despite all command successes. This exact final named run is the subsequent genuinely successful original workflow on bound source. No change to that source or production branch is made by adding this evidence.

Scope: native CPU and the actual software Vulkan adapter above; no physical GPU, browser, general performance/parity or release-wide certification claim. Image comparisons occur inside the unchanged Rust tests; the archive contains logs, not PNG/raw image files. The full seven mandatory release checks are tracked independently.
