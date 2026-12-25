# R41 finite box/plane multi-contact positional correction diagnostic

**Test-only, unexecuted native hypothesis.** Exact accepted R40 base `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, tree `aebc9276aad0ab4cf0e75bda904a1238936015f0`. No product/solver change or native result is implied by this fixture. A source-derived overcorrection hypothesis is different from a measured native defect; only a complete guarded native result may establish it.

## Exact narrow source and independent geometry

- `crates/tria-physics/src/collision.rs` blob `e2ca2dd6be13c5b53a028df730af47511b3c431b`, `obb_plane` lines 366–405: retain up to eight actual corners below an infinite half-space plane, sorted in decreasing original penetration.
- `crates/tria-physics/src/lib.rs` blob `2f843df271c251adbf58500a86b21d4e7fbe75b2`, stage5 lines 2861–2900: stated intention of gentle positional relaxation avoiding stack ejection jitter. Each normal-size contact contributes independently (penetration−.005).max(0)*.2 using original depth; small colliders already use relative movement/residual.
- `crates/tria-physics/src/contact_impulse.rs` blob `6e780afb7e9e7958ccb4c05517307a9f78f24294`: existing finite transactional position response preserves static endpoint and ordinary arithmetic. No prior finite-range (R34) or collision/ray changes proposed.

For a mass-one identity cube half extents .5, center signed distance −1.5 below a fixed plane, the four near corners each penetrate2 and the four far corners each penetrate1, independent of body order, cardinal axis or exact finite plane translation. Zero gravity, no scripted velocity, force, torque, joint or sleep. Original per-contact correction predicts total translation2.392, but complete geometric separation requires only2. Independent f32 arithmetic predicts a gap about **.392** above the plane; a second quiet step should preserve such a gap if it occurs. This is a hypothesis about physically unintended separation, not a promise of exact convergence in one solver iteration. The corrected predicate allows residual penetration, requires no material positive gap, and retains at least the usual deepest-row progress.

The fixture independently reconstructs original geometry from represented dyadic inputs: all exact corners, histogram, normal and projected plane witnesses. It asserts actual quiet finite body state, unchanged static plane, tangential position and rotation, sensor trigger behavior, and positive legacy position bits. It does not infer the initial histogram from solver output. The strict Python guard reconstructs the geometry and every represented f32 legacy accumulation independently of native reported predictions. It verifies exact ordered role and case inventory, numerical checks, complete actual exit/panic/test terminal status, and positive controls separately. No broadphase, contact-list, rotation, other shape, general solver or CCD hypothesis.

## Guarded rows and controls

One named integration test, 10 case rows × 4 cardinal normals (+Y, −Y, +X, +Z) × 3 exact finite plane offsets (−4, 0, +4) × 2 body insertion orders = 240 observations. All cases are axis-aligned cubes, not adversarial extreme finite ranges.

- 72 candidate observations at signed center −1, −1.5, −2, half .5.
- 168 positive controls: shallow .25, ordinary −.125, fully submerged but **non-overshooting** −.75 at half .5 (the first four/eight ordinary per-contact outputs must remain exact), clear .75, sensor-plane and static overlapping controls, small .03125 half at center −.125 (existing residual-aware branch).
- A candidate fault must have the exact significant positive first-step gap explained by the original f32 sum and an identical second-step position with zero contacts. The native test collects all rows before the single terminal assertion.
- A non-ejecting candidate must retain ordinary deepest-row progress, no unintended positive gap in either step. Positive controls must retain old exact first-position bits where applicable and unchanged sensor/static/clear states, no unrelated motion. Exact old controls and all prior full physics gates must remain after a possible correction.

## Native guarded baseline plan

Root controls the sole actual hosted helper. Run debug and release independently; do not treat a compile failure, unrelated panic, partial case inventory, or arbitrary nonzero exit as evidence. No toolchain present locally at draft time; no Rust builds or runs performed. Capture complete original stdout/stderr (combined native log) and numeric exit separately, plus source identity, toolchain, manifest and strict classifier receipt.

```sh
set +e
cargo test --locked -p tria-physics --test r41_box_plane_position_overshoot box_plane_position_correction_does_not_eject_finite_box -- --exact --nocapture --test-threads=1 > physics.log 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > physics.exit
python3 -B docs/evidence/r41-box-plane-position/guard.py physics.log "$rc" classification.json
```

Insert `--release` after `--locked` in the separate release job. Synthetic parser preflight (not native) may run `python3 -B docs/evidence/r41-box-plane-position/guard-self-test.py`.

Predicted baseline classification if the source arithmetic manifests: exact one named test, RC101, test result0/1/0, all 240 rows present, positive controls168, all72 candidate faults and exact terminal `R41_BOX_PLANE_OVERSHOOT` list. If actual no gap (RC0,1/0/0, all rows, no faults), classify `confirmed_no_gap` and stop the hypothesis. Mixed/partial or unrelated results are inconclusive. Do not alter solver until actual root-authorized response. Later corrected acceptance would require the same test raw positive controls and stable geometric inputs as baseline, actual passing full physics with strict Clippy/fmt, preserving prior release markers and stack controls. No performance promise.

Test-only exact fixture SHA-256 `55be63987a7b0deb7a78eaf4da218467933bf1e6071e76162802140ad7067933`, guard SHA-256 `12f706c46c92222dd483490515bfacf065bd4a34c5d31ee25046c1abb899aff0`. Synthetic parser preflight 2 accepted patterns and 20 invalid variants is supplied separately; analytic synthetic values are not an actual native baseline.
