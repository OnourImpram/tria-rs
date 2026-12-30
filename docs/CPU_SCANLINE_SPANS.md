# Conservative native CPU scanline spans

`SoftwareFramebuffer::render_with_conservative_scanline_spans(&frame, workers)`
renders the existing ordinary CPU frame and returns a
`CpuScanlineSpanReport` on success, or the ordinary `FrameError`.
This is an explicit standalone opt-in; ordinary `render` and
`render_with_workers` do not enable the span route or its counters.
Worker zero means one.

```rust,ignore
let work = framebuffer.render_with_conservative_scanline_spans(&frame, 4)?;
let candidates = work.candidate_edge_visits;
let coverage = work.covered_edge_visits;
let analysis = work.edge_constraints;
```

## Admission and exact coverage

- A viewport up to 4096 pixels in each dimension and a coherent bounded
  conventional unjittered camera are required. Shadows, outlines, overlays,
  custom shaders and the extended image effects excluded by the existing
  conservative frame-admission check retain ordinary traversal.
- Candidate draws are static, opaque, untextured built-in unlit indexed
  triangles with bounded positive affine model, no alpha cutoff, blending,
  transmission, selection, line/point style, skin or morph data. Other draws
  remain ordinary.
- Admission is per actual clipped and snapped triangle. All snapped points
  must lie within the bounded viewport. The original full pixel bounding
  rectangle must be at least 128 columns by 16 rows, and the doubled signed
  triangle area must be no greater than one quarter of that rectangle's
  area, compared in integer subpixels. The density threshold is an admission
  decision, not a coverage approximation. The full, pre-band rectangle
  makes that decision independent of the worker split.
- On each admitted row, the same three original top-left-rule-biased edge
  values at the leftmost pixel center and their integer horizontal steps
  define three affine inequalities. Intersect their exact integer lower
  and upper bounds with the original half-open column rectangle, using
  widened signed arithmetic. Empty intersections omit the row; otherwise
  restore the three literal biased edge values at the first retained pixel.
  If initialization is unrepresentable the original row is retained.
- The retained pixels still use the existing edge tests, unbiased
  barycentric values, depth comparison and interpolation, shader/color
  path, clipping order, draw order and band ownership. Dense, small and
  uncertain cases retain the original traversal. Frame validation and
  ordinary error chronology are unchanged; there is no new frame state.

## Successful-render work report

All four counters saturate at the maximum u64 value and count occurrences
in the actual main-color triangle loops, including ordinary fallbacks.
Auxiliary shadow, selection and overlay passes and non-triangle sample
loops are excluded. This standalone ordinary-color method does not compose
a separately bound screen-refraction profile/pass.

| Field | Meaning |
| --- | --- |
| `candidate_edge_visits` | Actual candidates tested against the three biased edges. |
| `covered_edge_visits` | Actual inside candidates before depth and shading. |
| `classified_rows` | Actual row-classification attempts, including empty rows. |
| `edge_constraints` | Actual edge inequalities examined during those attempts. |

Each strip folds its counters once per original preparation batch; no
shared per-pixel atomic counter or timing claim is involved. The option does
not claim GPU/Web acceleration, memory reduction or universal speedup.
The old CPU traversal in the [R100 old proof](https://github.com/OnourImpram/tria-rs/actions/runs/52833236224/job/163547981645)
measured the following exact main-color work in each build profile.
The corrected work ceilings are independent test expectations pending the
corrected native evidence.

| Authored 1024 × 1024 chart | Genuine old candidates | Frozen desired candidates | Coverage before depth |
| --- | ---: | ---: | ---: |
| Diagonal | 523,774 | 1,021 | 1,021 |
| Anti-diagonal | 523,774 | 1,022 | 1,022 |
| Wider sliver | 525,300 | 4,078 | 4,078 |
| Dense fallback | 523,774 | 523,774 | 521,731 |

The frozen regression also checks half-pixel and shared edges, ties, clipped
fans, perspective, masks/blend/textures, jitter, small and one-dimensional
bounds, culling and invalid-camera attachment preservation, against complete
ordinary RGBA/depth attachments across workers 0, 1, 4 and 17. No timing
or general Three.js superiority is inferred from these work counts.
