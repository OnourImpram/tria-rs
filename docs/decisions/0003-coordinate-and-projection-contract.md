> Historical scope. Updated in [ADR 0007](0007-frame-and-distribution.md).

# ADR 0003: Coordinate and Projection Contract

- Status: accepted for CPU foundation; renderer-specific details remain open.
- Date: 2026-12-14

Right-handed coordinates, +Y conventional up, camera forward -Z, column-major matrices multiplying
column vectors, local T×R×S and parent-world×local composition. Projection helpers use WebGPU [0,1]
depth. UV origin, winding, tangent handedness, color space, reverse-Z and infinite far plane remain open.
