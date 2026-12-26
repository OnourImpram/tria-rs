# Exact constant vertex alpha at the GPU mask boundary

A MASK surface discards fragments whose alpha is **strictly below** its authored cutoff. Under perspective interpolation, the GPU can round even a mathematically constant interpolant below its authored value. At equality this caused visible holes in ordinary imported meshes with absent or constant vertex alpha. An epsilon would also admit genuinely below-cutoff fragments, so the renderer keeps the strict comparison and only bypasses interpolation where constancy is proved.

`MeshData` caches whether `COLOR_0` is absent (opaque white default) or every authored alpha has identical bits, independently of whether RGB varies. The flag updates atomically with the validated color stream; there is no per-frame vertex scan. Varying or one-ULP-different alpha streams retain ordinary perspective interpolation. In an explicit masked draw, the original vertex alpha can be passed flat because every possible provoking vertex has the same alpha. The main color fragment uses that exact authored alpha in its mask comparison; color RGB, blended alpha, varying alpha, texture filtering, and shader paths for selection, shadows, styled flat geometry and custom shaders are unchanged. This is not a general guarantee of exact interpolation for varying inputs, or for other hardware texture-sampling precision cases.

The existing 160-byte `DrawRecordV5` uses a formerly unused lane, `morph_meta.z`, as an exact numeric 0/1 flag (`w` stays reserved). No record/vertex buffer size or binding layout changes; the downlevel representation remains ten RGBA32Float texels per row and 0/1 is exactly represented. The private built-in vertex output uses one additional flat `vec2<f32>` at location 7 (18 to 20 user-defined components). This remains below the pinned wgpu WebGL2 downlevel default of 31 inter-stage components, and the full default of 60. The vertex input and locked custom shader ABI have not changed. Core tests verify the cache after color edits, the shared material/draw-record separation, 160-byte storage and exact ten-texel data-texture transport. All live shader WGSL/Naga and ES300/WebGL2 composition/budget checks passed.

## Actual software Vulkan before and after

The CPU asset reproducer's fitted camera (192×144) exposes the issue on real native GPU rendering/reading back the image, not a synthetic interpolation simulation. Seven constant-alpha configurations each test flat and tilted geometry on full 1×, full 4× MSAA and forced downlevel: absent color stream, material factor 0.5, explicit vertex alpha 1 or 0.5, opaque texture, opaque texture with 0.5 factor, and uniform RGBA8 texture alpha 128/255. All 42 equal-cutoff images previously lost pixels, irrespective of which constant source supplied alpha. The repaired images are byte-exact to the same renderer at a lower cutoff. Every one-ULP-higher cutoff still yields the blank image (the cutoff above 1 follows the fully-masked draw filter).

| Actual adapter and shape | Lower cutoff | Baseline equal cutoff | Repaired equal cutoff |
| --- | ---: | ---: | ---: |
| Vulkan full 1× and forced downlevel, flat | 2,580 | 2,423 | 2,580 |
| Vulkan full 1× and forced downlevel, tilted | 1,223 | 999 | 1,223 |
| Vulkan full 4× MSAA, flat | 2,660 | 2,508 | 2,660 |
| Vulkan full 4× MSAA, tilted | 1,291 | 1,073 | 1,291 |

Additional controls were not weakened: varying vertex and texture gradients retain coverage 13,824/6,912/0 (1×/downlevel) and 13,920/6,960/0 (4×) for the three thresholds. The clipped styled line remains exact at equality and has zero leaks at next-up. All four shadow/selection image comparisons were already exact and remain exact (lit/shade 194/67, 352 outline pixels). Mixed constant and varying meshes share a single mask material while preserving RGB gradients, and color-stream edit, clear and restoration on a warm renderer preserve the correct output. The independently repaired unpaired-skin regression also passed all 60 image comparisons in the combined run.

Evidence: [baseline](evidence/native_gpu_exact_alpha_r19_before.log) on production `78b9593` with only added fixture files; [combined repaired adapter gate](evidence/native_gpu_exact_alpha_r19_after.log) with this fix and the independent unpaired-skin fix (5/5 tests); [GPU layout/shader controls](evidence/native_gpu_exact_alpha_r19_layout.log) (30 unit + 6 composed WebGL2 shader tests); [geometry tests](evidence/native_gpu_exact_alpha_r19_geometry.log) (80 tests/docs); [GPU strict Clippy](evidence/native_gpu_exact_alpha_r19_clippy.log) and [geometry strict Clippy](evidence/native_gpu_exact_alpha_r19_geometry_clippy.log).

```sh
WGPU_BACKEND=vulkan cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --test r19_exact_alpha_gpu -- --ignored --nocapture --test-threads=1
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --lib --test wave0_webgl2_spike
cargo test --manifest-path crates/tria-geometry/Cargo.toml --locked
```

This evidence is from an actual llvmpipe software Vulkan adapter, not hardware timing or proof of all GPU implementations. The ES300 checks demonstrate shader lowering and resource budgets, not browser readback for this specific fixture.

## R24 follow-up: a hosted texture-filtering edge

Hosted Linux graphics [run 51569046346](https://github.com/OnourImpram/tria-rs/actions/runs/51569046346/job/159382898082), commit `e13297e0254d6da2473b0ef7dd88089da4703006`, used Vulkan llvmpipe Mesa `25.2.8-0ubuntu0.24.04.5` (LLVM 20.1.2). The older local Mesa gate above had passed; the hosted gate did not. For the 2×2 uniform RGBA8 texture alpha byte 128, tilted geometry alone leaked at the immediately higher cutoff despite exact equality. The original test is retained and extended, not relaxed.

| Hosted Vulkan mode, tilted | Lower cutoff coverage | Equality coverage | Immediately higher coverage |
| --- | ---: | ---: | ---: |
| Full 1× | 1,223 | 1,223 | 44 |
| Full 4× MSAA | 1,291 | 1,291 | 52 |
| Forced downlevel | 1,223 | 1,223 | 44 |

The canonical CPU alpha is `128.0_f32 / 255.0` (bits `0x3f008081`); the immediately higher cutoff is `0x3f008082`. Untilted RGBA8 and the other original factor/vertex controls passed. The [hosted failure record](evidence/hosted_gpu_constant_alpha_r24_before.json) includes actual driver identity and the exact output. The source still took `textureSample(...).a` in the mask comparison even when the vertex alpha was already proven uniform. A driver-dependent filtered UNORM result is the plausible source of the observed leak; the raw sampler's f32 bit distribution was not measured on that host. Thus neither that specific mechanism nor the corrected hosted result is claimed as directly measured yet.

The narrow correction retains an exact alpha byte at construction only for immutable **decoded RGBA** whose alpha bytes all agree, independently of RGB. Generated mips write this same alpha byte directly; RGB and varying-alpha mip calculations retain their original path, including NPOT footprints. Cloned wrapping/filter/color-space views preserve the proof. Compressed data never claims it (even though its CPU placeholder is opaque white); no-texture fallback is also unchanged. Production GPU texture cache entries are private and uploaded from the exact `Arc<Texture>` source; the only insertion is validated source upload, with no public manual GPU texture override. WASM texture replacement constructs a new validated texture and replaces its shared material slots; old immutable frames retain their old resource identity.

For an explicit MASK only, the formerly unused material `flags.z` is a 0/1 proof and `anisotropy.w` contains the canonical CPU-normalized `f32` alpha. The exact data reaches full storage and downlevel RGBA32Float texture transport without any new material rows, bindings, or record width (240 bytes, 15 texels). The main color and selection comparisons use the canonical alpha when proved, but sampled RGB, ordinary blend/opaque paths and unproven texture alpha are unchanged. For this proved-texture path, all passes preserve the CPU mask multiplication order `(factor * vertex_alpha) * texture_alpha` rather than reassociating floating-point products. A non-dyadic control with factor and vertex alpha both 0.1 and texture byte 17 distinguishes the CPU order (`0x3a2ec340`) from texture-first multiplication (`0x3a2ec33f`); the actual repaired GPU test checks the canonical cutoff and its immediate successor. CSM adds one private flat `vec2` (two components) containing the same texture alpha and the exact complete alpha if vertex alpha is also proven constant; no custom WGSL or styled-flat shader interface changes. No epsilon, cutoff clamping, anisotropy disablement or nearest-filter substitution is used. This is a source-proof correction for uniform decoded alpha only, not a general claim about hardware precision for varying textures, vertex data or compressed content.

The corrected local actual Vulkan gate (explicit lavapipe ICD, not the hosted driver) passed all four native test functions in 26.40 s. Across full 1×, full 4× MSAA and forced downlevel there were **85 strict comparison rows, each with zero differing equality pixels and zero next-up leaks**: 60 original/extended flat and tilted cases (including the non-dyadic product), 3 styled-line controls (that shader is unchanged), 12 odd-sized varied-RGB/mip/filter/minification cases, and 10 color/shadow/selection comparisons (both tiers, including byte 128 and the non-dyadic product). The formerly failing tilted alpha-byte-128 cases gave 1,223/1,223/0, 1,291/1,291/0 and 1,223/1,223/0, respectively. Varying alpha gradients, warm uniform→varying→uniform replacement, retained snapshot and RGB controls passed. Shadow/selection retained lit/shaded values 194/67 and 352 outline pixels in every control.

Core `tria-render` library tests: 86 passed, including all 256 alpha bytes through even/odd/one-dimensional mips and compressed/varying proof exclusion. GPU library: 33 passed (8 adapter-gated tests not run in the ordinary library command), with both packed storage layouts verified. Real shader Naga validation and six ES300/WebGL2 lowering/resource-budget checks passed. GPU all-targets and core library strict Clippy passed. An additional core all-test Clippy run encountered the pre-existing unrelated `len_zero` lint in the R23 mixed-pose test on this isolated base; the root fixed that lint independently (`b9e002b`). The existing unused workspace manifest `authors` warning is not a source lint. No unrelated source was edited for these runs. Logs preserve actual output with workspace-local path prefixes normalized:

- [Local actual after](evidence/native_gpu_constant_alpha_r24_after.log)
- [GPU layout and shader checks](evidence/native_gpu_constant_alpha_r24_layout.log)
- [Core texture/mip tests](evidence/native_gpu_constant_alpha_r24_core.log)
- [GPU Clippy](evidence/native_gpu_constant_alpha_r24_clippy_gpu.log), [core library Clippy](evidence/native_gpu_constant_alpha_r24_clippy_core_lib.log), and [unrelated pre-existing core-test lint](evidence/native_gpu_constant_alpha_r24_clippy_core_tests_prior_lint.log).

**The original same-driver hosted gate is still pending after this correction.** Local software Vulkan success does not establish a pass on the hosted Mesa 25.2.8 driver or an actual browser implementation.

## R72 follow-up: multiplication order with genuinely varying decoded alpha

A different boundary is exposed when the texture alpha varies across its
immutable decoded source but the authored vertex alpha is proved constant.
The old ordinary color shader used texture × factor × vertex, whereas the
CPU MASK comparison uses (factor × vertex) × texture. At decoded alpha byte
17, factor/vertex 0.1/0.1 give canonical bits `0x3a2ec340` versus
`0x3a2ec33f`; 0.1/0.3 give `0x3b03126f` versus `0x3b031270`.
An actual old native test on software Vulkan (llvmpipe, Mesa 25.2.8) showed
one whole 48×48 panel missing at exact equality and one whole panel leaking
at the immediately higher cutoff in each of Full1, Full4 and forced Tier1.
All other 118 of the 124 complete CPU/GPU RGBA images matched their exact
independent threshold and geometry references.

The correction is restricted to built-in Standard/Unlit ordinary indexed
triangles, explicit MASK, a nonselected noncaster draw with no authored pose,
no transmission or active baked-lightmap override, a proved constant
authored color alpha and a genuinely varying decoded single-level nearest
texture. A private material flag marks only this ordinary color record; its
value fits both the existing full integer storage and Tier1 numeric f32
transport. The varying sample itself, UV, RGB, cutoff and strict comparison
are unchanged. The proved record takes the existing exact full material-row
interner rather than the frame-local material identity memo, since the new
proof is per draw. This can add packing and interning work for that eligible
scope; no speed gain is asserted. Every ineligible record retains the old
memo path, and the old expression remains for compressed, mipmapped,
linear-filtered, selected, posed, other unproved or nonordinary records.
The uniform-alpha proof and selection, shadow, custom, raw primitive and
optical shader paths are unchanged. No layout, binding or public API is
expanded.

The independently guarded corrected test requires exactly the six intended
whole GPU endpoint changes and all other images byte-for-byte unchanged;
this is a bounded same-backend MASK comparison, not a general hardware
UNORM precision, depth, shadow/selection, physical GPU or performance claim.
