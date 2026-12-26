# Finite authored punctual light ranges

Point and spot light ranges specify the maximum attenuation distance in world units.
The shared GPU PBR punctual-light evaluator uses the authored finite positive range,
including ranges below `0.001`. Finite zero and negative ranges contribute no
punctual light. The previous GPU minimum radius could light an out-of-range
receiver and disagree with the CPU attenuation or the clustered light assignment.

This is a correction to the built-in punctual surface-light evaluation, not a new
light type or a change to the light-buffer layout, shadow views, clustering,
rectangular area lights, directional lights, or volumetric lighting. The existing
coincident-distance guard remains unchanged. Finite ranges at or above
`0.001` keep the prior arithmetic, as does the previous nonfinite-value path.
No particular behavior for nonfinite authored values is promised.

## Focused verification

The native fixture `crates/tria-wgpu/tests/r66_punctual_authored_range.rs` uses a
covered planar receiver, represented dyadic world-space distances, an independent
same-effective-camera ordinary-range positive reference, and complete color
buffers. It distinguishes outside and inside tiny authored radii, finite zero
and negative radii, the existing minimum and ordinary radii, and stable
jittered GPU views. It also checks the CPU range contract using matching effective
authored projections; the CPU renderer intentionally ignores temporal camera jitter.

Run the analytic and CPU selectors on the native host. The ignored GPU selector
requires actual software Vulkan Full1, Full4, and forced Tier1 devices.

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r66_punctual_authored_range r66_finite_punctual_range_analytic -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r66_punctual_authored_range r66_cpu_finite_punctual_range -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r66_punctual_authored_range r66_gpu_finite_punctual_range -- --ignored --exact --nocapture --test-threads=1
```

The scope is finite authored point and spot ranges in this native fixture. It is
not a claim about physical GPUs, browser pixel identity, general light-culling
accuracy, or performance.
