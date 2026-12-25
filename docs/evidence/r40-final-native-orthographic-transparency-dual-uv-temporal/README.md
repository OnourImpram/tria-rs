# R40 final native named render receipts

This folder preserves the single **original successful** 28-command final native
artifact on exact bound R40. The independent audit replays archived classifiers
and the complete wrapper byte-for-byte; it does not render again and does not
replace mandatory full release, distribution, or browser gates.

- Tested source: `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, tree
  `aebc9276aad0ab4cf0e75bda904a1238936015f0`, detached with clean tracked
  worktree. Direct promotion parent `e64ab0592e6b49aa00ae48e16ab2e315c30fbbb8`,
  tree `909c840b00c7a1ebca2322c3c8d339deb8bf8172`.
- Workflow-only helper: `723e0fb67c3507f14d8af20e12cf408cb2f3d6c4`,
  tree `893f4bf71ecce36bfd93ca63cbda7b3c1c084293`, direct child of the
  tested final source; product and fixture bytes unchanged. Only its workflow
  and exact temporary-branch CI exclusion changed.
- Actual hosted [run 51718614556](https://github.com/OnourImpram/tria-rs/actions/runs/51718614556),
  [job 159879600517](https://github.com/OnourImpram/tria-rs/actions/runs/51718614556/job/159879600517),
  conclusion success. Provider artifact ID 17823045108, original ZIP 108184
  bytes, SHA-256 `54cff88e12e0d4f1b4a702286290005b63b826b6d70bd52c27ef87d5297fbf07`.
- Independent archive CRC and 94 exact manifest hashes for 95 unique regular
  portable file members; all 50 source SHA/Git/mode pins and 28 command exits
  zero. Eleven owner classification receipts, whole composite wrapper stdout,
  final correction JSON and zoom JSON independently reproduced byte-for-byte.
  Final correction receipt SHA-256
  `b4c8319534e856e9f85eacdd107db0c2e8494ef21eea4ceb4e4b733a2732d2a3`.
- Actual native environment: Rust 1.101.0 Linux x86-64, pinned Mesa llvmpipe
  software Vulkan (Mesa 25.2.8, LLVM 20.1.2), Full1×, Full4× MSAA, Tier1/downlevel
  1× as explicitly exercised by named multi-adapter fixtures; Rgba16Float HDR
  where asserted. The separately selected native temporal test requires a full
  HDR advanced pipeline under the same pinned software adapter environment.
  No physical GPU/browser/general parity or performance claim.

## Actual strict named controls

| Gate | Verified actual result |
|---|---|
| R34 orthographic splat and boundaries | CPU3 witnesses +9 controls; GPU9+27; math1/CPU2/GPU6 boundaries |
| R30 strict projected splat/raw-mask depth/cache | CPU2, GPU6 |
| R35 textured particle coverage | 26 witnesses +14 textured +2 procedural +2 zero-size; exterior difference sum0 |
| Native library controls | CPU99 passed, GPU46 passed /16 ignored; exact full named inventory and new regular/ignored identities |
| R36 authored tangent parity and zero/absent hand | CPU8+18 and6 zero controls; GPU24+54 and18 zero controls |
| R37 orthographic shading | CPU15+43+3 references, GPU45+129+9 references |
| R38 static low-world tangent and compatibility | CPU15+36 and9 compatibility, GPU45+108 and27 compatibility |
| Shader | 7 tests,6 live WGSL,19 ES300 entries; private interface 9 locations /25 components |
| Perspective stylized materials | 2 actual native Vulkan modes ×10 cases; unchanged strict tolerances |
| R39 low-opacity particles | CPU5+34, GPU15+102; three actual software adapter modes |
| **R40 canonical orthographic transparency** | **CPU6 witnesses +16 controls; GPU12 +42, three actual software adapter modes; all same-backend desired full images exact, pair/ref diff0** |
| **R40 dual UV AO/emissive** | **18 constant and6 clipped comparisons, all exact against independently baked same-backend references, three adapter modes** |
| **R40 temporal ownership** | **Explicit separately selected ignored native test, 1 passed /61 filtered; retained history after portable rejection and both valid views advance on masked successful submission** |

All 18 composite markers conclude with `R40_FINAL_NAMED_GATES_GREEN`. The
library command does not claim it executed the 16 ignored GPU tests; the
temporal case above was separately executed. R32's 65 raw blend/cache markers
were verified in actual strict normalized R40 V2 (referenced by the final
comparison) and were not redundantly executed in these 28 commands.

## Independent scoped comparison

- Exact actual hosted stdout vs original ZIP: 1,059/1,059 structured runtime
  rows and 18/18 complete final wrapper marker lines byte-identical.
- Prior R39 final24 structured rows: 923/924 byte-identical. The one intentional
  difference is the private R38 tangent interface component count 23→25 at the
  same nine locations (dual UV), with perspective-center interpolation and
  four lowering controls retained.
- R40 strict normalized V2 corresponding rows: 136/136 byte-identical, covering
  ortho CPU/GPU (23/58), dual UV (28), temporal (1), shader (26). Both R40
  original strict owner classification receipts byte-identical, full library
  names identical (99 CPU,62 GPU including ignored).
- Actual R40 baseline-to-correction evidence is preserved separately: 18
  reproduced transparent ordering witnesses changed pair and desired reference
  mismatch 128→0; 58 positive controls unchanged, independent desired vs legacy
  images separated by 128 pixels at coverage512. Dual UV normalized V2 constant
  separation2340–2540 and clipped1245–1316, all desired comparisons exactly
  zero mismatches. No broad custom-shader interleaving, arbitrary OIT, or
  cross-run image-byte equality claim.

The original ZIP is stored once. The independent manifest contains all source
pins, raw log/receipt hashes, provenance and exact comparison details. The
separate audit script records the exact independent replay implementation; it
requires the named local checkout and exact original helper YAML (the helper
workflow blob above) and uses only temporary files for replay. No further
native run is inferred from replay.
