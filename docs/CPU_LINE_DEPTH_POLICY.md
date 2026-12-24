# Distinct scene and diagnostic line depth policies

One-pixel mesh lines are geometry. The normal GPU LineList pipeline tests
strict Less against the scene depth buffer; raw mesh points and the styled
mesh-triangle paths also use this policy. World-space debug lines are
diagnostic overlays: their documented depth-tested mode tests against scene
depth (LessEqual on the GPU), with a separate always-on-top mode (Always).
Neither GPU debug pipeline writes depth.

The CPU one-pixel rasterizer previously shared the debug comparator
(LessEqual) and conditional opaque depth writes between both uses. Mesh
lines could paint at far/clear depth or over existing equal-depth geometry,
and diagnostic lines could change the scene depth and hide subsequent
diagnostic lines. Scene depth is also consumed by later software image
effects, so this was not limited to line color.

## Actual baseline

The 64×64 standalone probe at production pin `5bfc747` used the existing
compiled renderer after verifying byte-identical raw point/line and debug
raster functions and equivalent opaque paint behavior. [Actual baseline
image and depth observations](evidence/cpu_line_depth_policy_r26_before.log).

| Case | Incorrect CPU behavior |
|---|---|
| Ordinary raw line at far/clear depth 1 | 49 red pixels instead of blank; depth unchanged |
| Raw red line over equal-depth blue plane | 49 red pixels instead of blue; depth unchanged |
| Second equal raw green line over red line | 49 green pixels instead of red; depth unchanged |
| Depth-tested near red then far blue debug, empty scene | 49 red instead of blue pixels; 49 depth values .3 instead of 1 |
| Debug near/equal/behind over opaque plane | 49 red instead of green pixels; 49 depth values .3 instead of .5 |

The ordinary nearer line changed the expected 49 color and depth pixels;
the farther line, exact-far styled line and exact-far raw point were blocked.
A debug line behind the scene was blocked, an always-on-top line behind the
scene remained visible without depth writes, and debug equality at clear/far
depth was visible. These are positive controls, not changes to those policies.

## Scoped correction

Give the shared CPU line rasterizer an explicit private depth policy:
ordinary mesh geometry uses strict Less and retains its existing
coverage-dependent depth write; scene-tested debug uses LessEqual but never
writes depth; overlay debug uses Always and never writes depth. The raw line
stroke sampling, clipping, interpolation, blending, topology, materials,
triangle/point rasterization, GPU pipeline and optical-transmission
classification are not modified. This does not claim new general sorting or
depth-write parity for translucent raw primitives, or identical line sample
coverage across rasterizers.

The new CPU tests compare complete color and public depth buffers against
independent clear/opaque/overlay controls, including exact far, next-down,
equal-depth paint order, both diagnostic modes, and meaningful nearer/behind
controls. The adapter-required test records existing full/downlevel GPU
color behavior with the same depth oracles, comparing images within each
backend rather than requiring different line rasterizers to cover identical
pixels.

## Actual corrected CPU verification

The isolated corrected source `726e92f` passed **112/112** debug-profile
scoped tests (90 renderer library, 10 existing flat, 10 existing visibility
including worker/culling/shadow controls, and 2 focused depth-policy tests).
All five previously incorrect cases now agree byte-for-byte with their
complete expected color and depth buffers. In particular, the immediately
nearer depth 0.99999994 still paints and writes all 49 line pixels. Both
debug overlap cases now preserve the original scene depths exactly. The
diagnostic equality, behind-scene and always-on-top controls remain
meaningful and pass.

[Actual scoped CPU output](evidence/cpu_line_depth_policy_r26_scoped.log)
and [strict all-target renderer Clippy](evidence/cpu_line_depth_policy_r26_clippy.log)
passed; both workspace and separate GPU manifest format checks passed.
The new test-only real adapter oracle has not yet been executed in this
isolated run; the GPU's existing pipeline is unchanged and the later
integrated adapter/browser gates are separate.

```sh
cargo test --locked -p tria-render --test r26_line_depth_policy -- --nocapture
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r26_line_depth_policy -- --ignored --nocapture
```
