# Round 24.1: finite contact impulse application

## Native red reproduction

The R24 widened scalar normal row solved small positive inverse masses, but its represented f32 velocity-response guard rejected finite final responses if an intermediate product overflowed. The previously unguarded tangential update could also become nonfinite under the newly admitted normal load. The four public regressions were first executed against exact R24 production source `889672c516614cffb4b739ad4256e320e72c16c6`: six existing tests passed and all four new tests failed.

All fixtures below use checked dynamic primitive construction, zero gravity/damping, disabled sleeping and one generated discrete contact. With the exception of the deliberately extreme elastic-reversal velocity/time and translated-plane controls, geometry and velocities are ordinary sized.

| Fixture | Actual R24 result | Actual R24.1 result |
|---|---|---|
| Box half extents 10, mass 1e36, speed 100, static sphere centered at (11,8,0), radius 2, restitution/friction 0, dt 1e-6 | vx 100, wz 0 | vx 48.97959, wz 6.122449 (both analytic oracle) |
| Sphere radius 10, mass 1e36, center y=9.9, speed (200,-100,0), static Y plane, restitution 0, friction 1, dt 1e-6 | vx 142.03235, vy 0, angular (NaN,NaN,-Inf) | vx 142.03235, vy 0, wz -14.346848 (analytic oracle) |
| Sphere radius .5, mass 1e30, center (1e10,.49,0), vy -2, static Y plane, restitution/friction 0, dt 1/60 | vy -2 | vy 3.6437086e-8, zero angular velocity |
| Sphere radius .5, mass .5, center y=.49, vy -2e38, static Y plane, restitution 1, friction 0, dt 1e-41 | vy -2e38 | vy +2e38 exactly |

For the off-center box, the represented scalar normal impulse is approximately 5.10204e37 and its 8-unit arm produces a moment exceeding 4.08e38, yet the final angular response is only 6.122449. For the heavy sliding/sticking sphere, the normal impulse is approximately 1e38, free tangential impulse 5.79676e37 lies within the Coulomb disk, and the 9.899899 arm produces a moment exceeding 5.73e38. In both cases the intermediate f32 cross product is too large, not the final f32 angular velocity. Multiplying an infinite intermediate by a zero off-diagonal inverse-inertia element gives NaN.

The R23 source's absolute normal effective-mass cutoff made the heavy sphere's normal accumulator stay zero, skipping its friction branch; the R24 correction thus made the old unguarded tangential application reachable on this fixture. This is a source-path comparison to R23, not a separately executed R23 runtime measurement. The R24 native execution above establishes the actual nonfinite regression. The other R24 failures were safely skipped finite responses, not new nonfinite state.

The translated plane's stored origin produces a large, physically irrelevant arm for its zero inverse inertia. The elastic reversal instead exceeds f32 range in the intermediate linear velocity delta; both the accumulated impulse and the final velocity are representable.

## Bounded correction and controls

Both normal and tangent impulse applications share a private staged response. The successful ordinary f32 computation keeps the old operation order, including sign/order of each body's linear and angular response. Only if a candidate final velocity is nonfinite, form the impulse from represented accumulator components, perform cross/inertia products and addition/subtraction in f64, and narrow the four final velocity vectors. Commit the two bodies and the relevant normal or tangent accumulator only if all four represented vectors are finite. Normal and friction updates remain independent. Invalid/unrepresentable outcomes are not silently clamped; the corresponding update is skipped without partially writing velocity or adding a phantom accumulated impulse.

Controls include both body insertion orders, one and ten iterations for heavy rotational fixtures, ordinary mass 1 and heavy mass 1e18, restitution 0/.5 and friction .25/1. The heavy off-center restitution .5 case returned vx 23.469385 (oracle 23.469387), wz 9.183674 exactly. The friction .25 sliding control remained exactly (175,0,-6.187437). Private tests compare all twelve ordinary f32 velocity component bit patterns, ensure a genuinely unrepresentable final velocity leaves **both** bodies unchanged, and exercise a finite wide response from the difference of two opposite representable accumulated components.

The scalar normal solve, tangential Coulomb disk optimizer, public f32 accumulator, broadphase/narrowphase, restitution rule and position correction remain unchanged. This is not a general extreme-scale, arbitrary-input or swept-volume CCD guarantee; other unrepresentable intermediates, state, or accumulators can still limit simulation.

## Verification

```sh
cargo test --release -p tria-physics --locked --offline --test r24_contact_mass -- --nocapture --test-threads=1
cargo test --release -p tria-physics --locked --offline --lib contact_impulse::tests -- --nocapture
cargo test --release -p tria-physics -p tria-geometry -p tria-scene --locked --offline -- --test-threads=2
cargo clippy -p tria-physics -p tria-geometry -p tria-scene --locked --offline --all-targets -- -D warnings
cargo fmt --all -- --check
git diff --check
```

Corrected focused gate: **10/10 public + 3/3 private tests passed**. Full release gate: **264 passed, five deliberately opt-in performance tests ignored, zero failures**. Strict Clippy, formatting and diff checks all passed. See [captured test output](round24_1-contact-impulse-verification.txt) for the red and green runs.
