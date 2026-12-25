# R31 exact final bound browser PLY and device recovery replay

Actual successful hosted [run 51628428507](https://github.com/OnourImpram/tria-rs/actions/runs/51628428507), job 159581439064, attempt 1. Dedicated test-only helper `71ecfb0908db52e91f800b671f83acce192a0245` / tree `c2e276eeda2a3b026347c013945352d6efee1665` is the direct child of the exact final bound R31 product `48734171d9287bd3a319a27a0b11ced4e0eda9f5` / tree `dd6c26a5e605e3906733bafdc46f22157b8743f3`. Generic CI was excluded only for the temporary replay branch. The helper is not product source.

## Proven package, not an old artifact or extra rebuild

- Corrected source `30ee1b00da16d30e5b641be131cc517b10335eb4` / tree `b4014c6aaa37f24ac16ff5c2d60fb206ea697945`.
- Successful fresh producing helper `71e5a306c59e8456bb64901f2738a59d06a70d4b`, run 51626605558, job 159575322510, artifact 17785247319: 4,736,461 bytes, SHA-256 `0e045b0a25efdee009e5fa590afc02ab30fee5c5a22fd1a3cdc7d922f030d131`; 70 files, 69 manifest entries.
- Npm package 2,403,480 bytes, SHA-256 `4bcca002808e308ab298e2d1d63e8c93c69ba1b219b97fe336de03e86a92d9df` (65 regular members). Fresh binding SHA-256 `1b7f88750dc5a1bf88a2c1e3163c801a7bce0ea046d4a52d7d34b519be0aa066`, 208 source inputs with canonical digest `039b1a6a7048b286c325d6a665342904d5ac47b0d847551797cf6de0ec9d000b`, 11 outputs.
- CPU WASM SHA-256 `bb7a2be4e5ec15ef9cfb81ef29e4e22befce562f58894ef2e7565bcf65fc2574`; asset-enabled GPU WASM SHA-256 `479c21af079a9e2faf35bab383ff0a7406f8725ae6adc317e214ff2d85667464`.

The hosted replay validated the exact bound checkout, producing run and original fresh artifact, npm inventory and standalone Web binding before browser installation. No Wasm, Rust or TypeScript rebuild in this replay. One pinned Playwright 1.62.1 Chromium install ran independent forced actual WebGPU (headed Linux Xvfb software Vulkan) and WebGL2 (default headless SwiftShader) for visual and recovery separately. Chromium 151.0.7922.34, software host only. No fallback, no synthetic loss or capture acceptance relaxation.

## Actual evidence

Original provider artifact 17785242471 is preserved once as `hosted-artifact.zip`: 258,467 bytes, SHA-256 `c0820a7a5b8e7e5100684f4850f72671e4d2b9029dcc8e2e34dc835db7e1e32d`. Independent audit verified archive CRC, all 198 manifest entries / 199 files, both nested receipts and joined identity. All **53 actual PNGs** independently decoded with Pillow and matched their archived GPU RGBA byte-for-byte. All **108 RGBA files** (106 paired CPU/GPU + two lost-state CPU) were verified. All 53 PNGs and 108 RGBA files also matched the corresponding prior actual R30 visual and R31-on-R30 recovery files byte-for-byte. Prior-byte equality was not an acceptance condition.

| lane | visible stages | independently verified result |
|---|---:|---|
| WebGPU visual | 22 | real backend, frame 0→44, 12 semantic groups, whole opaque black where intended, no native loss/error |
| WebGL2 visual | 22 | same strict authored visual controls, frame 0→44, no fallback or unexpected loss |
| WebGPU recovery | 5 | real device 1 destroyed, actual lost promise and replacement device 2, typed first-op resize loss, retained transferred PLY, zero-size suspend and full fresh-reference match |
| WebGL2 recovery | 4 | real context lost/restored, typed premature restore rejection, valid replacement while lost clears projection, explicit project then import retires cloud |

Across CPU and both GPU visual lanes, degree-1 red swing 48, degree-3 swing 74, degree-2 reflected delta 35, behind-geometry green lift 17; independent raw checks include degree 0–3, explicit project/no hidden camera update, malformed atomicity, full blank, occlusion and rotated anisotropic EWA witnesses. Both recovery callback sequences are `lost:device_lost, restored`. WebGPU first changed-size resize still made one additional configure call on the old destroyed device (1→2), but returned typed loss, retained desired viewport and recovered with exact pixels and no unexpected error. No user-facing defect was reproduced and no production recovery repair is claimed here.

Read `hosted-replay-receipt.json`, `hosted-input-receipt.json`, `hosted-visual-receipt.json`, `hosted-recovery-receipt.json` and `hosted-SHA256SUMS` for exact actual receipts extracted unchanged from the ZIP. `independent-audit.json` records the separate raw PNG/RGBA, native loss, source/byte and semantic checks. The initial offline auditor expected redundant run/head keys in the joined receipt; this was corrected to validate the initial workflow identity and both exact hashed subreceipts (which do contain run/head), retaining all raw/pixel/native assertions. The hosted gate, original artifact and product did not change. `independent-audit.py` is the final independent checker, not a renderer. Example (requires Pillow and the separately audited producing fresh artifact ZIP; prior comparisons optional):

```sh
python independent-audit.py hosted-artifact.zip \
  c0820a7a5b8e7e5100684f4850f72671e4d2b9029dcc8e2e34dc835db7e1e32d \
  258467 success /path/to/verified-fresh-r31-web.zip \
  --prior-visual ../r30-browser-ply/hosted-artifact.zip \
  --prior-recovery ../r31-ply-recovery/hosted-artifact.zip
```

This is exact fresh R31 software-browser correctness and narrow manual device/context loss evidence, not physical GPU, all-browser compatibility, throughput, large-payload/worker/Offscreen or automatic repeated-loss proof. Back/forward cache actual restoration remains a distinct stock-browser manual checklist and was **not run**. No standard glTF Gaussian extension/compression compatibility claim.
