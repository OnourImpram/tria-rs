# Explicit CPU clearcoat amount and roughness maps

The native software renderer accepts borrowed, per-render clearcoat maps through
`SoftwareFramebuffer::render_with_clearcoat_maps`. An entry in
`CpuDrawClearcoatMaps` identifies an original `Frame::draws` ordinal and can
bind either or both of two independent `CpuClearcoatMap` values:

- amount: multiply the authored `Material::clearcoat` by sampled red;
- roughness: multiply the authored `Material::clearcoat_roughness` by sampled
  green, then apply the existing perceptual roughness clamp.

Both use decoded linear RGBA8 with nearest filtering and exactly one mip level.
Each has its own explicit primary/complementary mesh chart, UV transform and
source addressing. A complementary chart includes retained authored UV0 if the
primary stream instead samples UV1. The source's alpha, irrelevant RGB
channels and PBR secondary-UV sampling-view metadata are not consulted.
Sources may be shared without copying texels or changing their metadata.

The profile is deliberately bounded to at most 256 distinct original draws:
static positive-affine, single-sided opaque Standard or Physical triangles with
ordinary scalar base material, no material texture maps, emission,
transmission, sheen, iridescence, anisotropy, deformation, caster or selection.
A supported separate unjittered camera, neutral Linear post-processing,
zero ambient, at most four directional lights and the active sun with
represented radiance channels within 0–64, and no indirect/local/shadow
lighting, fog, outlines or overlays are required. Each requested original
ordinal, even if hidden or with authored clearcoat zero, is validated before
framebuffer writes. Invalid sources, missing complementary charts, invalid
UV domains, missing maps, duplicates and unsupported profiles have typed
errors. Later ordinary renderer failures retain ordinary behavior. Empty
requests use ordinary rendering and worker counts clamp to 1–16.

The bound appearance retains the existing CPU direct clearcoat lobe and
attenuation of the ordinary base layer. It does not change geometry, coverage,
culling, depth, original draw ordering or geometric picking. The ordinary
unbound path retains the previous scalar material behavior. This is a
standalone CPU rendering option, not a persistent material texture slot,
general composition of CPU sidecars, clearcoat normal map, GPU/Web feature,
glTF/MTL importer or exporter, indirect-lighting extension, or claim of
complete Three.js BRDF or hardware parity.
