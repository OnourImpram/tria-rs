# Prepared viewport picking

For one screen query, continue to use `Frame::pick_pixel([x, y], [width, height])`.
For repeated hover and selection queries against one snapshot, build a
`FramePixelPicker` through `Frame::pixel_picker([width, height])`, then query
`picker.pick_pixel([x, y])`. Coordinates are integer pixels, origin top left.
The picker borrows the frame; camera, pose, layer mask, geometry, or viewport
edits require a new picker. It has the same geometric (not alpha-composited)
semantics as the one-off query. It excludes unstyled points; for separate
one-off native unstyled PointList selection, see [raw point pixel picking](RAW_POINT_PICKING.md). For a separate native one-off particle-only coverage query, see [particle pixel coverage picking](PARTICLE_PIXEL_PICKING.md); the prepared picker does not include particles.

Preparation validates, deforms, projects, clips, snaps, and culls geometry
once. The adaptive tile grid has at most 16,384 cells; each indexed clipped
triangle has at most 16 auxiliary references. Primitives that span more tiles
have a single fallback-list reference rather than duplicating across the grid.
The fallback preserves correctness and bounded storage even in maximally
overlapping scenes; proportional-query acceleration is not promised for
that worst case. Picking retains clip positions, world positions, and UVs,
not color-renderer normals/tangents/colors. Querying is allocation-free and
uses exactly the same pixel coverage, depth test, perspective interpolation,
flat-world reconstruction, and draw/primitive/fan tie order as one-off picking.

## Reproducible release workload

Native x86_64 software CPU environment, rustc 1.100.1, viewport 1024×768,
64 deterministic mostly distinct pixel queries, five warmed timed batches.
The measured baseline was R5 commit 901d12a. These are local elapsed times,
not hardware-independent or Three.js claims. Input counts include all
instanced vertices and indexed input triangle instances.

```sh
cargo test --release --locked -p tria-render --test r6_pick_workload -- --ignored --nocapture --test-threads=1
```

| Workload | Input triangles | Draws | R5 baseline 64 picks (ms) | R6 one-off 64 picks (ms) | R6 build + 64 picks (ms) | R6 same-run speedup | Prepared query p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dense sphere | 65,024 | 1 | 407.832 | 423.680 | 8.708 | 48.65× | 0.001492 |
| Instanced spheres | 61,440 | 64 | 163.733 | 152.930 | 9.630 | 15.88× | 0.001792 |
| Mixed with dashed lines and sprites | 61,440 + expanded styles | 208 | 181.255 | 157.526 | 9.112 | 17.29× | 0.001142 |

These medians are from the same R6 release benchmark for both query paths.
Prepared build medians: 8.602, 9.494, and 8.960 ms, respectively. Build+query
five-batch ranges: 5.435–17.188, 6.202–67.472, 6.787–12.708 ms.
Prepared indexed clipped-triangle/reference counts: 17,416/23,699;
29,064/38,300; 29,960/40,225. All three workloads had zero fallback triangles;
the fallback is separately tested with viewport-spanning clipped triangles.

The exact R5 one-off result digests (including draw/primitive, depth and f32
position/UV bits) remained identical for R6 prepared and one-off:

- Dense 30/64 hits: `9f7e31b5e7b86997`.
- Instances 43/64 hits: `764702b90c425ef8`.
- Mixed 45/64 hits: `b91a2e7570621be8`.

Timing tests are opt-in and intentionally have no brittle machine-dependent
time assertion. Regular tests check one-off parity for styled strokes/sprites,
posed triangles, clipping, mirrored and masked draws, unjittered projection,
large-triangle and tile tie ordering, invalid/extreme viewports, and rebuilt
snapshots. A compile-fail documentation test enforces the immutable borrow.
