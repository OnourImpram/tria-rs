# R39 corrected native physics v2: runtime and Clippy passed; formatter diagnostic retained

Original exact debug/release artifacts from [run 51702579837](https://github.com/OnourImpram/tria-rs/actions/runs/51702579837), helper `0ce05d08ad512f787b5fac94df902501d4f68327`, tested detached source `6da82cb4b7cbe37b0f95c8675deaa59a9547136a`, tree `6b65afd1acd86bbd6754f8f2c233e10686e96edd`. Both original guarded red baseline archives and the initial corrected-v1 named-runtime/parser diagnostics are retained separately; no raw archive is duplicated here.

Both profiles actually completed the exact named test and the full physics suite with RC0: **237 passed, 0 failed, 5 ignored** in each. Exact same 217 R39 full/named row and summary markers; 216 named rows, 184 old controls and all 32 candidate cases matched. The original control and stable-input hashes equal the original guarded red receipts. The complete parsed corrected result is identical in both profiles and to the independently replayed corrected-v1 named results (SHA-256 `42c9400170856307c03eb35a6b68b883e53d425afc29dedbae62ec6301f52c05`). The original classifier and the strict exact-success-line adapter are unchanged and archived inside each ZIP.

The actual debug all-target/all-feature Clippy command completed RC0. Debug rustfmt check returned 1, identifying precisely 15 test-only emitted formatting hunks (4 in the collision private-test module, 11 in the public R39 fixture). No production behavior changed in the subsequently proposed formatter-only amendment; its actual strict green remains pending. Debug wrapper thus failed solely on formatter output. Release wrapper succeeded (only runtime gates are executed in release).

Independent audit verified provider outer hashes, regular unique ZIP entries/CRCs, every inner SHA256 manifest, exact 98 source path pins, owner and adapter bytes, original result receipts and all actual exit records. It replayed original named raw logs using their archived adapter and owner guard, and compared every R39 marker with the corresponding raw full log. It also compared the exact raw R31–R38 numerical marker sequences (530 per profile, identical order and values, SHA-256 `978d1b19c9664f66d3221efac93783efd1a23337e4f42adc5122627326511d7d`) and the full named-test inventory to the previously independently validated R38 strict v2 artifact. All 239 previous named results remain, plus exactly three R39 tests. This checks old guarded markers without manufacturing standalone prior invocations or claiming fresh prior-driver executions.

Reproduce this independent read-only audit with the original ZIPs, including the already-retained prior R38 strict v2 archive:
```sh
python3 -B physics-independent-audit.py r39-physics-debug-corrected-v2.zip r39-physics-release-corrected-v2.zip ../r38-physics-corrected-v2/r38-physics-corrected-v2.zip
```

The evidence is scoped to exact discrete spherical-plane overlap repair and retained native physics regressions. It does not establish general plane numerical accuracy, arbitrary CCD/solver stability, or final distribution/browser verification.
