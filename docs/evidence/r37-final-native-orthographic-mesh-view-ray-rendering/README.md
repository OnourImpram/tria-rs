# R37 exact final native named renderer replay

Actual exact bound source: `ad9391c249681ae1e474d73f525ccce0743fa429`, tree `4f368c6d51dc3984a185db03366bf5dfb9e7c2e6`. The temporary helper `ce3b425afe45c47377d62084de51203dddb4ac3b` (tree `dad8995f96b2c87fe69534426bdf8e68068f4a2f`) differs only by the named native workflow and a branch-specific generic CI exclusion. It detached to the exact final bound source, checked the clean tracked worktree and all 26 source/fixture path blob and SHA-256 pins, then performed the actual tests. It was not a product source variant.

- [Actual GitHub workflow run](https://github.com/OnourImpram/tria-rs/actions/runs/51686177770), job 159773193339: **success**. All 16 named runtime commands exited zero.
- Original uploaded ZIP artifact 17808408896, 58,814 bytes, SHA-256 `a7c1fe537f867984af83242ccc5728dcf103fb2863b379f4a25b64c4eac8388b`. The original ZIP, not repacked contents, is preserved here once. Independent archive CRC, safe paths, 55/55 SHA-256 manifest entries and 56-member inventory passed.
- Actual Rust 1.101.0 (LLVM 23.1.8); Ubuntu hosted x86_64; actual Vulkan CPU llvmpipe (Mesa 25.2.8, LLVM 20.1.2) across WebGpuFull 1×, WebGpuFull 4×, and WebGl2Downlevel 1× using HDR Rgba16Float. Explicit software ICD; no adapter skip. These are native software Vulkan results, not physical GPU or browser claims.

## Exact actual named runtime inventory

| Guard | Verified result |
|---|---|
| R37 standard separately represented orthographic mesh view direction | CPU 15 witnesses / 43 controls / 3 references; GPU 45 / 129 / 9, actual three adapter modes, all desired-reference and old-reference separation assertions passed |
| R36 mirrored tangent handedness | CPU 8 witnesses / 18 controls; GPU 24 / 54, all exact same-backend references |
| R36 zero/absent tangent hand | CPU 6 controls; GPU 18, all exact |
| R34 raw orthographic isotropic splat zoom | CPU 3 witnesses / 9 controls; GPU 9 / 27; four independent reference rows |
| R34 finite orthographic math/footprint boundary | one math, two CPU, six GPU controls |
| R30 projected splat/raw MASK depth and cache interaction | two CPU, six GPU exact controls and three actual adapters |
| R35 textured CPU billboard pixel centers | 26 witnesses, 14 textured controls, two procedural and two zero-size controls; exterior pixel difference sum zero |
| Named libraries | CPU 96 passed (seven specifically guarded names); GPU 43 passed, 15 ignored (three specifically guarded names). The separate explicitly selected ignored adapter tests above did run. |

The original particle, mirrored-tangent and orthographic-view Python classifier bytes were checked against the helper's pinned hashes. Five independent full classifier replays from the raw logs produced the same JSON bytes as the archived receipts. The exact helper wrapper was independently replayed with no renderer execution: both receipts and its output matched byte-for-byte, all nine final markers were present. Wrapper receipt SHA-256 `f0424e0a7e000e7d8f6828979556265fe073ecd00ced802fb1f278eea5d86377`.

Independent audit extracted 512 actual runtime marker lines from the original ZIP. All were identical to the actual hosted log, including all **263** prior final R36 numeric/semantic marker lines and **249** corrected scoped R37 orthographic-view marker lines. Earlier zoom, boundary, projected-depth/cache, particle, mirrored and zero-hand recorded structured receipts, and R37 scoped primary CPU/GPU receipts, were exactly preserved. This does not assert unrecorded whole-image bytes were identical across runs. Same-backend full-image and geometry comparisons are strict within each recorded test.

The scoped R37 correction's original wrapper failed only formatting, which was corrected in the exact final source; that distinct original and previous guarded-red originals are already archived in `../r37-orthographic-mesh-view-ray-corrected/` and `../r37-guarded-native-baselines/`. Prior final R36 native evidence is in `../r36-final-native-mirrored-tangent-rendering/`. No additional runtime or candidate/ref modification was performed for this evidence-only archive.

## Scope limitations

The measured result is native CPU plus software Vulkan exact fixture behavior and prior guarded controls, not a universal CPU/GPU or browser pixel-parity claim, physical GPU coverage, arbitrary projection/optical/fog/culling/skinning correctness, or performance comparison. Integrated platform, browser and distribution gates are separate.
