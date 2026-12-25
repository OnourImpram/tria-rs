# R39 test-first: valid low-opacity billboard particles

**Test-only candidate. Actual renderer runs: 0.** This is a source-backed
hypothesis, not verified rendering behavior or a cross-backend parity claim.

Exact parent: `69b8a755554b7fd90c144fede2c0e7d691866d0d`, tree
`3890c8cd37ad6c0988068bda9f99a21178ca29c3`.

## Source-grounded witness

CPU `draw_particles` skips composed alpha only at `alpha <= 1e-4`;
GPU `particles_v4.wgsl` discards textured or procedural composed alpha
at `< 0.002`. The valid finite instance opacity `2^-9 = .001953125`
is strictly between these thresholds. Both are intended particle paths;
we do not change any production code in this candidate.

The test uses an opaque black clear, linear tone-map output, conventional
separate orthographic camera with bounds [-1,1] and depth [0,4], particle
center depth .5, and half-size .25. A white linear nearest 1×1 sprite
covers the exact integer rectangle [24,40) squared at 64×64. Procedural
center is offset to the exact center of pixel (32,32), so peak falloff
is independently one. There is no pixel-edge ambiguity at the measured
probes. In procedural cases the desired comparison is deliberately
the center pixel, not an image comparison of the fading skirt: different
reference alpha would change that skirt's cutoff.

- For ordinary Alpha blending over opaque black, red1 × alpha2^-9 and
  red2^-8 × alpha0.5 have the same exact premultiplied contribution,
  independent linear display result approximately 6.
- For Additive blending, 256 copies with red1 × alpha2^-9 sum to .5,
  exactly representable throughout the half-float accumulation.
  Independent one red1 × alpha0.5 reference gives display code 188.
- Textured composed factor: texture alpha1/255 × instance alpha0.5
  against a white opaque sprite with red1/255 × alpha0.5 gives display
  code 6. This verifies composed alpha, not only instance alpha.
- Analytic display check allows at most one code unit; **same-backend
  actual versus reference remains exact** (textured full RGBA image or
  procedural center pixel as specified). Actual reference coverage must
  be nonzero, white textured reference exactly 256 pixels.

The predicted baseline is CPU five witnesses exact and all 34 controls;
actual native software Vulkan 15 witnesses missing (three modes × five),
all 102 controls. The strict guard accepts only all-verified legacy blank
loss, or all exact desired results. Partial data or another failing test
is inconclusive.

## Positive and compatibility controls

Each sprite/blend has eight named controls: zero, safely below the CPU
floor `2^-15`, exact floor `1e-4`, safely above both old cutoffs
`2^-8`, ordinary .5 opacity, opaque-front low and high, opaque-behind
high. Zero/below/floor use 256 copies to expose even tiny unintended
acceptance; the two zero-alpha sprite controls likewise amplify.
Expected ordinary procedural radial sample four pixels from center is
`(3/4)^2 * .5 = 9/32` (sRGB code 145), above-floor radial code 7.
Textured ordinary probe code 188 everywhere inside the exact rectangle.
All tests keep unchanged opaque-front occlusion and exact behind-control
image. Actual CPU depth is checked everywhere and full color/depth
matches for worker requests 1 and 4 (not a claim about physical worker
count). Exterior pixels must stay opaque black; all outputs must be red-only.

Native GPU uses actual strict software Vulkan llvmpipe CPU device,
Rgba16Float HDR, and Full 1×, Full 4× MSAA, Tier1/downlevel 1×. This is
not physical GPU or WebGL browser evidence. GPU depth is inferred from
opaque occlusion, not claimed as readback. No change to sorting, depth
state, blending, billboard shape, negative/invalid input, arbitrary
procedural skirt parity, or other shader semantics is proposed by this
test-only fixture. At the exact floor the amplification control may
expose represented interpolation drift on a later correction; it must
not be silently weakened.

## Reproduction

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r39_particle_low_opacity cpu_billboard_particle_low_opacity_respects_shared_floor -- --exact --nocapture --test-threads=1
TRIA_R39_REQUIRE_SOFTWARE_VULKAN=1 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r39_particle_low_opacity gpu_billboard_particle_low_opacity_respects_shared_floor -- --ignored --exact --nocapture --test-threads=1
```

The hosted helper must pin Mesa lavapipe Vulkan ICD and retain original
stdout/stderr and cargo exit. Expected guarded-red terminal string only:
`R39 low-opacity billboard particle loss`, GPU left 15/right 0 RC101
after complete row/adaptor guards. CPU RC0 expected; GPU RC0 with all
same-backend expected witnesses and controls instead falsifies the gap.
A separate strict parser is retained with the reviewer (SHA-256
`ad26e864d3f3882bae802919a9d945f8d782ecdf03d45f120ae54c8c9dff16bb`). Its synthetic classifier-only preflight
accepted three complete outcomes and rejected fifteen adversarial inputs;
this is not an actual renderer run.
