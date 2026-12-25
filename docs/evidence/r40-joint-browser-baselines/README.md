# R40 actual joint browser baselines (canonical originals)

These are the two exact provider artifacts, stored once for both the SDK
VideoFrame and temporal renderer investigations. They are baseline
evidence, not evidence that a proposed correction passes. Do not duplicate
these ZIPs or their extracted raw arrays in other owner evidence folders.

| Original | Actual run / job / artifact | Bytes | SHA-256 | Entries / manifest rows |
| --- | --- | ---: | --- | ---: |
| [v1](original-v1.zip) | 51711557231 / 159856692444 / 17819850749 | 125992 | `2618c6e7d0a600f5a1bb1ccff57dd77c13652268aea1ad18c859443cfaada622` | 87 / 86 |
| [v2](original-v2.zip) | 51712240264 / 159858895502 / 17820121091 | 271599 | `4a1f4d318fca9354a3d53a371c9f9c1ea424dee579a25f7d99a6eb0ac1fddada` | 262 / 261 |

- Original v1 helper `5aee79a7a2ad575c51f8a7adedc7a70562129b5a`,
  common test source `d0555936863adf454fa232f2e0ae8fb04f06af80`.
  Original archive SHA256SUMS digest
  `364abf48404c5293b10aa48cd6465dbf7248d9dc9e246b1169ec46ae73d0c6b9`.
- Original v2 helper `313839afd488da2ce173b99179c699c881538dab`,
  common test source `12a70298ada421ade8bb8428d5a25030a4567495`.
  Original archive SHA256SUMS digest
  `dd2895e7c4f32422b6c937fc3b7eceb45558b37e246ea85c125d753270c7633d`.
- Both used the exact final bound R39 package
  `1f5a977e8ba2483683a30eb0477fcaf36140da16`, tree
  `66008101d278b87d60c81bd4cd431864d75f2cb4`. Original R39 fresh
  producer run 51703811442/job 159831301524/artifact 17816762699,
  4969057 B, SHA-256
  `59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d`.
  Actual prior npm archive 2426951 B, SHA-256
  `9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7`,
  65 members, binding 208 inputs/11 outputs.

## SDK owner: actual observed result and independent raw audit

The v1 browser VideoFrame lane stopped before any SDK import because
Chromium normalized the requested cropped VideoFrame coded storage to
2×2 and visible offset zero while retaining displayed extent 6×2. This
is a genuine fixture limitation, **not runtime target red**. The
separate v1 actual installed TypeScript lane independently confirmed the
additive direct VideoFrame exclusion: six real compile cases, eight
precise target TS2345 errors, existing and structural negative controls.

The v2 fixture and matching guard admit exactly the two legitimate
requested or normalized cropped representations, without dropping the
independent native pixel, scene, texture ID, caller lifetime, and
closed-frame controls. Actual bundled Chromium 151.0.7922.34, Node
24.22.3. All four actual independent Window/dedicated-worker × CPU/asset
entries completed. Eight direct frame create/update attempts hit the
exact old no-pixels error before native admission; 66 RGBA files, 46
scene exports and 46 exact installed requests. Independent native
reference pixels, genuine HTMLVideoElement controls in both Windows,
OffscreenCanvas controls, retained caller ownership and genuine closed
frame controls were complete. The v2 runtime original exit was 1,
strict receipt guard exit 0, classification confirmed_guarded_red. The
v2 installed TypeScript 6.0.2 lane separately reproduced the exact
eight intended errors across six cases and 12 installed public
declaration resolutions; original exit 1 and guard exit 0. This is
evidence for a practical additive interoperability feature, not a claim
that direct VideoFrame was previously promised.

Both complete original ZIPs were independently verified for file safety,
CRC, manifest hashes, prior fresh package 65-member identity, complete
binding, literal fixture/guard pins, and original guard receipt replay.
The precise audit scripts, exact audit inputs, and actual output JSON
are preserved in [sdk-v1](sdk-v1) and [sdk-v2](sdk-v2). Reproduce each
read-only audit with the exact original R39 fresh producer ZIP (which
is not duplicated here):

```sh
python3 -B sdk-v1/audit.py original-v1.zip R39-fresh-original.zip < sdk-v1/audit-inputs.json
python3 -B sdk-v2/audit.py original-v2.zip R39-fresh-original.zip < sdk-v2/audit-inputs.json
```

The independent guards run as pure readers of preserved actual evidence,
not browser/test/compiler reruns. The actual per-case JSON, direct
compiler logs, image/scene bytes and original exits remain inside the
canonical originals. The temporal renderer owner's distinct assessment
of its lanes references these same ZIPs; these SDK receipts make no
temporal renderer conclusion.
