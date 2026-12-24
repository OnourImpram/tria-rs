# Round 30: bounded 3DGS PLY interchange

This is a scoped, reproducible file-ingestion and CPU-rendering receipt for
the new provider-neutral PLY path, **not** evidence of model inference, a
particular model's output fidelity, a physical GPU, or a current npm release.
All fixtures are independently authored in the tests. No model, weights,
provider code or generated example assets were downloaded or executed for
this work.

## Source and actual gates

- Exact R28 parent: `0f327035dc769d2362990e89dd0012d0e48ef3e7`
  (tree `75b78b7a5b80790d5e6a0be2bdb763b012060a21`).
- Corrected source-only R30 commit: `9b73ba1ed31311f60838fad0226a330876b498bf`
  (tree `bfa0cd29db4a80e9648833683e1171ed5159b31d`), eleven source/test/doc paths.
- Temporary hosted helper `fe10b3cfca6bebb33f7b458616017a6f1448f307`
  (tree `78930b04fa7a8efefd9bea3f38c6727e2402e3bc`) changes only the
  workflow, not production source. [Scoped run 51601876481](https://github.com/OnourImpram/tria-rs/actions/runs/51601876481),
  job 159492384388, completed success on Rust 1.101.0, Node 24.22.3.
- Native `cargo test --locked -p tria-splats`: 5 existing + 6 new tests passed,
  none failed or ignored. Strict Clippy `--all-targets -- -D warnings` passed.
- Native host `tria-wasm --features assets --lib strict_splat_ply_raw_load_is_transactional_and_preserves_sh`:
  1 passed, 64 unrelated tests filtered. Strict host test Clippy passed.
- Fresh `scripts/web_sources.py --build` and independent binding check:
  208 exact source inputs and 11 generated outputs. Both module variants
  emitted once from this source. Actual npm TypeScript build and 18 scoped
  Node tests passed (6 new PLY tests, 2 scene-retirement tests, 10 README
  tests; 0 failures, 0 skips). Both module variants used their CPU renderer.
- Final formatter patch was empty, and source-before and source-after SHA
  inventories were byte-identical. The Cargo manifest emitted its existing
  unused workspace authors warning; both strict Clippy gates succeeded.

The first scoped run [51601427983](https://github.com/OnourImpram/tria-rs/actions/runs/51601427983)
on the prior unformatted source `a8b4188caa9d2c59d379ef2c1f647dce6982381f`
passed all 11 native tests. Rust 1.101 Clippy then rejected a constant
`chunks_exact(4)` call; host raw and Web gates did not run. This failure is
retained in `first-native/` and the first original archive. The corrected source applied that exact
formatter output and safe `as_chunks::<4>()` (stable since Rust 1.88.0).
The final run did not suppress either lint.

## Actual baseline and pixel witness

An offline baseline used the previously verified R28 npm tarball SHA-256
`2950555ef6682a9ebadad66a989d1bdef9b51ff7d2ddb7ab242161c1bc444e26`
and CPU module SHA-256
`b25124e8aa5a879be997c793aa167a58eb1d7e12f04fb18fd9a01a43e1ee98f1`.
Neither the public SDK's `loadPly` nor the raw WASM byte entry point existed.
All 6 new test-first cases failed for that missing API on the two old module
variants. The existing 14-float packed API could render a degree-zero
preview but had nowhere to store the higher SH coefficients. The actual
six baseline images were exact matches (each 1004 changed pixels at 64 × 64;
center `[178,178,178,255]`; SHA-256
`8301e4bbe0c54b911375623026a0bb88759029badd49aed4a519233905e6eb8b`).
See the path-redacted expected-red log and original baseline JSON.

The first baseline JSON's degree-3 analytical comment used the wrong
coefficient index: its fixture had `f_rest_9`, the xyz basis, which is zero
at both Z poles. Consequently its correct analytical red there equals the
degree-1 reference, .353419/.646581. Its measured degree-zero pixels and
missing-API result remain exact. The final test uses `f_rest_11=.1`, the
nonzero third-order Z-pole basis, with analytical red .278784/.721216
before compositing; the final test independently checks a larger color
change than degree 1. No historical report was rewritten.

Actual final CPU readback in both module variants:

| SH degree | Front / back red at center | Control |
|---|---|---|
| 0 | 178 / 178 | exact pre-existing degree-zero image |
| 1 | 152 / 200 | view-dependent coefficient retained |
| 2 | 193 / 158 / 193 | reflected XY lobe, antipodal equality |
| 3 | 137 / 210 | larger variation than degree 1 |

For degree 0, 1 and 3, G/B = 178, alpha = 255, and all six
frames contain exactly 1004 changed pixels. The six full RGBA digests
are recorded in the exact `sdk.log`; they match across the CPU and
GPU-feature **CPU** variants. Native tests additionally verify degree 2
channel-major RGB coefficients, a negative DC offset recovered by a
positive SH lobe, saturated opacity endpoints, normalized anisotropic
geometry, malformed field/row/schema and decoded-budget rejections,
and finite-coefficient overflow rejection. Web negative cohorts assert
that wrong view types, detached backing, malformed PLY, overflowing
SH and invalid limits do not replace previous cloud or pixels. Valid
replacements, explicit projection, cross-realm offset views, successful
and failed scene import, and degree-zero packed reset are controlled.

## Artifact and independent bytes

- Corrected artifact [17774747569](https://github.com/OnourImpram/tria-rs/actions/runs/51601876481/artifacts/17774747569),
  2,267,614 bytes, ZIP SHA-256
  `5b2a9bbf1b4500c74dd1b5b1b3806a60f643dd4f6b9d146fac46affebaa8dac8`:
  28 unique archive paths, CRC and all 27 listed member digests verified.
  `artifact-SHA256SUMS` is the original full artifact manifest, including
  generated binaries which are **not** copied into this evidence folder.
- First native/lint-red artifact 17775035414, 8234 bytes, ZIP SHA-256
  `316ef07519981fd720a597b8847c3e1aa374fa89a8886f15da35c2a49c6397bb`,
  9 unique paths and all 8 listed digests verified. The exact original formatter patch remains in that archive.
- The original hosted archives retain the raw logs. Copies named
  `.normalized.log` trim only trailing whitespace/blank lines for repository
  hygiene; the historical expected-red log also redacts local scratch paths.
  All other copied receipt/log bytes are exact. The full original manifests
  include files not copied into this folder.
- Independently recomputed all 208 actual bound source bytes against
  source snapshots; aggregate input digest
  `4b71e257aa59210acee3b3316621f11f30c60737b851c5c4cdf6e8de854c06df`.
  The previous verified corrected R28 inventory shares 203 hashes;
  four changed native files and one new strict module account for
  the remaining five. Independently verified all 11 changed source-path
  digests and 11 generated output digests. The unchanged output license
  bytes were verified against the previous exact R28 package artifact.
  `SOURCES.sha256` contains exactly the union of the 208 input and 11
  output entries, no duplicates; `BUILD_BINDING.json` records the fresh
  build mode. CPU WASM SHA-256
  `9749d21dd57318b704103fc72bc5b02460354eb8e32cefdd4759d4f57e53b8c8`,
  GPU-capable WASM SHA-256
  `c4c1be62ebc181231fbf7b3f02fade79ff506e3c2115d97a3375fe4d386ba256`.

The source changes are additive. Legacy native PLY and packed degree-zero
behavior remain available. This proof is for vertex-only float32 PLY and
degree 0–3 numeric SH in the existing linear rendering convention;
not SPZ, Gaussian-specific glTF extensions, arbitrary per-producer
display-space conversion, antialiasing/optical parity, per-object multi-cloud
scene ownership or splat picking. Input and decoded-storage caps are not
a process RSS limit. A camera move requires explicit projection. The
final combined release source must rebuild its own bound artifacts and
pass its wider platform gates.
