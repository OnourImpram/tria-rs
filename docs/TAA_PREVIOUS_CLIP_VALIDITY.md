# Previous-camera depth validity for TAA

Full WebGPU TAA reconstructs a world point from the current depth and
projects it into the previous camera. In addition to the existing screen
UV bounds, the previous homogeneous clip must have finite depth and
strictly positive finite W, with 0 <= Z <= W. A point that was outside
the old near/far planes cannot borrow the old view's color merely
because its projected X/Y falls on screen.

The velocity pass uses an out-of-range (2, 2) sentinel in the existing
Rg16Float attachment; ordinary velocity remains clamped to [-1, 1].
The resolve checks its corresponding physical texel before the original
filtered velocity and neighborhood moments. No new attachment, binding,
uniform, public option or graph edge is needed. The existing far-depth
background proxy is checked by the same rule; its reconstruction is
otherwise unchanged. Valid reprojection retains the existing blend,
motion weighting and color clipping. The forced WebGL2 downlevel tier
still bypasses this Full-only pass.

## Scoped regression oracle

The native fixture fixes the eye, view, field of view and X/Y, with
static geometry at axial distance 4. The current clip range is 0.1–10;
the previous range is 0.1–2 or 5–10. The rational previous Z/W values
are 1.02631579 and -0.5, respectively, while the current value is
0.98484848. The fixture compares every pixel of a 128×128 target,
using 1- and 2-pixel stripes in both sample counts. Each prior clipped
frame is uniform gray, and the separate valid prior gray frame really
covers a contrasting red background. A valid previous history must
continue to attenuate the stripe contrast. The corrected targets and
their repeats must equal cold color exactly; disabled, reset,
zero-blend, constant color, stationary variance-clipped stripe and
forced downlevel controls remain active.

Before this correction the independently audited genuine software Vulkan
baseline classified all eight invalid-depth target cases as old behavior:
each was the complete valid-history blend rather than cold color.
All 144 full raw RGBA buffers and the independent guard were archived.
The stationary width-one case intentionally includes existing variance
clipping; its exact repeat and uniform analytic grayscale class check
are separate controls, not target tolerances.

Reproduction on a genuine software Vulkan adapter with the pinned
repository toolchain (or an explicitly identified native adapter):

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r63_taa_previous_clip \
  taa_previous_clip_depth_and_projected_stripe_oracle -- --exact --nocapture
# Create a fresh raw evidence directory first.
TRIA_R63_TAA_RAW=/path/to/fresh-raw cargo test --locked \
  --manifest-path crates/tria-wgpu/Cargo.toml --test r63_taa_previous_clip \
  actual_taa_rejects_static_points_outside_previous_depth_clip \
  -- --ignored --exact --nocapture --test-threads=1
```

This is a previous-camera homogeneous depth validity correction, not
general disocclusion detection, object-motion-vector tracking, temporal
quality across arbitrary scenes or an assertion of equal behavior on
physical GPUs and browsers.
