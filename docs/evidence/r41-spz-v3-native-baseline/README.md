# R41 existing PLY and additive SPZ boundary: original native evidence

Original actual [R41 baseline workflow job](https://github.com/OnourImpram/tria-rs/actions/runs/51723208835/job/159894582509)
completed successfully. The exact artifact
[17824017763](https://github.com/OnourImpram/tria-rs/actions/runs/51723208835/artifacts/17824017763)
is preserved once here as `original.zip` (5,858 bytes, SHA-256
`b27940ec4ae392a2afcaeba913f5501a6e9bdf0cea9d9469379f122c6f7af30e`).
It has 13 members and 12 manifest-covered member digests; all CRCs,
manifest digests and exact 21 source pins independently verified.

Tested immutable R41 common test-only source
`cc4b0416584433fa969c2c157b7c2186e0380450`, tree
`6fc0072e637a23d0b6cca0f9b419d14191c4d7ba`, via workflow-only helper
`f58f5894d19d720f54938e128b2b2d7e3b7af3a2`, tree
`f1d93bc3a566c6063580a18f02273596a6cbb10a`. Direct accepted base
`f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`; actual rustc/cargo1.101.0.

Exact selector:
```sh
cargo test --locked -p tria-splats --test r41_spz_v3_baseline -- --nocapture --test-threads=1
```

Actual RC0, 4 passed, 0 failed/ignored/filtered, 11 strict markers.
All four independently authored grouped SPZ wire/framing cases and
four degree0–3 numeric Classic PLY oracle cases passed. The existing
strict PLY parser retained endpoint/count checks; both existing strict
and legacy PLY correctly rejected the valid 169-byte stored and
94-byte fixed-Huffman gzip containers as an unterminated PLY header.
The separate static grep on the accepted pre-feature source returned
exit1 and zero bytes for the proposed additive API. These are
**positive existing-contract and unsupported-format controls**, not
a behavioral regression or a native SPZ decoder test. No third-party
model, sample, weights, rendering or Apple output was used.

The independently replayed exact original classifier produced identical
317-byte receipt SHA-256
`d805ffe46f429eb89ce0b07f0f8d9cf127fef54d7ba87c7e7fb8875ad9f8856d`,
status `confirmed_existing_ply_boundary`; its 11 pure synthetic
positive/negative controls also passed. The raw actual log, exit status,
manifest, toolchain, helper path inventory and source pins are in the
single original ZIP. `independent-audit.json` is the exact independent
verification output. `independent-audit.py` replays it using the
original ZIP, the exact helper YAML (SHA-256
`cc2e1bb9649c775e49e2ccac77674e0097643104f19519406ebd67b592755dd2`;
read from the helper commit), and unmodified
`scripts/verify-r41-spz-v3-baseline.py`. Its only non-stdlib dependency
is PyYAML for parsing the original workflow. This is offline verification,
not a second native run or a corrected decoder validation.
