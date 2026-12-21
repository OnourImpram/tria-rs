> Historical scope. Updated in [ADR 0007](0007-frame-and-distribution.md).

# ADR 0005: CPU Reference Rasterizer

- Status: debug/test backend only.
- Date: 2026-12-14

A small CPU rasterizer accepts already projected NDC vertices, interpolates linear RGBA affinely,
performs a less-than depth test and writes RGBA8/PPM. It omits clipping, perspective-correct
interpolation, blending, MSAA, culling, textures and lighting. It is not a production renderer.
