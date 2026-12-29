# Opt-in native CPU screen-space smooth glass

Tria's default optical transmission uses its existing alpha/environment
approximation. The native CPU reference now has an **explicit opt-in**
smooth dielectric profile that sees the opaque geometry behind a surface
and bends the sampled scene image. This is an intentionally bounded first
step, not full volume refraction or Three.js feature parity.

## Use and admission

The API is additive; ordinary render calls, existing material fields,
portable Frame/Stage records, glTF import/export, and GPU/Web rendering
are unchanged.

```rust
use tria::prelude::*;

fn render_glass(
    surface: &mut SoftwareFramebuffer,
    frame: &Frame,
) -> Result<ScreenRefractionStatus, FrameError> {
    surface.render_with_screen_refraction(
        frame,
        ScreenRefractionSettings { ray_length: 0.35 },
        1,
    )
}
```

Use a separately represented right-handed rigid camera
(`Frame::new_with_camera`) with a standard orthographic or symmetric
perspective projection, no jitter, and `ToneMapMode::Linear` with exposure
one, no active image effects, fog or selection outline, and opaque clear
alpha. The existing neutral Reinhard path tone-maps some surfaces during
rasterization, so an opt-in request for that configuration deliberately
retains the old route rather than mixing nonhomogeneous scene radiance.

The last admitted visible draw must be the only optical/transparent draw,
with static, front-sided triangle geometry and ordinary Standard/Physical
shading. Use full OPAQUE coverage, `transmission > 0`, ordinary `ior >= 1`,
metallic zero, roughness at most 0.045 (the current roughness floor), no
material maps or additional clearcoat, sheen, iridescence or anisotropy
lobes. Existing opaque and MASK geometry behind it remains available for
sampling. Other transparent draws, multiple optical draws, unsorted
visible draws, raw or styled glass, double-sided/reflected models,
deformation, visible scene overlay streams and noncanonical cameras stay
on the legacy path. The intended geometry is a front surface of a convex
object or a single sheet; this approximation does not solve front
self-overlap or multiple refractive interfaces inside one mesh.

`ray_length` is a finite, nonnegative **world-space traveled ray length**,
shared by the explicitly opted render call, not an authored volume
thickness. Zero is sharp straight-through transmission. Positive values
move the projected exit sample according to the existing surface IOR.
Leaving the ordinary renderer API in use is OFF.

- `Applied { snapshot_bytes }` means the eligible scene was routed through
  the immutable opaque snapshot; individual invalid or blocked exit samples
  can still take the safe straight-through or legacy fragment route.
- `NoOpticalDraw` means there was no admitted optical draw.
- `LegacyFallback(reason)` means the unmodified legacy renderer handled the
  request. The reason distinguishes unsupported settings/camera/post/
  material/scene and checked snapshot budget or reservation failure.

Invalid ordinary Frame input still returns the existing typed error.
The GPU, forced downlevel/WebGL2, and WebAssembly/SDK facades do not yet
expose this optional native CPU render operation; there is no new GPU or
browser transmission support claim.

## Scene sample and surface energy

The CPU raster draws every earlier opaque surface in its original order
and captures immutable linear RGBA and depth **once**. Bands then render
the one eligible optical draw using this shared read-only snapshot, so
a worker never reads feedback from another glass fragment. The original
geometry, strict depth comparison, and non-depth-writing optical draw
policy are unchanged.

At a valid shaded pixel, the profile computes the dielectric Snell
direction with the existing camera view and surface normal. It projects
the world-space exit using the same camera, loads the nearest opaque
scene texel, and checks that the opaque depth is at or behind the
projected exit. Offscreen, invalid, backward or foreground samples use the
straight-through opaque pixel rather than edge clamping or stale history.
A nonfinite/invalid straight sample or surface direction retains legacy
fragment shading.

The transmitted scene color is tinted by the existing albedo and scaled
by transmission and the remaining Schlick dielectric reflectance share
`(1-F)`. It replaces the environment-through contribution rather than
adding both. Existing surface direct/IBL reflection and emission remain;
transmission reduces the diffuse contribution, not the coverage alpha
of the surface's reflection. The eligible full-coverage optical draw's
output alpha is one. Rough transmission, blur/mips, model/texture
thickness maps, dispersion, off-screen geometry, internal interfaces,
multi-layer sorting and caustics are intentionally not implemented.

## Optional linear travel-distance absorption

The separate native CPU method adds a uniform medium to the same sharp
screen-space profile, without changing the existing method or material:

```rust
use tria_render::{
    Frame, ScreenRefractionAbsorptionError, ScreenRefractionSettings,
    ScreenRefractionStatus, SoftwareFramebuffer,
};

fn render_tinted_glass(
    surface: &mut SoftwareFramebuffer,
    frame: &Frame,
) -> Result<ScreenRefractionStatus, ScreenRefractionAbsorptionError> {
    surface.render_with_screen_refraction_absorption(
        frame,
        ScreenRefractionSettings { ray_length: 0.35 },
        [0.25, 0.5, 1.0], // linear transmittance over one attenuation distance
        1.0,             // attenuation distance in world units
        4,
    )
}
```

For channel transmittance C, traveled world distance L and attenuation
distance D, the Beer-Lambert factor is C^(L/D). The renderer validates
finite linear RGB in [0, 1], positive finite D or positive infinity,
and finite nonnegative L. Both signs of zero L and positive infinite D
are exactly neutral; a zero color channel with positive finite D and
positive L gives zero. Factors are computed once from the represented
inputs with a widened ratio before narrowing. This avoids f32 ratio
overflow or underflow and does not introduce a per-fragment power function.

Ordinary frame validation comes first; invalid color, distance or length
returns `ScreenRefractionAbsorptionError` before any framebuffer writes,
including invalid options on hidden, absent, unsupported or neutral
optical requests. Valid options retain the same admission and fallback
status. Worker counts clamp to 1–16 only in this new method.

The filter applies just once to the final valid captured scene RGB,
including the existing safe straight-through sample for an offscreen or
occluded exit and IOR one. If there is no valid captured sample, the
legacy fragment route is unchanged. Surface reflection, emission,
ambient/IBL diffuse reduction, alpha, opaque depth and the immutable
snapshot budget are unaffected. This is an explicit uniform traveled
distance, not authored volume thickness, model-scale-dependent volume
refraction, texture absorption, or a new GPU/Web/SDK option. It does
not compose the other independently opted native profiles.

## Actual native evidence

The test-first old route rendered the original CPU images and failed
15 intended comparisons (11 scene bend/straight/foreground-safe,
two reflective, two energy); the independently visible opaque-foreground
control and 19 full RGBA/depth legacy/fallback rows passed. The opted
route passes the same controls.

- For a 129×97 canonical orthographic tilted sheet, independent f64
  Snell geometry projects the center exit to opaque scene texel 49,
  not the center texel 64. Old center blue `[0,0,237,255]` changes
  to the independently visible red `[255,0,0,255]`. The perspective
  source projects to texel 59 and has the same scene-color witness.
- The opposite tilt and swapped source stripes reverse the observed color.
  IOR one or zero ray length gives the exact straight-through blue; exit
  foreground and offscreen witnesses take the same safe straight-through
  result. An opaque center blocker remains green. Opaque depth is exact
  and each full image/depth array matches with one and four workers.
- Direct reflection with a black tint/black scene has old center
  `[54,54,54,255]` vs independently rendered opaque reflection
  `[137,137,137,255]`. The opted image matches the full reference.
  IBL reflection likewise changes from `[7,7,8,255]` to the full reference
  `[30,32,34,255]`. Both previously differing 5,229-pixel images now
  exactly match their respective reference.
- Partial tint/transmission and ambient diffuse independently predict
  linear `[0.3125,0.125,0.0625]` and sRGB `[152,99,71,255]`;
  the opted result is exact. The IBL scene-through witness is directly
  red, not a second contribution from environmental refraction.
- At normal incidence, IOR 1.5 and specular one independently predict
  transmitted blue linear 0.96, sRGB 250 (legacy 237). The same reused
  framebuffer exactly follows red→blue→red scenes, the largest finite ray
  takes the straight sample, and a later ordinary render matches legacy.

The final debug and optimized release focused runs emit 41 byte-identical
actual markers. The [extracted actual receipt](evidence/r54-cpu-screen-refraction/README.md)
retains the 35 original guarded-red and complete 41/41 corrected inventories,
source anchors, and the reproducible original test-only patch.

The extra logical snapshot cost is exactly 20 bytes per pixel (16 color
and 4 depth), with a 64 MiB checked reservation cap. This is 41,472,000
bytes at 1920×1080; full 3840×2160 would exceed the cap and retains the
legacy route. No additional snapshot is allocated by default or for
unsupported/no-optical frames. A covered pixel may cost more due to
projection and one scene lookup; this is a visual capability, not a
speedup claim, physical-GPU timing, or browser FPS assertion.

Re-run the actual native witnesses using:

```sh
cargo test --release --locked -p tria-render --test r54_screen_refraction -- --nocapture --test-threads=1
```
