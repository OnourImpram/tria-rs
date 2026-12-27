# Explicit CPU authored Toon gradients

The native CPU reference renderer accepts one borrowed gradient row for an
original mesh draw ordinal through `SoftwareFramebuffer::render_with_toon_gradients`.
Ordinary authored `ShadingModel::Toon { steps }` remains the default.

```rust
use tria_render::CpuDrawToonGradient;
// frame, framebuffer and a decoded linear nearest gradient texture exist.
let binding = CpuDrawToonGradient { draw_index: 0, source: &texture };
framebuffer.render_with_toon_gradients(&frame, &[binding], 4)?;
```

For each active direct light, the existing normalized world-space shading normal
and normalized direction toward the light give a signed dot (d). Sample the row
at `u = 0.5 * clamp(d, -1, 1) + 0.5`, using its level-zero nearest clamp-to-edge
sampler. The linear red value is the received-light factor. The direct diffuse
term is base color multiplied by interpolated vertex RGB, divided by π, times
the light's represented linear radiance and the sampled red factor. Add the
active sun first, then secondaries in authored order. Negative incidence is
deliberately not discarded; a ramp may have nonzero red there. Mesh UVs,
texture alpha, green/blue and material-relative UV flags have no role. The
ordinary Toon step count is not used on a bound draw.

The standalone admission is deliberately narrow:

- At most 256 distinct original frame draw ordinals, before visibility/layer
  filtering. Every requested hidden draw is validated too.
- Static positive-affine single-sided opaque authored Toon triangle surfaces;
  opaque unit-range vertex colors if present; no pose, material textures,
  alpha mask, blending, transmission, emission, advanced lobes, selection or
  shadow casting. The ordinary material's metallic/specular/roughness factors
  do not re-enable non-diffuse lobes for this route.
- Decoded linear RGBA8, exactly one level, nearest filtering, one row of
  1–256 texels, clamp-to-edge in both axes.
- Separate coherent unjittered rigid perspective/orthographic camera and
  neutral Linear post. Zero ambient and no hemisphere, SH/IBL, local/area
  lights, shadow passes or casters, fog, outline, debug overlays, particles or
  splats. At most four secondary directionals plus the active sun; each
  represented radiance channel must be within [0,64], including the
  multiplication of directional color by intensity.

Invalid frame or binding admission reports a typed error before framebuffer
writes. Later ordinary render failures retain ordinary behavior. Empty requests
use ordinary rendering; worker budget clamps to 1–16. Unbound draws keep their
ordinary material route. Geometry, culling, coverage, depth, draw order and
picking do not change; this is not a shadow, pose, GPU, WASM/Web, glTF,
persistent-material or general profile-composition feature.

Three.js r188 defines a non-color nearest-filtered gradient map for
`MeshToonMaterial`; its gradient shader samples red using a signed normal/light
dot remapped to [0,1], then the direct Toon light uses that factor with
Lambert diffuse. This option follows that mathematical distinction for its
admitted CPU scope. It is not a whole-image equivalence, API compatibility
or speed claim. The R83 fixture independently compares complete literal
color/depth buffers and ordinary baked reference surfaces, including retained
ordinary Toon and earlier object-normal-map controls.
