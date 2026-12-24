# Round 25: waking sleeping loads when a kinematic support departs

## Native red reproduction

A unit-mass sphere of radius 0.5 rests on a stationary kinematic box deck (top y=0) under default gravity, with restitution and friction zero. Stepping at 1/60 s until naturally asleep yields center y=0.484124064, overlap 0.015875936. Command the deck to descend at 2 units/s. Its first step opens a gap, so the preexisting end-pose contact wake rule cannot see the formerly contacting pair. The sleeping load is skipped by integration and remains suspended despite the departing support.

A standalone native probe linked against the exact R24.1 release libraries (source `637674df9f9f5bf6d997821dfa156c2ab4bb704d`) measured the same outcome in both insertion orders:

| Observation | Dormant load | Explicitly woken control |
|---|---:|---:|
| First-step center y | 0.484124064 | 0.481399983 |
| First-step vertical velocity | 0 | -0.163445517 |
| After 60 steps, deck travel | -1.999999046 | -1.999999046 |
| After 60 steps, load travel | 0 | -1.999978185 |

The dormant load was still sleeping; the unrelated far sleeper, sleeper overlapped by a moving sensor and sleeper whose AABB touches a geometrically missing moving solid all remained unchanged. Sensor overlap was still reported.

The permanent regression suite executed on R24.1 production before the repair: **zero passed, three failed**. The ordinary box-deck, joint-linked island and kinematic mesh versions all failed to match their explicitly woken controls at the first departing step.

## Bounded correction

Before integrating motion, check old poses for actual contacts between sleeping dynamic solids and finite commanded moving bounded solid kinematics. No allocation is made for this query if either role is absent. Otherwise the role-filtered BVH contains only matching objects with finite bounds, visits only compatible driver/sleeper pairs, checks individual bounds and the existing exact discrete narrowphase, and lazily marks actual sleepers to wake. It neither materializes a pair Cartesian product nor appends old contacts to the end-pose solver's contact snapshot. Directly joined pairs retain their collision exclusion. Connected dynamic joint groups wake together before substeps, reusing the group map later in the step; unrelated fixed anchors do not merge islands. Commit wake marks in BodyId order independent of BVH traversal order. The existing end-pose contact wake behavior stays in place for new contacts.

The early role scan is linear, and worlds without moving supports or sleepers do not build an extra tree or allocate wake marks. When both roles exist this is one additional restricted old-pose tree and query; densely overlapping eligible pairs can still require substantial work. No new timing or universal speedup claim is made.

This is an old-pose discrete wake operation, **not swept collision detection**. It neither moves static world-equation planes with their body pose nor adds sensor impulses, arbitrary teleport/support-removal detection, or continuous moving-mesh collision. It uses actual old-pose shape contacts as emitted by the existing narrowphase.

## Verified controls

In both insertion orders the corrected first step wakes the load and moves it to y=0.48139998, exactly equal to the explicitly woken control. After 60 steps deck travel is -1.999999 and load travel -1.9999782. Every step compares the complete represented body state, end-pose contact snapshot and trigger snapshot with the control. The three unrelated/far/sensor/corner-miss sleepers stay unchanged. With stationary supports all loads stay asleep, and the moving support can stop, let its load sleep again, then depart a second time and wake it again without stale contact history.

Two bodies joined into a sleeping dynamic island match the manually woken pair across 60 steps in both orders. A naturally sleeping sphere on a kinematic triangle-mesh deck likewise matches the explicitly woken control. The existing slow lift/conveyor/rotation, sensor, joint, CCD and deterministic replay suites remain regression controls.

## Verification

```sh
cargo test --release -p tria-physics --locked --offline --test r25_departing_support -- --nocapture --test-threads=1
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
cargo fmt --all -- --check
git diff --check
```

Corrected focused gate: **three passed, zero failed**.
Full release physics + geometry + scene gate: **267 passed, five deliberately opt-in benchmarks ignored, zero failures**. Strict Clippy, formatting and diff checks all passed. See [captured regression output](round25-departing-support-verification.txt).
