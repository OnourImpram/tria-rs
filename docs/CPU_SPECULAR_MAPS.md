# Explicit CPU dielectric specular intensity and color maps

The native software renderer accepts borrowed per-render specular maps via
`SoftwareFramebuffer::render_with_specular_maps`. Each
`CpuDrawSpecularMaps` entry binds either or both of two independent
`CpuSpecularMap` values to an original `Frame::draws` ordinal:

- intensity: multiply the authored `Material::specular` by sampled alpha
  from a decoded linear RGBA8 source; ignore its RGB;
- color: multiply the authored `Material::specular_color` componentwise by
  sampled decoded RGB from a linear or sRGB RGBA8 source; ignore its alpha.

For example, given an existing validated frame, target, and caller-owned
decoded nearest single-level textures:

```rust,ignore
let maps = [CpuDrawSpecularMaps {
    draw_index: 0,
    intensity: Some(CpuSpecularMap {
        source: &intensity_texture,
        uv: CpuSpecularMapUv::Primary,
        transform: TextureTransform::default(),
    }),
    color: Some(CpuSpecularMap {
        source: &color_texture,
        uv: CpuSpecularMapUv::Complementary,
        transform: TextureTransform::default(),
    }),
}];
target.render_with_specular_maps(&frame, &maps, 4)?;
```

Each map has its own explicit primary or complementary chart, including the
retained source UV0 stream when present, its own bounded affine texture
transform after perspective interpolation, and its existing nearest
level-zero address modes. Source-view secondary-PBR metadata never selects the
chart. Sources are immutable; no alpha from either map changes coverage.
Compressed, filtered-linear, stored-mip and active CPU mip sources are outside
this profile.

For nonempty requests the mapped draws must be static positive-affine,
single-sided opaque Standard or Physical triangle draws, without ordinary
material maps, emission, clearcoat, anisotropy or other competing
extra lobes, skinning or morphs. The authored legacy zero IOR sentinel is not
admitted; the existing valid finite positive IOR and finite tint ranges are
retained. The frame uses the supported separate unjittered camera, neutral
Linear post-processing, no ambient/IBL/local/shadow light, fog, selection
effects or overlays, and at most four directional lights plus the active sun
with each represented RGB radiance channel in [0, 64]. Every requested
ordinal, including hidden, zero-strength and full-metal draws, is validated
before writes. More than 256, duplicates, missing charts and malformed
sources receive typed errors; later ordinary rendering failures retain their
ordinary behavior. Empty requests use ordinary rendering. Workers clamp to
1..=16.

The existing dielectric F0 computation clamps the IOR-scaled tint before
applying the mapped strength; the grazing reflectance uses that same mapped
strength. Existing metallic interpolation, the shaded base layer, geometry,
winding, coverage, depth, draw order and picking keep the ordinary pipeline.
Unbound draws and ordinary scalar clearcoat remain on their existing paths.
This is a standalone CPU sidecar, not a persistent material change, general
sidecar composition, or a GPU/Web or asset import/export feature. It adopts
the channel and factor semantics of the official Three.js r188 dielectric
specular maps, not an assertion of complete BRDF or performance parity.
