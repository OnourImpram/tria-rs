# R34 actual corrected joint browser proof (two causal SDK views)

The source corrections and added tests are exactly
`d6525df317d3167b90aeca771b3cca11b731350b`,
tree `1dbe4071195290346b70370f15b2d2598d5a0ee0`.
They fix the two independently guarded reds in
[the original baseline](../r34-joint-browser-baseline/README.md).
The unchanged browser fixture blobs are
`295c7025962caa3c872d55a399e69c0189586e96` (canvas) and
`ffdc023b90f5cb33c8591241d4fcfdae894c042e` (orbit).

The temporary proof workflow helper was
`8f6fb8f9627f424c15db4a2ef6c5625963d9e90f`,
[run 51656380628](https://github.com/OnourImpram/tria-rs/actions/runs/51656380628),
job 159674670758, one successful attempt. The exact original diagnostic
artifact 17796288393 is here once (122,267 bytes, SHA-256
`0db1f1d868ecd89f0e5dce3efc48ecbae4656e9c129e5f9c3fff82f24ee4a2eb`).
Independent ZIP CRC, path, 90-file/89-member manifest and all member
digests verified. No generated SDK/native payload is added to the source
tree by this evidence.

The job verified the exact original R33 package from the known successful
fresh artifact, then ran **one** strict TypeScript 6.0.2 emission on both
source fixes. Exact original npm inventory65, all original file hashes
and independent original tar bytes checked. Only six members changed:
`src/{engine,controls}.ts`, `dist/{engine,controls}.js`, and their source
maps. All ten Wasm/binding files and all other package members, including
declarations, were unchanged. Two separately audited causal runtime views
each overlaid just its own three corrected files; the other SDK source
remained the original for that lane. The original, combined and both
65-member views were rehashed after actual browser execution.
Compile receipt SHA
`ac120ca0e2ebeda0c0a658705f32c124c26d85319b2456e4ac8e90e9b444702c`.
Actual engine.js SHA
`c182d89a0674b70115dde745a25ff745a0795391d5d07aa8b059051ebfc319bb`;
controls.js SHA
`77418399bb0bca65e4a7974326349b69dc65e94199249c371d5af663ddb63000`.
Full combined source/unchanged Wasm Node controls passed 17/17,
including two new tests per correction and existing orbit/renderer
lifecycle regressions. No native rebuild or final R34 package claim.

## Canvas: corrected native rejection before CPU render or resize

Both original SDK CPU fixtures were run unchanged, using actual native
WebGL2 contexts on Chromium151 / ANGLE SwiftShader.

- Both 97×65 mismatched invalid targets retained all 6,305 red pixels and
  97×65 drawing-buffer extent, with exact byte hash
  `0d314a8732c35ceb6289c50f35192e9417e4bf4ee81b0fe3ad4db7567a6c616f`
  before and after rejection. Both same-size targets retained all 4,096
  red pixels and 64×64 extent, exact hash
  `0bcc07de1631aa0395013f35790f719bd754f61e4bb2847a86fdc2365d3d8d63`.
- All four exact original rejection messages, live same contexts, no errors
  or losses, CPU frame delta zero (2→2), and native green controls passed.
  Changed-size green control retained 97×65; same-size retained 64×64.
- Four healthy initial and final 2D blits and both independent CPU
  references kept their exact original full pixels
  `b8b3ee74bf0b8f2881521ee85e33eefde07750f4d1f9a04936898a5eb6e15fcb`:
  256 opaque-blue and 3,840 opaque-black pixels, frame deltas one (1→2,
  2→3). All 22 scene JSON hashes unchanged from original baseline.
- The separate canvas auditor independently decoded each full RGBA array
  and verified dimensions, context guards, exact error, counters, scene
  bytes, original npm bytes, compile member deltas, receipts and logs.

Target `OBSERVED_NO_HARM`, exit 0, actual green.

## Orbit: corrected held pointer capture before mouse-up

All ten original real input cases completed, two healthy rejected replacement
controls and all eight held target cases released before mouse-up. Both
CPU SDK entries and exact trusted event trace controls independently
verified. No fake pointer events or GPU renderer. Target
`confirmed_corrected_green`, exit 0. The combined joint receipt records
`auditVerified: true`, `bothTargetsPass: true`, and exact post-browser
view rehashes. This is scoped actual software-browser causal evidence
with unchanged original R33 native modules. The final fresh combined R34
package requires its own replay; no hardware, compositor, BFCache or
performance claim is supported.
