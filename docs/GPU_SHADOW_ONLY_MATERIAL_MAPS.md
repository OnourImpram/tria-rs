# Shadow-only decoded material map residency

The native GPU cache distinguishes original `Frame::draws` from off-camera
`Frame::shadow_casters`. Ordinary, unstyled, nonblended Standard triangle
casters need their mesh and base-color texture for the existing CSM depth
pass, including MASK alpha. Their decoded normal, metallic-roughness, occlusion
and emissive textures are not sampled by that pass. A cold side map on this
shadow-only route is not uploaded unless another admitted consumer needs it.
The ordinary portable frame/material validation and the same cold-source
device extent check still apply. Alternate material/topology and compressed
texture upload paths are unchanged.

Caster-only batches use the existing single base-texture bind group, not a
five-slot PBR color group. Ordinary visible, selected, custom, line, point,
flat and particle resources retain their existing paths. A texture also
used by a visible material, as another base map or by a particle still
uploads and shares its immutable source identity normally. Moving a caster
into the color stream admits its current maps; live previously created
color groups retain the existing inactive-cache policy. No new eviction
policy, material/shader layout, geometry, mask, draw ordering, shadow-layer
or logical draw-count changes are introduced.

The focused native test records real allocation descriptors, source/handle
reuse, cold/warm/reversed/visible/shared/filtered/cleared/invalid-extent
recovery and retirement, eleven shadow layers, MASK and each independently
visible side map, in Full1, Full4 and forced Tier1 native software Vulkan.
It checks every complete 97×97 RGBA image against same-renderer controls
and the exact resource inventory. Run the scoped ignored test with a
real native GPU adapter:

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r68_shadow_only_map_tests::shadow_only_decoded_maps_do_not_consume_color_resources \
  -- --ignored --exact --nocapture --test-threads=1
```

The 16-caster cold workload contains 64 independently authored decoded
64×64 side maps. Each ordinary full seven-level RGBA8 mip chain accounts for
21,844 logical payload bytes; the total 1,398,016 bytes is descriptor-derived
logical decoded payload, not a measure of driver memory, frame time or
hardware throughput. The test's target is to retain the one actual base map
and defer those unused side-map uploads, without changing the visible result.
