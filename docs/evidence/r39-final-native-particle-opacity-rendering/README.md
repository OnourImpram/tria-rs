# R39 final native named render receipts

This folder preserves the single **original** successful final native artifact
on exact bound R39, independently audited against hosted logs and original
immutable raw receipts. It is scoped named native proof and does not substitute
for mandatory full release, distribution or browser gates.

- Tested source: `1f5a977e8ba2483683a30eb0477fcaf36140da16`, tree `66008101d278b87d60c81bd4cd431864d75f2cb4`, detached with clean
  tracked worktree.
- Workflow-only helper: `35ba63af7d83b56b798a9d0c0030317b036b6bbf`, tree `f5b44c7207970b8bf138750c3e17b5ca1c7c1e1b`, direct child of
  the tested source; production and fixture paths unchanged.
- Actual hosted [run 51706446691](https://github.com/OnourImpram/tria-rs/actions/runs/51706446691),
  [job 159839885101](https://github.com/OnourImpram/tria-rs/actions/runs/51706446691/job/159839885101),
  conclusion success.
- Provider artifact ID 17817910616, `tria-r39-native-named-final.zip`, 92003
  bytes, SHA-256 `338035d6486e09cd41a49d8e39dc9ddf9087c6c6585f33e663a976017aa90253`.
- Independent original ZIP replay: exact CRC and 81 manifest entries for all
  82 regular unique portable file paths; 33 source SHA/Git blob/mode pins;
  all 24 command exits zero; nine unchanged owner classification receipts,
  entire wrapper stdout, correction JSON and zoom JSON reproduced byte-for-byte.
  Final correction receipt SHA-256 `758134eb0356a058556eee61256e74badae2d8271256d16c5b89bf8a1c3e5110`.
- Actual native environment: Rust 1.101.0 Linux x86-64, llvmpipe CPU Vulkan
  (Mesa 25.2.8, LLVM 20.1.2), Full1×, Full4× MSAA, Tier1/downlevel1×; named
  mesh and particle HDR Rgba16Float. Real software adapter proof, not physical
  GPU/browser/general parity or performance.

## Actual strict gate results

| Gate | Verified actual result |
|---|---|
| R34 orthographic splat | CPU 3 witnesses + 9 controls; GPU 9 + 27; 4 references |
| R34 orthographic boundaries | math1, CPU2, GPU6 |
| R30 strict projected splat/raw mask depth/cache | CPU2 + GPU6 |
| R35 textured particle coverage | 26 witnesses + 14 textured +2 procedural +2 zero-size; exterior difference sum0 |
| Native library controls | CPU97 passed; GPU44 passed,15 ignored (not claimed run by unit command), four named GPU controls include loss-ordering |
| R36 authored tangent parity | CPU8 +18; GPU24 +54 |
| R36 zero/absent handedness | CPU6; GPU18 |
| R37 orthographic shading | CPU15 +43 +3 references; GPU45 +129 +9 |
| R38 static low-world authored tangent recovery | CPU15 +36; GPU45 +108 |
| R38 compatibility | CPU9; GPU27 |
| Shader | 7 actual tests,6 live WGSL,19 ES300 entries,9-location/23-component private tangent interface |
| Perspective stylized materials | 2 native Vulkan modes ×10 cases; existing strict tolerances |
| **R39 valid low-opacity particle floor** | **CPU5 witnesses +34 controls; GPU15 +102 and three unique actual software adapters; all exact desired; zero failures** |

All 14 final strict gate markers end in `R39_FINAL_NAMED_GATES_GREEN`.
The original ZIP preserves actual named logs, exits, exact classifier source
and receipts. The independent manifest records provenance, every source pin,
receipt hash and numerical comparison.

## Exact within-scope comparison

All **924 structured marker rows** match the corresponding newest actual R38
final22 and strict R39-corrected-v2 raw marker rows exactly, and all 20
stylized numeric metric pairs match the prior exact final (maximum 0.212
under retained strict thresholds). The R39 exact primary receipts are also
byte-identical to the strict normalized v2 owner receipts. Thus every named
same-backend image/reference/depth assertion remains verified. This is
marker/receipt equality and within-run exact image comparison, not a claim
of bitwise identical cross-run image bytes.

R39 baseline-to-correction proof remains as previously archived: all 15
real GPU blank low-opacity losses restored, CPU unaffected, exact textured
full-image and procedural center reference controls. Of 102 GPU compatibility
markers, 84 remain unchanged and 18 deliberate procedural skirt coverage-only
changes are preserved (above-floor61→161, ordinary/behind185→193 across all
three modes/both blends; analytic probes and floor/opaque occlusion unchanged).
Original baseline, corrected-v1 format-only failure, and strict normalized
v2 artifacts are separately preserved and not duplicated here.

No further renderer runtime or performance claim is derived from offline
replay.
