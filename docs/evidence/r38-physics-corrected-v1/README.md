# R38 corrected native physics v1: runtime passed, strict wrapper failed

This is the original immutable artifact of combined helper `09945b38cd4ca1dcae987d48aa4de2ffaa9161ec`, run [51691670000](https://github.com/OnourImpram/tria-rs/actions/runs/51691670000/job/159791337036), artifact 17811059102. The tested detached source was `3f913fea9976670fd13b852a7878028479404692`, tree `433332de689798823826556179551df83763f279`. Rust 1.101.0. This receipt does not assert a successful overall gate.

The already retained two R38 guarded original baselines are in `../r38-guarded-native-baselines/`, with their own independent audit, and are not duplicated here. Their 48 actual faults recovered the target-length rod from exactly coincident anchors incorrectly (remained collapsed); 104 compatibility controls passed. On corrected v1:

- All ten actual runtime commands returned 0. The full native physics suite completed **234 passed, 0 failed, 5 ignored** in each of debug and release.
- Both profiles reported all 152 named rows: 104 unchanged control rows and all 48 guarded collapses restored in the first step and still correct after 64 steps. For example the fixed-A origin-X rod goes from centers -0.5 and +0.5, with coincident anchors at zero, to centers -0.5 and +1.25 and anchors zero and +0.75, with no linear/angular velocity. Guarded equal/unequal-mass cases, both ID and endpoint orders, translated mirrored placement, reset from valid shorthand, unrelated-body and contact/trigger controls also passed. The private TwoSum true-gap tests including H=2^56 passed. Prior R31–R37 exact guard rows and all required named controls passed.
- Strict Clippy **101**: one test-only `assertions_on_constants` on `assert!(TINY > 0.0 && TINY < 1e-5)` at fixture line 373. Strict fmt **1**: exact 16 emitted hunks in private joint tests (4) and the public fixture (12). The actual wrapper failed; both original diagnostic logs remain in the archive. The follow-on patch applies the emitted formatting and inline const assertion preserving the bound without changing the preceding runtime represented-gap assertion. No actual strict green or later source runtime is inferred from the v1 result.

## Independent raw replay

Outer archive: 157304 bytes; SHA-256 `36127f484b4bccd09a98c7b10a8ee2927d0f2552847a241e167f5dcead2d75dc`. All 37 ordinary ZIP entries and CRCs checked; all 36 non-manifest entries exactly match the internal SHA256SUMS. Detached source, helper, tree, 113 exact changed-path pins and 29 prior-physics anchors inventoried. The archived classifier was replayed directly in memory against immutable ZIP logs. Its output and generated receipt are byte-identical to the archived canonical JSON/log (`2bf190fb6f581770c5e401ce2821c1b7b903f2b456881b75dfc8fbfff99e83d8`). Old control and stable input/compatibility digests are identical to the original baseline, and R38 classified rows are identical between profiles. All R31–R37 strict replay gates passed again.

Reproduce the independent inspection using only Python stdlib and the original ZIP (no native test execution, extraction or external access):
```sh
python3 -B physics-independent-audit.py r38-physics-corrected-v1.zip
```

The committed independent-audit.json is the exact replay receipt. This is narrow evidence for position-only true-zero positive-distance recovery with distinct centers; not a guarantee of arbitrary underdetermined joint recovery, generalized solver stability, or physical GPU/browser behavior.
