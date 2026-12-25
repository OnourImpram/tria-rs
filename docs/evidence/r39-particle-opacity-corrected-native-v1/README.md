# R39 particle opacity corrected native v1

This is the original actual native correction run on exact integrated source,
preserved without relabeling the GPU wrapper failure. The narrow two-comparison
particle shader correction passed actual runtime and strict Clippy. The GPU
job failed only on emitted Rust formatting, affecting two independent test
locations. The exact formatted source and release-wide verification are
separate.

- Source `8ca60d5a7e43a9c95836d947854c91bd7502d228`, tree `f8707737bd96012dafbcadcb52ab1fd351e33e47`, parent
  `258a56d7ad69765b8b188646ea9910d7703a5a38`.
- Workflow-only helper `c66e5abb52cbdc55a22a7fe88e4ab3e3e6c0232e`, tree `b9b00f0dc1621550da0a4669321b7190a627efc8`.
- Sole actual [run 51701734646](https://github.com/OnourImpram/tria-rs/actions/runs/51701734646).
- CPU [job 159824517838](https://github.com/OnourImpram/tria-rs/actions/runs/51701734646/job/159824517838)
  success; artifact 17815104401, original ZIP 22670 bytes SHA-256
  `d407eb4d9545f4f0d85fa6f1163cb0e719a5f1b4a645fd1391d3aa4b9ed7c526`.
- GPU [job 159824518222](https://github.com/OnourImpram/tria-rs/actions/runs/51701734646/job/159824518222)
  failure (format only); artifact 17815134329, original ZIP 25971
  bytes SHA-256 `5a819a42a7c17eb51b958f1ac7a542548f0138a9799b4f198827ba039a610a72`.

## Actual exits and numeric oracles

| Command | Exit |
|---|---:|
| CPU R39 exact named particle test | 0 |
| CPU render lib (97 passed) | 0 |
| R35 exact particle coverage test | 0 |
| Strict renderer Clippy | 0 |
| Renderer rustfmt | 0 |
| GPU R39 exact named particle test | 0 |
| GPU lib (44 passed, 15 ignored, new device-loss ordering named control passed) | 0 |
| Shader ES300 (7 actual tests, six live WGSL, 19 Tier1 ES300 entries including both particle stages) | 0 |
| Strict GPU Clippy | 0 |
| GPU rustfmt (two emitted hunks) | **1** |

CPU full primary 5 witnesses +34 controls and its entire 40 structured
marker inventory remain exact to the original CPU baseline. The original
R35 strict classifier independently verifies 26 textured witnesses,14
textured controls, two procedural and two zero-size controls, zero exterior
pixel differences. GPU original owner strict classifier passes all 15
witnesses and 102 controls in three independently verified actual software
Vulkan modes (Full1×, Full4× MSAA, Tier1/downlevel1×). Previously blank
textured fades and composed sprite-factor cases now match entire same-backend
independent reference images (256 nonblank covered pixels). Procedural
center comparisons now match exactly. References preserve alpha red6 and
additive red187; CPU red188 is not asserted identical to GPU.

Of the 102 GPU compatibility rows, 84 are marker-identical to the original
guarded baseline. The other 18 rows change **only** coverage: procedural
above-floor 61→161; ordinary and behind-high 185→193, for both blend modes
and all three sample/tier modes. The center/radial probes, opaque-front,
behind image equality, zero/below/exact-floor amplified guards all remain
exactly as specified. This is the expected restoration of previously
discarded low-opacity procedural skirts, not a broad claim of bitwise
unchanged images. Original 15→0 failing witness count. No new shader
interface or color interpolation change. No universal GPU/CPU image or
physical hardware performance claim.

## Original GPU format failure

The original GPU rustfmt output, preserved in the original ZIP
(`fmt-gpu.log`, SHA-256 `23991de0d1a2260a71c223eceb9bd99a2ff3686e7073b98c16c67db4a23e490a`),
has exactly two hunks:
- `crates/tria-wgpu/src/gpu.rs:2118`: multiline independent WebGPU fault
  test assertion (owned separately).
- `crates/tria-wgpu/tests/r39_particle_low_opacity.rs:224`: replace only
  the five-line `if self.depth.is_some()` expression with
  `if self.depth.is_some() { "exact" } else { "na" }`.

The owner-specific fixture-only formatted object `87e1ce5dba683be797470a2e73af3faf7d7472d8` tree
`c5b899d26d6ad79c0165f10068995e0e69b51529`, direct original source, is independently verified as
whitespace-only (+1/-5, old fixture blob 589025f… → 86d186d…).
The production shader and original test assertions/guard are untouched by
this formatter hunk. No actual runtime is claimed on that isolated
formatter object yet.

## Independent archive replay

Both original ZIPs were transferred once, and their provider lengths and
SHA-256, CRC, all portable regular unique paths and all inner manifest
hashes were independently verified (CPU21 files/20 hashes; GPU23/22).
Both bind exact 53 cumulative mode/blob/byte/SHA pins and exact original
helper/source/tree. The same unchanged owner guard replays byte-identical
primary receipts for both backends. CPU40 and GPU121 raw structured rows
match the independently retrieved hosted logs exactly. The old R35 guard
is independently replayed from its previously verified exact bytes.

Primary receipt SHA-256 CPU `976594885eb8bfa54886cfabd87a22ee0efdf7d141dfc542dfbbfb6628a9aa94`, GPU
`eec81817114ae277618ec831fb39bebceff5dff50429dc154d8df58e31ebe3d4`. The original corrected runtime is
affirmed; the original GPU job conclusion remains failure because of format.
The guarded native baseline originals are separately preserved in
`../r39-particle-opacity-guarded-native-baselines/`.

```sh
python3 independent-raw-audit.py r39-render-cpu-corrected-v1.zip 22670 d407eb4d9545f4f0d85fa6f1163cb0e719a5f1b4a645fd1391d3aa4b9ed7c526 cpu < independent-audit-spec.json
python3 independent-raw-audit.py r39-render-gpu-corrected-v1.zip 25971 5a819a42a7c17eb51b958f1ac7a542548f0138a9799b4f198827ba039a610a72 gpu < independent-audit-spec.json
```

No additional renderer runs are performed by this independent replay.
