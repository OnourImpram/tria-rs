# R34 joint browser baseline: two independently guarded reds

This is the **original before-fix diagnostic**, not a repaired target pass. The
exact R33 bound candidate `24bcced9a118e8e28f3cd8eefd10a0324347a1a2`
(tree `c4ba52bca66eb2f57af3b8b81946d25cc8683bb2`) was tested without
TypeScript or WASM recompilation. The test-only child is
`eca8ed22b0f8754435ac726cac97becfbbbd3eef`. The temporary hosted helper was
`2ecfc6993e22d05c54247e8d4c186fedfa7fc914`, run
[51654300264](https://github.com/OnourImpram/tria-rs/actions/runs/51654300264),
job 159667736517. The exact original diagnostic archive is GitHub artifact
17796630959 (114,906 bytes, SHA-256
`b2cc523b431ee269c0a1c1f1c8e94518053605b7fbf3caea25750e833f7e48f3`).
It contains 85 files, all 84 manifest members independently verified with
ZIP CRC, exact SHA-256, path and inventory checks. The original ZIP is saved
once here; the direct JSON receipts are intentional small inspection aids.

The unchanged original installed npm archive came from successful fresh
run 51647747491, job 159645814208, artifact 17792872916. Exact ZIP
`e636013a08206adc908f42e8d46971948d88214a2d3dfaf32c6d4a3ea0493e99`,
npm `fd756c096b89a607ae0a689325fb3ad2f7065285c8616d94dcd60bd25fd1f52b`,
binding `2adf1bd4358a617d0fbc9b1489eb1b7e9b276a96b82f32765c1470e1deab16ab`,
102/101 archive files, 65 npm members, 208 binding inputs and 11 outputs.
See the original input receipt.

## Native GL2 canvas admission red

Actual Chromium 151.0.7922.34, headless ANGLE SwiftShader, both SDK entries
used the **CPU** rendering facade. The invalid target itself was a real
native WebGL2 drawing buffer, not a Tria GPU renderer or fake canvas.

- Both changed-size invalid calls threw the exact Error
  `Failed to acquire 2D blit context`, yet the 97×65 target with all 6,305
  pixels opaque red became a 64×64 buffer with all 4,096 pixels transparent
  black, before any redraw. CPU frame count advanced 2→3.
- Both same-size invalid calls retained all 4,096 opaque-red pixels and
  extent 64×64 but advanced CPU frame count 3→4 despite rejection.
- All four native contexts remained the same live object, with zero GL
  errors, no loss, and explicit green recovery. All four valid initial and
  final 2D blits matched the independent full CPU reference exactly: SHA
  `b8b3ee74bf0b8f2881521ee85e33eefde07750f4d1f9a04936898a5eb6e15fcb`,
  256 opaque-blue and 3,840 opaque-black pixels.
- All 22 scene JSON files matched SHA
  `3f9533493c024b808044c5b7795f8c2402b7d1cb34a2edbb6596736cd5f66788`.
  The independent Python archive audit decodes all 18 full RGBA arrays,
  verifies the observed real contexts, drawing-buffer sizes, CPU counters,
  same-scene identity, exact rejection, healthy controls and actual log.

Target classification: `OBSERVED_INCOMPATIBLE_TARGET_MUTATION`, exit 1,
not corrected. Source cause: CPU pointer rendering and canvas dimension
updates preceded acquisition/rejection of the 2D context.

## Actual held-pointer red

The second independent process used real Chromium mouse input, no synthetic
capture or GPU renderer. Both SDK entries ran ten observed cases total,
two healthy rejected-replacement controls and all eight target cases held
the old capture before mouse-up. The independently authored orbit parser
verified exact trusted event slices, physical hit/retargeted pointer state,
camera motion, style and listener cleanup, and 105 actual HTTP requests.
The SDK agent independently replayed that parser against the same original
ZIP and verified all 11 case/report file hashes. Its hosted receipt SHA is
`61e181294a800eb4ecb8423df232dce2e61b8899ded43353aa23c104d260f31e`.
Classification `confirmed_guarded_red`, original exit 1, target not fixed.

The joint receipt therefore records `auditVerified: true` while
`bothTargetsPass: false`. A successful diagnostic job is not a successful
target. The original fixtures and hashes remain unchanged for corrected
causal replays. This evidence makes no claim about physical GPUs, Tria GPU
render paths, compositor pixels, BFCache navigation or timing.

Source preservation note: the independently executed canvas audit script was
7170 bytes, SHA-256
`b1eff90666ca794ee245a57c586e1c5a36b584ad149340460dc250ae166930ce`. The stored copy removes exactly one extra terminal LF
(no code or result change), 7169 bytes, SHA-256
`d272a5e03cd98f7748851b9cd6dd3566f490c82302ed2cce32a100e7674a5d38`. Its original actual audit JSON and the original raw
ZIP/receipts are preserved byte-for-byte.
