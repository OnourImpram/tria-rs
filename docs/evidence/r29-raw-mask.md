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

## Native segment-extrema audit and bounded alternative buffer proposal

Actual corrected-v2 native CPU 28 exact rows and 84 constant GPU controls
passed, but partial MSAA line interpolation could extrapolate outside
the authored range. Both centroid and sample-qualified probes were
rejected by actual rendering, not assumed sufficient. The sample probe
[51600623900](https://github.com/OnourImpram/tria-rs/actions/runs/51600623900)
(artifact 17773487733, SHA-256
`671ffebca68265babedb3f442904998436c23b37716df7a0c28671e39d21335a`)
isolated the two covered samples at (49,32); estimated alpha 1.098 and
.910 despite max .8. One sample still survived cutoff1.

A separate test-only actual native baseline
[51602098154](https://github.com/OnourImpram/tria-rs/actions/runs/51602098154)
(artifact 17774303321, SHA-256
`3ff7b73ac64abe25577610f9103a661eba858422d271efbe43b14ceb7d113330`)
tested a shared vertex behind the near plane, two differently colored
segments and an unrelated third segment, forward and reverse. All CPU
expected reference image/depth assertions passed. Actual Full4× low-max
segment leaked one pixel at each .9 and 1 cutoff (despite its own .8
maximum), and low-min .4 comparison lost one pixel, both directions.
The ordinary 1× tier controls passed. The test also found a new varying
PointList issue: one-ULP-above-.8 leaked 1/2/1 pixels in Full1×, Full4×,
Tier1, though the cutoff .2 and .8 point controls passed. The expected-red
workflow itself stopped on this additional unexpected point discrepancy,
but all 27 actual rows and the named native test failure are preserved.

The bounded proposal retains the original GPU shader interface,
LineList pipeline and center color interpolation. Only when an explicit
raw line MASK has varying source alpha, lazily allocate one alternate
vertex buffer per immutable source mesh, one original vertex occurrence
per validated index. No geometry tessellation or extra pipeline variant
is introduced. The 96-byte existing vertex format is unchanged:
raw-unused UV0 carries exact per-segment endpoint alpha extrema (identical
on both occurrences) and raw-unused UV1 carries original u32 vertex ID
as two exact 16-bit numeric f32 halves. DrawRecordV5's previously reserved
morph_meta.w selects this buffer's metadata and original morph delta ID;
all position, normal, tangent, skin joint/weight and color attributes are
copied exactly. Existing flat MASK varying carries the range. Only raw
MASK alpha is confined to that exact segment's authored extrema before
the unchanged strict cutoff; singleton raw points use their exact flat
vertex alpha. Opaque, BLEND, custom, styled, shadow, outline and original
indexed mesh buffers retain their prior paths. The alternate buffer
stays with the original weak-source mesh cache entry, at most one per
live source; allocation is checked against validated even u32 count,
checked count × 96 bytes, the actual device buffer-size limit, and
fallible CPU reservation before upload. No silent fallback. Additional
resident geometry cost is 96 bytes per index occurrence of a varying
masked raw line mesh, not a universal zero-cost change. Contiguous
buffer-mode runs preserve the existing line group/instance order, and
both native first-instance and downlevel vertex-buffer-offset semantics.

Candidate tests include exact shared-index segment extrema, singleton
points, high original vertex IDs above 65535 with actual morph/skin
pose, same-run masked/opaque/BLEND images, interleaved equal-depth order,
lazy alternate upload/reuse/retirement and packing/byte-limit controls.
Actual corrected native/GLSL ES/previous regression/full/Clippy/fmt gates
remain required before reporting this proposal as verified.
