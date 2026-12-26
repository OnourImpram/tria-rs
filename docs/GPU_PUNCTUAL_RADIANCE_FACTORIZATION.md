# Finite punctual HDR radiance factorization

The built-in GPU point/spot surface-light path accepts linear RGB and a separate
intensity. Finite nonnegative authored RGB may be greater than one. A small
positive scalar attenuation alone does not establish that the represented
RGB contribution is negligible.

For a light without a local shadow link, the existing small-attenuation
cutoff now retains a finite positive contribution if any represented channel
of RGB multiplied by attenuation exceeds the same cutoff. The ordinary
above-cutoff multiplication order, radial and cone attenuation, authored
range, coincident-distance guard, cluster lookup, material BRDF and zero
contribution behavior are unchanged. Linked local-shadow lights retain their
previous scalar cutoff and shadow sampling policy. This is not general
equivalence for arbitrary floating-point factorizations, nonfinite radiance,
shadowed lights, volumetric lighting or every adapter.

The test-only regression fixture uses ordinary distance 0.5 and range 1,
with no shadows or jitter, and compares two dyadic representations of green
radiance: RGB green 1 with intensity 32, and RGB green 2^25 with intensity
2^-20. Both represent the same effective green radiance, 32, before radial
and angular attenuation. All-light and clustered routes have bit-identical
effective view-projection matrices. Complete same-backend readbacks compare
reference, factored, repeated and dark frames. Independent controls cover
ordinary moderate factors, zero intensity, zero range, outside range, low
radiance and zero RGB. The CPU analytic and actual software paths provide
separate reference checks. No cross-backend pixel or physical GPU speed
claim is implied.

Run the existing analytic/CPU/GPU fixture with a real supported adapter:

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r67_punctual_radiance_factorization r67_punctual_radiance_analytic -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r67_punctual_radiance_factorization r67_cpu_punctual_radiance_factorization -- --exact
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r67_punctual_radiance_factorization r67_gpu_punctual_radiance_factorization -- --ignored --exact --nocapture --test-threads=1
```

The native GPU fixture requires Full 1x, Full 4x and the forced downlevel 1x
route; the software Vulkan evidence is not evidence of browser WebGL2
execution or hardware latency.
