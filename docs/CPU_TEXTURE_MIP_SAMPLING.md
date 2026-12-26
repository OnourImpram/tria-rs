# Opt-in CPU texture minification

The software renderer is intended to be useful without a graphics device, including headless rendering and reproducible scene inspection. Fine repeating material textures can alias badly when their texels are much smaller than a screen pixel. Tria stores decoded, color-space-aware mip pyramids, but the existing CPU default remains bilinear sampling of level zero. The native GPU already uses a mipmapped linear sampler for stored levels. This is deliberately a new opt-in CPU capability, not a change to that documented default.

## Using it

In Rust, enable the new per-texture sampling policy when constructing a decoded texture:

```rust
use std::sync::Arc;
use tria_render::{ColorSpace, Material, Texture};

fn material() -> Result<Material, tria_render::FrameError> {
    let rgba = vec![255; 4 * 16 * 16];
    let texture = Texture::new(16, 16, rgba)?
        .with_color_space(ColorSpace::Srgb)
        .with_cpu_mip_sampling(true);
    Ok(Material {
        texture: Some(Arc::new(texture)),
        ..Material::default()
    })
}
```

The builder generates the existing full decoded mip chain if not already stored. The immutable base texels and cloned texture-view rules are unchanged. Disable automatic CPU mip sampling with `with_cpu_mip_sampling(false)`; the generated levels are kept for GPU upload or explicit sampling. `Texture::cpu_mip_sampling()` reports whether the view has both opted in and can actually use its decoded linear-filtered mip chain. A 1×1 texture needs no additional level.

For programmatic sampling, `Texture::sample_lod(uv, lod)` returns a linear-light, straight-RGBA sample at a fractional stored level. This explicit API does not require enabling automatic CPU mip selection. Bilinear taps at neighbouring levels are blended in linear light; a constant contributing alpha remains exact. Positive finite LOD clamps to the stored chain; zero, negative, nonfinite, non-mipped, nearest and compressed cases use the existing level-zero path. `Texture::sample(uv)` always retains its existing direct level-zero meaning. `Texture::with_mipmaps()` alone still stores levels without changing CPU sampling.

The automatic policy is currently native Rust texture-view configuration. It is not exposed as a new TypeScript texture option, a glTF import sampler mode, a SceneDocument property or a GLB export setting. The existing GPU sampler and shader layout are unchanged; an explicitly generated mip chain is still available to GPU upload in the normal way.

## Nearest-texel minification (separate opt-in)

The default `TextureFilter::Nearest` view continues to select the closest texel
at level zero, including under minification. Existing nearest textures, the
linear-mip opt-in above, direct `sample`, and direct nearest `sample_lod` calls
do not change. To retain crisp texel selection while reducing aliasing at
coarser footprints, select the nearest filter and explicitly opt into nearest
mips on the native CPU surface:

```rust
use tria_render::{Texture, TextureFilter};

fn nearest_mip_texture(rgba: Vec<u8>) -> Result<Texture, tria_render::FrameError> {
    Ok(Texture::new(8, 8, rgba)?
        .with_filter(TextureFilter::Nearest)
        .with_cpu_nearest_mip_sampling(true))
}
```

The builder generates stored decoded mips for a nearest-filtered texture if
needed. `cpu_nearest_mip_sampling()` reports the effective opt-in; disabling
retains the stored levels, and a linear-filtered, compressed or single-texel
view cannot activate this policy. Configure the nearest filter before enabling
it, so enabling a CPU policy on a linear view does not generate new
GPU-visible levels. The existing `cpu_mip_sampling()` query remains specific
to the linear-filtered policy.

Eligible CPU triangles use the same per-pixel perspective derivative and
per-slot transform described below. For finite footprints above one texel,
the represented `log2(rho)` rounds to the nearest integer (half-level ties
round up), clamps to the last stored level, then selects one closest texel
with that level's dimensions and the original address/color-space rules.
Magnification remains the exact original nearest level-zero path. This is
nearest-level/nearest-texel minification, not interpolation between levels.
The MASK base, shadow alpha, raw/styled primitives, particles, matcaps and
GPU-only compressed placeholders keep their prior sampling. There is no
new GPU sampler, GLB/glTF sampler/import/export setting, or Web SDK option.

## How the CPU chooses a level

For each accepted clipped triangle, the optional derivative plane uses the same represented screen-edge grid and homogeneous W as the rasterizer. The perspective-correct UV is a quotient of linear numerator and denominator functions. Its local screen-space gradient is evaluated by the quotient rule at each accepted pixel. UV differences are anchored at a triangle vertex before evaluation to avoid cancellation of large common UV offsets. The derivative plane is only constructed for actual eligible opt-in material textures; ordinary material metadata is checked once per draw/band.

For each supported slot, transform the two derivatives by that slot's UV scale and rotation, omit translation, and express them in texels. The isotropic estimate is:

```text
rho = max(length(dUVtexels/dx), length(dUVtexels/dy))
LOD = clamp(log2(rho), 0, last_stored_level)
```

A footprint at or below one texel, or a nonfinite derivative, takes the exact existing level-zero sample. Linear-filtered opt-ins use bilinear interpolation of stored decoded levels and trilinear interpolation between them; nearest-filtered opt-ins instead round the represented level and use the closest texel. Both use the same color-space conventions as the original sampling and mip generator. The gradient of the complementary UV stream is used independently for eligible views that select it.

This changes sampling only on opted-in built-in UV-mapped triangle materials, including base color, normal, metallic-roughness, occlusion and emissive. The base-color slot of a MASK material intentionally stays at level zero so its original alpha-threshold decisions and CPU shadow cutouts are unchanged. Other eligible slots may still use mip sampling. This is an isotropic LOD approximation, not an anisotropic filter, arbitrary shader texture-gradient API, or exact hardware implicit-LOD matching promise. Raw/styled lines and points, billboards/particles, matcaps and GPU-only compressed placeholders keep their existing CPU behavior.

## Controlled validation

The regression uses independent one-texel uniform references for high-frequency checkerboards. On the previous native CPU source with stored levels but no automatic CPU mip sampling, the forty finite witnesses have 38,964 differing pixels over 39,592 covered pixels (positive same-geometry/worker controls). With the explicit new policy, every one of those pixels matches the independent desired reference exactly. This includes identity and standard orthographic projections, equal-W and varying-W perspective, near-plane clipping, both color encodings, two phases, and distinct complementary UV emissive sampling.

Other tests exercise exact independently authored NPOT stored mip levels and fractional interpolation under all nine S/T wrap combinations, sRGB transfer and constant alpha, nearest and one-pixel/absent/unsupported mip fallbacks, perspective-quotient derivatives with a rational numerical oracle, unchanged magnification/default and MASK coverage, and a deliberately nonconstant fractional LOD image that distinguishes both neighbouring integer levels. Rotating that rectangular texture changes its analytic footprint from 1.5 to 0.25 texels per pixel, requiring exact magnified level-zero output. Independently authored normal, metallic-roughness and secondary occlusion references verify the per-slot transform at two rotations.

The separate nearest-mip fixtures use an independently authored, nonconstant
8×1 texture pyramid and complete analytic 64×64 color/depth oracles.
The legacy nearest path intentionally remains level zero; its 13 minified
reference cases demonstrate a useful optional sampling policy rather than a
defect in the old contract. The explicit opt-in is checked against the chosen
integer mip and nearest-texel reference, alongside five level-zero/MASK
controls, all three horizontal address modes, negative offsets, rectangular
rotation, sRGB/linear levels, complementary UV emission, an ordinary
equal-W perspective surface and the enable/disable path. An additional
numeric test covers represented half-LOD ties and finite/nonfinite bounds.
Requested worker counts 1 and 4, direct level-zero APIs and exact depth
remain independently checked.

Run the reproducible native controls from a source checkout:

```sh
cargo test --locked -p tria-render --test r43_cpu_mip_sampling -- --nocapture --test-threads=1
cargo test --locked -p tria-render --lib perspective_mip_gradient_uses_local_quotient_and_relatives
cargo test --locked -p tria-render --test r62_cpu_nearest_mip_legacy -- --nocapture --test-threads=1
cargo test --locked -p tria-render --test r62_cpu_nearest_mip_desired -- --nocapture --test-threads=1
cargo test --locked -p tria-render --lib r62_nearest_mip_represented_ties_and_fallbacks
```

The image controls are same-engine CPU oracle comparisons, not a comparison with Three.js raster images, physical GPU, universal performance or bitwise cross-platform results. Requested worker counts 1 and 4 are compared under the existing execution policy.

For feature context, the official [Three.js Texture API](https://threejs.org/docs/pages/Texture.html) and the [r188 source](https://github.com/mrdoob/three.js/blob/r188/src/textures/Texture.js) distinguish magnification from mipmapped minification on its graphics backends. This implementation is independently derived using Tria's own clipped triangle/texture architecture and is intentionally narrower: no general filter-combination, automatic asset import, or anisotropy parity claim.
