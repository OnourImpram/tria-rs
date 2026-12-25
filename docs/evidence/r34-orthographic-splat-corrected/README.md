# R34 corrected raw isotropic orthographic splats: actual runtime and formatter receipt

The original scoped correction passed every runtime command and both strict Clippy commands. Its overall workflow conclusion was **failure**, exclusively on the two formatting commands, not rendering or numerical assertions.

- Actual executed source `1aa9278aa22c95e720733ce6fd047af58c00b614`, tree `8b808f24ac1e594e78419c4c2a8de592d80e1396`.
- [Run 51655254599, job 159670919209](https://github.com/OnourImpram/tria-rs/actions/runs/51655254599/job/159670919209). Artifact 17796274145, 24,509 bytes, SHA-256 `b1b28c9f631bb42f1f0d885351e807f51b50a3e0e60cad25fe036450d6205232`.
- Exact formatter-only child `17ad07c5f9630c16db6c1b827ee49a7a9f583802`, tree `621aff26d0ea858ba1e2cc0f1ae7052a47a41579`. Eight unique emitted whitespace-only hunks (raster repeated in both manifests applied once). Normalized tokens identical; no production behavior or test assertion delta. Final integrated strict formatting/runtime gates required.

## Observed correction

| Actual command scope | Original result |
| --- | --- |
| Original exact CPU zoom fixture | RC0, 3 corrected witnesses, 9 exact positives, 1 reference |
| Original exact software Vulkan zoom fixture | RC0, 9 corrected witnesses, 27 exact positives, 3 refs/adapters |
| Camera/finite candidate mathematical boundary test | RC0, all canonical, unit, flipped, perspective, custom, combined-only, jitter and finite overflow/lowpass checks |
| Actual CPU / software Vulkan boundary images | RC0, 2 CPU and 6 GPU rows; extreme determinant overflow retains exact finite legacy footprint, flipped zoom matches expanded reference |
| Existing renderer core lib / GPU lib | RC0, 92 CPU tests and 42 regular GPU tests, 15 adapter-ignored lib tests (actual named adapter tests run separately) |
| Prior R30 preprojected EWA + MASK CPU/GPU | RC0, 2 CPU and 6 actual GPU cross-feature rows, 3 adapters |
| Strict renderer / GPU Clippy all targets/features | RC0 both |
| Renderer and GPU formatter | **RC1** both, eight unique actually emitted whitespace-only hunks |

The original guarded-red CPU and real software-Vulkan baseline archives are preserved separately in [common native baselines](../r34-guarded-native-baselines/). In the corrected original zoom fixture, all 36 previous positive control rows, four reference rows and three actual adapter rows exactly match the earlier real guarded-red output. All 12 original witnesses change only by the expected reference difference becoming zero, old-wide difference becoming positive, coverage matching the expanded reference, and probes matching the same-backend reference. CPU uniform zoom covers 2,088 vs previous 540; asymmetric X-only covers 1,072 vs previous 540. Actual software Vulkan uniform 2,016 vs previous 508; asymmetric X 1,052 vs previous 508 in each actual mode. The distinctive x probe red87, and the uniform y probe red87 versus X-only y black, now match the projected and scaled-world references. CPU depth remains exact; GPU output/occluder controls exact, no GPU depth-array claim.

Actual boundary controls: finite nonrepresentable scaled determinant fallback CPU coverage540 and GPU508 per mode; flipped standard-ortho zoom CPU2088/GPU2016, all exact same-backend images and CPU depth. Shared camera helper only recognizes separate canonical standard RH orthographic scales; unit/identity/combined-only/custom/perspective and jitter scale semantics retained. Existing isotropic fallback only, no full anisotropy, affine model covariance or KHR compliance implication.

Actual software Vulkan adapter: llvmpipe CPU (LLVM 20.1.2, Mesa 25.2.8-0ubuntu0.24.04.5), Rgba16Float Full1x/4x and downlevel1x, all strict original and boundary modes. Prior actual projected R30 cross-feature marker rows match prior same-driver evidence exactly.

Original ZIP verified byte-for-byte, CRC, 37 safe unique members and all 36 manifest hashes. All 80 diagnostic marker lines match actual hosted output in sequence. Independent offline replay of the exact original archive guard returns RC1 exclusively for the two fmt failures, byte-identical original guard output and both classification/receipt JSON. All numerical guards completed successfully. This parser replay is not an extra renderer execution.

Scope: native CPU and the above actual software Vulkan adapter; complete image comparisons occur in unchanged Rust tests, archive is logs/receipts rather than raw image files. No broad GPU/browser/physical hardware, performance, arbitrary projection or numerical validity claim. Final fresh integrated strict fmt, Clippy and exact named runtime/source must still pass.
