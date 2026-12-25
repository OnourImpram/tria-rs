# R40 test-only native filtered-ray capability design

**Not yet executed on Rust.** This round proposes an additive controller query, not a failure of the existing raycast contract. Accepted base `1f5a977e8ba2483683a30eb0477fcaf36140da16`, tree `66008101d278b87d60c81bd4cd431864d75f2cb4`. Existing physics source is unchanged from the strict R39 v3 native replay. The old query in `crates/tria-physics/src/lib.rs` blob `cbc3ae6d46394a6eee1b5c42c5a52bef018d440e` explicitly reports containing primitives at distance zero, skips sensors, selects by precise internal f64 distance and lower ID on exact ties. No self-exclusion/filter variant is available. The collision ray geometry blob is `e2ca2dd6be13c5b53a028df730af47511b3c431b`; existing R12 ray oracle blob `e076cc84d291cdd84e14a9ade872d8ab4327a5d7` remains untouched.

Practical scenario: from an upright controller center at y=1, a ray directed downward has distance zero to its own collider, but a ground probe needs the closest *other* eligible surface along that same ray. For the tested capsule (r=1/4, cylinder half-height=1/2), a platform top at y=1/4 should be hit at distance 3/4. With a shallow overlap (platform top5/16), the distance is 11/16. Excluding both self and platform reaches the plane at distance1. Moving the ray origin instead does not preserve the requested distance and can miss overlapping supports. The existing raycast is correct; this is a genuinely useful missing capability.

Proposed sole additive native method:

```rust
pub fn raycast_filtered(
    &self,
    origin: Vec3,
    dir: Vec3,
    max_dist: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Option<RaycastHit>
```

The old raycast delegates an allow-all predicate without modifying its geometry or internal t comparison. Sensors remain automatically excluded before predicate invocation. Invalid query input returns None before invoking predicate; accepted primitives containing the origin still hit at distance zero, exact cutoff and stable lower included BodyId ties preserved. Predicate is evaluated before existing narrowphase with body metadata; callers should not rely on invocation counts outside the current deterministic linear traversal. No new SDK/WASM/TS API, shape geometry, collision response, broadphase, CCD, physics state mutation, or performance claim. Native API only.

## Separate actual legacy runtime and compile/API baseline

Do not run a whole-package baseline suite against this test-only object: the separate feature acceptance target intentionally calls the not-yet-present method exactly once at line15. Run the **legacy positive** target and the **compile-only** feature probe separately in debug and release. Add `--release` after `cargo test --locked` for release, preserve raw stdout/stderr/exit files, do not conflate compiler exit with runtime failure:

```sh
set +e
cargo test --locked -p tria-physics --test r40_raycast_legacy_controls -- --nocapture --test-threads=1 > legacy.log 2>&1
printf '%s\n' "$?" > legacy.exit
cargo test --locked -p tria-physics --test r40_filtered_raycast --no-run --message-format=json > api.jsonl 2> api.stderr
printf '%s\n' "$?" > api.exit
set -e
python3 -B docs/evidence/r40-filtered-native-ray/guard.py baseline legacy.log legacy.exit api.jsonl api.stderr api.exit classification.json
```

Required legacy actual success: exact three named tests, 24 self/support controller rows, three precise controls, four two-sided surface rows and six invalid-query controls. Each legacy self hit is positive expected behavior, not a red. Expected missing capability only: compile exit101; one exact E0599 missing `raycast_filtered` on `&PhysicsWorld` (or the fully qualified same type), exact call span in the separate feature target, no other compiler errors or produced executable, exact unsuccessful build-finished. The guard permits at most the exact matching one-error compiler abort summary. Any unrelated compile error, legacy runtime failure, unexpected compile success, missing/duplicate/incorrect diagnostic or raw result is inconclusive. The baseline success verdict `legacy_positive_api_absent` is **not** an old-runtime defect. At this source-only stage none of these outcomes is claimed measured.

## Corrected acceptance (after root authorizes implementation)

Same legacy positive controls and actual API compile probe with exit0, produced feature executable and successful build-finished. Run the feature target actual debug/release:

```sh
set +e
cargo test --locked -p tria-physics --test r40_filtered_raycast -- --nocapture --test-threads=1 > feature.log 2>&1
printf '%s\n' "$?" > feature.exit
set -e
python3 -B docs/evidence/r40-filtered-native-ray/guard.py corrected legacy.log legacy.exit api.jsonl api.stderr api.exit feature.log feature.exit classification.json
```

Expected five tests: exact ordinary controller geometry/shape/role/insertion order and state unchanged; exact accepted tie and sensor/metadata predicate role; independent seeded mixed-geometry precision oracle (240 cases, predicted 125 hits/115 misses/32 recovered next hits after excluding true nearest, verified in purely analytic Python/JS); exact old/accepted rotated mesh and plane paths; 8 invalid inputs invoke no predicate, 8 inside/zero-cutoff old bit equality. Every allow-all comparison checks f32 bits, not only equality. Seeded oracle reconstructs binary surface locations and filter masks independently of claimed Rust rows; nearest IDs and rounded distances must match, x points within 1e-6, plus native assertions for normal and other coordinates. All old R39 full physics and R12 tests must remain valid with strict Clippy and fmt; no general throughput, broader physics or browser claim.

`guard-self-test.py` and its receipt are synthetic parser-only preflight, not actual Rust results. They test three accepted synthetic result patterns and 22 malformed variants without invoking native tests. Actual scoped/multiple profile runs and full integrated release gates are independently required.

Exact test/guard bytes at this test-only draft:
- Legacy test blob `1b32ca8de1d5413e9ebfd9b6fb0eb42d24c653c1`, SHA-256 `e19e001b8fa3c5aca10960f693ca69f19ccb52a53b389c370b513fa9689a9bb3`, 7154 B.
- Separate feature test blob `329651a0932b56b52be26c9a6a170cff9bdff1c1`, SHA-256 `059deb4ed85d9d4fcc11e9c2c10694d20858603ed751c55450aa1e6eddc5a051`, 15342 B.
- Guard blob `82f27598e5c486bf41a486ba1888853b8c15a748`, SHA-256 `3a07fe86cf3a8acf0ea28e5e9f6ae90824b70129d384b0a66125765a61d669df`, 15068 B.
