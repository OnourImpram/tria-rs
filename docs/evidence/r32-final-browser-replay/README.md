# R32 exact final-package browser visual, native recovery and first-lost GL2 replay

Actual successful hosted [run 51639435153](https://github.com/OnourImpram/tria-rs/actions/runs/51639435153), job 159618217333, attempt 1. Temporary workflow-only helper `a6af7d624ff05407a41f907ce03f084a73047103` / tree `684cfc26bc8ac0677aef24313dd8dfae8ea23d45` is the direct child of final bound R32 product `192e8e306df2a4d963b7bf609ad126c648b54b9c` / tree `16434b943721271697573126157a31fe11f302b4`. This is a separate actual final artifact replay, not a claim of verification from the older R31 package. Workflow helper is not product source.

## Exact fresh inputs

- Corrected build source `1ca63fe12453eb465340b5c1dbaeb1032c779f13` / tree `cc7f379a600b1f7afca324a908ce079baaac46a0`. Successful producing helper `8e001396df050134930d1a46911cddd087f04fb5` / tree `a39f0bc59ada166a8f032852dd9770a83501cbee`, run 51637544491, job 159611858713, artifact 17789087431.
- Original fresh ZIP 4,763,487 bytes, SHA-256 `eaea04c309751865dde34d044874bd7bb40c3cfcdb8da7352b347def78ce831c`, 85 files/84 manifest entries.
- Npm archive 2,405,144 bytes, SHA-256 `263a7b9fa7c055e5d81afb852fb499c2eb1d15d4bdd9f4f9e08e5e63fd196759`, 65 regular members. Fresh binding SHA-256 `676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355`, 208 input files/11 outputs, canonical input digest `2b6fdb315d58e12a5fcc488726a9a945e73ab76104f010b4303be709e07b1976`.
- CPU WASM SHA-256 `d8b6ae8eeafcf0aa5ed84a05b278109d21a1dc80dd92445cec03a3629c94aec3`; asset-enabled GPU WASM SHA-256 `7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa`.

Hosted replay checked exact source closure and original successful fresh artifact, all manifest/package bytes and standalone binding before installation. No Rust, WASM or TypeScript rebuild. One pinned Playwright 1.62.1 Chromium dependency install; five independently launched actual software browser processes, no fallback or acceptance relaxation. Actual Chromium 151.0.7922.34, headed Linux Xvfb software Vulkan WebGPU and independent headless ANGLE SwiftShader WebGL2.

## Actual independent raw and native audit

Original artifact 17790710206 preserved once as `hosted-artifact.zip`: 292,529 bytes, SHA-256 `21bf13b4b1a2e529717da74ddeb37000b99b1b69cfeaf8facf8266d7751fd934`. Independent checker verified provider ZIP CRC, all **223 manifest entries/224 files**, exact producing artifact and final source/binding identity, three distinct hosted receipts and joined receipt. All **59 actual PNGs** independently Pillow-decoded byte-exact to their archived GPU RGBA; all **121 raw RGBA** verified (118 paired CPU/GPU + three intentionally lost-state CPU). Every PNG and RGBA file also byte-matched the corresponding earlier actual final R31 visual/recovery or R32-on-R31 first-resize witness. Historical byte equality was observational, never an acceptance condition.

| lane | pictured stages | result |
|---|---:|---|
| Forced WebGPU visual | 22 | strict actual physical screenshot/CPU+GPU bytes, 12 semantic hash groups, frame0→44, no unexpected loss/error |
| Forced WebGL2 visual | 22 | same authored visual checks, strict backend, no fallback |
| WebGPU native recovery | 5 | actual destroyed device 1 → configured device 2, typed first-operation changed-size loss, transferred/detached PLY retained, zero-size suspend and exact fresh reference |
| WebGL2 native recovery | 4 | native context lost/restored, typed premature restore, valid replacement clears prior projection; explicit project then import retirement |
| WebGL2 first changed resize | 6 | genuine before-event loss barrier observed, valid requested extent retained without throw, actual native/manual restoration and exact healthy/fresh reference |

Visual checked degree0–3, explicit project vs camera-only, malformed atomicity, opaque full blanks, geometry depth/occlusion and anisotropic EWA; degree1 red swing48, degree3 swing74, degree2 reflected delta35, behind-geometry green lift17 on CPU and both GPU lanes. The existing WebGPU first-lost resize still made one extra observed configure on destroyed device, but retained desired viewport, typed loss and restored actual reference pixels without unexpected error; no user-facing loss defect or production repair claimed.

The distinct final-package GL2 first operation reproduced the **genuine** same-task barrier: native isContextLost=true, SDK ready, zero native events and callbacks. Changed resize returned the existing renderer without exception, desired/canvas97×65, logical engine65×65/frame6 until actual draw. SDK ready until browser's subsequent trusted cancelable contextlost already defaultPrevented by SDK. Later trusted native context restored, manual SDK restore, typed device_lost for lost render/premature restore, no after-event resize repair. All 19 selected instance hooks installed/restored. Both ordinary changed resize and actual first-lost resize made exactly eight scoped JS entry-point calls (two canvas setters; six GL calls), every call returned, zero dropped; healthy no-op observed zero. This does not prove driver/GPU work or actual allocation while lost. Actual restored97×65 center RGBA [211,179,179,255] matches healthy resize and separately created fresh reference; returned65×65 center [137,179,179,255] exact initial. Original engine frame0→11 with lost CPU frame, fresh separate0→2. Native callbacks exactly lost:device_lost, restored; no page errors or unexpected native diagnostics. `OBSERVED_NO_HARM`, not a presumed red and not a patch.

`hosted-input-receipt.json`, `hosted-visual-receipt.json`, `hosted-recovery-receipt.json`, `hosted-first-resize-receipt.json`, `hosted-replay-receipt.json`, and `hosted-SHA256SUMS` copied byte-identically from original ZIP. `independent-audit.json` records separate actual raw PNG/RGBA, native and semantic checks; `independent-audit.py` is an offline checker, not a renderer. Example (Pillow and original independently verified producing fresh ZIP required; historical comparisons optional):

```sh
python independent-audit.py hosted-artifact.zip \
  21bf13b4b1a2e529717da74ddeb37000b99b1b69cfeaf8facf8266d7751fd934 \
  292529 success /path/to/verified-fresh-r32-web.zip \
  --prior-combined ../r31-final-ply-replay/hosted-artifact.zip \
  --prior-first ../r32-gl2-first-resize/hosted-artifact.zip
```

This is narrow exact final R32 installed-package software-browser evidence, not physical GPU, broad cross-backend or all-browser parity, all native scheduling, worker, BFCache, benchmark performance, repeated automatic loss, or large-asset support. BFCache remains separate manual stock-browser checklist and was **not run**. No claim that the new transparent pipeline or owner/GLB changes were exhaustively assessed by these PLY-specific images; their independent correctness tests remain separate.
