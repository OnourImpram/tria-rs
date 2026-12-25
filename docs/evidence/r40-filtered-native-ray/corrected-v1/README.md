# R40 actual native filtered-ray corrected v1: runtime green, debug fmt-only failure

Exact corrected integrated source `3e4497620c6d8baa21d9a3b6942c5156c993fb45` (tree `eaac6c88f90c4159f94ac5be26b8586b26fe5dde`, parent `5060469085c23c2f6dc7837f748bd9cce11c2cad`), temporary helper `165f32de07ae485e5b6243abe89110f9707e742a` (tree `3faf51231c67e48aa1cb07dd7e3409fe89170d3e`), [run 51713616505](https://github.com/OnourImpram/tria-rs/actions/runs/51713616505). Debug job 159863333994 failed its final wrapper because of strict rustfmt alone. Release job 159863334384 succeeded. The original test-only baseline with valid legacy runtime and absent additive method is independently retained in `../baseline/`, not duplicated here.

Both actual targeted profiles returned RC0 for legacy (3/0/0), separate new API compile (actual feature executable), and feature runtime (5/0/0). The immutable independent guard reproduced each actual classification byte exactly: `additive_api_accepted`, 24 controller rows, all 240 independently seeded rows, 125 hits, 115 misses, 32 recovered next hits when nearest was excluded. No new collision geometry, solver, SDK, or performance claim. Full actual native physics returned RC0, 246 passed, 0 failed, 5 ignored in each profile. All 747 R31–R39 numerical markers retained exactly, 242 old named tests plus precisely nine new names (including the doc example). Legacy 34 paired full/named markers match the original old baseline exactly, SHA-256 `a212b28580dd0c6282c896187655115ed29fa005fd46e0b25688b43ae2d9cf7a`; feature 272 paired markers identical within and across both profiles, SHA-256 `398ecfd037cb1c92536bd29d6c216aa136c4dbd12df80c26733e779536c99e99`.

Debug strict all-targets/all-features Clippy returned RC0. Debug rustfmt returned RC1, sole wrapper failure; the exact original diagnostic SHA-256 `b3600ac5394b2a1e2cb81f8a0ef88d0760ef2f53202a7596cb4c13f423790dfb` contains nine emitted hunks across lib.rs (one line wrap), filtered test (five hunks), and legacy test (three). Both original archives and raw exits are preserved unaltered. The included read-only formatter prediction applies exactly those nine hunks to represented source bytes; compact tokens identical allowing optional trailing comma formatting, exact call line15 and doctest line2135 unchanged. This is a prediction from actual emitted diagnostics, not a claim that v1 formatting passed. The later normalized actual source and clean native verification are separate.

| Original provider ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| 17820203188 debug | 53262 | `40996f0ac601f15ed00e7e766c8d8ef39c4fb790f71666a623aa6524cb4a9084` |
| 17819859078 release | 51313 | `7fd009d6329a8b4952b652d24febfb8cf7dc7fc26e1f92be4b3117905804058e` |

Independently audited exact original outer provider bytes, CRC, all regular paths, debug 23/22 and release 20/19 ZIP/manifest members; every manifest member, exact 147 source pins, toolchain and separate raw exits, original owner guard and synthetic preflight, exact prior R39 archive SHA, full prior and new raw marker sequences, and exact new/retained named inventory. Original debug and release classification SHA-256 `07a665e8c9e6e2256a3f0ed9cea268367f35646758df551ccbdee3a8cb6edd38` and `c9c59c5185e2f2ffd37429b39c6c03f3cd83b1193995dd0276a4289252a51b2c`. No regenerated/altered ZIP or diagnostic substitution.

Pure Python independent replay, from this directory:

```sh
python3 -B independent-audit.py debug tria-r40-physics-debug-corrected-v1.zip ../../r39-physics-corrected-v3/r39-physics-debug-corrected-v3.zip ../guard.py ../parser-only-preflight.json
python3 -B independent-audit.py release tria-r40-physics-release-corrected-v1.zip ../../r39-physics-corrected-v3/r39-physics-release-corrected-v3.zip ../guard.py ../parser-only-preflight.json
sha256sum -c SHA256SUMS
```

Actual full integrated strict formatting/fresh binding, platform and distribution acceptance are not asserted by this v1 evidence.
