# R36 final installed browser replay: actual, independently audited

This evidence is from the final bound candidate `adba2a2cb25644afb3b2635ae07ba8c3d5adbd02` (tree `c5ffdebe58a80923230c90c0117dac00ee333e3a`), not from a development checkout or a scoped TypeScript overlay. It records a real successful replay on the new R36 installed package. No Tria build or TypeScript/WASM recompilation ran in the browser replay job.

## Exact provenance

- Final bound source parent `fc614e267edbee761769f3b073981d2ea13def53`, tree `996b9d412160ee38c0aa1ed92528132e6b6237bf`.
- Fresh producing source `dfecd756ff1201f1751f8a677bf851b2bf31ec6a`, tree `da56c6b5bbdbbcb785cd96798e05c62d73c93af0`; helper `97b99efc811ba21b1c9227ffe0887880d10e06b7`.
- [Fresh producing run 51675238130, job 159737061951](https://github.com/OnourImpram/tria-rs/actions/runs/51675238130/job/159737061951), artifact 17803969158, 4,890,750 bytes, SHA-256 `c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d`. Original fresh archive verified independently: 163 files, complete 162-row manifest, actual npm tar 65 members / 2,422,382 bytes, SHA-256 `075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a`. Binding input count 208 and output count 11, SHA-256 `4f92f62642db28168a9d7ead7640e14d6aa05bc029ad3f10bed1eaf40fcb06e0`. The exact package was checked against final source and all 65 member bytes were rechecked after the browser lanes.
- Temporary workflow-only helper `cdb883a96eaafb50e9724ee62b46ce5d5b764822`, tree `ec61820961e3f678ba63e7b04be4b00c993b39a4`; it checked out the final candidate, not its own temporary workflow commit.
- [Actual sole browser run 51678061568, job 159746416665](https://github.com/OnourImpram/tria-rs/actions/runs/51678061568/job/159746416665), attempt 1; [artifact 17804478970](https://github.com/OnourImpram/tria-rs/actions/runs/51678061568/artifacts/17804478970), original `hosted-artifact.zip` 629,001 bytes SHA-256 `843302bf53bc83a7efa5056d404088e9cf7d16c022f815f7f7d27cde7ad23e23`; 494 files / 493 manifest rows; manifest SHA-256 `a108d2e5a99a0bcec8cbb859c51eaf99d8482001940ce65b9c642aabcc86ae3e`. Exact joined receipt SHA-256 `40ddd95d00bf8c80b20075ce20db5e3c8ae65fd9ddc9782ac11a0de29be107f6`.

The original archive is stored once. The standalone JSON receipts and manifest are exact, unmodified extracts from that archive; no individual PNG or raw pixel file is duplicated outside it. `FILES.sha256` covers all evidence files except itself.

## Actual acceptance

All thirteen lanes and ten independent receipt groups passed on Chromium 151.0.7922.34. WebGPU used the forced headed software-Vulkan/Xvfb profile; actual WebGL2 used the separate default headless software profile. No renderer fallback was accepted. Actual callback/fence/geometry/state and native context/device-loss observations were required.

| Scope | Actual observations |
| --- | --- |
| PLY visual | 22 stages WebGPU and 22 WebGL2; real image bytes, explicit projection, geometry/depth/anisotropy and semantic controls |
| Recovery | 5 actual WebGPU and 4 WebGL2 stages; real device/context-loss, resize, transfer and replacement |
| First-lost GL2 resize | 6 captures; real same-task native loss-before-event barrier observed, strict no harm |
| Relative model Worker / boundaries | 9 actual HTTP worker stages and 12 actual Node/opaque Worker boundary cases; no hidden fallback |
| Incompatible CPU canvas | 18 full RGBA and 22 scene files; no unwanted draw/resize/scene mutation |
| Orbit pointer cleanup | 10 cases, 8 held targets released before pointer up and 2 healthy controls |
| Late invalid GL2 restore | 12 actual captures, 24 full RGBA, 12 scenes; real invalid restore typed rejection, valid rescue and two healthy controls |
| Dedicated Worker Offscreen CPU | 2 actual dedicated workers with CPU / GPU-asset module entry, 8 pixel phases and 16 full RGBA; CPU drawing, not GPU renderer |
| Fixed GL2 creation options | 9 actual PNG, 18 full RGBA and 9 scenes; 2 native owners, 4 trusted native events and 4 callbacks; A remains lost on native return and needs one manual restore, B automatically restores without a manual call, each owner receives its own callbacks |
| CSS content-box ray/pixel queries | 2 real DOM entries using CPU drawing, 14 full 128×96 RGBA, actual geometry and analytic query/layout/zero-content controls; exact prior full RGBA hash |

The independent audit checks ZIP CRC and the complete manifest, original producing package/tar/binding provenance, source/actual output identities and strict raw receipts. All **80 actual PNGs** fully decode independently to exactly their corresponding captured GPU RGBA; all **223 full raw RGBA files** are preserved and checked by their lane validators. Four new original runner/guard reference-only inverse proofs are exact, and the independently rerun GL2/CSS raw validators reproduce the hosted receipts byte-for-byte. The previous orbit/Offscreen provenance inverses remain exact. Both scopes pass without conditional threshold or fixture changes.

Comparison with prior independent evidence manifests found all 262 common R35 PNG/RGBA paths have the same SHA-256, and all 36 scoped R36 fixed-options PNG/RGBA/scene paths have the same SHA-256. This hash comparison is not an additional renderer run or a general parity guarantee. All fourteen CSS full raw buffers retain the prior exact SHA-256 `41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db`.

## Re-running the independent read-only audit

The exact original fresh producer ZIP (artifact 17803969158, SHA pinned above) is required. From repository root with Python 3.12 and Pillow available:

```sh
python3 docs/evidence/r36-final-browser-replay/independent-audit.py   docs/evidence/r36-final-browser-replay/hosted-artifact.zip   /path/to/r36-fresh-web-release-audit.zip   docs/evidence/r34-final-browser-replay/independent-audit.py   docs/evidence/r35-final-browser-replay/independent-audit.py   docs/evidence/r35-final-browser-replay/hosted-SHA256SUMS   docs/evidence/r36-joint-browser-corrected/fixed-options-independent-audit.json
```

The independent audit output `independent-audit.json` matches the actual verification; it reports completed lane counts, all decoded PNG evidence, source and adapter identity, and detailed raw state controls. `parser-only-preflight.json` is the prior local actual package pin/inverse and syntax proof, explicitly not a browser run.

The separate `sdk-independent-audit.py` and `sdk-independent-audit.json` independently reconstruct the four dual-reference copies, CSS both-entry six corrected rows and fourteen exact buffers, relative model Worker nine HTTP cases plus twelve boundary cases (26 + 5 actual requests; all twelve raw RGBA and scenes plus three source files), dedicated Offscreen original guard (two workers/eight phases/sixteen RGBA), and all ten orbit event cases including eight released before pointer up. They use the same single original archive, not a second browser run. Run this separate archive-only audit from repository root:

```sh
python3 docs/evidence/r36-final-browser-replay/sdk-independent-audit.py \
  docs/evidence/r36-final-browser-replay/hosted-artifact.zip \
  /path/to/r36-fresh-web-release-audit.zip \
  scripts/verify-orbit-pointer-capture.cjs \
  docs/evidence/r34-joint-browser-baseline/orbit-receipt-parser.py
```

Qualification: hosted software-browser evidence for these self-authored fixtures only. No physical GPU benchmark, general engine parity, performance or true browser BFCache/back-navigation claim is made. The separate manual stock-browser BFCache checklist remains unexecuted.
