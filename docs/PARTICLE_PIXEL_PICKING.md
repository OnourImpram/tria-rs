# Native particle pixel coverage picking

`Frame::pick_particle_pixel([x, y], [width, height])` is a separate, one-off
particle-billboard query on a frame snapshot. Coordinates are integer physical
pixels, origin top left. It returns `Result<Option<ParticlePixelPick>, FrameError>`.
Ordinary mesh and prepared pixel picking retain their existing `PixelPick`
identity and semantics.

The query uses the unjittered CPU billboard footprint and level-zero textured
or procedural alpha sampled at the pixel center. Local coverage must be finite
and strictly greater than `1e-4`; projected center depth must be in `[0, 1)`.
A hit returns the snapshot batch ordinal, original instance ordinal, authored
world-space center (not a billboard surface point), center depth, sampled UV
and local coverage alpha before compositing. The nearest covered center wins;
equal depths retain earlier batch then original instance order.

This is **particle-only local coverage**, not visible framebuffer ownership.
Mesh depth, other particle/topology compositing, post-processing and GPU
coverage are not evaluated. A covered particle behind opaque geometry may
therefore be returned. Zero dimensions and more than 16 Mi pixels produce
`FrameError::Size`; an out-of-viewport pixel returns `Ok(None)` after
frame validation. No Web, prepared particle query or NodeId mapping is added.

The R109 isolated native proof used separate legacy and additive integration
tests in debug and release. The old method was absent (the existing two
legacy tests passed); the new method passed all three tests in each profile.
Eleven 64×64 scenes per profile yielded 45,056 pixel probes, with 117
locally covered pixels (including 16 behind an opaque blocker). All 66 old
and new legacy raw framebuffer/depth/identity files were byte-identical, and
22 newly emitted query tables matched the immutable independent oracle.
These are deterministic software CPU observations, not timed or GPU claims.

```sh
cargo test --locked -p tria-render --test r109_particle_pixel_legacy --test r109_particle_pixel_api
```
