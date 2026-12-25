# R39 formatted sphere-plane overlap correction: actual native v3

This evidence records the physics-only replay on exact integrated candidate `04ffe8631f285cbea4fd8d1aba6966dad6e6412f` (tree `4acee80649a232c4eacc0783bcbe9b39323d15ea`), not a new behavior change. Temporary workflow-only helper `0a2645a4a41856ffc7c367c7dc80ea08960214e1` (tree `9921ff2f937af1cd1deb05c8ef60a723defec838`), run [51703394572](https://github.com/OnourImpram/tria-rs/actions/runs/51703394572), detached and verified all 116 pinned paths both before and after actual execution. Debug job 159829934442 and release job 159829934129 completed successfully. The separately retained v1 named-harness parser-only wrapper failure and v2 formatter-only wrapper failure remain in their respective evidence directories. The only subsequent physics source changes were the 15 actual emitted formatting hunks confined to private/public tests; the production prefix and test numerics were unchanged.

Both profiles ran the exact original named public regression and the complete tria-physics package. The unchanged owner classifier and exact named-success adapter independently replayed from original logs: 216 rows, 184 positive controls and all 32 formerly faulty candidates matched, zero faults, RC 0, classification SHA-256 `42c9400170856307c03eb35a6b68b883e53d425afc29dedbae62ec6301f52c05`. Full physics: 237 passed, 0 failed, 5 ignored per profile. Each full log contained exactly the same 217 raw R39 markers as its named run. Actual control and stable-input digests match the original guarded baseline in `../r39-guarded-native-baselines/`. The prior R38 strict full logs also supply an independent comparison: all 530 numerical markers from R31–R38 retained exactly in each full v3 log, including ordering, and all 239 prior test names retained with exactly three newly added tests. This is not a claim about untested physics domains or performance.

Debug additionally ran strict all-feature/all-target Clippy and rustfmt with RC 0 and an empty rustfmt diagnostic. Release both named/full exits 0. Every original archive member was independently verified including CRC, regular path inventory, original manifest, lineage, owner/adapter bytes and full/named log receipts. The raw ZIPs are recorded exactly once here, without regenerated contents or log substitution.

| Original provider artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| 17815968465 debug | 51232 | `5508c91d44028ef75e52de8a1b89184185a9fe66095c10c11c3fda981275efbc` |
| 17816062762 release | 50218 | `864d10af1e71d1c8dbd5e2a580f76f788bf5aab7a27bb0492698a4d92f5e1a9c` |

Reproduce the independent evidence audit from this directory (pure Python, no native rerun):

```sh
python3 -B physics-independent-audit.py r39-physics-debug-corrected-v3.zip r39-physics-release-corrected-v3.zip ../r38-physics-corrected-v2/r38-physics-corrected-v2.zip
sha256sum -c SHA256SUMS
```

The source-scoped native gates do not substitute for the integrated release, browser, packaging or cross-platform final gates.
