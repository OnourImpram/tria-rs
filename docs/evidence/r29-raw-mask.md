# Raw primitive MASK coverage audit (R29)

## Historical actual CPU WebAssembly evidence

Verified on the previously built R27 CPU WebAssembly, source
`3bb1c09f5a01683c5637e3ac54cdf9e60ac68fb0`, SHA-256
`7d35cc0b8591fde320644fca7f5c0bda39cdcba43d44d86aeb3aef03318a80eb`.
The artifact's source binding for `raster.rs` matches the recovered R27
source exactly. R28's only raster change is an unrelated point-shadow
argument, verified by source diff. Node v24.24.0; no new compiler or GPU
execution was used for this baseline.

The 65×65 perspective image has a green opaque quad behind a red raw
line or point, no texture, and an optional blue blended quad between them.
The 18 cases vary constant tint, vertex alpha, their product, zero tint,
zero vertex alpha, or fully opaque one over an ordinary line, a point,
and a near-plane-clipped line.

| Shape | Pixels of correctly visible equality control | Erroneously retained at next-up cutoff, for all five non-one cases |
| --- | ---: | ---: |
| Line | 31 | 31 |
| Point | 1 | 1 |
| Near-only clipped line | 14 | 14 |

Fifteen of 18 masking comparisons failed; all three whole-draw alpha-one
next-up (>1) controls passed. The above-threshold image was exactly
equal to the surviving equality control (not merely a few extra pixels).
The transparent quad was also occluded by the masked raw primitive,
red [255,0,0,255] instead of blue-over-green [0,188,188,255]. This is an
image occlusion/depth witness, not a direct WASM framebuffer depth read.
Raw primitives remained excluded from geometric pixel picking, as documented.
Far-behind-opaque, lower/equal/zero cutoff, and whole-draw controls passed.

[Actual baseline log](r29-raw-mask-baseline.log) and
[exact executable historical probe](r29-raw-mask-baseline.mjs).

From a workspace with the exact extracted R27 artifact:

```sh
TRIA_R29_WASM_DIR=tria-evidence/r27-hosted-web/wasm node docs/evidence/r29-raw-mask-baseline.mjs
```

The historical probe explicitly asserts the known 15 failures after
all positive controls; its exit success means reproducible red evidence,
not a green renderer. No actual native test claim is made here.

## Native regression candidates

The new shared test geometry checks complete within-backend color images,
direct CPU depth buffers, a later blended image witness, geometry-only
picker independence, exact constant thresholds, opaque vs explicit
zero MASK, true varying alpha, and both directions of a near-clipped line.
The adapter test requires real full 1×, full 4× MSAA, and forced downlevel
1×; it prints each adapter and actual sample count. Each backend is
compared only against its own coverage (not CPU/GPU line-sample identity).
The GPU zero test uses a normal positive cutoff rather than portable
subnormal preservation; fractional cases retain exact one-ULP thresholds.
No texture, new primitive picking, blending-order, or raster sample coverage
claim is added by this work.

```sh
cargo test --locked -p tria-render --test r29_raw_mask -- --nocapture
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r29_raw_mask_gpu -- --ignored --nocapture
```

These native fixtures are prepared source only until the actual hosted
baseline/fixed gates are executed. Existing R19/R25/R27 regressions and
strict Clippy/fmt remain required.

## Proposed source correction (not yet executed natively)

The CPU's raw color path formerly forced alpha to one before the MASK decision.
For explicit masks it now carries authored vertex alpha through the existing
clipping and DDA color interpolation, evaluates tint × vertex alpha with the
strict cutoff, and writes full opacity only for surviving samples. The exact
constant endpoint proof also applies at equal clip W, without changing the
existing raw line color interpolation, depth comparison, or diagnostic path.
Points apply the same test before plotting.

The GPU raw fragment shader uses the existing R19 constant vertex-alpha
proof and the same factor × vertex comparison. Material flags.w was reserved
and zero before this patch. The marker is set only on standard raw color
records after the custom, styled, caster, and selection branches, so ordinary
triangle/other material rows and their interning remain unchanged. Full GPU
storage stays 240 bytes; downlevel packing stays 15 RGBA32F texels, with this
boolean in texel 6 lane w. Existing shader composition retrieves the entire
flags vector exactly in both full and forced downlevel modes. The explicit
marker distinguishes MASK(0) from Opaque(0), including signed finite vertex
colors accepted by the existing geometry API. The existing coverage and
optical transmission sentinels (-1 and -2), texture sampling, and all other
fragment entry points remain unchanged.

No local compiler was used to validate this proposal. A fresh native CPU red
and corrected gate, actual full and downlevel Vulkan gates, earlier alpha,
transmission and perspective-line controls, strict Clippy, and formatting
checks are still required before reporting the fix as verified.

## Actual MSAA diagnostic before the coverage-safe raw varying proposal

The corrected-v2 source passed all 28 native CPU and 84 actual Vulkan
constant-alpha image/depth witness comparisons, but the new gradient
control found a separate one-pixel failure at cutoff 1 in Full 4× MSAA,
in both directions of the near-clipped line. Both 1× tiers were correct.
A dedicated diagnostic at source `5f9d5ce2933a454f3a2c80efd8772ff6af24174a`
used the same unmodified production shader to render actual solo primitive
alpha, with an opaque coverage reference and factors .25 and .5. Actual
Vulkan llvmpipe Mesa 25.2.8 diagnostic run
[51597817691](https://github.com/OnourImpram/tria-rs/actions/runs/51597817691),
artifact 17773680548, SHA-256
`4f38c108b48ea85b99765bd63425a68cb42db658930f0090d4296e98233aa61d`.

At (49,32) Full 4× near-clipped forward and reverse, opaque pixel alpha
127 (~two covered samples), blended alpha 40 (.25 factor) or 79 (.5 factor)
implies an approximate interpolation of 1.260 or 1.244 respectively from
the resolved RGBA8 values, despite authored maximum .8. The actual
cutoff-one pixel was [187,187,0,255] instead of the green [0,255,0,255].
The other tier/mode endpoint controls did not leak. These are quantized
readback estimates, not direct shader-register reads.

The [WGSL interpolation specification](https://www.w3.org/TR/WGSL/#interpolation)
defines centroid sampling within covered samples, unlike center sampling.
A dedicated raw primitive vertex interface now proposes perspective-
centroid alpha for the strict varying MASK comparison only. It shares
the original deformation/transform calculation with the unchanged
standard PBR vertex interface. The center-sampled vertex color remains
unchanged, including RGB and ordinary BLEND; the old exact flat constant
alpha proof remains the priority. Raw pipelines use four varying
locations (eight scalar components) rather than the previous eight
locations. No new GPU buffer/texture binding, material bytes, pipeline
variant, or sample-frequency shading is introduced. Actual corrected
native and GLSL ES compiler gates remain required; no finished green
claim is made from the diagnostic alone.
