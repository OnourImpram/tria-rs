# Native GPU baked diffuse lightmaps

The opt-in native Rust API accepts explicitly baked diffuse irradiance for
individual original frame draws. It does not alter `Material`, `Frame`, the
ordinary renderer, GPU draw-record layouts, the Web SDK, or asset serialization.

```rust
use std::sync::Arc;
use tria_render::{CpuBakedLightmapUv, Frame, Texture, TextureTransform};
use tria_wgpu::{GpuBakedLightmap, GpuBakedLightmapStatus, GpuError, RenderedImage, Renderer};

fn lightmapped(
    renderer: &mut Renderer,
    frame: &Frame,
    irradiance: &Arc<Texture>,
    draw_index: usize,
) -> Result<(RenderedImage, GpuBakedLightmapStatus), GpuError> {
    renderer.render_to_rgba_with_baked_lightmaps(
        frame, 640, 480,
        &[GpuBakedLightmap {
            draw_index,
            source: irradiance,
            uv: CpuBakedLightmapUv::Complementary,
            transform: TextureTransform::default(),
            intensity: 1.0,
        }],
    )
}
```

For an existing compatible texture target, use
`Renderer::render_with_baked_lightmaps` instead. Read back or fence the target
using the usual native synchronization. The status is `Applied` for an
admitted submission, `NoActiveDraws` when no effective visible nonzero
request remains, or `LegacyFallback(reason)` when a valid request exceeds the
initial supported profile. In the latter two cases ordinary rendering is
retained. Invalid authored bindings are rejected with
`GpuError::BakedLightmap` (including filtered and zero-intensity requests);
source extent errors use the existing device-size error.

The source is decoded **linear RGBA8**, with alpha ignored. Explicit chart
selection uses the primary or complementary mesh stream, not blindly asset
TEXCOORD_1. An independent transform, wrapping and nearest/linear level-zero
sampler are used; stored mips and ordinary material-map sampling metadata do
not select the lightmap sample. The extra RGB term uses the same convention as
the [CPU reference](CPU_BAKED_LIGHTMAPS.md):

```text
irradiance.rgb * (intensity / PI) * effective_albedo * (1 - metallic) * material_AO
```

It is added after ambient/IBL and before direct lighting, fog and post
processing. Existing emissive, material AO, base texture, vertex color,
MASK coverage, depth, reflected winding, selection and shadow paths keep
their existing semantics. Do not bake and dynamically apply the same light
twice. This is not a lightmapper, specular-lightmap path or GI solver.

## Admission and resources

- Native Full WebGPU tier, negotiated RGBA16Float scene color, sample count
  1 or 4 and sufficient enabled binding limits. Tier1 deliberately keeps
  ordinary output with `UnsupportedTier`.
- Authored Standard indexed triangle surfaces only, opaque or ordinary MASK;
  no blend, transmission, clearcoat, sheen, iridescence or anisotropy.
  Intensity is finite in [0,64]; UV/transform validation follows the CPU
  reference, with an additional conservative GPU chart and transformed
  absolute domain of 65536.
- Up to 256 effective requests and 64 MiB unique decoded source level-zero
  RGBA payload per profile call. This is a logical source bound, not a
  statement about physical device allocation or mip storage. An extreme
  represented sample coordinate or nonfinite sum skips its additional term.
  If the packed opaque records cannot prove the complete request mapping,
  the entire optional profile retains ordinary rendering.
- A separate, lazily created Full-tier pipeline keeps ordinary material
  resources and adds one texture, one level-zero sampler and one small
  immutable per-binding uniform. Exact source Arc identities share the
  normal weak-lifetime texture cache; no owned source is retained by one
  frame's binding descriptors. A decoded source first used only for a baked
  lightmap is uploaded at level zero, even if stored mips exist. Ordinary
  use of the same Arc preserves an already resident ordinary chain, or
  promotes the baked-only texture once to the existing ordinary mip policy
  before binding it. A source needing only one ordinary level reuses its
  texture, and ordinary textures are never demoted. This is a logical mip
  allocation and upload policy, not a measure of driver or physical VRAM.
  Contiguous active draw records use the
  existing opaque order and culling runs; the ordinary static bundle is
  bypassed when active. Logical mesh/texture submission and color-draw
  statistics include the actual optional work.
- This standalone call does not compose the explicit HDR background or
  screen-refraction profile. Existing temporal effects still obey their
  ordinary history rules; for a deliberately independent snapshot after
  changing lightmap inputs call `Renderer::invalidate_temporal_history`.

No cross-backend pixel identity, physical-device performance or universal
resource-efficiency improvement is asserted. Test lanes compare complete
same-backend buffers against independent ordinary emissive references, and
retain unsupported-tier, zero, MASK, occlusion, UV and ordinary controls.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib r69_baked_
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r69_gpu_baked_lightmap_desired r69_baked_lightmap_cpu_reference_desired
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib gpu::r70_baked_level_zero_residency_tests::r70_baked_level_zero_residency_and_promotion -- --ignored --exact --nocapture --test-threads=1
```
