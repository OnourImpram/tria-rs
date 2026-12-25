# R42 reflected skeletal tangent handedness — actual corrected native verification

These are both original, unchanged actual hosted renderer artifacts after the bounded correction and actual formatting. Both native jobs passed their complete strict scopes. The corresponding original guarded-red receipts are preserved separately in [the baseline evidence](../r42-skin-tangent-native-baseline/README.md). The common original test and independent guard retain their assertions; normalization only formatted the Rust fixture.

- Exact normalized tested source `b22349b6b7ebc1eccd8b2c56a3c695fff0964f9e`, tree `3eb4b16c448f11515ce714fec7aed9f95cfeda85`; direct product parent `4ebf794943e9264361b0d315de9578185a9e42a3`.
- Workflow-only helper `c1ee4c87b354913fa6ba33f2c76a66787fd9bd8d`, tree `4aa8c101e7eb81d594f8056ad05f5bf2f6c8f5aa`, actual run [51735014739](https://github.com/OnourImpram/tria-rs/actions/runs/51735014739).
- Test-first common source `3a8b5d6b5b1d90404e927c8458432b07c508cd1a`, accepted R41 ancestor `af0a66214dbf975bb8ef6104b16689741ac92ee1`.
- Actual product repair changes only live meaningful authored tangent handedness for a safely normalizable tangent with an ordinary finite orientation-reversing active affine skin blend, composing with existing model parity. It uses the determinant of the represented blend, preserving the previous normal, position, tangent XYZ, stream, varying and model paths. The exact private CPU eligibility test covers signed zero storage bits, near-singular/nonfinite orientation, active versus inactive projective source, non-exact normalized weight sum and unsafe tangent magnitude. No new shader layout/interface.

| Actual lane | Actual job / artifact | Original ZIP bytes | SHA-256 | Witness / positive / compat | Complete strict commands |
|---|---|---:|---|---:|---:|
| CPU | [159932537465](https://github.com/OnourImpram/tria-rs/actions/runs/51735014739/job/159932537465) / 17829235249 | 40147 | `e97be6144788265d2148887fc6abd3b52dc906c40667ca99b5aade49265d1d55` | 16 / 38 / 2 | 18/18 |
| GPU | [159932537884](https://github.com/OnourImpram/tria-rs/actions/runs/51735014739/job/159932537884) / 17829325005 | 49073 | `7a6ae34681064f2110650626abca0bdc1d2a5d0c96f970174392a62922d3d49b` | 48 / 114 / 6 | 20/20 |

Both native test commands returned 0 and the exact independent original classifier reports `confirmed_no_gap`: all 16 CPU and 48 native Vulkan witness images match their independently baked desired counterpart on every covered pixel, with legacy-image difference remaining 1,024 pixels. All 38/114 positive rows, 2/6 compatibility rows, and independently generated desired/legacy reference rows are recorded unchanged from the original actual baseline with the same original controls. For example, the reflected X +hand case now reports Normal [127,218,218,255] and directional PBR [168,168,168,255], instead of prior [127,37,218,255] and [29,29,29,255]. The mixed parity blend, combined model+skin reflection, inactive/rest controls, both nonzero hands, no-map/zero scale, signed zero and absent attributes remain fully guarded. CPU includes full depth, pixel picks and requested 1/4-worker exact comparisons; GPU tests use all three genuine software Vulkan modes, llvmpipe LLVM20.1.2 Mesa25.2.8, Full1x, Full4x, WebGl2Downlevel1x, HDR Rgba16Float.

The strict actual renderer scopes additionally passed:
- Full core render lib 102/0/0; exact previous 101 named tests plus one new private CPU eligibility test.
- Native GPU lib 47/0/17 (the prior 46/16 plus R42 independent Hi-Z pure/ignored product test names, actual Hi-Z ignored execution is separately owned).
- Original R41 positive nonuniform live normals: 4 CPU / 12 GPU witness and 18 / 54 positive rows, unchanged observed receipts.
- R36 original model parity 8/24 witnesses, 18/54 controls; signed-zero and absent visual 6/18. R38 bound/degenerate tangent 9/27 and R40 orthographic ordering 6/12 witness +16/42 positive unchanged original independent observed owner rows. R15/R23/picking/small-morph/tangent-morph/unpaired/active-skin sorting/dual UV exact old controls retained (see full strict receipt).
- Actual Naga and ES300 shader tests 7 passed, 6 WGSL validations, 19 composed Tier1 ES300 validations, 9 private locations / 25 components, perspective-center source tangent unchanged. The only 5 of 26 observed shader markers differing from R41 are intentional PBR source/compiled-code sizes with same resource counts/interface.
- Both strict all-target/all-feature Clippy and formatting commands passed; no native skipped-adapter success is claimed.

Exact shader marker deltas:
- `[WGSL OK] clustered_pbr_v5.wgsl (52193 bytes)` → `[WGSL OK] clustered_pbr_v5.wgsl (53695 bytes)`.
- `[TIER1 ES300 OK] pbr_tier1::vs_main (ubos=1, tex=4, storage=0, glsl=29325 B)` → `[TIER1 ES300 OK] pbr_tier1::vs_main (ubos=1, tex=4, storage=0, glsl=30888 B)`.
- `[TIER1 ES300 OK] pbr_tier1::fs_main (ubos=3, tex=12, storage=0, glsl=54780 B)` → `[TIER1 ES300 OK] pbr_tier1::fs_main (ubos=3, tex=12, storage=0, glsl=55630 B)`.
- `[TIER1 ES300 OK] pbr_tier1::fs_selection (ubos=0, tex=2, storage=0, glsl=21489 B)` → `[TIER1 ES300 OK] pbr_tier1::fs_selection (ubos=0, tex=2, storage=0, glsl=22339 B)`.
- `[TIER1 ES300 OK] pbr_tier1::fs_primitive (ubos=0, tex=1, storage=0, glsl=21408 B)` → `[TIER1 ES300 OK] pbr_tier1::fs_primitive (ubos=0, tex=1, storage=0, glsl=22258 B)`.

Independent offline verification checked exact original ZIP/provider lengths and SHA-256, 49/48 CPU and 56/55 GPU members/manifest entries, CRC and portable member paths, all 107 exact changed-source Git path pins, helper-only Git lineage and exact wrapper. Four owner guard replays per lane (R42/R41/R40/R36) reproduce each original archived strict receipt byte-for-byte. The exact original embedded full Python regression guard was also replayed from the verified hosted wrapper against the raw logs; its stdout and JSON match the original archived bytes. This is an independent record audit, not a new Cargo or renderer execution. The exact raw logs provide same-backend full-image comparison counts and sample centers rather than a raw image/PNG archive. Equality of prior numeric rows here is an observed same-software-adapter result, not universal cross-run image-byte equivalence.

With both original baseline and corrected directories, a source history containing the tested/helper/common objects, and the exact hashed validation wrapper:
```sh
python3 -B docs/evidence/r42-skin-tangent-native-corrected/audit.py   /path/to/source-with-exact-git-history   docs/evidence/r42-skin-tangent-native-corrected   docs/evidence/r42-skin-tangent-native-baseline   docs/evidence/r42-skin-tangent-native-corrected/renderer-validation.sh
```
The complete independent output is archived as `independent-audit.json`.

Scope: finite ordinary signed XY permutation blend, authored normal-map tangent sign and positive controls, double-sided images independent of reflected culling. No claims about reflected nonuniform normal inverse transpose, singular/projective or extreme/variable orientation skin transforms, physical GPU, arbitrary WebGL browser or relative rendering performance. This scoped native verification alone is not the complete release platform gate.
