# R38 corrected native physics v2: all strict gates passed

Actual immutable artifact of combined helper `882dfab31a610f8595dd8c2de1e0ffa260e5c1a9`, run [51692916523](https://github.com/OnourImpram/tria-rs/actions/runs/51692916523/job/159795491284), artifact 17811826250. Tested detached source `fa0494e225db41032e06999a5949accff0782a96`, tree `e66af97437ddb83e35fc9a648fbcd0d893b52cef`. Rust 1.101.0.

The two guarded R38 original native baselines (48 confirmed faults, 104 controls) are retained once in `../r38-guarded-native-baselines/`. Original corrected v1 runtime and strict-failure diagnostics are retained once in `../r38-physics-corrected-v1/`. No baseline or v1 raw archive is duplicated here. V2 applies the 16 exact formatter hunks and inline const bound assertion previously emitted by the v1 strict checks; production behavior of that narrow position-only correction is unchanged.

## Actual strict v2 results

- All 12 commands returned **0**, including strict all-features/all-targets Clippy with `-D warnings` and crate rustfmt check. A nonfatal workspace manifest authors warning remains separate from Clippy lint failures. rustfmt output was empty.
- Full physics: **234 passed, 0 failed, 5 ignored** in each of debug and release.
- Both profiles report the exact 152 named R38 rows: all 104 compatibility controls unchanged and all 48 guarded positive-distance zero-gap cases restored after one step and still correct after 64. Distinct center geometry, fixed/equal/unequal-mass modes, both body and joint endpoint orders, translated/mirrored frame, reset scenarios, invalid/tiny/nonzero/ambiguous and unrelated controls preserved. Private large-coordinate true-zero TwoSum and cancellation guards pass. All previous R31–R37 exact guard rows and required named joint regressions passed.
- Entire classified result object of both profiles exactly matches the independent v1 runtime result object (canonical JSON SHA-256 `a0c7653ab84c7af296534f10553dff6e29816eb8b0b91cc3e49343d04807b6cb`). R38 classified rows are identical between debug and release and retain the original old-control/input-compatibility digests. This is a full actual strict replay, not an inference from earlier successful runtime.

## Independent raw replay

Outer archive 155285 bytes, SHA-256 `4669efcb4a33fa22a1beef56cab930b2119a59d12333d77274af9e8ae4b814ee`. All 37 ZIP entries, CRCs, 36 non-manifest member hashes, source lineage, 123 integrated path pin rows and 29 prior physics anchors checked. Exact embedded classifier (81,705 bytes) replayed directly in memory against original archived logs. Generated JSON and stdout exactly match both archived classification members (`8e07a7dc2e587395532766f033e487ee9193a8c9bc793b198c48117a9f06ff17`). Strict all-zero exit inventory independently verified.

Read-only reproduction with Python stdlib and the original ZIP; no native execution, extraction or external access:
```sh
python3 -B physics-independent-audit.py r38-physics-corrected-v2.zip
```
The committed JSON is the exact independent audit receipt. This evidence is limited to the scoped native engine, including true-zero positive-distance positional recovery for distinct centers. It is not a claim of arbitrary underdetermined joint recovery, whole-scene solver stability, browser/GPU parity or final distribution verification.
