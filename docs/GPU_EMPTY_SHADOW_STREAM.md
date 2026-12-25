# Skip empty GPU shadow streams

An authored shadow configuration can be active even when the current frame has
no admitted shadow-caster draw. A perspective camera may request four cascades,
a spot shadow and six point-light faces, while all actual meshes either only
receive shadows, are excluded by camera layers, or are fully masked. Previously
the native renderer still allocated and cleared these depth-array layers. No
caster could write any depth value, so the clear-to-1 maps did not occlude the
receiver.

The renderer now checks the exact submitted shadow stream after frame and
adapter shadow-extent validation. It uses the same visible opaque casts-shadow
predicate and caster-only batch list as the real depth pass. Only when neither
stream can submit a caster does it use the existing unshadowed route: zero
active cascades, zero local shadow layers, and no local shadow-view links in
point and spot light rows. The authored configuration, device-limit errors,
light radiance, rectangular-light half axes, ordinary lighting, and all active
caster behavior are retained. The existing fallback depth texture still exists;
only the unused frame shadow array and its passes are omitted.

## Actual native regression

The ignored `gpu::r51_empty_shadow_tests::no_admitted_caster_needs_no_shadow_pass_or_array`
fixture uses real native Vulkan rendering and a test-only counter immediately
after each actual shadow render-pass begin. It inspects the allocated physical
Depth32Float texture layer count and reads back the complete 97 × 97 RGBA image.
The separate regular test checks bit-exact nonshadow light payloads, including a
rotated rectangle's nonzero half-axis component and a directional light.

The exact R49 test-only baseline and isolated correction were executed using
Mesa lavapipe/llvmpipe 25.0.7 (software Vulkan CPU adapter), with full-tier 1×,
full-tier 4× and forced downlevel 1× rendering. Each mode exercised ten frames,
including five empty authored cases, disabled-shadow controls, an actual
noncasting and filtered/masked caster stream, a visible caster, an offscreen
caster wholly outside the camera, and the off/on repetition. The offscreen
caster has independently visible shadows: 752 receiver pixels darken by at
least eight RGB codes, and the center changes from `[95, 97, 97, 255]` to
`[49, 49, 49, 255]` in all three modes.

| Scoped actual measurement | Baseline | Corrected |
| --- | ---: | ---: |
| Empty authored frames | 15 | 15 |
| Actual depth-pass begins on those frames | 165 | 0 |
| Sum of allocated shadow-array layers observed on those frames | 165 | 0 |
| Shadow draws on those frames | 0 | 0 |
| Active-caster depth-pass begins per positive frame | 11 | 11 |
| Cross-version full RGBA comparisons | — | 30/30 byte-identical |
| Adapter extent rejection controls (16,385 with limit 16,384) | 6/6 | 6/6 |

The layer sum counts observed allocation within each target frame, not unique
reallocations or bytes of device memory. Both runs independently verified all
30 raw images and matched the same-device disabled-shadow reference on every
empty target. Source and fixture were restored byte-identically after an
interrupted local environment; this result is the completed recovered run,
not a claim based on an interrupted attempt. Reproduce on an actual available
native Vulkan adapter (the fixture is deliberately not a browser WebGL2 test):

```sh
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r51_empty_shadow_tests::no_admitted_caster_needs_no_shadow_pass_or_array \
  -- --ignored --exact --nocapture --test-threads=1
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --lib \
  gpu::r51_empty_shadow_tests::empty_shadow_mask_keeps_nonshadow_light_payloads_and_active_controls \
  -- --exact
```

This is verified removal of unnecessary native shadow work in the scoped
workload, not a wall-clock benchmark, physical-GPU result, general WebGPU
latency claim, or evidence of universal speed improvement.
