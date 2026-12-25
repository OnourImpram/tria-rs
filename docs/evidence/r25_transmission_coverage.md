# R25: distinguish optical transmission from alpha coverage

The [Khronos KHR_materials_transmission extension, Blend Mode
section](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_transmission/README.md#blend-mode)
distinguishes optical transmission of the surface from opacity coverage
of that surface. An optically transmissive material without coverage
blending should use OPAQUE. The extension permits explicit BLEND or MASK
coverage in addition to transmission.

## Actual baseline

A tiny generated GLB contains one triangle, authored POSITION, NORMAL,
COLOR_0 (RGBA), a metallic-roughness material, and no texture. For the
three independent finite COLOR_0 alpha values, the RGB values and all
other geometry/material fields are unchanged. The transmission fixtures
are 1,104 bytes. An idle previously emitted CLI (SHA-256
`28c2228cff4fe33680b3397d4b670555fa57a5097bb07010f79866feec2982cd`)
rendered the actual models, with the following 192×144 checksums:

| alphaMode | transmission | COLOR_0.a = 0 | = .25 | = 1 |
|---|---:|---|---|---|
| OPAQUE | 0 | df585cbf1802563b | df585cbf1802563b | df585cbf1802563b |
| OPAQUE | .8 | ee227cc9a0c6a439 | 3db4594688850da6 | 1e8309750e8e5edd |
| BLEND | 0 | 49f1767cc81340f5 | 3ddd0a66c59ef501 | df585cbf1802563b |
| BLEND | .8 | ee227cc9a0c6a439 | 3db4594688850da6 | 1e8309750e8e5edd |
| MASK (cutoff .5) | 0 | 49f1767cc81340f5 | 49f1767cc81340f5 | df585cbf1802563b |
| MASK (cutoff .5) | .8 | 49f1767cc81340f5 | 49f1767cc81340f5 | 5a88a53855c8a221 |

For OPAQUE without transmission all three PNGs were RGBA-exact.
For OPAQUE with transmission the alpha-zero and .25 images each differed
from the alpha-one image at all 3,417 visible pixels (maximum channel
error 41 and 34 respectively). They matched the corresponding explicit
BLEND images byte-for-byte. MASK removed the expected covered-out
triangle. Thus transmission erroneously made ignored vertex alpha
act as coverage, independent of the limits of the optical model.

There is a related coverage error in the old explicit BLEND result:
at zero coverage with transmission .8, the image differs from the
zero-coverage no-transmission BLEND and MASK reference at 3,417
pixels, maximum channel error 16. Center RGBA is [34,35,46,255]
instead of the unchanged background [18,29,44,255]. The positive .05
floor on the product of optical attenuation and coverage creates that
visible residual even at exactly zero coverage.

A second actual CLI witness exported this native scene:

```json
{"materials":[{"transmission":0.8,"blend":false}],"nodes":[{"name":"triangle","primitive":"plane","material":0}]}
```

The 1,760-byte returned GLB contained `"alphaMode":"BLEND"`,
base-color alpha 1 and `"transmissionFactor":0.8`. There is no authored
coverage blend there. Explicit `blend:true` and a tint alpha .25 each
correctly returned BLEND; an explicit .5 cutoff correctly returned
MASK, while nontransmissive `blend:false` returned OPAQUE.

Read-only review on integrated R24 source
`ec7168fba5776baa618d94ddc3211cd3285dcf5d` confirmed the same
root cause: `Material::transparent()` classifies transmission for
sorting, but was also used as the GLB alphaMode predicate and to pack
the GPU alpha coverage sentinel. CPU shade likewise multiplied
ignored vertex alpha into the transmission attenuation.

## Scoped correction

Add a separate `Material::alpha_blended()` predicate for coverage
(without MASK, explicit blend or base-color factor alpha below one).
The existing `transparent()` predicate remains logically identical
for sorting and shadow policies. Preserve the optical
attenuation factor and MASK logic. For optical-only materials, use
coverage one in both CPU shading and GPU full/downlevel shaders.
Replace the positive .05 floor of the combined coverage and optical
factor with zero, retaining the original upper clamp. With full
coverage, the existing optical factor lies in [.15, 1] and is unchanged;
with genuine BLEND coverage, zero stays zero and a small positive
coverage attenuates proportionally instead of being raised to .05.
Use a distinct internal GPU packed sentinel -2 for optical-only,
retaining -1 for genuine coverage BLEND and all nonnegative cutoffs
unchanged. The same coverage distinction holds on the line and point
paths, which do not model optical transmission. Existing mesh vertex
alpha data is retained, while the importer's existing opaque factor
and texture alpha policy is unchanged. GLB export uses the coverage
predicate and retains OPAQUE for optical-only materials. SceneDocument
and WASM authoring keep their existing independent fields; the packed
sentinel is never an authored cutoff. Both native storage and downlevel
15-texel RGBA32Float material paths transport -2 exactly without
changing the 240-byte record layout.

This is coverage/authoring correctness, not a new refraction model,
nor a change to depth sorting, order-dependent transparency or shadow
behavior. Native sorted transmission still uses Tria's pre-existing
approximate optical attenuation and explicit MASK behavior.

## Regression commands

```sh
cargo test --locked -p tria --no-default-features --features assets --test r25_transmission_coverage
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib coverage_pack_distinguishes_optical_only_from_alpha_blend
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r25_transmission_coverage -- --ignored
```

The native facade witnesses generate small textured and untextured
GLBs, compare complete CPU RGBA and depth, preserve exported alphaMode /
COLOR_0 / transmission factors, and check explicit BLEND/MASK and the
no-transmission controls. Native scene material combinations exercise
explicit blend, base tint alpha, cutoff precedence and optical-only
export after canonical scene JSON serialization/reparse. A zero-and-small
coverage witness checks exact clear for zero vertex, factor, or texture
alpha, plus expected RGBA8 alpha 5/10 at .0625/.125 BLEND coverage with
transmission .8 (16/32 without transmission). The adapter witnesses
check those same controls on the actual full and forced
downlevel tiers, including constant and varying vertex alpha, texture
alpha, and native flat primitive coverage. Packed-material testing
checks unchanged sort and fully masked rules.

## Executed verification

On the exact integrated R24 source
`ec7168fba5776baa618d94ddc3211cd3285dcf5d`, temporarily reverting
the three native production files while keeping the R25 tests gave
exit 101 with four intended failures: optical-only vertex alpha,
native flat primitive coverage, erroneous exported BLEND rather than
OPAQUE, and the positive alpha floor for zero BLEND coverage. The
explicit BLEND/MASK coverage/roundtrip control passed. Restoring the
corrections (`8417993` and `8bc4373`) gave all five tests green.

Both the exact R24 baseline CLI and the isolated fixed CLI were
rebuilt to avoid old binary ambiguity. Across all 18 original
192×144 GLB images, the corrected opaque optical material equals its
original alpha-one reference at every one of 27,648 RGBA pixels for
vertex alpha 0, .25 and 1 (all checksum `beab0e08ed525840`). The
exact-pinned baseline still had 3,417 differing pixels, maximum
channel errors 41 and 34. The original older emitted CLI's
alpha-one checksum in the initial table differed in one channel of
one pixel from the exact R24 baseline; the exact-pinned comparison
eliminates that unrelated ambiguity. Corrected zero-coverage
transmissive BLEND equals the old clear no-transmission reference
at every pixel, checksum `49f1767cc81340f5`. All unchanged explicit
BLEND, MASK, and no-transmission controls match their exact-pinned
baseline RGBA bytes. All five native scene export controls returned
the expected mode; optical-only now exports a 1,740-byte GLB with
implicit OPAQUE and the exact .8 transmission factor retained.

The native test also verifies alpha 5/10 in RGBA8 at .0625/.125
explicit coverage with transmission .8 and 16/32 without it.
These are complete framebuffer/color/depth and exact scene
serialization/GLB return tests, not just scalar assertions.

A real native Vulkan run on Mesa llvmpipe 25.0.7 (LLVM 19.1.7)
passed both adapter-required witnesses, asserting actual
`WebGpuFull` and forced `WebGl2Downlevel`. On both tiers:
- Optical-only triangle images are identical with distinct constant,
  varying vertex and constant texture alpha.
- Zero BLEND vertex/factor/texture coverage equals the empty-frame
  RGBA; small coverage yields exact same 5/10 and 16/32 controls.
- Genuine BLEND, implicit tint-alpha blending, MASK and optical
  attenuation remain distinguishable.
- Optical-only and alpha coverage on styled/un-styled native lines and
  points retain the intended image distinction; this does not claim
  comprehensive raw line/point blend, overlap, or mask parity.

Scoped locked/offline gates (two build jobs, no incremental/debug
info) passed:

| Scope | Passed | Intentional ignores |
|---|---:|---:|
| Facade assets: r25_transmission_coverage, r24_signed_normal_scale, glb_round_trip, r22_flat_normals, v1_assets_motion, cli | 37 | 0 |
| tria-render lib and integration tests | 187 | 5 timing probes |
| tria-assets gltf and v1_extensions | 24 | 0 |
| No-default canonical schema CLI | 1 | 0 |
| Native Vulkan R25 adapter-required witnesses (both tiers) | 2 | 0 |
| GPU packed coverage/sort/full-mask unit | 1 | 0 |

Strict `-D warnings` Clippy passed for the facade lib/focused test,
renderer all targets, assets all targets, and standalone GPU lib and
focused adapter test. Workspace and standalone GPU fmt/diff checks
passed. Test logs and the actual synthetic images were kept outside
source. These are isolated native and software Vulkan results, not a
WASM re-emission, browser or physical-GPU claim. Full integrated
verification remains a separate gate.
