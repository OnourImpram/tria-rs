# Native explicit perspective transparent draw-center depth

The ordinary renderer still uses its existing perspective eye-distance sort and
its canonical orthographic camera-depth sort. The following native calls
explicitly select a different, bounded perspective ordering policy without
changing those defaults or adding a field to `Frame`, `Material` or `Options`.

```rust
use tria_render::{Frame, PerspectiveTransparencySortStatus, SoftwareFramebuffer};
fn render_depth_sorted(
    framebuffer: &mut SoftwareFramebuffer,
    frame: &mut Frame,
) -> Result<PerspectiveTransparencySortStatus, tria_render::FrameError> {
    let status = frame.sort_with_perspective_transparency_depth();
    framebuffer.render(frame)?;
    Ok(status)
}
```

For a Stage, use `Stage::extract_with_perspective_transparency_depth(view,
projection, eye, cull)`. It returns the snapshot and typed status, using
the original hierarchy traversal order to resolve equal transparent depth
keys. Unlike sorting an already radially ordered snapshot, it does not
lose those original ties. The Frame method resolves ties using the current
draw vector's original order. Both keep the ordinary opaque keys. Set up
bindings that refer to draw ordinals *after* explicitly sorting a Frame.

Native GPU users can call `Renderer::render_with_perspective_transparency_depth`
with a caller-owned target, or `Renderer::render_to_rgba_with_perspective_transparency_depth`
for synchronous native offscreen readback. The GPU uses the same shared
admitted transformed rest center and the signed camera-depth scalar,
without mutating the input Frame. It does not require the caller to
pre-sort a Frame.

## Bounded admission and fallback

- A finite conventional symmetric right-handed perspective projection, a
  separately represented rigid right-handed view and consistent eye,
  projection and view-projection. A coherent subpixel jitter applied using
  the ordinary Frame API is allowed; ordering uses the unjittered camera.
  Combined-only, nonrigid, off-axis, inconsistent and unusable cameras
  retain the ordinary sort.
- All retained active transparent draws must be ordinary static
  alpha-blended indexed triangle surfaces with a finite affine represented
  center and representable signed depth. No custom shading, authored
  transmission, skin/morph streams or attachments, or nontriangle draw in
  the admitted group. Inactive layer draws and empty geometry do not
  decide the group. Stage eligibility is evaluated on its retained
  snapshot, so culling an otherwise unsupported off-camera draw can
  change whether the request is admitted. Opaque or MASK draws retain
  their existing color/depth and ordering semantics.
- `PerspectiveTransparencySortStatus::Applied` means the bounded active
  group used the explicit metric. `NoTransparentDraws` means no active
  transparent draw remains. `LegacyFallback(UnsupportedCamera)` and
  `LegacyFallback(UnsupportedGroup)` retain the whole ordinary group sort
  rather than mixing distance and camera-depth keys. A canonical
  orthographic camera keeps its existing orthographic policy on fallback.

For a conventional perspective camera, ordering by camera-forward depth
avoids a simple failure of radial eye-distance order: two nonintersecting
front-facing parallel transparent panels can overlap in projection even
when the closer panel has a larger radial center distance. The explicit
mode is still a **draw-center heuristic**. It does not sort individual
triangles, resolve arbitrary intersecting or self-overlapping surfaces, or
implement order-independent transparency. No new blend/depth/shadow/pick
policy, camera type, material or scene-file field, or Web SDK setting is
introduced. The explicit native GPU entry is separate from native baked
lightmaps and HDR background/refraction profile calls.

## Verification

The old actual native baseline retained ordinary ordering on CPU direct
Frame and Stage paths and software Vulkan Full1, Full4 and downlevel1.
Independent nonintersecting panel references reproduced the documented
radial inversion; the new explicit API was separately absent at compile
time. The requested fixture uses independent opaque screen-panel
references, complete RGBA, CPU depth and worker equality, original input
ties, rigid rotated/translated camera, coherent jitter, opaque MASK
occlusion and typed unsupported/empty/hidden-group controls. The existing
R40 ordinary orthographic and perspective legacy controls remain intact.
No cross-device pixel identity, physical GPU timing or universal Three.js
parity is claimed.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r70_perspective_transparency_legacy r70_legacy_perspective_transparency_cpu -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r70_perspective_transparency_desired r70_requested_perspective_transparency_cpu -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r70_perspective_transparency_legacy r70_legacy_perspective_transparency_gpu -- --ignored --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r70_perspective_transparency_desired r70_requested_perspective_transparency_gpu -- --ignored --exact --nocapture --test-threads=1
```

The GPU selectors require a real native software Vulkan adapter. These
scope tests check the opted-in behavior plus the unchanged ordinary path;
they are not a performance benchmark.
