# Explicit CPU anisotropy orientation and strength maps

The native software renderer accepts a caller-owned texture for a single
render via `SoftwareFramebuffer::render_with_anisotropy_maps`. Each
`CpuDrawAnisotropyMap` binds one original `Frame::draws` ordinal. The decoded
linear RG8 lattice maps red and green to signed tangent-space coordinates
`(2R - 1, 2G - 1)`. Their direction, not their magnitude, is rotated by the
authored `Material::anisotropy_rotation`. The signed pair cannot be exactly
zero for an RGBA8 texel. Blue multiplies the authored anisotropy strength;
alpha is ignored. Both authored and mapped zero strength select the existing
isotropic BRDF, not a zero-strength stretched GGX evaluation.

Given a validated frame, target and caller-owned decoded linear nearest
single-level texture:

```rust,ignore
let maps = [CpuDrawAnisotropyMap {
    draw_index: 0,
    source: &brushed_direction_texture,
    uv: CpuAnisotropyMapUv::Primary,
    transform: TextureTransform::default(),
}];
target.render_with_anisotropy_maps(&frame, &maps, 4)?;
```

The map explicitly selects primary or complementary sampling UVs, including
retained source UV0 where present. Its bounded affine UV transform follows
perspective-correct interpolation and uses the texture's existing nearest
level-zero addressing. The source's PBR secondary-view flag does not choose
the chart. Sources are immutable. sRGB, compressed, linear-filtered,
stored-mip and active CPU mip sources are outside this profile.

Mapped surfaces are static positive-affine, single-sided opaque Standard or
Physical triangle draws with unit alpha and unit-range vertex colors, no
ordinary material maps, emission, clearcoat, sheen, iridescence, transmission,
skinning, morphs, selection or shadow casting. They require an authored
finite tangent with squared length greater than 0.25 and exact hand +1 or -1,
constant across each triangle. The transformed normal and tangent squared
lengths must be in [1e-12, 1e12]; all cross combinations of a triangle's
normalized vertex normals and tangents must have a common binormal with a
positive margin above 1/1024. This bounded conditioning check rejects missing,
parallel, cancelling or mixed-handed tangent frames before any writes.
The map uses the represented interpolated authored tangent projected across
the existing face-oriented normal and its signed bitangent, not a UV-derived
substitute. Defensive nonfinite UV or unusable represented interpolation
selects the ordinary isotropic alternative.

The frame requires a supported separate unjittered camera, neutral Linear
post-processing, zero ambient, no indirect, local or shadow lighting, fog,
selection effects or overlays. At most four directional lights plus the
active sun are admitted, each represented RGB radiance channel in [0, 64].
Up to 256 original-draw requests are supported. All requests, including
hidden draws and zero authored strengths, are prevalidated before framebuffer
writes. Invalid/duplicate ordinals, bad basis, missing complementary charts,
unsupported source/surface/frame and the ordinary frame validation errors
remain typed. Subsequent ordinary rendering failures retain ordinary
behavior. Empty requests use ordinary rendering; workers clamp to 1..=16.

Only the existing stretched GGX orientation and strength change. Tria's
existing roughness clamp, base diffuse, dielectric F0/F90, metal blend,
legacy zero-IOR sentinel and direct-light order remain unchanged. Unbound
scalar anisotropy and clearcoat draws follow their ordinary routes. Geometry,
winding, coverage, depth and picking are unchanged. This is the channel and
orientation convention of the official Three.js r188 anisotropy map with
Tria's own native BRDF, not a complete Three.js BRDF or performance-parity
claim. It is not a persistent material slot, general sidecar composition,
GPU/Web/Studio or asset import/export feature.
