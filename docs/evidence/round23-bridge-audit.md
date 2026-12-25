# Round 23: independent checked-bridge audit

The production bridge, math and scene sources are unchanged from R22 (`caa8d074e4c80b423f5ec5d907c7e37ec4f8b713`); their source files were checked against the integrated R22 bridge. This round adds regression and opt-in measurement evidence only.

## Correctness and state mutation

The seeded forest test builds a separate reference scene for each of seeds 3, 71 and 24301, with 512 nodes and 256 bindings per case. It covers positive uniform scales with rotations and aligned positive nonuniform scales with exact axis sign rotations. The source scene intentionally starts the bound nodes at different local poses, with identical unbound intermediates and authored scales. Bodies are bound in reverse node order.

All six cases (1,536 bound nodes) synchronized successfully. The maximum recomposed world position error relative to the requested body position was **9.83025e-7 world units**; the maximum unit-axis vector discrepancy was **5.9976e-7**. Unbound authored poses and all local scales were unchanged. Repeated identical pushes left the scene revision unchanged. A separate staged-parent failure test verifies both body-ID orders: a bound parent with nonuniform scale (2, 3, 4) receives a 45° target rotation, making the child's previously representable identity world rotation impossible. The checked transaction rejects the child without committing the parent or changing the scene revision. Aligning the child target with the parent then succeeds.

A pull immediately after a push should not be confused with a repeated identical pull. The f32 composed scene pose can differ slightly from the requested body pose. Across these fixtures, the first pull after a successful push updated and woke 1,199 / 1,536 initially sleeping bodies, exactly the bodies whose *represented* poses changed. The second pull of the unchanged scene updated and woke zero, preserving body state. This agrees with the public exact represented-pose wake contract; callers who wish to preserve sleep should push simulated poses and use the pull operation for authored pose changes, rather than alternating both directions each frame. The test does not introduce an implicit tolerance that could swallow small authored edits.

## Bounded staging timings

The performance test generates positive uniform-scale forests of 1,024 and 4,096 nodes with half the nodes bound. It measures whole checked synchronization operations on fixed no-op inputs, and changed pushes after shifting all body targets alternately by ±0.25 world units along X. Time excludes creation of the synthetic scene and the assertion of recomposed world poses. All no-op counts and revision/body-state assertions hold. Observed changed local transform counts can be less than the binding count because some descendants move with their bound ancestors.

Measured on 24 December 2026 at 10:52–10:53 UTC on the cloud AMD EPYC 9V74 host, a single test thread pinned to logical CPU 8. Two serial runs; each median is the middle of nine samples, each containing eight operations. Raw samples: [round23-bridge-timings.txt](round23-bridge-timings.txt).

| Scene nodes | Bound bodies | No-op push medians (ms) | No-op pull medians (ms) | Changed push medians (ms) | Changed local count range |
|---:|---:|---:|---:|---:|---:|
| 1,024 | 512 | 0.375819 / 0.387003 | 0.173942 / 0.186944 | 0.380805 / 0.394814 | 474–511 |
| 4,096 | 2,048 | 1.843933 / 1.630223 | 0.854497 / 0.809684 | 1.804032 / 1.637788 | 1,919–2,047 |

This is a synthetic hierarchy staging measurement, not frame time, renderer throughput or a representative guarantee across hardware or scenes. Comparing these times directly with the legacy local-copy bridge would conflate distinct semantics. There is no evidence-based reason to introduce a production optimization from this measurement alone.

## Reproduce

```sh
cargo test --release -p tria-physics --locked --offline --test r23_bridge_audit -- --nocapture
cargo test --release -p tria-physics --locked --offline --test r23_bridge_audit -- --ignored --test-threads=1 --nocapture
```

Pin the release test executable to one available CPU on Linux if desired. Timing remains opt-in and never determines test pass/fail.

Full default release gate for physics, geometry and scene: **247 passed, five deliberately opt-in performance tests ignored**, zero failures. Strict Clippy across the three crates, formatting and diff checks passed. Both new regression tests and both opt-in timing runs passed. No production changes or new API were made.
