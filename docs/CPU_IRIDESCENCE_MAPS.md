# Explicit CPU iridescence intensity and thickness maps

The native software renderer accepts borrowed per-render iridescence maps
through `SoftwareFramebuffer::render_with_iridescence_maps`. Each
`CpuDrawIridescenceMaps` entry binds one or both independent maps to an
original `Frame::draws` ordinal:

- intensity: multiply the authored `Material::iridescence` by sampled
  linear red;
- thickness: replace the authored `Material::iridescence_thickness`
  with the sampled linear green remapped from zero to one over a finite
  caller-authored closed nanometer range.

Both sources must be decoded linear RGBA8, nearest-filtered and single
level. Intensity green/blue/alpha and thickness red/blue/alpha are ignored.
The endpoints and a degenerate thickness range select the represented
bounds exactly. The mapped film range and the authored scalar thickness
are bounded to [0, 2000] nm; authored film IOR is bounded to [1, 4], even
when a map overrides thickness. An absent slot retains its authored
factor. On an explicitly bound draw, effective thickness equal to zero
(including negative zero) disables the film, while a positive thickness,
however small, does not. Unbound draws retain their ordinary scalar
semantics, including the existing scalar zero-thickness behavior.

For example, given a validated frame, target and caller-owned sources:

```rust,ignore
let maps = [CpuDrawIridescenceMaps {
    draw_index: 0,
    intensity: Some(CpuIridescenceMap {
        source: &intensity_texture,
        uv: CpuIridescenceMapUv::Primary,
        transform: TextureTransform::default(),
    }),
    thickness: Some(CpuIridescenceThicknessMap {
        map: CpuIridescenceMap {
            source: &thickness_texture,
            uv: CpuIridescenceMapUv::Complementary,
            transform: TextureTransform::default(),
        },
        minimum_nm: 100.0,
        maximum_nm: 400.0,
    }),
}];
target.render_with_iridescence_maps(&frame, &maps, 4)?;
```

Each map uses its own explicit primary or complementary chart, including
retained source UV0 where available, with a bounded affine texture
transform applied after perspective-correct interpolation. Sampling uses
the existing source's nearest level-zero address modes. Source-view
secondary-PBR metadata never selects a chart. Sources remain immutable.
Compressed, linearly filtered, stored-mip, active CPU mip, or sRGB sources
are outside this profile.

Nonempty requests require static, positive-affine, single-sided opaque
Standard or Physical triangle draws with unit alpha and unit-range vertex
colors, without ordinary material maps, emission, clearcoat, sheen,
anisotropy, transmission, skinning or morphs. No authored tangent frame
is required. The frame requires a supported separate unjittered camera,
neutral Linear post-processing, zero ambient, no indirect, local or
shadow lighting, fog, selection effects or overlays. At most four
directional lights plus the active sun are admitted, each represented RGB
radiance channel in [0, 64]. Every requested original draw, including
hidden and zero-intensity or zero-thickness draws, is validated before
framebuffer writes. More than 256 requests, invalid or duplicate ordinals,
missing maps or complementary charts, invalid film ranges or parameters,
and unsupported sources or surfaces yield typed errors. Empty requests
use ordinary rendering; workers clamp to 1..=16. Subsequent ordinary
renderer failures retain ordinary behavior.

The explicit maps modify only the existing direct iridescence factors,
not the underlying Tria cosine-film approximation, base material policy,
geometry, coverage, depth, picking, or unbound scalar paths. The red
intensity, green thickness-range, and explicit zero-film conventions
match the official Three.js r188 data-map convention; this is not
spectral, complete BRDF, rendered-image or performance parity.

This is a standalone borrowed CPU sidecar, not a persistent material
slot, general sidecar composition, or a GPU, Web, Studio or asset
import/export feature.
