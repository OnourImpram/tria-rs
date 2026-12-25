# R41 standalone SPZ v3 native data decoder: actual corrected gates

The feature is an additive bounded native **data-only** decoder, not a repair for
an existing rendering bug. Prior PLY behavior and the previously absent SPZ API
were independently observed in the
[original baseline](../r41-spz-v3-native-baseline/README.md). No model weights,
Apple/other provider assets, producer code execution, Web SPZ loader,
renderer/photometric comparison, or physical GPU capability is established.

## Original V1 runtime pass, strict wrapper failure retained

- Run [51725360620/job159901596565](https://github.com/OnourImpram/tria-rs/actions/runs/51725360620/job/159901596565).
- Exact tested source `2dc9797f6ab28bcfef9e469e6612320314151ccf`,
  tree `b0c36a6fa728b1f1b294dea8580751c0fc8de442`.
- Helper `4f3f124821c8998c816ed80ce088a196384a6ec3`,
  tree `f125cd803a38923fa284ae892f335b9209899803`,
  workflow SHA-256 `5f0eed6a6ca4350031eabbc2901b4b54a1af80f94028210261494224203817f9`.
- Original artifact17825096056 is `v1-original.zip` (25,854 bytes,
  SHA-256 `f1a83fbc42c0275b21d0f32fa75d1ff7647666be161f411990ecc990c447c17c`).

Actual baseline4 tests/11 markers, new decoder8/18, full native crate23
(harnesses5/6/4/8/0) and format check all pass. Clippy actually exited101:
inconsistent digit grouping in the signed-position extrema test and excessive
decimal precision in the independent SH numeric oracle. No product decode or
native test failed. The strict wrapper correctly remained inconclusive/nonzero.
The 854-byte original classifier receipt SHA-256
`026c76f834924debaa291b693677adda3e8fb67d919e87a4a426c7f39673f0a4` was
independently replayed byte-for-byte.

## Exact V2 two-test-literal normalization and strict pass

- Run [51725763594/job159902894972](https://github.com/OnourImpram/tria-rs/actions/runs/51725763594/job/159902894972).
- Exact tested source `87f1dda81389d229e918d66cf5da1478eabcdc6a`,
  tree `bad418c76fca45cdcd6e3258a5f8fd7ab288298c`, direct V1 child.
- Helper `be008d19751c3c17873aa18cd4b331912a6ebce5`,
  tree `e9f07bee81c237ac62d3585e6d4a915e2fd27ea7`,
  workflow SHA-256 `8e307aac594da985705ec6157060699433835748b679c42b62c36a19c2d722eb`.
- Original artifact17825166729 is `v2-original.zip` (25,346 bytes,
  SHA-256 `7c476f51044799cc3aa2f0d1c308e925f238fa8f98c52edfaa712dcc6f812687`).

The exact V2 Git comparison is ahead1, behind0, two modified test support
paths only, each +1/-1. Both emitted Clippy suggestions preserve the exact
IEEE 754 binary32 value:

| Test literal V1 | V2 | Identical f32 bits |
|---|---|---|
| `2047.999_8` | `2_047.999_8` | `0x44fffffe` |
| `0.122_150_625` | `0.122_150_62` | `0x3dfa2a1b` |

The proof is independent decimal-to-binary32 rounding, exact affected
source-file blobs and inverse single replacements. All7 actual native commands
pass in V2; same original baseline4/11, decoder8/18 and full23, strict
Clippy and rustfmt exit0. Both classifier replays produce exact original
receipts (`confirmed_native_spz_v3_data_decoder` in V2, 825-byte receipt
SHA-256 `22348ab2d96d1dbd123b019e18cbd61781778fa3879f9018929e0de1fb899e78`).
All18 SPZ decoder markers, all11 retained PLY markers and the original PLY
classifier receipt are byte-identical between V1 and V2. The decoder tests
actually evaluate the independently authored 146-byte wire, 94-byte
fixed-Huffman gzip, complete SH degrees0–3, view-dependent projected data
against the separate Classic PLY oracle, exact opacity and signed positions,
four omitted quaternion axes, bounds before large allocation, 18 malformed
gzip/member cases and optional header metadata/CRC. This is not an image
parity claim, and the initial strict failure is not overwritten.

Both original ZIPs have 28/28 CRC-valid members, 27 manifest-covered
member hashes and exact 109 source pins. Only the two exact literal-file
pins differ between receipts. Actual native closure plan confirms that
removing the single direct `flate2` edge restores every prior byte in
each of the five lockfiles; the existing version1.1.11/checksum is reused.
At the V2 source, Web source closure209, Studio189 and crate426 inputs,
19 expected crates, 393 ordinary/75 generated members, 26 shared
references/13 copies/14 rewritten sources; the tria-splats archive plan
contains exactly14 members (both support fixtures included). Web and
Studio input digests are identical to V1; only the crate closure digest
changes due to the two test support literals. Actual staged archive and
fresh downstream per-platform validation are separate release gates.

The two raw ZIPs are canonical originals, not duplicated elsewhere in
this evidence set. The complete independently replayed outputs are
`v1-independent-audit.json` and `v2-independent-audit.json`. These preserve
actual raw-result classes, all member digests, exact source/closure pins
and the actual runtime/strict distinction. SHA256SUMS binds this evidence
set. No failed result has been recategorized as a pass.
