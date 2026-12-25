# Static opaque untextured unlit GPU vertex and flat-tint specialization

The R44 untextured-unlit opaque fragment already removes work from the
generic PBR fragment. A fully static original batch also does not need
per-vertex skinning/morphing, normal/tangent transport, or a material-base
lookup in each fragment. This optimization is a second, conservative
specialization, not a new material model or public API.

## Scope and implementation

An original R44-proven batch additionally qualifies only when **every**
packed draw record has zero skin count, zero morph count and zero expanded
raw-vertex marker. An active morph slice, even with zero weights, or a
paired skin with an identity palette keeps the R44 generic vertex stage.
An independently removed skin stream was already packed with count zero
and may use the static rest path. Mixed same-key static and deformed
instances never split or reorder their original group. All mapped,
explicitly masked (including MASK(0)), blended, transmitted, lit, custom,
line, point, shadow and selection paths retain existing behavior.

The original model and VP products remain separate and in the same order.
The static vertex entry reads position, center-interpolated vertex color
and the original per-instance draw index. It fetches only the model and
material ID from the existing draw record, plus its base-color tint.
The fragment receives the center color and **flat** material tint. It
multiplies the same values as R44, preserves the strict negative-alpha
discard and returns alpha one. No new draw/material record or vertex
attribute, public field, batch grouping, depth/cull/MSAA/blending state,
or pass is introduced.

The generic vertex pipeline already uses four storage buffers. Its
fragment-only material binding is intentionally not widened. The two
static cull/double pipelines share the original global layout and use a
dedicated group 1 containing two vertex-visible bindings to the existing
draw and material resources. This adds no buffer/texture payload or
upload. The additional cached bind group follows the same reallocation,
failed upload and cache-clear invalidation as the old frame groups.
The opaque loop switches the group only when entering/leaving static
batches, omits unused material-texture/morph binds for the static lane,
restores the generic group before raw line/point draws, and preserves the
existing pass-specific bindings for flat/custom/transparent/shadow/selection.

Tier 1 uses the same immutable record strides (ten and fifteen texels)
and material-ID decoding. The reduced draw fetch loads model texels
0–3, then info texel 8; the tint loads material texel 0. No storage
buffers are used on downlevel. The new interstage contract is just a
center vec4 and flat vec4, rather than the generic nine locations/25
components; the generic interface is unchanged.

## Actual test-first evidence

This isolated patch was prepared on exact R45 integrated candidate
`443e2c7dd556a0a3ebef2d1cc88e4a69adba0d3e` (tree
`4ac188c0f72347a7db0d08334bfdda00fc314449`). At preparation time,
R45's release/paired-browser validation was pending. No claim of a
published R46 release follows from these scoped native tests.

Test-only baseline `8422996d48108c3da69daa467dbae420ee74a963` ran
the same previously verified provisional fixtures on this exact integrated
source. Actual software Vulkan, Mesa llvmpipe 25.0.7-2+deb13u1 / LLVM
19.1.7, completed all 33 native rows (132 actual renders), with exact
image/stat/graph/alias and independent positive controls. Its only terminal
failure was the missing 39 static draws in 27 target rows; six conservative
fallback rows already behaved correctly. Both shader tiers reached all
four missing-entry witnesses before the expected terminal assertion.

The corrected product passed all 33 native rows and selected all 39
target draws, preserving six fallback rows. Full 1x and 4x explicitly
requested and verified a device storage-buffer stage limit of four; forced
Tier 1 used the real data-texture path with nonzero instance-buffer offsets
and no first-instance support. On each device, every complete first/repeat
RGBA buffer matches the actual original generic and R44-only reference
paths, with identical warmed submission statistics, compiled graph and
transient aliasing. Independent probes cover signed varying vertex alpha,
flat tint per instance, strict equal-depth order, clipping, mixed active
and zero/identity pose fallback, removed streams, culling, raw/flat/custom/
transparent transitions, selected and caster-only draws, old-frame material
edits, cache clear and replay. Existing R44 tests retained all 57 exact
controls and the separate 192-material rollover fixture's 18 steps/54
actual renders, including 55 base-color records beyond the first Tier 1
row. Existing R45 post controls retained all 105 exact native rows and
the dual-UV metallic-roughness GPU fixture retained all 18 exact desired
versus baked/clipped rows. Existing post (4) and readback (12) tests passed,
and 47 regular renderer library tests passed (21 ignored).

Two retained actual constrained-adapter tests additionally prove the new
static bind-group handle lifecycle without weakening the old generic
checks. A valid 40,000-byte payload at the 49,152-byte binding limit
reallocates and rebinds; a rejected 64,000-byte payload clears the group,
then valid 250- and 1-instance images recover exactly with a new handle
and steady reuse. Tier 1 handles 400 instances with the storage cap
without incorrectly applying it to data textures. A deliberately late
134,400-byte upload rejected under the 131,072-byte buffer limit clears
both groups on Full and Tier 1; the next valid 20-instance image equals
a new renderer, the new static handle differs, and the following frame
reuses it. Both actual constrained tests passed; strict all-target/
all-feature Clippy and rustfmt passed on the final test-only additions
(Cargo reports its pre-existing optional unused winit manifest warning).

Actual selected-entry Naga resource closure is:

| Entry | Full active globals | Tier 1 active globals | Tier 1 reachable image loads |
|---|---:|---:|---:|
| Original general vertex | 5 | 5 | 16 |
| Static unlit vertex | 3 | 3 | 6 |
| R44 untextured unlit fragment | 1 | 1 | 1 |
| Static unlit fragment | 0 | 0 | 0 |

The new static vertex/fragment lower to actual ES 3.00 with 1/0 UBO,
2/0 sampled textures and zero storage buffers. The complete shader suite
retains 10 tests and all 24 composed entry lowerings. Its original
inventory blanket texelFetch guard intentionally remains for every old
PBR entry; the new zero-resource fragment instead requires exactly zero
UBO, texture and storage resources. The first new inventory run failed
only that old blanket assertion; the exact zero-resource closure test
had already passed. The scoped inventory correction retains the failure
receipt and does not change product code.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike -- --nocapture --test-threads=1
# Configure a genuine software Vulkan ICD and WGPU_BACKEND=vulkan.
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r46_static_unlit_tests::r46_static_unlit_vertex_flat_tint_specialization_preserves_exact_images_and_batches \
  -- --exact --ignored --nocapture --test-threads=1
```

Source-level reachable operations are not a count of GPU invocations or
a measured speedup. Two additional pipelines and an extra cached bind
group have creation costs. Real WebGPU and WebGL2 tests and quality-matched
paired timing on the accepted R45 base must separately verify actual
entry selection, complete output equality, startup and warmed
submit/fence/completion latency. Queue-fence time is not GPU execution
time. No hardware claim, performance ratio, parity with unrelated
workloads or universal engine ranking follows from these native tests.
