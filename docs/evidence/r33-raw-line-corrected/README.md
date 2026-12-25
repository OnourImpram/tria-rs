# R33 CPU raw line correction: actual runtime and formatter receipt

The original scoped correction runtime passed, but its overall workflow conclusion was **failure**, exclusively for three test-only formatter hunks. Do not represent it as a completely green original workflow.

- Actual executed source `06618767cbcc3cb5c09977358f9e8bd9d27c7330`, tree `242fd36dc57f296761f0ee593ebfe3e9ebfee8f9`.
- [Run 51646429399, job 159641415906](https://github.com/OnourImpram/tria-rs/actions/runs/51646429399/job/159641415906), original artifact 17793256775, **22,626 bytes**, SHA-256 `e2fdfc61397c5bb926f695ac0921489616d4e366a7dc476f898c9f42ba440570`.
- Exact formatter-only child `01ca3f60a5ae87209398a923abc2514835d07e98`, tree `a3ca70da227e6853ad7623eca182a9826bc7e154`, production raster blob unchanged `ab9dbda84aaf2881b988303cfbf5882abadb5318`. Three emitted rustfmt hunks applied only to the two tests. Normalized tokens identical (trailing call comma removal only). No additional runtime or formatter execution in this child. Strict integrated gates remain required.

## Observed results

| Actual command | Result |
| --- | --- |
| Corrected baseline fixture unchanged, 24 target / 36 control rows | RC0, all 24 now exact and every positive control identical to guarded red baseline |
| Independent seven varying cases × three policies × two directions | RC0, 42 exact full-image, depth and worker-budget comparisons |
| Native renderer lib + R26 line depth + R29 raw MASK | RC0, 92 + 2 + 2 tests, 28 MASK marker rows |
| R31 native CPU cross-feature PLY+MASK test | RC0, 2 exact rows |
| R32 prior exact CPU, actual software Vulkan color/depth/order and cache | CPU RC0 (14 markers), actual Vulkan RC0 (45 markers), cache RC0 (6 markers) |
| Strict renderer Clippy all targets/features | RC0 |
| Renderer formatter | **RC1**, three test-only hunks; original guard ended nonzero at final RC check |

The complete corrected baseline actual red is retained separately in [common guarded baselines](../r33-guarded-baselines/) alongside the initial inconclusive Opaque fixture. For the 24 target rows the only diagnostic difference after correction is pixel_diff 1→0 and actual red matching the reference 225→188 for one segment, 248→225 for two authored segments. All coverage, depth and worker-budget markers unchanged. Every one of the 36 prior positives is byte-identical in sequence. New cases include nearest represented sample, spatial/depth/RGBA ties, valid zero alpha, unequal-W perspective (probe [144,104,0,255]) and exact near-only clip ([137,137,0,255]), all across three policies and both endpoint directions.

R32 prior native software Vulkan controls run on actual llvmpipe CPU Vulkan, Mesa 25.2.8-0ubuntu0.24.04.5, Rgba16Float, Full1x, Full4x MSAA and downlevel1x. All 65 R32 marker rows match the earlier actual bound R32 named evidence on the same driver version. Production GPU code unchanged.

The original ZIP is preserved once, verified byte-for-byte, CRC and 36 unique portable members/35 SHA-256 manifest entries. All 198 diagnostic marker lines in their command scopes independently match the hosted stdout. Independent offline replay of both original subguards returned 0; original final summary guard returned 1 exclusively for fmt=1. All three guard logs plus receipt/status JSON bytes are identical to archive originals. No extra renderer execution was made.

Scope: exact native CPU correction and prior named actual **software Vulkan** controls, not physical GPU or browser coverage parity, arbitrary reversed float-boundary equivalence, broader nonfinite robustness, FPS/performance, physical worker count or release certification. Image equality is tested in process; the archive contains logs/receipts, not PNG/raw pixel files. Integrated final strict format and runtime/distribution gates must still pass.
