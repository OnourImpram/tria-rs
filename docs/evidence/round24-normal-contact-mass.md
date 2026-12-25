# Round 24: normal-contact effective mass scale audit

## Red reproduction

On the R23 source, a dynamic sphere of radius 0.5 was placed 0.01 units into contact with each of a static plane, box and sphere, moving toward it at 2 units/s. Gravity, damping, friction and restitution were zero; the step was 1/60 s. All shapes and masses were admitted by the checked primitive constructor, and both body insertion orders were tested.

Every case generated a single geometric contact with penetration approximately 0.043333. Masses 1e-18, 1, 1e6 and 1e7 stopped with outward normal speed zero. At masses **1e8, 1e9, 1e12 and 1e18**, all three collider pairs instead retained incoming normal speed -2, despite finite geometry, inverse mass, position correction and a representable required impulse. Positions after correction were unchanged across mass scales. Equal-mass elastic sphere pairs entering with velocities (+1, -1) exchanged velocities at masses up to 1e8 but retained (+1, -1) at 1e9, 1e12 and 1e18.

The absolute `k_n > 1e-8` condition discarded positive finite effective inverse mass. This was a contact velocity solver failure, not missed narrowphase or unsupported CCD.

## Bounded correction

The existing successful ordinary f32 scalar/accumulator path is retained, but its prior cutoff only selects that fast path. Other rows are evaluated with a finite positive f64 scalar effective mass (inverse masses plus the rotational quadratic terms), and the accumulated normal impulse must be representable as f32. Candidate normal linear and angular velocity updates are staged together and applied only if all are finite; a rejected update does not grow the normal accumulator or its friction cap.

The restitution rule, friction disk, contact generation, positional correction, collider dimensions and public API are unchanged. This is not a guarantee of arbitrary extreme-scale integration: the f32 normal accumulator or represented velocity update can be unrepresentable. In particular, the test with two finite inverse masses near f32::MAX checks the recovered **velocity** response when their f32 scalar sum overflows; the separate positional correction is not revised.

## Verified numerical controls

At mass 1e18, the actual corrected outputs were:

| Fixture | Corrected response |
|---|---|
| Static plane, box and sphere; restitution 0 | outward normal speed 0 (before: -2) |
| Static plane, box and sphere; restitution 0.5 | outward normal speed +1 |
| Equal-mass elastic pair | (-1, +1) (before: incoming +1, -1) |
| Elastic mass ratio 2:3 | (-1.4000001, 0.6) |
| Off-center box contact | linear X 0.42363107 (analytic 0.4236311), spin Z 1.2103746 (analytic 1.2103746) |
| Friction disk with coefficient 0.25 | linear X 0.75, normal speed 0, spin Z -1.2249974 (analytic -1.2249974) |

A pair at a finite positive mass whose inverse is just below f32::MAX exchanged velocities exactly (-1, +1), despite the old f32 effective sum being infinity. A static contact requiring an impulse above the representable f32 accumulator range safely skipped that impulse without corrupting state. Both mass-ratio and static collider tests cover insertion order; zero-effective-mass kinematic contacts retain their scripted velocities.

Four private scalar tests confirm the ordinary f32 accumulated update is identical, check the rotational scalar, positive tiny and large rows, and reject invalid, null or unrepresentable impulses. Six public tests cover analytic restitution/momentum/energy, off-axis response, friction, boundary guards and kinematics.

## Verification

On the isolated R24 production base `6a5d1e54b63e927cb6011b2dbb7941c46b1dfe52`:

```sh
cargo test --release -p tria-physics --locked --offline --test r24_contact_mass -- --nocapture
cargo test --release -p tria-physics --locked --offline --lib normal::tests -- --nocapture
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
cargo fmt --all -- --check
git diff --check
```

All ten new tests passed. Full release gate: **257 passed, five intentionally opt-in performance tests ignored, zero failed**. Strict Clippy, formatting and diff checks passed. No performance or general extreme-scale CCD claim is made.
