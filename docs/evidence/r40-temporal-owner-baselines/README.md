# R40 actual cross-engine TAA history baseline evidence

These two baseline runs used the exact accepted R39 installed npm package,
with no Tria rebuild, physical GPU claim, cross-backend parity requirement
or froxel rendering claim. This directory contains the independently executed
archive-only audits and direct hosted classifier receipts. The original
joint archives are preserved exactly once in the sibling
`../r40-joint-browser-baselines/` directory; raw PNGs, RGBA, native uniform
buffers, logs, process exits and full cases stay inside those originals.
Do not duplicate or replace them with reconstructed outputs.

## Original v1: launch/environment inconclusive, genuine GL2 healthy

Run 51711557231, job 159856692444, artifact 17819850749,
helper 5aee79a7a2ad575c51f8a7adedc7a70562129b5a. Original
`../r40-joint-browser-baselines/original-v1.zip` is 125,992 bytes, SHA256
2618c6e7d0a600f5a1bb1ccff57dd77c13652268aea1ad18c859443cfaada622,
87 ZIP/86 manifest exact paths and hashes. The actual WebGPU runner
failed its existing headed native profile admission before browser
launch: inherited CHROME_BIN had to be unset for Playwright full Chromium.
No WebGPU frame, native write, image or product diagnosis exists for v1.
Process exit2, independent guard exit1, incomplete raw classification
inconclusive. Actual forced GL2 did complete one case, four successful mesh
frames, four physical PNG/RGBA with independent cold B and switched B exact
same image SHA256 479b611f73f68815fe556454f995e6972cbd5cb35f4155b77a52e8799066879a.
Its original exact raw classifier was independently rerun, byte-exact hosted
receipt, genuine healthy control. The WebGPU missing report was independently
rejected as inconclusive. Actual helper v2 unsets CHROME_BIN; no product
or temporal fixture/guard changes.

## Original v2: confirmed guarded red on genuine native WebGPU, GL2 healthy

Run 51712240264, job 159858895502, artifact 17820121091, helper
313839afd488da2ce173b99179c699c881538dab/tree32630eabc5d459a6a2ebc59f3f13e7cc953883c6,
exact common test-only source12a70298ada421ade8bb8428d5a25030a4567495.
Original `../r40-joint-browser-baselines/original-v2.zip` is 271,599 bytes,
SHA256 4a1f4d318fca9354a3d53a371c9f9c1ea424dee579a25f7d99a6eb0ac1fddada,
262 ZIP/261 manifest exact paths and hashes. All exact temporal runner,
guard and document bytes remained unchanged. Browser Chromium151.0.7922.34,
Node v24.22.3, explicit headed software Vulkan WebGPU1×, separate actual
default GL2. All 19 WebGPU + four GL2 frames, 23 physical PNGs and 23 full raw
RGBA, 19 raw 448-byte native advanced uniforms, native call linkage,
independent owner states and receipts passed the strict independent guards.
WebGPU process exit1 is the **specific expected diagnostic red**, not product
green; both independent classifiers exit0, GL2 actual healthy.

Cold B first frame had history flag0, while independent pristine B's first
frame after warming A (B frame0→1) had flag1 and exactly the same entire RGBA
as the positive same-owner edit S. Their first432 actual uniform bytes
are bit-identical (camera/effect input), excluding only history flags.
Exactly 64 pixels, all y0..63 at physical x40, changed from
[0,0,0,255] to [229,229,229,255]; no other RGBA differs. Red gain sum14656,
maximum229, same-owner sensitivity and cross-owner target exact.
Returning A retained flag1; actual TAA-disabled and zero-blend controls
remain within their exact cold/switch image contracts, and genuine GL2 is
healthy. This isolates cross-engine renderer temporal history ownership.
The later correction must preserve the same-owner temporal sensitivity,
ignore old renderer history on the actual first different-owner submission,
and preserve previous typed-failure/skip and independent GL2 semantics.
This baseline verifies no corrected runtime by itself.

## Reproduction of the archive-only audits

The independent audits verify provider ZIP bytes, all manifest entries,
exact previously produced R39 package tar and 65 members, 208/11 native
binding, and rerun exact original
`scripts/verify-webgpu-temporal-owner-receipt.py` SHA256
8587f420d87484a3735f94d3b1dabbce7a15d329084c1323c870c9b20d1a2d24.
The original R39 fresh producer artifact is17816762699 (4,969,057 bytes,
SHA256 59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d).
The v1 and v2 independent audit scripts are exact executed bytes; given
original joint ZIP, exact prior fresh ZIP, original guard file and new
receipt path, they only extract temporary data, decode and verify actual
captured evidence. No renderer/browser/compiler or network execution.

```sh
python3 -B v1-independent-audit.py ../r40-joint-browser-baselines/original-v1.zip \
  /path/to/exact-r39-fresh-web.zip /path/to/original-temporal-receipt.py audit-v1.json
python3 -B v2-independent-audit.py ../r40-joint-browser-baselines/original-v2.zip \
  /path/to/exact-r39-fresh-web.zip /path/to/original-temporal-receipt.py audit-v2.json
```
