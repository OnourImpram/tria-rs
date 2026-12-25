# R40 actual formatter-normalized native filtered-ray corrected v2

Exact normalized source `42b72ee86f9f196d18907980d4de66056026e03c` (tree `f959b0595333e811af9968dfc07052afda35e2da`, direct parent `a9084e2a67371c96db82b94ed9f1f677ff85f446`), temporary helper `b99a58a61ed480d16ed3ede34c529710cc3cd140` (tree `2a55a2c6b9821088d92bd0ca94ae822322b9b186`), [run 51714472164](https://github.com/OnourImpram/tria-rs/actions/runs/51714472164). Debug job 159866082004 and release job 159866081641 **both succeeded**. This is the actual strict replay after formatting, not a reconstructed success. The independently verified original legacy/absent API baseline in `../baseline/` and v1 actual corrected-runtime/formatter-only failure in `../corrected-v1/` remain separate, not replicated here.

Actual debug and release: legacy 3 passed; separate additive API compile RC0 and produced exact feature target executable; feature 5 passed; owner guard exact independent replay `additive_api_accepted`, 24 controller rows and 240 independent seeded accepted cases (125 hits, 115 misses, 32 next-hit recoveries after excluding nearest). Full physics each profile 246 passed, 0 failed, 5 ignored. All 747 prior R31–R39 numerical markers retained exact order and values, and all 242 earlier named tests retained plus eight R40 tests and the new doctest (251 names). Actual paired full/named R40 legacy markers34 SHA-256 `a212b28580dd0c6282c896187655115ed29fa005fd46e0b25688b43ae2d9cf7a` identical to original test-only legacy baseline; feature markers272 SHA-256 `398ecfd037cb1c92536bd29d6c216aa136c4dbd12df80c26733e779536c99e99` exactly match both original v1 profiles and both v2 profiles. Strict all-targets/all-features Clippy and rustfmt debug RC0, rustfmt log empty. Both actual full regression receipts verified exactly.

This verifies the bounded additive native controller query, preserving documented old raycast semantics, not general physics or SDK behavior, broader collision geometry, or performance.

| Exact original provider ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| 17821135614 debug | 53892 | `9536a5b5a427fc0bf0a5c6008a6bbdb5eb571e5fd72af4f8cb75d9eac8af5384` |
| 17821125013 release | 52874 | `46b2790b6c3153f996195e9f11e8ac114d141e8f2ea2ad23cc584695179dec1f` |

Independent audit of the two original immutable ZIPs: outer provider digest/length, CRC and regular path inventory, debug24/23 and release20/19 ZIP/manifest members, all member SHA-256, exact source/helper lineage and all 167 source pins, toolchain, raw exit files, exact owner guard/preflight bytes and replay classification, precise prior archive compare and full/named tests/marker sequences. Classification JSON bytes reproduced exactly; SHA-256 `cefeb56b319be88fe9e64a731029687d5cba8411b8b6be3d5a731d63a6a99035` debug and `136eee0d6be8365bedff15acc150ef044fdcc8b4b718b3ca0f4ff9dc4f8b3604` release. The three physics formatter-only source blobs match the exact previously independently predicted output from the actual v1 rustfmt diagnostic, retained in `../corrected-v1/fmt-expected.json`.

Pure Python independent replay from this directory (no native rebuild):

```sh
python3 -B independent-audit.py debug tria-r40-physics-debug-corrected-v2.zip ../../r39-physics-corrected-v3/r39-physics-debug-corrected-v3.zip ../guard.py ../parser-only-preflight.json
python3 -B independent-audit.py release tria-r40-physics-release-corrected-v2.zip ../../r39-physics-corrected-v3/r39-physics-release-corrected-v3.zip ../guard.py ../parser-only-preflight.json
sha256sum -c SHA256SUMS
```

No final browser, cross-platform, fresh binding or distribution acceptance is inferred from this source-scoped native evidence.
