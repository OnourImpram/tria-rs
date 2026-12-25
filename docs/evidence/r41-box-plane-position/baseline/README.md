# R41 native physics baseline originals

Two complete actual native diagnostic profiles, not synthetic results. Original helper `f58f5894d19d720f54938e128b2b2d7e3b7af3a2` tree `f1d93bc3a566c6063580a18f02273596a6cbb10a`, detached test-only common `cc4b0416584433fa969c2c157b7c2186e0380450` tree `6fc0072e637a23d0b6cca0f9b419d14191c4d7ba`, parent accepted R40 `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`.

Actual run 51723208835; debug job 159894582901 artifact 17823518043, release job 159894582755 artifact 17823907058. Both complete with wrapper success and actual Rust-test exit 101 for the intended sole named failure, not a build error. Both original archives are 10,340 bytes, provider digests recorded in `SHA256SUMS`. Original archive inventory exactly twelve regular members, all eleven members of each internal SHA manifest, exact twenty-one source pins, exact profile/lineage and original owner guard. Independent replay of each raw log byte-identical to the archived classification and to each other.

Observed complete `confirmed_guarded_red`: 240 rows, 168 controls, 72 faults. Maximum finite quiet persistent gap 0.692000389. All candidate second steps have zero contacts and the same position as the first. The quiet/geometry/role controls guard actual zero linear and angular motion; no inferred full physics correctness. See the independent receipt for exact case ranges, hashes and toolchain.

Run `python3 -B docs/evidence/r41-box-plane-position/baseline/independent-audit.py` to independently replay the exact originals and compare stdout to `independent-audit.json`. This is an offline original evidence verifier, not a new native runtime. The two ZIPs are preserved once here; no duplicated expanded raw logs.
