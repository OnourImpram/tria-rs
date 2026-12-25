# Projected Gaussian splat CPU Y-up conics

A projected splat from `tria-splats` carries an inverse covariance in **Y-up** pixel coordinates. The native CPU raster walks top-left image coordinates, so its conversion reflects the xy coefficient only. The xx/yy terms, source record, GPU shader, raw isotropic fallback, depth, projection, and material behavior are unchanged. This is the mathematically equivalent change of basis `C_cpu = diag(1,-1) C_yup diag(1,-1)` at the projected CPU boundary.

## Exact native red and green

A self-authored fixture projects a Gaussian centered at the origin with a +45° or -45° quaternion around Z, linear scales `.45,.055,.08`, opacity `.9`, red RGB and an odd 65×65 viewport. The optical center is pixel `(32,32)`. Upper-right `(37,27)` and lower-right `(37,37)` are symmetric offsets in image coordinates. A `.24,.24,.08` isotropic Gaussian is the b=0 control. Explicit linear post tone mapping and opaque black clear isolate EWA; no downloaded data or provider model.

For +45°, the actual Y-up conic `[0.34192762,-0.3294168,0.34192756]` gives analytic alpha `.6582764` upper-right and `4.626076e-8` lower-right; reversing quaternion sign gives the reverse. Before repair, actual CPU native and existing prebuilt CPU WASM were mirrored. Actual native Vulkan Full and forced Tier1 were correct on the same fixture. After repair, actual CPU orientation is correct, with exact whole-image sign swap and identical isotropic image relative to baseline. GPU six complete images (3 each tier) are byte-identical to baseline. Center R243 in every row; G/B0, A255.

| Actual backend | Isotropic UR / DR | +45° UR / DR | -45° UR / DR |
|---|---:|---:|---:|
| Before CPU native + prebuilt CPU WASM | 150 / 150 | 0 / 212 | 212 / 0 |
| After CPU native | 150 / 150 | 212 / 0 | 0 / 212 |
| Before + after native Vulkan Full/Tier1 | 149 / 149 | 212 / 0 | 0 / 212 |

The full-image comparison is within each backend. This is not a claim of native CPU/GPU byte equivalence or physical-hardware performance; GPU edge discretization can differ. The corrected CPU native also passes prior R14 mixed raw/projected and opaque depth tests (2 tests), and actual GPU retains 24 exact ordering controls per Full/Tier1 plus opaque depth. Scoped Clippy `-D warnings` passes. The original fixture was formatted using the same hosted toolchain afterward; only whitespace/line wrapping changed.

## Provenance

- Exact production baseline `0f327035dc769d2362990e89dd0012d0e48ef3e7`, tree `75b78b7a5b80790d5e6a0be2bdb763b012060a21`. Temporary diagnostic-only commit `9664faf8d284c36f3ea5e8ec619d91bd0d3a9778`, [hosted exact baseline job](https://github.com/OnourImpram/tria-rs/actions/runs/51601058259/job/159489645582), artifact `17774277364`, ZIP SHA-256 `f009b125014df62d706da792c63a7ceb0fbb04aca1cf3ce771a35a006015f70d`. Actual CPU native named orientation assertion exit 101 and existing CPU WASM exit 1; GPU exit 0. Independent raw decoder classified exact expected mirror versus valid orientation. [Raw independent report](evidence/r30-projected-splat-y-up-baseline.json).
- Corrected native source `8f227e1fdf3cb219325e73775ba95a96ca2d5f52` (production blob `7c0a63f7f09555e46c84a86fc3498b15d56e3b97`, exact original fixture blob `e9a4cae2c8d04013a95ba9f884e508b12e36bd41`); exact temporary hosted commit `b0d33e14e9b07a61838a4ddb9b66bb016f276080`, [hosted corrected job](https://github.com/OnourImpram/tria-rs/actions/runs/51602119019/job/159493182712), artifact `17774873562`, ZIP SHA-256 `ee9bc254f19a1a19d61414cfbeffbcb5810043b14c07bb3c1311f6241e5927a2`. [Raw independent report](evidence/r30-projected-splat-y-up-corrected-native.json).
- Actual adapter both runs: Vulkan CPU llvmpipe, Mesa 25.2.8-0ubuntu0.24.04.5, LLVM 20.1.2, Ubuntu hosted. Full 1× MSAA and forced Tier1 were explicitly verified, not inferred from flags. Both original artifact ZIP digests and all 21 raw image byte lengths, coordinate pixels and SHA-256 independently rechecked after download. Native CPU and existing prebuilt WASM baseline are byte-identical across all three images; local Node 24.24 reproduction used exact same tracked CPU WASM blob `da65536458db659ca67ac763197ef15bda845b51`, SHA-256 `b25124e8aa5a879be997c793aa167a58eb1d7e12f04fb18fd9a01a43e1ee98f1`.
- The corrected native lane deliberately did not rebuild or evaluate corrected WASM or claim corrected browser rendering. Fresh integrated WASM and a strict browser gate are separate acceptance work.

Run the portable CPU oracle without an adapter and the actual GPU oracle separately:

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r30_projected_splat_y_up cpu_projected_anisotropic_conic_uses_y_up -- --exact --nocapture
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r30_projected_splat_y_up gpu_projected_anisotropic_conic_uses_y_up -- --ignored --exact --nocapture
```

`TRIA_EWA_EVIDENCE_DIR` can retain raw RGBA images; create this directory first. `TRIA_EWA_REQUIRE_SOFTWARE_VULKAN=1` asserts actual Vulkan CPU adapter provenance for the software profile rather than claiming all adapters use Vulkan. On other supported adapters leave it unset.
