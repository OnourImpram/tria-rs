# Round 26: wake dynamic joint islands before their first constraint solve

## Actual native baseline

Two equal, unit-mass spheres (radius .2) with center anchors two units apart are joined by a distance constraint in zero gravity and zero damping. They naturally sleep after settling. Waking only one body leaves the other sleeping until the end-of-step shared sleep timer update. A sleeping body is treated as immovable by the joint solver, so the first contact or external impulse can disappear into an effectively fixed peer. This occurs at normal sizes, speeds and (1/60) s steps; it is not an extreme-magnitude or CCD issue.

Independent standalone probes were compiled in temporary storage and linked to the verified R25 release physics library (source `54b0e2e4149df240270ff49a4576fb107777683e`, byte-identical physics `lib.rs` and `joint.rs` to integrated R25 `5bfc747`). No Cargo target writes were made for these red probes. Both body insertion orders gave the same actual results:

| Fixture | R25 actual first-step result | R25 explicitly woken control |
|---|---|---|
| Apply unit +X impulse to one sleeping free rod member | vx=(0,0), total linear momentum 0 | vx=(.5,.5), momentum 1; x=(.008333215,2.008333206) |
| Apply +X force 60 over 1/60 s to one sleeping free rod member | vx=(0,0), momentum 0 | vx=(.5,.5), momentum 1; x=(.004687381,2.004687309) |
| Awake sphere velocity +12 X strikes one sleeping free rod member (one inelastic contact) | vx=(0,0,.01171875), momentum .01171875 | vx=(3.9999962,3.9999962,4.0000076), momentum 12 |
| Sleeping load directly joined to kinematic anchor moving -2 X | rod length 2.033333302, load vx=0 | rod length 2 exactly, load vx=-2 |

The unrelated dormant branch joined to the same fixed anchor as a separately awakened body remained asleep. This distinguishes true dynamic islands from multiple independent loads connected to the same immovable anchor.

The three permanent public regression tests were also compiled as a small standalone Rust test executable linked to R25 release libraries and run before the correction: **0 passed, 3 failed**. Each test failed at the first physical response, not because of a fixture error, missing contact, or missing public API.

## Bounded correction

Use the already constructed dynamic joint-group map before joint substeps. Its representative is always a dynamic member for any multi-body dynamic group; fixed anchors are not unioned. In a first pass, wake that representative when any dynamic peer is awake. In a second pass, wake sleeping peers of an awake representative. This allocates no group flags, does not reset already-awake timers, and leaves fully sleeping islands inactive. Apply the same rule after energetic solid contact wakes and before the contact/joint iterations, so the newly awake island answers that impulse together. A directly jointed, finitely commanded kinematic body is an explicit constraint drive: it wakes its sleeping dynamic endpoint before the first substep, then the same group propagation wakes any linked dynamic peers. A moving sensor overlap alone remains non-solid and does not wake an island.

No mass, inertia, restitution, joint solver, positional correction, substep count, or iteration rules are changed. R25's old-pose support wake remains intact. This is a first-solve wake timing correction; it is not a guarantee of arbitrary joint or collision stability or continuous collision detection. End-pose contact candidates already generated before energetic contact wakes are unchanged: contacts omitted while a body was dormant are not retroactively regenerated. The explicit-wake equivalence tests therefore cover the free-island/contact and direct-constraint fixtures, not every supported or stacked island.

## Corrected native results and controls

The Cargo native baseline independently repeated all three red tests against original R25 production (exit 101). The corrected focused suite passed all three tests. Both insertion orders and all eight impulse/force + fixed/stationary-kinematic-anchor variants returned exact vx=(.5,.5), momentum 1. The energetic collision returned vx=(3.9999962,3.9999962,4.0000076), momentum 12 exactly. The directly driven rod had exact length 2, vx=-2; a chain with an additional dynamic peer had first-step length 2.0000083 and vx=-2, matching the explicit-wake control. All fixtures compare represented body state, contact and trigger snapshots with the corresponding manually awakened controls through 20 or 30 steps. Stationary joint islands naturally sleep, a moving sensor overlapping the independent dormant branch still reports its trigger without waking that branch, and a stationary kinematic or common fixed anchor does not merge the branches. The tests use no forced initial sleep flags.

## Verification

```sh
cargo test --release -p tria-physics --locked --offline --test r26_joint_wake -- --nocapture --test-threads=1
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
cargo fmt --all -- --check
git diff --check
```

Corrected focused gate: **three passed, zero failed**.
Full release physics + geometry + scene gate: **270 passed, five deliberately opt-in benchmarks ignored, zero failures**. Strict Clippy, formatting and diff checks passed. See [captured red/green logs](round26-joint-island-wake-verification.txt).
