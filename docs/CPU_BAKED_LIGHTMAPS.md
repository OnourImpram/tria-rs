# Native CPU baked diffuse lightmaps

`SoftwareFramebuffer::render_with_baked_lightmaps` is an explicit native CPU
reference-renderer option for a separately baked RGB irradiance texture. The
source stays borrowed for the call: no persistent material field, texture
copy, scene-file field or GPU resource is created.

Bind requests to the ordinal of the desired draw in the **final** `Frame::draws`
array (after any application or Stage sorting, before renderer layer filtering
and vertex/band batching). Multiple independent draws may be bound; a draw
cannot appear twice in one request list, even at zero intensity.

```rust
use tria_render::{
    ColorSpace, CpuBakedLightmap, CpuBakedLightmapUv, Frame,
    SoftwareFramebuffer, Texture, TextureTransform,
};

// Given a compiled frame with its own baked chart.
fn draw_with_lightmap(
    target: &mut SoftwareFramebuffer,
    frame: &Frame,
    draw_index: usize,
    irradiance: &Texture,
) -> Result<(), tria_render::CpuBakedLightmapError> {
    assert_eq!(irradiance.color_space(), ColorSpace::Linear);
    target.render_with_baked_lightmaps(
        frame,
        &[CpuBakedLightmap {
            draw_index,
            source: irradiance,
            uv: CpuBakedLightmapUv::Complementary,
            transform: TextureTransform::default(),
            intensity: 1.0,
        }],
        1,
    )
}
```

The two explicit UV choices refer to the mesh's primary sampling stream and
its **complementary** stream. The latter uses the existing
`MeshData::secondary_sampling_uv` convention, including retained source UV0
when an imported primary chart is authored UV1. It is not unconditionally
the original asset's TEXCOORD_1. The selected chart is clipped and
perspective-interpolated with geometry, then transformed independently of
all ordinary material maps. The source must be decoded linear RGBA8; RGB
is irradiance, alpha is ignored. Its nearest or linear level-zero filtering
and independent texture wrapping are respected. Stored mips and any CPU
surface mip opt-ins do not affect this separate lightmap.

For a supported surface, the extra linear RGB term is:

```text
lightmap.rgb * (intensity / PI) * effective_albedo * (1 - metallic) * material_AO
```

Here effective albedo includes the existing base texture and vertex tint,
metallic includes the existing metallic-roughness map, and material AO is
the existing sampled/blended occlusion. This Lambertian irradiance convention
adds diffuse energy once before direct lighting, fog and the normal
post-processing path. It does not replace ambient/IBL, direct lights, or
emissive radiance. A caller can author an appropriate lighting setup to
avoid counting the same baked light twice. It supplies no specular light,
new shadow casting, probe generation, lightmap baking or indirect bounce
calculation.

## Supported scope

- Standard effective shading on indexed triangle meshes, no alpha blend,
  transmission, clearcoat, sheen, iridescence or anisotropy. Opaque and
  ordinary MASK coverage are supported; the existing mask, depth, geometry
  queries and selection outline paths do not sample the lightmap.
- Finite intensity from 0 through 64. All binding validation (including zero
  intensity requests) and ordinary frame validation happen before target
  writes. A missing chart, compressed/sRGB source, duplicate or invalid
  ordinal, unsupported surface or invalid intensity/transform yields a
  typed `CpuBakedLightmapError`. The chosen UV domain and scale/offset sum
  are conservatively checked in widened precision against a limit of
  `f32::MAX / 1024` to reject potentially overflowing arithmetic, rather
  than accepting finite fields alone.
- An exceptional nonfinite represented interpolated sample coordinate or
  resulting RGB addition on an otherwise extreme frame skips only the
  additional lightmap term. Later ordinary rendering failures have the same
  behavior as `render_with_workers`; this is not a new transaction guarantee
  for all existing renderer failures.
- Empty and valid zero-intensity requests follow ordinary rendering.
  The source texture remains immutable, and ordinary material slots,
  `render`, `render_with_workers`, and native optical/HDR profiles retain
  their existing semantics. This standalone call does not compose the
  panorama or screen-refraction options.

This CPU option remains a standalone reference shading path. The separate
[native GPU baked-lightmap profile](GPU_BAKED_LIGHTMAPS.md) has its own
explicit admission and typed fallback. Neither option is a GLB or
scene-file extension, Web SDK option, light-probe grid, IES profile, or an
exact implementation of Three.js light maps.

## Verification

The test-only legacy fixture demonstrates the previous documented absence of
a lightmap slot through 15 native scenes, including 11 nonzero independent
baked references and four zero-contribution controls. The separate desired
fixture checks the new API, full RGBA and depth against independently authored
quadrant materials, two worker budgets, original draw ordinal and UV
provenance, perspective, rotation/wrapping, metal/AO/emissive, MASK, and
selection outline. It also checks 22 typed binding rejections without
changing either framebuffer plane. Run with:

```sh
cargo test --locked -p tria-render --test r63_cpu_baked_lightmap_legacy
cargo test --locked -p tria-render --test r63_cpu_baked_lightmap_desired
```
