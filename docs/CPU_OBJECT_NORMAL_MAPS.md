# Explicit CPU object-space normal maps

The CPU reference renderer supports an opt-in borrowed object-space normal map for an original mesh draw ordinal through `SoftwareFramebuffer::render_with_object_normal_maps`. It does not replace or modify the existing material tangent-space normal-map route.

```rust
use tria_render::{CpuDrawObjectNormalMap, CpuObjectNormalMapUv, TextureTransform};
// frame, framebuffer and decoded linear nearest texture are already constructed.
let binding = CpuDrawObjectNormalMap {
    draw_index: 0,
    source: &texture,
    uv: CpuObjectNormalMapUv::Primary,
    transform: TextureTransform::default(),
};
framebuffer.render_with_object_normal_maps(&frame, &[binding], 4)?;
```

The explicit primary or complementary chart (including retained source UV0 when present) is perspective-correctly interpolated, transformed, then sampled using the source's existing level-zero nearest address modes. Linear RGB encodes object-axis XYZ as `2 * RGB - 1`. The represented model inverse transpose maps this direction into the renderer's world-space lighting basis; scale-relative widened normalization yields a unit direction. Alpha, material normal scale, tangent handedness and the texture's ordinary PBR UV-view flag are not part of this object-space convention. Normal diagnostics and Standard lighting share the same replacement. If an exceptional local sample cannot yield a finite direction, it keeps the ordinary face-oriented shading normal.

This is a deliberately bounded, native CPU standalone rendering option: up to 256 unique original draw ordinals, including hidden-layer ordinals; static positive-affine single-sided opaque Standard or Normal triangle surfaces, without texture slots, deformation, selection, casting or advanced lobes. Sources must be decoded, linear and nearest with exactly one level; transform and chosen chart must meet the finite UV bound. Nonempty requests require a supported separate rigid unjittered camera and neutral Linear post profile without fog, active shadows, outlines, debug overlays, particles or splats. All requested bindings and frame validation complete before framebuffer writes; later ordinary render failures retain ordinary behavior. Empty requests use ordinary rendering; workers clamp to 1–16.

Coverage, culling, depth, order, geometry, picking and shadow geometry are unchanged. No GPU, WASM/Web material import, glTF extension, persistent material mode, double-sided surface orientation, reflected transform, mipmapped filtering or general composition with other explicit profiles is promised.

Three.js r188 distinguishes object-space normal maps from tangent-space normal maps in its material and shader source: object-space RGB decodes directly and is transformed by the normal matrix; tangent-space maps use TBN and normal scale. This CPU opt-in follows that mathematical distinction within the admitted scope, not an image-equivalence or performance claim. The R82 tests use independent literal normal/lighting charts, ordinary baked reference surfaces, complete attachments, and retained older tangent and scalar-bump controls.
