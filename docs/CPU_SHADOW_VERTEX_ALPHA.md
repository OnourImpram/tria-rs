# CPU shadow maps and authored vertex alpha

The main color and depth pass already uses the product of base-color factor,
authored vertex alpha and sampled texture alpha in its MASK decision. The
directional and local-light shadow maps previously omitted the middle term.
This could leave a visible shadow from geometry discarded by the main pass.

At production source `6d075e8`, the standalone image probe was linked to the
existing optimized renderer, after verifying that its directional and local
shadow sources were unchanged from that build. It rendered 15 pairs of
complete images and depth buffers: authored constant vertex alpha versus the
identical alpha represented by the base-color factor. Both representations
gave exactly the same main depth in every case. Nine color pairs instead
showed spurious shadows from discarded casters:

| Light | Incorrect shadow value | Equivalent reference | Differing pixels per failing pair |
|---|---:|---:|---:|
| Directional | 67 | 194 | 552 |
| Spot | 0 | 151 | 4,352 |
| Point | 0 | 151 | 4,312 |

For each light, authored vertex alpha 0 and .25 with cutoff .5, or vertex alpha
.5 with the next representable cutoff, failed. Exact equality at .5 and 1
passed. [Raw actual baseline image/depth observations](evidence/cpu_shadow_vertex_alpha_r24_before.log).

The implementation includes vertex alpha in the existing strict cutoff,
without changing opaque material behavior, depth bias, PCF, shadow-map fit,
or raster coverage. Directional shadows use the same affine weights as their
UVs; local shadows use the same perspective-correct weights as their UVs and
carry alpha through near-plane clipping. Mathematically constant alpha is
preserved exactly, but varying alpha is not flattened or given an epsilon.

The added tests cover the original 15 image pairs, factor/vertex/texture
products at and above equality for all three light types, genuine varying
alpha holes and shadowed regions, and direct local map perspective and clipped
triangle controls. All four focused tests passed on repaired production source `ff059a2`:
the 21 complete color/depth pairs are byte-exact (zero differing color pixels),
including all nine previous ghost shadows. The source strictly retains
equality and discards the next-higher cutoff including the mixed texture
product. The gradient left/right samples are 194/67 (directional), 151/0
(spot) and 151/0 (point), each exactly matching the open and opaque control
at the same pixel. The private perspective/near-plane controls both passed;
neither compares only coverage without the corresponding analytic checks.
Release focused tests took 0.33 seconds after compilation; no throughput
or full-suite speed claim is made.

Actual repaired [image/depth tests](evidence/cpu_shadow_vertex_alpha_r24_after.log),
[private near/perspective controls](evidence/cpu_shadow_vertex_alpha_r24_unit.log),
and [strict all-target renderer Clippy](evidence/cpu_shadow_vertex_alpha_r24_clippy.log).
The isolated renderer-only source also passed rustfmt. Integrated native/GPU
and browser gates remain separate.

```sh
cargo test --manifest-path crates/tria-render/Cargo.toml --locked --test r24_shadow_vertex_alpha -- --nocapture
cargo test --manifest-path crates/tria-render/Cargo.toml --locked --lib vertex_alpha_tests -- --nocapture
```
