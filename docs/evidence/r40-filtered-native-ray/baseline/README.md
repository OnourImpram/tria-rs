# R40 actual native additive capability baseline

Both profiles ran the exact independent legacy runtime and separate compile-only new-API probe on immutable test-only source `d0555936863adf454fa232f2e0ae8fb04f06af80` (tree `acb109a1fde682b0c29e6d585cf1ccf61b9ec34d`, parent `1f5a977e8ba2483683a30eb0477fcaf36140da16`), temporary helper `bb50786e0bc87689776e7613967d6ef58d1ca68c` (tree `29c591845ffcad037201117e3bdf80be38667667`), [run 51711464604](https://github.com/OnourImpram/tria-rs/actions/runs/51711464604). Debug job 159856390323 and release job 159856390231 both succeeded in the strict baseline wrapper. Physics production source was unchanged. This is a positive legacy contract and an observed missing **additive native API**, not an old runtime defect or a new capability runtime pass.

Both actual legacy commands RC0 with exactly 3 passed, 0 failed, 0 ignored. All 24 controller geometry/role/order/overlap rows, 3 precise nearest/cutoff controls, 4 two-sided surfaces and 6 invalid controls passed. All 34 retained raw legacy markers, including summary, were byte-identical in both profiles (marker sequence SHA-256 `a212b28580dd0c6282c896187655115ed29fa005fd46e0b25688b43ae2d9cf7a`). Legacy self hits at zero remain expected; the separate world without the self collider has analytic support distances 3/4 or 11/16 and ground distance1.

Separate actual feature target **compilation only** RC101 in each profile, exactly E0599 at the intended line15 public call `world.raycast_filtered(origin, direction, limit, include)`, same target `r40_filtered_raycast`, no produced executable and unsuccessful build-finished record. No unrelated compiler error. The original owner guard replay of genuine originals matched each stored classification byte exactly; semantic receipt identical across profiles, verdict `legacy_positive_api_absent`. The strict wrapper success means its expected capability observation was valid, not that the new feature ran.

| Exact original provider ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| 17819850446 debug | 8521 | `e7fd67b4708a11a7933afb0235c50a76b8c101e2c954a40c0063c6eb0e46af2e` |
| 17819412304 release | 8523 | `67b12c3dbdde2d0c70bda7246f461cc063706b3a7531a16e88255c9244cafa24` |

Independently verified both original outer bytes against provider digest, CRC, regular path inventory, 15 members/14 manifest members, full lineage and 21 source pins, original self-test, raw exits and exact owner classifier. The raw ZIPs are retained once here. Rust 1.101.0 / Cargo 1.101.0 actual. Synthetic parser preflight remains separately identified and does not count as native evidence.

Reproduce the original artifact audit from this directory (pure Python only, no native rebuild):

```sh
python3 -B independent-audit.py tria-r40-physics-debug-baseline.zip tria-r40-physics-release-baseline.zip ../guard.py ../parser-only-preflight.json
sha256sum -c SHA256SUMS
```

Actual corrected runtime, full physics and final integrated gates remain separate.
