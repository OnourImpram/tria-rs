# Checked perspective AABB framing

Use the native `CameraRig::frame_aabb_checked(bounds, view_direction, padding)`
when focusing a perspective editor camera on selected geometry, without
changing its field of view, aspect ratio, or clipping distances. For example,
an unculled selected triangle snapshot can provide an envelope through
`Frame::triangle_world_bounds_filtered` (see
[scene and animation](SCENE_AND_ANIMATION.md)). A successful checked fit keeps
that complete envelope within the requested view:

```rust
// Given a CameraRig, finite world-space Aabb, and view direction:
rig.frame_aabb_checked(bounds, direction, 1.25)?;
```

The target is the represented AABB center, and `direction` points from
target to eye. Padding is finite and at least one: padding one admits the
closed viewport edges, while 1.25 restricts the envelope to normalized
horizontal and vertical coordinates from -0.8 to +0.8. The current closed
near and far depths must also contain all corners. Both the projection and
the rig's procedural shake state are preserved. Errors leave the entire
rig unchanged.

This is a distinct checked operation, not a change to the legacy
`frame_aabb` bounding-sphere heuristic. A bounding sphere can be
unnecessarily large for long, narrow geometry, and a valid look-at pose
does not imply that its projected depth range fits the existing near and
far planes. For example, a unit half-extent cube in a square 90-degree
perspective view with near 1, far 4, and padding 1.25 has a feasible eye
distance between 2.25 and 3. The former bounding-sphere heuristic can
place the eye past 3.06, clipping the back corners.

For a corner with center-relative coordinates (x, y, z) in the camera
basis, its positive forward depth at eye distance d is d-z. The near plane
and padded horizontal/vertical constraints bound d from below; the far
plane bounds it from above. The intersection of those intervals for all
eight corners gives the feasible distance range. The checked fit chooses
near its lower end, with a small relative inward numerical margin only
when room is available. The margin has no fixed world-unit floor. It then validates the actual represented eye, direction,
and view/projection matrices, including all six homogeneous clip
inequalities and explicit near/far view depth for every corner. Widened
row checks also reject rounding uncertainty instead of expanding the
accepted frustum.

Invalid padding or an empty feasible interval returns
`CameraError::InvalidProjection`. Invalid direction or an unstable or
unrepresentable resulting fit returns `CameraError::InvalidView`.
Severe coordinate cancellation or a rounding-sensitive boundary can
therefore reject a mathematical fit instead of returning a camera that
cannot reliably enclose the geometry. The algorithm does not promise a
globally minimal representable distance, success for every mathematical
extreme, a changed projection, orthographic/off-axis framing, shader
displacement, occlusion or pixel visibility. It does not resize the
clip planes, and it does not provide a Web SDK API.
