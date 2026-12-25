# R42 reflected skeletal tangent handedness — actual guarded native baseline

The two original, unchanged GitHub Actions artifacts below are preserved once. This records an actual controlled defect in the test-only common source, before the product correction, not a corrected build or a new renderer run during this audit.

- Accepted R41 source: `af0a66214dbf975bb8ef6104b16689741ac92ee1`.
- Test-only R42 common source `3a8b5d6b5b1d90404e927c8458432b07c508cd1a` (tree `beb35e3a445bb71d76314e043018ab9ed35c9475`), direct evidence parent `8c53f92d245a8897a5bc6bcb58c927fa9e08a864`, which descends directly from the accepted R41 source.
- Workflow-only helper `a11d764a2c85fb0bbb38e00be58eedec52e7baa1` (tree `fc410b29c4ae5a79132c228da13ccb2442aa8f6c`), actual run [51733787538](https://github.com/OnourImpram/tria-rs/actions/runs/51733787538). Both wrappers completed successfully because their original strict owner classifier verified the intended failing test, not because the Cargo tests passed.

| Actual lane | Actual job / artifact | ZIP bytes | SHA-256 | Exact red / positive / compatibility |
|---|---|---:|---|---:|
| CPU | [159928632447](https://github.com/OnourImpram/tria-rs/actions/runs/51733787538/job/159928632447) / 17827787673 | 13623 | `438842e8c78e352b5117c71e4e46dcfded1415bfd0c3a49e5e83d1bed84ca5fe` | 16 / 38 / 2 |
| GPU | [159928632685](https://github.com/OnourImpram/tria-rs/actions/runs/51733787538/job/159928632685) / 17828128986 | 16233 | `66afd7f539d1d154307aef33cd078a3bc6a786dc0fedde8efe8366eb09493bb1` | 48 / 114 / 6 |

Both original Cargo exits are 101, precisely the intended named terminal assertion after every control, with `confirmed_guarded_red`. All 16 CPU / 48 GPU witness images cover exactly 1,024 pixels; they exactly match an independent legacy-handed image and differ from the desired independently baked image on all 1,024 covered pixels. The real named geometry controls include two opposed source-matrix parities blending to a negative orientation and the separate positive mixed-parity identity. Model-only reflection, double reflection, inactive/rest/no-map/signed-zero/absent controls remain exact. CPU additionally compared complete depth, pixel picks and requested workers 1/4. The four observed mirrored pose types and two hands, Normal/PBR appearance, per-mode controls and adapter evidence are stored in the raw logs and exact classifier receipts. For one reflected X +hand row, CPU and all three Vulkan modes reported Normal actual [127,37,218,255] versus desired [127,218,218,255]; directional PBR actual [29,29,29,255] versus desired [168,168,168,255].

The native GPU jobs ran real llvmpipe (LLVM 20.1.2, Mesa 25.2.8) software Vulkan, actual full 1x, full 4x MSAA, and WebGl2Downlevel 1x, HDR Rgba16Float. These are independent same-backend oracle comparisons, **not** a physical GPU/WebGL browser claim or mathematical guarantee for arbitrary skinning. The finite ordinary signed XY permutation fixture holds +Z normal unchanged and uses double-sided rendering. It proves authored tangent hand of the actual weighted blend, not reflection culling, nonuniform reflected normal inverse transpose, varying pose interpolation, custom shaders, unsupported degenerate/extreme matrices, performance or cross-backend byte identity. Original artifact raw logs record full-image comparison counts and center samples, not raw PNG images.

Independent offline audit: both exact provider lengths and hashes, ZIP regular portable members and CRC, all original 8/11 SHA-256 manifest members, identical recorded source lineage, and all 77 exact pinned files against the local Git common tree/accepted-source diff. The exact original Python owner guard was replayed on both archived raw logs and actual exits, reproducing the original receipt **byte-for-byte**:
- CPU: raw log `aa5d061b1e08d5ef75a2870cce8ea6c3afbe70cf09a4e4a3817d4cfe7c45289e`, original receipt `7b6a63c2767000c6afed96864df3539a450764905400c1de731cd8a13e12ab7c`.
- GPU: raw log `81ec6d33b669684ca68060f761c4a68f76ab7adf527a1e3c605dc123ea5cf352`, original receipt `857493816cc55d88de0d3ca7544e34bc7c2405334818af1fc36a87a5bb28ab70`.

The audit itself executes no renderer. With an exact source history containing the common source and its evidence/accepted parents:
```sh
python3 -B docs/evidence/r42-skin-tangent-native-baseline/audit.py   /path/to/source-with-exact-common-git-history   docs/evidence/r42-skin-tangent-native-baseline
```
The exact unchanged guard source from the common checkout must be available at `scripts/verify-r42-skin-tangent-handedness.py`. The command returns the complete independent JSON receipt (archived as `independent-audit.json`).
