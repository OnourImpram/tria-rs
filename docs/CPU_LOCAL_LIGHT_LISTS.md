# Conservative native CPU local-light lists

`SoftwareFramebuffer::render_with_conservative_local_light_lists(&frame, workers)`
explicitly renders the ordinary CPU frame and returns a
`CpuLocalLightCullReport` on success, or the ordinary `FrameError`.
The default `render` and `render_with_workers` methods are unchanged;
this option is separate from the explicit static frustum-culling and
punctual incident-light options. Worker zero means one.

```rust,ignore
let work = framebuffer.render_with_conservative_local_light_lists(&frame, 4)?;
let point_entries = work.visited_point_slots;
let spot_entries = work.visited_spot_slots;
let classification_work = work.classification_slots;
```

## Conservative admission and bounded preparation

- The viewport dimensions must be in 1..=4096 with a coherent bounded
  conventional unjittered camera. The frame must contain 16..=256 original
  point and spot lights combined, and satisfy the existing conservative
  frame-admission predicate. Jitter, active shadows, outlines, custom
  shaders, overlay geometry and excluded image effects retain ordinary
  traversal.
- The candidate draw is a static opaque untextured indexed triangle-list
  draw with effective Standard or Physical shading, a bounded positive
  affine model, and no alpha cutoff, blending, transmission, selection,
  line/point style, skin or morph data. Ineligible draws remain ordinary.
- The list is prepared lazily for an actually shaded clipped triangle
  and raster band with a bounding rectangle of at least 256 pixels.
  It uses the actual represented clipped world corners, snapped screen
  coordinates and reciprocal W, not mesh-box center or inferred depth.
  The bounds and reciprocal W must meet the finite component limits of
  the certificate.
- A slot can be excluded only when a single-axis separation, outward
  rounded against a conservative 512 f32-epsilon position-scale margin,
  proves the original represented finite distance exceeds its range.
  Nonpositive or tiny ranges (below 1/65,536), nonfinite or out-of-bound
  inputs, unprepared spot cones, uncertain and equality cases retain the
  original evaluator. The existing range test and lighting math still
  run for every retained source; point and spot source ordinals, order
  and accumulation order are unchanged.
- A completed classification must omit at least 25% of the original
  combined slots, or the entire candidate list falls back to the
  ordinary traversal. Classification work is bounded by 65,536 original
  slots per original vertex-preparation batch and actual color band.
  Before any classification starts, the remaining budget must cover the
  complete list, so a partial list is never used.

Frame validation still precedes target writes. This path neither changes
geometry or authored light state nor changes the ordering of the ordinary
vertex batches. Ineligible and uncertain cases continue on the original
render path. Ordinary error behavior remains; this is not an atomic
attachment transaction or an API for editing lights. No GPU, Web,
persistent light or new attenuation feature is implied.

## Successful-render work report

All five counters saturate at the maximum u64 value, count occurrences,
and cover actual main-color work rather than auxiliary shadow, selection
mask or overlay passes:

| Field | Meaning |
| --- | --- |
| `visited_point_slots` | Original point-light slots actually visited before the range test. |
| `visited_spot_slots` | Original spot-light slots actually visited before the range test. |
| `prepared_spot_distances` | Actual prepared-spot distance evaluations before the range test. |
| `classification_slots` | Original source slots actually classified in complete list attempts, including attempts that fall back. |
| `restricted_lists` | Committed restricted clipped-triangle/band lists, including empty lists. |

Each worker counts its actual color-strip work and publishes its report
once; there is no shared per-sample atomic counter in this option.

## Scoped actual evidence

The [old native CPU job](https://github.com/OnourImpram/tria-rs/actions/runs/52723094718/job/163173987061)
recorded the genuine old traversal. The
[corrected native CPU job](https://github.com/OnourImpram/tria-rs/actions/runs/52731904390/job/163203487674)
verified 31 authored charts and three error cases in debug and release
with one and four workers. The 272 corresponding original/corrected
ordinary/explicit attachment observations (complete RGBA and depth) were
literal matches. All 256 adjacent R98 attachment files were retained
exactly. The worker-zero control matched worker one.

The matching legacy instrumentation and explicit report in the actual
**one-worker** work-count fixtures gave the following per-chart counts in
both build profiles. In these four cases the point slots, spot slots and
prepared spot distances have identical respective counts.

| Chart | Old → explicit point slots, spot slots and prepared-spot distances (each) | Explicit classifications | Explicit committed lists |
| --- | ---: | ---: | ---: |
| Sparse | 196,608 → 12,288 | 256 | 2 |
| Distributed | 524,288 → 32,768 | 4,096 | 32 |
| All far | 196,608 → 0 | 256 | 2 |
| Dense | 196,608 → 196,608 | 256 | 0 |

The sparse and distributed charts thus visit 93.75% fewer slots in each
reported category. Dense traversal is unchanged with added, separately
reported classification work; no dense-scene benefit is implied. The
controls also retain unprepared spotlight fallback, unsupported draws
and frames, image/depth equality, original source order, and ordinary
error behavior. The counts are real work occurrences, not timings,
frames per second, per-frame memory, physical GPU/VRAM or Three.js
performance comparisons. No universal speedup is claimed.
