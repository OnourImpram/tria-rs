# R33 deferred CPU DDA duplicate blend: test-only acceptance

Source base: final R32 bound `192e8e306df2a4d963b7bf609ad126c648b54b9c`, tree `16434b943721271697573126157a31fe11f302b4`. R33 uses no new production implementation, runtime, branch or workflow. The original fixture actually ran in unified baseline run 51644291908: all 24 duplicate witnesses matched the predicted red, and the first 24 controls passed. It then stopped at an incorrectly specified Opaque point reference (authored non-masked tint alpha .5 implicitly blends, regardless of blend flag; actual red188 was correct). The original artifact 17791172792 and inconclusive guard are retained by release. This child corrects **only the test fixture**: Opaque tint alpha 1 and explicit MASK factor/cutoff .5, asserts both materials are non-blending and verifies exact writing-control reference depth. The corrected complete fixture has not yet run. Numeric source arithmetic below is not presented as a complete guard-valid renderer result.

## Why it matters

A single ordinary unstyled raw BLEND line can composite its authored alpha more than once into a covered pixel. The CPU `Band::raster_line` takes `ceil(max(|dx|,|dy|)).max(1)` intervals, visits both endpoints, floors each interpolated position, and executes source-over independently per sample. Adjacent DDA samples may fall in the same pixel. Before R32, mesh depth writes sometimes incidentally suppressed repeated equal-depth samples. Correct R32 raw BLEND no longer writes depth; that exposes the longstanding sampling issue, also present in both non-writing diagnostic line policies. The proper per-segment compositing multiplicity is distinct from R32 transparency sorting/depth policy.

Exact 64-square identity projection source arithmetic:

| Segment in pixel coordinates | DDA intervals | Pixel visits, forward | Unique pixels |
| --- | ---: | --- | ---: |
| subpixel (32.25,32.25) to (32.75,32.75) | 1 | (32,32),(32,32) | 1 |
| fractional diagonal (32.25,30.25) to (36.5,34.5) | 5 | (32,30),(33,31),(33,31),(34,32),(35,33),(36,34) | 5 |
| integer horizontal (8.5,32.5) to (12.5,32.5) | 4 | (8,32),(9,32),(10,32),(11,32),(12,32) | 5 |

All coordinates exactly representable, clip W=1, z=.25, no clipping, constant authored RGBA=(1,0,0,.5). Binary32 source operation replay preserved alpha=.5 for every sample and reversed both visit sequences exactly. The duplicate pixel is unchanged by endpoint reversal. One intended contribution over clear black has linear red .5, sRGB byte188. Two accidental visits produce .75, byte225. Two separately authored coincident segments should produce .75, byte225; accidental four visits produce .9375, byte248. Other pixels unchanged. These were analytic predictions at fixture creation; all 24 corresponding actual original witness rows matched them, but the original run is still inconclusive for the missing final controls and terminal assertion. The corrected fixture must be run in full.

`tria-geometry::MeshData::from_points` retains indexed occurrences, and the existing CPU PointList path calls `plot_ndc` once per occurrence. The test supplies explicit pixel-center coordinates from the geometric fixtures (not a second DDA), verifying reference full color and depth as an independent same-backend oracle.

## Actual guarded baseline (pending authorization after R32)

One exact native CPU command only:

```sh
cargo test --locked -p tria-render --all-features --test r33_raw_line_coverage cpu_nonwriting_line_composites_once_per_source_segment_pixel -- --exact --nocapture --test-threads=1
```

Possible guard-valid **red** (predicted, not observed):
- exact named test ran and final assertion specifically says `raw non-writing DDA must composite each source segment at most once per covered pixel`; RC101, 0 pass/1 failed; assert summary inventory 24 witnesses and 24 differing.
- 24 unique `R33_DDA_WITNESS` rows (subpixel/fractional diagonal × RawBlend/DebugScene/DebugOverlay × both directions × 1/2 authored segments). Every row correct nonempty coverage=1 or5, depth_diff=0, worker_exact=true, pixel_diff=1, alpha_bits=3f000000. Probe references 188 or225 and predicted actual 225 or248 respectively.
- 32 `R33_DDA_CONTROL` rows: 12 integer-length (3 policies × both directions × 1/2 segments), 12 alpha0/1 (3 policies × both directions × 2 alpha), 8 Opaque alpha1 / explicit MASK .5 equal-cutoff (two fractional cases × two policies × both directions). Complete full-image/coverage/depth and workers1 vs4 budget checks, difference=0. Opaque/MASK references are genuine depth-writing semantics; BLEND/diagnostic cases do not write depth.
- 4 `R33_DDA_DEPTH_CONTROL` rows: two same-pixel samples depths .4/.6, opaque blue plane .5; raw strict LESS and diagnostic depth test, both endpoint directions. Only near contributes, full color and depth exact to a raw point at .4, target [188,0,188,255] with depth .5. Prevents an incorrect dedup implementation from discarding a later passing sample after a rejected first sample.

A missing/incomplete control, compiler error or different failure is inconclusive; do not certify red by exit code alone. If actual red differs from prediction, preserve and diagnose. Only after actual red and approved correction can the same unchanged test become green: 24 witnesses difference=0, all 36 controls exact.

## Potential bounded correction (not implemented and not assumed proven)

Keep current clipping, DDA coverage, screen-depth interpolation and perspective RGBA (including R27), raw MASK/opaque policies, and R32 cross-topology depth/order intact. For non-writing line paths only, group consecutive visits to the same pixel **per source segment**; a monotone line cannot revisit a pixel after stepping to a different pixel, so no full-frame hash/bitmap or global primitive dedup needed. Accumulate no more than one accepted contribution per group, while retaining candidate depth/finite checks and never suppressing the only passing sample. Preserve unique sample behavior. An eventual representative for varying RGBA/depth in a repeated group must be explicitly documented, deterministic, and tested with reverse/clipping, preferably a nearest-center accepted candidate with deterministic tie control. Do not ship simply ignoring all visits after the first coordinate; that fails the rejected-first control and can change varying colors under reversal. Add varying-alpha/color/clipped same-pixel controls and previous exact R26/R27/R29/R31/R32 tests only when actual constant case red and fix scope authorized. No depth-policy, raster coverage algorithm, material or GPU pipeline changes unless independently demonstrated. This fixture is CPU-specific; native GPU line coverage conventions need not match DDA pixels. No performance claim.
