# R40 exact final-candidate distribution and clean repack

This is scoped evidence for the actual Linux distribution producer on exact candidate `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, tree `aebc9276aad0ab4cf0e75bda904a1238936015f0`, direct parent `e64ab0592e6b49aa00ae48e16ab2e315c30fbbb8`. The actual mandatory workflow run `51718368212`, Linux graphics job `159878774967`, completed success and produced the original provider artifact `17822942224` (`tria-distribution-linux`). The complete mandatory workflow assessment, including the separate observed desktop Apple WebKit smoke failure in this run, is not established by this distribution receipt. No merge, branch update or publication is implied.

| Exact object | Bytes | SHA-256 |
| --- | --- | --- |
| Original provider ZIP | 27,365,516 | `3fb5fee203f386401bf71ab95cab47ee085d26bcb63fc14e21d0e8e7caeaa845` |
| Original inner distribution | 28,052,499 | `241971fa1f83716680d2c2aca04493099b583768963c04ba1fd2aa97a2e190d6` |
| Independent clean extracted repack | 28,052,499 | `241971fa1f83716680d2c2aca04493099b583768963c04ba1fd2aa97a2e190d6` |

The provider ZIP has one exact regular member, the source distribution ZIP. The inner original has 3,754 unique regular entries, 3,753 exact checksum rows, full CRC verification and manifest SHA-256 `c8925e78603a25750edcd379dd44f9adf2181b79b28b7d65cc40906f6297cb3a`. All 3,730 source paths were independently derived from the immutable final Git tree and compared byte for byte; source-row digest `2a52398b38ccf3385331901ac55e5e97e9c91f35f5e4c825480a2f0b42779e6e`. Distribution counters: 3,752 project files, 63,473,405 project bytes, 364 Rust files/153,392 lines/5,678,450 bytes, no vendor files or bytes. Bound inputs/outputs: Web 208/11, Studio 188/1 and crates 419/19. All six actual archive compilation/test gates, 22 product artifact validators, 19 exact nested crate inventories and the extracted consumer/include report passed.

The independent original-byte oracle verified 474 actual nested members: 372 ordinary and 14 narrowly sanctioned Rust relocations, 13 exact canonical relocated copies, 38 root license copies, 18 generated README files (one crate has a tracked README) and 19 staged Cargo.toml.orig files. All 75 generated canonical member rows have exact digest `deb7da4f05092fb7a15edfaa5e5e056160aeaf56e759f4bfa1446fb58b59d8c6`; exact staged original manifests include 66 sanctioned version insertions, row digest `659650a395dca54a5d2a16bdf247c3fd9d89c6ab1ab31b541fd4cfd06c880bb7`. All five source-derived categories plus staged originals produce exact 474-row digest `dfaebea83062222dd19a633ee12389fa0639b85f5f1b45f5f20ec4cbca9abc3f`. These are exact source-consistency checks, not cryptographic authorship or authenticity attestations.

The actual original was retrieved once from the recorded provider. All independent verification and deterministic repack took place in a new isolated extraction; no build/compiler/test/runtime was rerun. Original and repack bytes were compared directly, every extracted member was unchanged after repack, and both archive/extracted verifiers and the Web source-binding check passed. The outer/provider binary and inner/repack binaries are not duplicated in the repository; the immutable original provider identity and exact executed audit source/config/receipt are kept here. The root independently confirmed all source bytes, complete manifest and identical repack.

To reproduce without rebuilding, obtain the same original provider ZIP and immutable Git objects, and choose a path that does not exist:

```sh
python3 -B audit.py ORIGINAL_PROVIDER.zip NEW_EMPTY_OUTPUT REPO config.json
```

The exact full actual stdout is `receipt.txt` (8,202 bytes, SHA-256 `95c89c5e799604a311e7348d7b6cb7ff54020f922e078dbf5526f52bcddd7de1`). The audit's product source, provider pins and independent oracles fail closed on any mismatch. This next-round evidence-only directory does not modify the tested candidate, its workflow, or any release ref.
