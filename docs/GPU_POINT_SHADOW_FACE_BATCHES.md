# Native point-shadow batch face admission

The native renderer can skip an entire original static opaque indexed-triangle
batch in a point-light shadow face when every represented vertex is proved
outside one common homogeneous side plane of that actual face. This does not
change the camera-visible list or the order, identity, material, geometry or
instance records of any retained batch. Both the visible and the separate
off-camera caster stream use their existing original batches.

The first scope is deliberately conservative: one authored point shadow and
six actual views of that point, without spot shadows, cascades, or the legacy
directional map. Explicit per-draw binding profiles and uncertain groups keep
the existing path. Non-triangle, custom or other unsupported shading, blended,
masked, transmissive, selected, skinned or morphed instances cannot qualify a
group for rejection. If one original group member lacks proof, the whole
group remains submitted to all six faces.

Immutable local mesh bounds and each represented affine model yield an
outward world-space interval. The renderer unions those intervals once per
original group, then evaluates each exact packed point-shadow projection.
The proof uses represented f32 coefficients with conservative f64 endpoints
and allowances for rounded products/additions, fused evaluation and
subnormal intermediates. Subnormal coefficients, potential overflow,
nonfinite/uncertain coordinates and strict plane contact retain the group.
Only the four homogeneous X/Y side planes are used; there is no division by
W, near/far rejection, guessed light cone or approximate sphere culling.
The old shadow/depth shaders and clipping, light selection, normals,
sampling, allocation, six passes and clears remain unchanged. A group
spanning faces is never split.

The proof is collected only for the narrow native candidate, not the Web
renderer. It adds CPU bound work and temporary per-group metadata when
eligible; there is no universal speed, physical GPU execution, or VRAM
savings claim. `Stats::shadow_draws` describes the retained indexed
submissions, not estimated visible triangles or shader invocations.

The native regression fixture compares complete images and actual post-call
indexed submission streams across Full1, Full4 and forced Tier1 software
Vulkan, including all six receiver views, visible and camera-hidden casters,
warm movement, padded seams, mixed poses, enclosing bounds, empty streams
and untouched directional/spot/mixed passes. The same-device independent
unshadowed references must remain meaningfully brighter, and complete
old/new images must agree in the scoped proof.
