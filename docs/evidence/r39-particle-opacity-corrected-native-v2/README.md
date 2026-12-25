# R39 strict corrected native v2

This preserves both original actual normalized native renderer lane artifacts.
Unlike corrected v1, both complete hosted wrappers pass, including strict
Clippy and rustfmt. The original v1 formatter-only failure and raw baseline
remain separately preserved.

- Tested source `6da82cb4b7cbe37b0f95c8675deaa59a9547136a` tree `6b65afd1acd86bbd6754f8f2c233e10686e96edd`, parent
  `f505b7ee95f26e082081f240523f6bf0576edef2`, exact normalized integrated source.
- Workflow-only helper `0ce05d08ad512f787b5fac94df902501d4f68327`, tree `b7c7d4974dfff02f3be763b29268fd5e0b3d1099`.
- Actual [run 51702579837](https://github.com/OnourImpram/tria-rs/actions/runs/51702579837).
- CPU [job 159827282162](https://github.com/OnourImpram/tria-rs/actions/runs/51702579837/job/159827282162)
  success. Artifact 17815648740, 26462 bytes, SHA-256 `dddd0f4cc739b2c35b12df2ca51e6ac24dd417fae3be8814ac4af4a724b54bcb`.
- GPU [job 159827282115](https://github.com/OnourImpram/tria-rs/actions/runs/51702579837/job/159827282115)
  success. Artifact 17815912547, 29382 bytes, SHA-256 `a40d3cecf1f79de67551054a5f261f7a49c089347df716b295af271860b40b88`.

## Actual verified runtime and strict gates

All ten command exits are zero. CPU primary five witnesses and 34 controls
pass; CPU render library 97/97, original R35 coverage 26 witness +14
textured +2 procedural +2 zero-size controls with exact zero exterior,
strict renderer Clippy and formatter pass. GPU primary 15 witnesses, 102
controls and three real software Vulkan adapters pass, GPU lib 44 passed
(15 ignored, distinct from explicitly run ignored GPU primary), new
fault-ordering unit control, seven shader tests (six live WGSL, all 19
Tier1 ES300 entries including both particle stages), strict GPU Clippy
and formatter all pass.

All 40 CPU and 121 GPU primary structured rows are exactly identical to
the corresponding original corrected v1 marker rows; the same strict
owner classifier reproduces byte-identical receipts. Baseline-to-correction
GPU changes remain 15 restored witnesses (desired exact textured full
images and procedural centers), 84/102 compatibility marker rows unchanged
and 18 intended procedural coverage-only changes. Above-floor procedural
coverage 61→161; ordinary and behind-high 185→193 for both blends in all
three modes. All exact zero, below, amplified equal-floor, ordinary
analytic probes, opaque-front and behind image guards remain intact.
No cross-run image byte equality or all procedural skirt parity claim.

Actual native software adapter is llvmpipe CPU Vulkan, HDR Rgba16Float,
Full1×, Full4× MSAA, Tier1/downlevel1×. This is not physical GPU or general
CPU/GPU parity, performance, or browser evidence. The isolated v1
format-only correction preserved the original runtime assertions; v2 is the
actual verified normalized source run.

## Independent original archive replay

Both original provider ZIPs were transferred once. Verified original
lengths/SHA-256, CRC, all portable regular unique names, every manifest
entry (CPU21 files/20 hashes; GPU23/22), exact helper/source/tree/parent,
98 cumulative mode/blob/byte/SHA pins, exact owner guard source. Independent
primary JSON receipts reproduced byte-identically and all 161 raw structured
markers match independently retrieved hosted logs. CPU receipt
`976594885eb8bfa54886cfabd87a22ee0efdf7d141dfc542dfbbfb6628a9aa94`, GPU receipt
`eec81817114ae277618ec831fb39bebceff5dff50429dc154d8df58e31ebe3d4`. Old R35 classifier from its original exact
bytes independently replayed PASS. The independent manifest records the
source and both actual exits, markers, receipts and toolchain.

```sh
python3 independent-raw-audit.py r39-render-cpu-corrected-v2.zip 26462 dddd0f4cc739b2c35b12df2ca51e6ac24dd417fae3be8814ac4af4a724b54bcb cpu < independent-audit-spec.json
python3 independent-raw-audit.py r39-render-gpu-corrected-v2.zip 29382 a40d3cecf1f79de67551054a5f261f7a49c089347df716b295af271860b40b88 gpu < independent-audit-spec.json
```

This offline replay does not rerun rendering and does not substitute for the
later exact bound final-source native, fresh package, browser or distribution
gates.
