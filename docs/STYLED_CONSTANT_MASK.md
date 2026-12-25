# Exact constant alpha for styled MASK coverage

Wide lines and sized points/sprites expand into shared CPU flat triangles.
The GPU's flat fragment shader originally tested an interpolated tint times
sampled texture alpha. In a perspective line, even when every authored
alpha is identical, independently rounded interpolation weights can move
the result across an exact mask cutoff. The CPU already preserves the
constant alpha.

For explicit MASK only, the GPU preparation path now resolves the strict
draw-uniform comparison if the authored finite nonnegative vertex alpha
is proven constant and the base texture is absent or has one proven
decoded alpha byte. The exact operation order is the flat expansion's
`(factor * vertex_alpha) * (texel_alpha / 255)`. The existing flat vertex
cutoff field reserves two internal negative codes, distinct from ordinary
opaque (0), alpha blending (-1) and optical-only (-2): -3 means reject,
and -4 means pass. The flat fragment rejects the former without consulting
rounded alpha; the latter bypasses the varying cutoff test. It still
samples the texture and interpolates RGB as before. No vertex layout,
bind group, material table, public API, submitted geometry, batching,
draw statistics or depth/blend state changes.

Unproven/varying vertex alpha or texture alpha, compressed textures,
negative authored alpha and nonfinite composed results retain the old
path. The correction is not a change to triangle, raw one-pixel primitive,
ordinary opaque or BLEND semantics. It does not introduce an epsilon,
new texture filtering, or a general claim about varying-alpha MSAA.

## Actual controlled regression

The independent within-backend oracle renders a 128×96 scene with a
constant mask alpha at a lower cutoff, exactly equal cutoff and the next
representable higher `f32` cutoff. Lower/equal full RGBA must be identical;
above must match an empty frame. A later far blue styled sprite also tests
discard before depth writes. The low accepted near line must cover the
far sprite. The unchanged fixture tests an equal-W legacy line, a
perspective varying-W line, a side/near-clipped line and a rotated sprite,
each with five authored factor/vertex/texture alpha combinations. The
CPU additionally compares every render's whole RGBA and depth at workers
1 and 4.

Actual Mesa 25.0.7 llvmpipe software Vulkan (LLVM 19.1.7, CPU adapter)
before/after results:

| Native renderer mode | Case | Lower coverage (both builds) | Baseline equality differences (pixels) | Baseline next-up leaks (pixels) |
|---|---|---:|---:|---:|
| Full 1× | tilted, first four alpha cases (each) | 1356 | 192 | 0 |
| Full 1× | tilted, composed alpha 17 | 1356 | 826 | 105 |
| Full 1× | clipped, first four (each) | 1232 | 193 | 0 |
| Full 1× | clipped, composed alpha 17 | 1232 | 85 | 799 |
| Full 4× | tilted, first four (each) | 1444 | 213 | 0 |
| Full 4× | tilted, composed alpha 17 | 1444 | 516 | 279 |
| Full 4× | clipped, first four (each) | 1303 | 206 | 0 |
| Full 4× | clipped, composed alpha 17 | 1303 | 266 | 774 |
| Downlevel 1× | tilted, first four (each) | 1356 | 192 | 0 |
| Downlevel 1× | tilted, composed alpha 17 | 1356 | 826 | 105 |
| Downlevel 1× | clipped, first four (each) | 1232 | 193 | 0 |
| Downlevel 1× | clipped, composed alpha 17 | 1232 | 85 | 799 |

The first four cases are factor 0.5, vertex 0.5, texture byte 128,
and factor 0.5 × vertex 0.5 × byte 128/255. The fifth uses the
non-associative represented product `(0.1_f32 * 0.1) * (17.0_f32 / 255.0)`.
Each next-up leak count also matched the difference from the far sprite
depth witness. All 30 previously faulty GPU rows become exact: equality
differences, next-up leaks and depth-witness differences are all zero.
The other 30 GPU constant rows and 20 CPU constant rows were already
exact. All 80 lower-coverage and alpha-value markers, along with 12
varying vertex/texture, explicit mask zero, opaque and BLEND control
markers, are unchanged. The varying controls are nonblank, partially
masked at an intermediate threshold and blank at an upper threshold.

A native preparation unit additionally verifies five adjacent styled
draws with one shared texture remain one 30-vertex batch (five instances,
ten triangles), with the 56-byte flat vertex layout unchanged. It guards
unproven inputs and the original opaque/BLEND/optical-only codes.

Reproduce on an available Vulkan adapter (the recorded measurements used
a genuine software adapter, not physical hardware):

```sh
WGPU_BACKEND=vulkan cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r51_styled_mask_alpha -- --include-ignored --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --lib flat_mask_proof_is_per_draw_and_preserves_shared_texture_batch_and_layout
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test wave0_webgl2_spike -- --nocapture
```

The proof is a same-backend comparison and an exact threshold regression,
not a byte-parity guarantee between CPU/Vulkan or a physical GPU/browser
performance claim. The downlevel lane uses the native renderer's forced
downlevel mode on the same software Vulkan adapter; the ES 3.00 shader
lowering test is a separate compilation check, not a browser execution.
