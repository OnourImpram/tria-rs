# Wave 0.1 Empirical `naga 24` GLSL ES 3.00 (`is_webgl = true`) Lowering Spike

Measured on 2026-12-21 via `cargo test --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike -- --nocapture` (`wgpu = "=24.0.5"`, `naga = "24.0.0"`, `Version::Embedded { version: 300, is_webgl: true }`, `WriterFlags::ADJUST_COORDINATE_SPACE`, `EXIT=0`, `4 passed; 0 failed`).

## 1. `wgpu --features webgl --lib --target wasm32-unknown-unknown`
- Result: **PASS** (`EXIT=0`, `31.37s`), pulling `glow v0.16.0`, `wgpu-hal v24.0.4`, `wgpu-core v24.0.5`, `wgpu v24.0.5`.
- Decision: Stay on `wgpu = "=24.0.5"` for Wave 0; re-test real browser ANGLE shader compilation in Wave A before deciding on any `wgpu` version bump.

## 2. Shader Inventory Lowering Results (`GLSL ES 3.00`, `is_webgl = true`)

| Shader / Entry | WGSL Validation (`Capabilities::empty()`) | GLSL ES 3.00 (`is_webgl = true`) | Output / Exact Error |
| :--- | :--- | :--- | :--- |
| `particles_v4.wgsl::vs_main` | PASS (`1755 B`) | PASS | `1498 bytes GLSL` |
| `particles_v4.wgsl::fs_main` | PASS (`1755 B`) | PASS | `1367 bytes GLSL` |
| `gaussian_splat_v5.wgsl::vs_splat` | PASS (`1611 B`) | PASS | `1558 bytes GLSL` |
| `gaussian_splat_v5.wgsl::fs_splat` | PASS (`1611 B`) | PASS | `973 bytes GLSL` |
| `primitives.wgsl::vs_debug_line` | PASS (`1869 B`) | PASS | `1332 bytes GLSL` |
| `primitives.wgsl::fs_debug_line` | PASS (`1869 B`) | PASS | `867 bytes GLSL` |
| `post_v4.wgsl::fs_ssao_blur` | PASS (`12397 B`) | PASS | `3463 bytes GLSL` |
| `post_v4.wgsl::fs_main` | PASS (`12397 B`) | PASS | `4592 bytes GLSL` |
| `post_v4.wgsl::fs_fxaa` | PASS (`12397 B`) | PASS | `4824 bytes GLSL` |
| `post_v4.wgsl::fs_ssao` | PASS (`12397 B`) | FAIL | `glsl write error: WGSL textureLoad from depth textures is not supported in GLSL` |
| `post_v4.wgsl::fs_ssao_msaa` | PASS (`12397 B`) | FAIL | `glsl write error: WGSL textureLoad from depth textures is not supported in GLSL` |
| `clustered_pbr_v5.wgsl::fs_main` | PASS (`24693 B`) | FAIL | `The selected version doesn't support Features(BUFFER_STORAGE \| DYNAMIC_ARRAY_SIZE)` |
| `csm_shadow_v5.wgsl::vs_csm_depth` | PASS (`4237 B`) | FAIL | `The selected version doesn't support Features(BUFFER_STORAGE \| DYNAMIC_ARRAY_SIZE)` |

## 3. AutoFusion Contradiction Verdicts

1. **Contradiction #1 (`texture_depth_2d_array` + comparison sampling):**
   - `textureSampleCompareLevel(texture_depth_2d_array, sampler_comparison, uv, 0, 0.5)` lowered cleanly to `sampler2DArrayShadow` + `textureGrad(_group_0_binding_0_fs, vec4(uv, 0, 0.5), vec2(0.0), vec2(0.0))`.
   - `textureSampleCompare(...)` lowered cleanly to `sampler2DArrayShadow` + `texture(_group_0_binding_0_fs, vec4(uv, 0, 0.5))`.
   - Status: **Resolved at `naga` lowering layer** (do NOT rewrite CSM to a `2x2` atlas yet). Live ANGLE/WebGL2 driver compilation still needs verification in Wave A (`NOT_RUN` in Wave 0).
2. **Contradiction #2 (`texture_depth_multisampled_2d` vs `texture_depth_2d`):**
   - Both `texture_depth_2d` and `texture_depth_multisampled_2d` fail `textureLoad` in `naga 24.0.0` GLSL ES 3.00 (`WGSL textureLoad from depth textures is not supported in GLSL`).
   - `textureSampleLevel(texture_depth_2d, s_depth, uv, 0)` lowers in `naga 24.0.0` to `uniform highp sampler2DShadow` + `textureLod(_group_0_binding_0_fs, vec2(uv), 0)` (important caveat: Wave A must verify live WebGL2/ANGLE acceptance of `sampler2DShadow` with `textureLod`, or fall back to reading depth from an `R32Float` / `Rgba16Float` non-depth target or disabling SSAO on Tier1 when unsupported).
3. **Wave A Data-Texture Pattern (`Probe C`):**
   - `textureLoad(texture_2d<f32>, vec2<i32>(idx & 2047, idx >> 11), 0)` lowers cleanly to `uniform highp sampler2D` + `texelFetch(_group_0_binding_0_fs, coord, 0)`.

## 4. Other Wave 0 Measured Outcomes
- **`TransientPool` negative controls:** `3 passed; 0 failed` (`unlisted_formats_never_alias_physical_slots`, `d3_and_multimip_descriptors_never_alias_d2_single_mip`, `render_graph_physically_aliases_ssao_and_bloom_slots`).
- **`ttf-parser` / `owned_ttf_parser` removal:** `0` matches across all 4 `Cargo.lock` files after disabling `winit` default `wayland-csd-adwaita`.
- **`CatmullRomCurve3` differential oracle (`three.js-dev.zip`):** **`615/615`** (`centripetal_open 123/123` `max_rel=8.689e-07`, `centripetal_closed 123/123` `max_rel=1.052e-06`, `chordal_open 123/123` `max_rel=1.253e-06`, `catmullrom_open_t03 123/123` `max_rel=7.578e-07`, `catmullrom_closed_t07 123/123` `max_rel=1.076e-06`).
- **`tria-wasm` rebuild:** `528,524 B` with `+simd128` and `--remap-path-prefix` (host workstation username string absent).
