# R104: repeated outer Catmull-Rom neighbors

The nonuniform spline evaluator now assigns the active knot interval to an
exactly repeated outer neighbor when the active chord and represented spans can
support it. This avoids an artificial near-zero interval flattening the end
derivative. Uniform curves, endpoints, nonzero outer chords, repeated active
segments, insufficiently resolved active intervals and nonfinite candidates
retain the previous evaluation route.

## Scoped isolated evidence

The frozen integration test exercises repeated predecessor, successor, both
outer neighbors, reversed and mirrored traversal, and a closed seam using both
centripetal and chordal modes. Ordinary, tiny nonzero outer, repeated active
interval and uniform controls preserve literal native output words. The two
invalid inputs remain rejected.

- Accepted baseline: `af32491d0322505f51a4ea17528c97a077cb59b8`.
- [OLD host run](https://github.com/OnourImpram/tria-rs/actions/runs/53018363322):
  five intended test failures and one healthy test in each native profile.
  Each profile retained 87 raw points; maximum target errors against the
  independent interval-weighted Hermite oracle ranged from 0.04663 to 0.07032.
- [NEW host run](https://github.com/OnourImpram/tria-rs/actions/runs/53021722298):
  all six tests passed in each native profile. The 37 healthy raw point words
  are unchanged and the 50 target points have maximum coordinate error
  below 1.60e-7 against the independent oracle. Both profiles agree literally.
- The exact official Three.js r188 source was executed in the OLD lane only.
  Its 50 reference points agree with the independent Hermite oracle; both NEW
  profiles were independently joined offline to that admitted reference and
  the original native OLD raw records. No reference or native test was rerun
  for the offline join.

This evidence applies to the tested curve cases, not arbitrary near-coincident
points, every spline parameterization, rendering speed or universal superiority.

The native integration test is discovered by the existing Cargo workspace
checks; the official reference runner and raw verifier are preserved for audit.
No duplicate reference execution is required by ordinary CI. The integrated
release still requires its ordinary source, native and distribution gates.
