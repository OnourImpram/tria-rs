# Native raw point pixel picking

`Frame::pick_raw_point_pixel([x, y], [width, height])` is an additive,
one-off **native CPU geometric** query for unstyled indexed
`Topology::PointList` draws. It returns `Result<Option<RawPointPixelPick>,
FrameError>` and uses pixel indices measured from the top-left corner.

For example, a point projected to NDC `(-0.25, +0.25, 0.375)` in a
65 × 49 viewport maps to pixel `[24, 18]` by the CPU raw-point raster
floor operation. This query returns the point itself, not the pixel center
unprojected at that depth.

```rust
let hit = frame.pick_raw_point_pixel([24, 18], [65, 49])?;
if let Some(point) = hit {
    // The occurrence is an ordinal in the original index array; the vertex
    // is that occurrence's original stored index value. They can differ.
    println!("{:?}: draw {}, occurrence {}, vertex {}, world {:?}",
             point.node, point.draw, point.occurrence, point.vertex,
             point.position);
}
```

The result also exposes unjittered projected depth in `[0, 1)` and the
original vertex UV, before material UV transforms. The geometry is the
current immutable frame's morph-then-skin pose and model transform. Query
the frame snapshot that was rendered.

* Only retained, layer-visible, unstyled indexed PointList draws
  participate. Styled sprites, lines, triangles, shadow-only draws,
  particles and splats are outside this query.
* Positive homogeneous W and the six clip planes are checked; the left and
  top edges are included and the right and bottom projected boundaries
  map outside the viewport. The strict depth test excludes depth 1.
* The nearest geometric point wins; equal depths retain the earlier draw,
  then earlier original index occurrence. Repeated indices retain source
  occurrence identity.
* This is **not** a visible-owner or alpha/compositing query. A point behind
  a triangle or with material alpha zero is still geometrically selectable.
  Custom shader displacement is not evaluated. It uses the CPU reference
  raw-point pixel convention, not a GPU readback or a guarantee of
  platform rasterization edge parity.
* Zero dimensions or more than 16,777,216 pixels return
  `FrameError::Size`. Frame validation and camera errors follow the
  existing pixel-query contract. A pixel outside a valid viewport returns
  `Ok(None)`.
* This initial API scans eligible point draws; it has no spatial index,
  prepared point picker, world-distance threshold, or timing claim. It
  does not extend the original triangle/styled pixel picker,
  `PickPrimitive`, or Web `engine.pickPixel` result ABI.

Existing `Frame::pick_pixel` and `FramePixelPicker` behavior is unchanged.
Three.js r188's `Raycaster.params.Points.threshold` is a world-unit ray
threshold; this native API solves a narrower, different pixel-geometry
selection task. It is not a claim of general Raycaster parity.

For a separate native world-unit radius query of raw indexed lines and points,
see [Raw world radius picking](RAW_WORLD_RADIUS_PICKING.md).
