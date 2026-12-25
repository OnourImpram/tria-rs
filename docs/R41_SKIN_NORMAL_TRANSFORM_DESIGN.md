# R41 test-first: nonuniform skinned normal transform

**Source-only guarded hypothesis; actual renderer runs = 0 at this checkpoint.**
The accepted R40 source is `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`,
tree `aebc9276aad0ab4cf0e75bda904a1238936015f0`. The independent external classifier was syntax-checked and exercised on four
complete purely synthetic CPU/GPU red/green log shapes; all 13 deliberate malformed,
missing-row, adapter, return-code and terminal mutations were rejected. Those are
parser checks only, not actual renderer observations. No renderer,
asset parser, shader, cache, ABI, picking, or public API change is in this
test-only addition.

## Causal source discrepancy

- `crates/tria-render/src/raster.rs`, blob
  `7afd5ae5e212bbc336d004471dbc467c2d1753a1`, live
  `deform_vertices` blends joint matrices, then transforms the normal as
  a forward vector.
- `crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl`, blob
  `ce5c6fc456e2658e795aee3e2b1d0df85715c507`, the shared built-in vertex
  stage likewise blends forward joint-normal vectors.
- In contrast, `crates/tria-animation/src/skin.rs`, blob
  `c3b62f57b68f5f53df607d67b470b2fbff941610`, explicit
  `JointPalette::deform` uses an inverse-transpose unit normal under
  the blended invertible affine transform. `docs/SCENE_AND_ANIMATION.md`
  blob `ffc26099d01a491f2be20b90f84fea847300f8f3` documents that
  convention for CPU baking with locally constant weights. Motion's
  CPU-baked path calls that implementation. This is a source-supported
  possible visible live-vs-baked inconsistency, not an observed runtime
  defect until actual guarded evidence.

## Independent ordinary finite oracle

Use a 64×64 black opaque background, separately represented conventional
orthographic camera with bounds ±1, near0/far4, origin looking −Z, and
model translation z=−2. Two CCW triangles are formed from exact
binary-representable substrate edges A=(1/8,0,−1/8), B=(0,1/4,0):
rest normal is (1,0,1)/√2. No clipping, extreme scales, reflection,
tangent or normal map. Every vertex has the same influence matrix.

Witness 1 uses one joint `S = diag(2,1,1/2)` with weight1. Witness 2
uses two finite invertible diagonal joints
`diag(1,1,1/4)` and `diag(3,1,3/4)` with positive weights1,1.
Normalization gives exactly the same represented blended S. The
independent baked positions explicitly use A'=(1/4,0,−1/16), B'=B,
not the renderer's position transform. Their geometric normal A'×B'
is proportional to (1,0,4), so expected unit normal is (1,0,4)/√17.
The hypothesized old forward transform gives (4,0,1)/√17.

Tria's Normal shading maps (n+1)/2 to display RGB: analytically the
desired center is [158,128,251,255], old center [251,128,158,255].
CPU oracle exact; GPU encoder may differ by one code only against that
analytical expectation, never within a same-backend complete-image
reference comparison. Independent ordinary Standard PBR appearance
uses a neutral positive base, no normal map or optical effects,
ambient and +Z directional light. Both baked surfaces receive illumination,
but the desired normal must produce at least 20 more center red codes
than the legacy normal. This is not an independent complete BRDF
implementation or a CPU/GPU bit-parity claim.

All geometry corners align to integer pixel edges. Witness coverage is
exactly 16×16=256. Render every live and desired reference; for a
witness additionally render the independently explicit legacy normal
with identical posed positions. Require exact complete image equality
to one of those references, not an arbitrary mismatch. The desired and
legacy references must differ at **all 256 covered pixels** with no
exterior change. CPU: exact complete baked depth, deterministic 1 vs 4
requested worker budgets, and exact geometry-only pixel picks at center,
two interior corner pixels, and exterior miss. GPU: exact color/coverage
only; no native GPU depth/pick readback claim.

Nine positive cases, each in Normal and Standard PBR, retain exact
desired images: identity; pure translation; positive uniform scale;
exact proper 90° Z rotation; equivalent two-joint translation blend;
zero weights; tiny total (1e−6); unpaired streams; paired unbound skin.
Coverage 128 except uniform512. Each row also checks independent opaque
nonbackground rectangular coverage and normal code/neutral PBR center.
The identical one-/two-joint witness rows, equivalent translation
blend and zero/tiny/unpaired/unbound rest probes are cross-checked.

## Exact actual baseline commands

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r41_skin_normal_transform cpu_skinned_nonuniform_normals_match_baked_inverse_transpose \
  -- --exact --nocapture --test-threads=1
TRIA_R41_REQUIRE_SOFTWARE_VULKAN=1 cargo test --locked \
  --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r41_skin_normal_transform gpu_skinned_nonuniform_normals_match_baked_inverse_transpose \
  -- --ignored --exact --nocapture --test-threads=1
```

Pin a real llvmpipe software Vulkan ICD for the GPU lane. Three actual
adapter modes are mandatory: WebGpuFull1×, Full4× MSAA,
WebGl2Downlevel1×; each actual Rgba16Float HDR, Vulkan, CPU, llvmpipe.
The unchanged fixture only passes when the desired image is exact;
the strict external classifier separates a reproducible expected-red
baseline from unrelated compiler/adapter/assertion failure.

```sh
python3 -B scripts/verify-r41-skin-normal-transform.py cpu cpu.log ${CPU_RC} cpu-receipt.json
python3 -B scripts/verify-r41-skin-normal-transform.py gpu gpu.log ${GPU_RC} gpu-receipt.json
```

Guard-valid red requires Rust RC101, CPU4 exact wrong-normal witnesses
and18 complete positives, GPU12 exact wrong-normal witnesses and54
complete positives plus3 genuine adapter rows, all controls before the
single targeted terminal assertion with its exact failure vector. Red:
`desired_diff=256, legacy_diff=0, separation=256` for every witness.
Guard-valid no-gap requires Rust RC0, the full same inventories,
`desired_diff=0, legacy_diff=256, separation=256`, zero failures.
Mixed, missing row, arbitrary mismatch, invalid adapter or unrelated
panic/compile failure is inconclusive; it is never a claimed defect or
successful correction.

If confirmed, the narrow candidate is inverse-transpose of the finite
invertible blended 3×3 on the normal only, retaining current positions,
bounds, indices, draw/culling, skin-stream admission, zero/tiny fallback,
tangent/handedness, morph ordering and layouts. Consider appropriate
singular/non-affine/nonfinite legacy behavior and per-vertex
normalization semantics before any product patch. Do not claim general
varying-weight differential normals, reflected/singular/projective/extreme
transforms, normal-map or tangent-handedness repair, physical GPU,
browser parity, or performance from this fixture.
