# Fixed Gaussian-splat showcase visible background witness

R24/R25 Apple desktop WebKit26.5 rev2336 hosted screenshots of the seventh
Studio scene (index6, Gaussian Splatting) were insufficient proof of that
scene's picture. The fresh rendered scene and serial and PNG uniqueness
passed, but the five earlier rejected black/stale PNGs and all seven
accepted PNGs were byte-identical across R24 and R25. The R25 Apple
failure on the eighth scene (index7) was an actual CPU fallback after
preset6 request, not proof of its underlying cause or newly introduced
staleness. The capture risk predated R25.

Decoded RGB pixel pair physics canvas-06.png→splat canvas-07.png:
Apple exact equality 98.3724078755%, >8 any channel 1.4142363894%,
mean absolute channel error 0.9103824561. Both Apple corners [8,13,22],
center [211,171,124]. Actual local R25 Chrome GPU pair: equality0%,
>8 64.4157058594%, MAE50.5476160504; splat corner [6,8,17].

The fixed splat scene has a strongly distinguishable dark clear color
[0.006,0.008,0.014], bloom and SSAO off. Existing decoded screenshot sample
(128×96 nearest, no extra GPU readback): for GPU Studio index6 ONLY,
check regional composited RGB x=[2%,7%) and x=[93%,98%), y=[8%,13%)
against [6,9,18] within ±2 per channel, at least90% of each region.
Preceding physics regions approximately [9,13,23]. Keep all existing
distributed-content, unique hash, strict backend, exact scene/serial,
native queue fence and bounded fresh retry. This is not a broad
similarity threshold, CPU requirement or production renderer change.

## Original observed controls before workspace reset

Exact JS witness replay on actual source PNGs decoded via Pillow and
nearest resized to scorer dimensions:
- 17 positive splat captures, both region fractions1.0: R24/R25/R26
  local desktop+mobile WebGPU+WebGL2 (12), hosted R24 Linux Chromium
  GPU/GL2 and Firefox (3), Apple desktop WebKit GL2 and iOS WebKit (2).
- 21 negatives, both fractions0.0: 19 preceding physics captures
  and two accepted-but-near-stale R24/R25 Apple desktop GPU splat PNGs.
- Original actual archive data and full row-level JSON were lost in the
  cloud reset. These are observed results, not reconstructed raw evidence.
  Repeat archive replay and hosted Apple gate after restore. Prior
  passing R24 Apple gate did not establish correct splat pixels.

Exact R26 HTML SHA256
9f968f874320e4081a6d50042949ec052a0385bcc8a102b93d2a4c856e6bd780.
Before reset actual Chromium156 desktop WebGPU strict10/10, no errors,
splat screenshot SHA9ec627ad38a53207453d9fac724349890d747e36d8a5a9c7b36fe2c340c4e56c,
each region24/24. Full WebGPU report lost. Correct WebGL2 default
(no forced Mesa ICD) strict10/10, same HTML SHA, each region24/24,
splat PNG SHA ecd24851a44b26b7ceab6fbc8fe40acbd1e62fae1bdb7102fe07c1ecd8361db3.
The **surviving raw GL2 smoke report** is stored alongside this document
under evidence/studio_splat_witness_gl2_r26_surviving.json (unaltered bytes).
The pure scorer and diagnostic controls originally passed6/6 after witness.
Reconstructed source must be verified again; no Apple fix or hosted rerun
is claimed.
