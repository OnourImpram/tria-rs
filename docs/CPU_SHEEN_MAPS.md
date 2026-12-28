# Explicit CPU sheen roughness and color maps

The native software renderer accepts borrowed per-render sheen maps via
`SoftwareFramebuffer::render_with_sheen_maps`. Each `CpuDrawSheenMaps`
entry binds either or both independent `CpuSheenMap` values to an original
`Frame::draws` ordinal:

- roughness: multiply the authored `Material::sheen_roughness` by sampled
  alpha from a decoded linear RGBA8 source; ignore its RGB;
- color: multiply the authored `Material::sheen_color` componentwise by
  sampled decoded RGB from a linear or sRGB RGBA8 source; ignore its alpha.

For example, given an existing validated frame, target and caller-owned
decoded nearest single-level textures:

```rust,ignore
let maps = [CpuDrawSheenMaps {
    draw_index: 0,
    roughness: Some(CpuSheenMap {
        source: &roughness_texture,
        uv: CpuSheenMapUv::Primary,
        transform: TextureTransform::default(),
    }),
    color: Some(CpuSheenMap {
        source: &color_texture,
        uv: CpuSheenMapUv::Complementary,
        transform: TextureTransform::default(),
    }),
}];
target.render_with_sheen_maps(&frame, &maps, 4)?;
```

Each map has its own explicit primary or complementary chart, including
retained source UV0 when present, its own bounded affine texture transform
after perspective-correct interpolation, and the source's existing nearest
level-zero address modes. Source-view secondary-PBR metadata never selects the
chart. Color decoding affects RGB only, not roughness or coverage. Sources
are immutable. Compressed, linear-filtered, stored-mip and active CPU mip
sources are outside this profile.

For nonempty requests mapped draws must be static positive-affine,
single-sided opaque Standard or Physical triangle draws with unit alpha and
unit-range vertex colors, without ordinary material maps, emission,
clearcoat, anisotropy, iridescence, transmission, skinning or morphs.
The ordinary scalar base material and legacy zero IOR sentinel retain their
existing behavior. The frame requires a supported separate unjittered
camera, neutral Linear post-processing, zero ambient, no indirect, local or
shadow lighting, fog, selection effects or overlays. At most four directional
lights plus the active sun are admitted, each represented RGB radiance channel
in [0, 64]. All requested draws, including hidden draws, zero authored tint
and zero authored roughness, are validated before framebuffer writes.
More than 256 requests, invalid or duplicate ordinals, missing complementary
charts and unsupported sources or surfaces produce typed errors; subsequent
ordinary renderer failures retain ordinary behavior. Empty requests
use ordinary rendering. Workers clamp to 1..=16.

Only the existing sheen contribution changes: mapped roughness is clamped
to [0.04, 1] by the existing Tria Charlie lobe, after the map multiplication,
and mapped tint scales that same lobe. Ordinary base diffuse and GGX
reflection, shape, winding, coverage, depth, draw order and picking are
unchanged. Unbound scalar sheen and clearcoat draws remain on their
ordinary paths. The channel and factor semantics follow the official
Three.js r188 sheen maps, but Tria retains its own roughness floor and direct
lighting model; this is not complete BRDF or performance parity.

This is a standalone CPU sidecar, not a persistent material change, general
sidecar composition, or a GPU, Web, Studio or asset import/export feature.
