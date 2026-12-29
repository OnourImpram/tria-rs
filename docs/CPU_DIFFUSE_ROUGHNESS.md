# Native CPU independent diffuse roughness

`SoftwareFramebuffer::render_with_diffuse_roughness` is a standalone
borrowed sidecar for explicit, independent roughness of the direct diffuse
lobe of a native CPU Physical surface. Diffuse roughness is not the
material's ordinary GGX roughness.

```rust
use tria_render::{CpuDrawDiffuseRoughness, SoftwareFramebuffer};

# fn example(target: &mut SoftwareFramebuffer, frame: &tria_render::Frame) -> Result<(), tria_render::CpuDiffuseRoughnessError> {
let requests = [CpuDrawDiffuseRoughness {
    draw_index: 0,
    roughness: 0.75,
    map: None,
}];
target.render_with_diffuse_roughness(frame, &requests, 4)?;
# Ok(()) }
```

A request identifies the **original** draw ordinal before visibility
filtering or batching. The scalar is finite in [0, 1]; zero is meaningful.
An optional `CpuDiffuseRoughnessMap` multiplies it by decoded linear red.
The map is nearest-filtered, single-level RGBA8 without compressed or CPU
mip sampling. Green, blue, alpha and PBR view-selector metadata do not
participate. Select `CpuDiffuseRoughnessMapUv::Primary` or
`Complementary` explicitly. The latter uses the ordinary complementary
sampling stream, including retained source UV0 when present. The
independent bounded transform follows perspective-correct interpolation.
If exceptional represented clipping/interpolation produces a nonfinite
transformed coordinate, the finite authored scalar is retained rather
than sampling an invalid coordinate.

At or below the represented 1e-7 threshold the bound surface uses the
ordinary Lambert direct lobe. Positive rough diffuseness above that
threshold uses directional and average-albedo Energy-Preserving
Oren-Nayar compensation, then applies the existing metallic and
Fresnel diffuse share. It does not replace the existing specular GGX
roughness, geometry, coverage, depth, picking, light order or unbound
Physical scalar approximation. The independent scalar/red convention
and direct diffuse compensation are grounded in official Three.js r188
source. This is not full BRDF, indirect-light, image or performance parity.

The conservative profile admits static positive-affine, single-sided,
opaque Physical triangle draws with unit alpha and finite unit RGB,
ordinary validated dielectric IOR (not the legacy zero sentinel), and
no skin, morph, selection, shadow casting, competing material maps or
other active material lobes. It requires a supported separate
unjittered perspective or orthographic camera, neutral Linear post,
zero ambient, no IBL, local lights, shadows, fog or overlays, and at
most four directional lights plus the active sun with represented
radiance bounded to 64 per channel. Unbound ordinary draws retain
their existing material behavior inside this frame profile.

The entire frame and all requested ordinals are validated before
writes, including hidden, zero-factor and fully metallic requests.
Out-of-range scalars, duplicate ordinals, more than 256 requests,
unsupported sources or surfaces, missing complementary charts, unsafe
UV arithmetic and unsupported frames return typed errors. Ordinary
frame errors take precedence; later ordinary rendering failures retain
ordinary behavior. Empty requests delegate to ordinary rendering;
workers clamp to 1..=16.

No persistent Material slot, general sidecar composition, GPU/Web,
Studio, import/export or serialization support is introduced.
