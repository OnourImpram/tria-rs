> Record of version 1.0.0, 21 December 2026. It says nothing about later changes. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Tria.rs 1.0.0 · Validation Report

**Run date:** 2026-12-21  
**Commit verified:** `c084eeb` (parent `9689d51` built `dist/Tria-Studio.html` and `packages/tria-web/wasm/*`; `c084eeb` changed only 6 clippy/rustdoc lines with identical runtime behavior)  
**Host:** Microsoft Windows 11 Pro `10.0.26300` (Build `26300`), Intel Core Ultra 9 275HX (`24C/24T`), NVIDIA GeForce RTX 5080 Laptop GPU (vendor `4318`, device `11353`; Vulkan driver `NVIDIA 621.24`, DX12 driver `32.0.16.2124`)  
**Toolchain:** `rustc 1.97.1 (8bab26f4f 2026-07-14)`, `cargo 1.97.1 (c980f4866 2026-06-30)`, `wasm-bindgen 0.2.105` (`[previous run, #5]`), `Node v24.14.0`, `Python 3.14.3`, `Chrome 159.0.8154.108`

## Release Gates

| Gate | Status | Measured Result | Evidence |
|---|---|---|---|
| Root workspace tests (16 crates) | PASS | `207 passed, 0 failed, 0 ignored` (50 suites incl. doctests) | `cargo test --workspace` |
| Facade `--no-default-features` | PASS | `17 passed, 0 failed, 0 ignored` | `cargo test -p tria --no-default-features` |
| `tria-wgpu` on RTX 5080 Vulkan (`WGPU_BACKEND=vulkan`) | PASS | `27 passed, 0 failed, 0 ignored` (`10` unit + `6` readback + `10` `v1_multipass_rtx` + `1` doctest); CPU↔GPU `256×256` parity: **PSNR `60.79 dB`, SSIM `1.0000`, MAE `0.05`, max_diff `3`** | `driver: NVIDIA 621.24` |
| `tria-wgpu` on RTX 5080 DX12 (`WGPU_BACKEND=dx12`) | PASS | `27 passed, 0 failed, 0 ignored` (`10` unit + `6` readback + `10` `v1_multipass_rtx` + `1` doctest); CPU↔GPU `256×256` parity: **PSNR `60.79 dB`, SSIM `1.0000`, MAE `0.05`, max_diff `3`** | `driver: 32.0.16.2124` |
| `tria-wasm` tests | PASS | `3 passed, 0 failed, 0 ignored` (incl. `naga 24` validation of all presets + displacement + node coverage) | `cargo test --manifest-path crates/tria-wasm/Cargo.toml` |
| `apps/studio` tests | PASS | `5 passed, 0 failed, 0 ignored` (all 10 showcase scenes, picking, physics, shaders, particles, LOD, `.obj`/`.ply`/`.hdr`/invalid `.glb`) | `cargo test --manifest-path apps/studio/Cargo.toml` |
| Clippy (`-D warnings`) | PASS | Exit `0` across root workspace (`--all-targets --all-features`), `tria --all-targets --no-default-features`, `tria-wgpu` (`--features window` & `--all-features`), `tria-wasm` (native & `wasm32`), `apps/studio` (native & `wasm32`) | Fixed in `c084eeb` |
| Rustdoc (`RUSTDOCFLAGS="-D warnings" --no-deps`) | PASS | Exit `0` across root workspace, `tria-wgpu`, `tria-wasm`, and `apps/studio` | Fixed in `c084eeb` |
| `wasm32-unknown-unknown` target checks | PASS | Exit `0` for root workspace, `tria-wgpu --features demo --lib`, `tria-wasm`, and `apps/studio --lib` | `cargo check --target wasm32-unknown-unknown` |
| Non-comment `\bunsafe\b` & manifest lints | PASS | `0` hits across `132` `.rs` files (`crates/**`, `apps/**`); `19/19` manifests enforce `unsafe_code = "forbid"` | `static_audit.py` |
| No fake Canvas2D 3D renderers | PASS | Only `2` hits (`apps/studio/index.html:429`, `dist/Tria-Studio.html:4962`), strictly the `putImageData` blit target for the Rust/WASM `SoftwareFramebuffer` | `apps/studio/index.html` |
| Strict anti-facade wiring gate | PASS | `0` findings (`scripts/wiring_gate.py`, no flags); `3/3` self-test control suites passed (`scripts/test_wiring_gate.py`) | `scripts/wiring_gate.py` |
| Workspace manifest/JSON validation | PASS | `4` workspaces, `19` local packages, `74` path deps, `1,228` JSON files, `175` Rust files, `239` `#[test]` annotations | `scripts/validate_workspace.py` |
| `dist/Tria-Studio.html` hardware WebGPU | PASS | `6,023,215` B, SHA-256 `e5a0fe95e4259cc709cfe329d13bc57f7f0eadef6d92cd139b2be27caaf044e3`; Chrome `159.0.8154.108` D3D11 (`nvidia / blackwell`), `WebGPU · 4× MSAA`, `197.0 FPS` / `0.5 ms`, `10/10` scenes non-blank & distinct, `0` console/page/HTTP errors | [verifier_studio_webgpu.json](evidence/verifier_studio_webgpu.json), [scene0](evidence/images/verifier_studio_webgpu_scene0.png) |
| `dist/Tria-Studio.html` CPU fallback & interactions | PASS | `CPU · Rust/WASM` (`7.5 FPS` / `137.1 ms`), `10/10` non-blank & distinct, center pick `Atlas`, physics `12 -> 15` bodies, `displaced_waves` WGSL (`4,013` chars, `VERT + FRAG`), QEM LOD `7,212 -> 5,850` tris, JSON export `v1.0.0` (`19` nodes), `.obj`/`.ply` load, invalid `.glb` recovery (`0` page errors), `390px` no overflow, `0` console/page/HTTP errors | [verifier_studio_browser.json](evidence/verifier_studio_browser.json), [cpu scene0](evidence/images/verifier_studio_cpu_scene0.png) |
| Differential oracle (`Three.js 0.187.0` / `188dev`) | PASS (with 2 noted deltas) | `Mat4` `150/150`, `Quat` `153/153`, `Euler` `180/180`, `Bezier3D` `600/600`, `packed_bezier1d` `600/600` `Object.is` exact, `Cameras WebGPU` `30/30`, `scene_10k_flat` `diff=0.00`; deltas: `CatmullRom` `377/615` (`tension`), `PBR_GGX` `62/64` (`f32` peak) | [THREEJS_V1_BENCHMARK_REPORT.md](THREEJS_V1_BENCHMARK_REPORT.md) |
| 5-trial alternating paired benchmarks | PASS | `flat_10k` `1.34× (5/5)`, `hier_10k` `1.84× (5/5)`, `inst_10k` `1.94× (5/5)`; non-qualifying: `particle_100k` `1.06× (3/5)`, `curve_1d_600` `0.08×–0.50× (0/5)`, `bezier3d_600` `0.07× (0/5)` | [v1_paired_bench.json](evidence/v1_paired_bench.json) |
| 72-asset Three.js corpus (`three.js-dev.zip`) | PASS | Default (`draco`): `65/72` strict static (`64` ex), `67/72` `allow_dup` (`66` ex), `40/47` GLB; `draco+ktx2`: `68/72` strict static (`67` ex), `70/72` `allow_dup` (`69` ex), `43/47` GLB; `0` crashes | [v1_corpus_sweep.json](evidence/v1_corpus_sweep.json) |
| Packaging (`.crate` offline consumer) | PASS | `18/18` v1.0.0 `.crate` tarballs packed and unpacked into an isolated offline consumer rendering `ribbon.glb` (note: `scripts/crate_bundle.py` still prints legacy `"Nine unpacked libraries"` string) | [v1_packages.json](evidence/v1_packages.json) |
| External Rust consumer | PASS | Standalone crate outside `tria-rs` built PBR + CSM + `iridescent_plasma` + physics scene, rendered `128×96` (`depth_hits=12288`), picked hit (`4.2976`), linked `tria_wgpu::Renderer::render_to_rgba`, serialized JSON (`2,317` B) | `EXT_RUST_CONSUMER_PASS` |
| External Node 24 `@tria-rs/web` consumer | PASS | Imported `packages/tria-web/src/index.ts` on Node `v24.14.0`, `version=1.0.0`, rendered `64×64` RGBA (`4,092` non-corner px), picked `nodeId=0`, stepped physics (`3`) & particles (`2`), exported PNG (`16,516` B) & JSON (`1,818` B) | `EXT_WEB_CONSUMER_PASS` |
| `cargo-audit` live scan | NOT_RUN | `cargo-audit` binary is not installed on PATH. Prior pinned snapshot (`docs/evidence/advisories.json`) covered 257 registry packages with 2 indirect `unmaintained` notices (`paste@1.0.15` macOS/iOS-only, `ttf-parser@0.25.1` Linux Wayland-only) | [advisories.json](evidence/advisories.json) |

**Primary Rust test count:** `242` (`207` root workspace + `27` `tria-wgpu` counted once + `3` `tria-wasm` + `5` `apps/studio`; `269` if counting Vulkan and DX12 `tria-wgpu` runs separately).

## Key Artifacts

- Single-file offline Studio: `dist/Tria-Studio.html` (`6,023,215` B, SHA-256 `e5a0fe95e4259cc709cfe329d13bc57f7f0eadef6d92cd139b2be27caaf044e3`)
- WebAssembly SDK binary: `packages/tria-web/wasm/tria_wasm_bg.wasm` (`527,364` B, SHA-256 `7e46793c70ff791b9fe61be8b21e77f48190aa92308e9c8db86076c02d195af3`)
- Checksums: the file `SHA256SUMS` of commit `cf91f5d`
- GPU rendered evidence: [v1_pbr_csm_ibl_bloom.png](evidence/images/v1_pbr_csm_ibl_bloom.png), [v1_shaders_splats_particles.png](evidence/images/v1_shaders_splats_particles.png), [v1_cpu_gpu_parity.png](evidence/images/v1_cpu_gpu_parity.png)

## Honest Limitations & Platform Boundaries

- **Asset corpus exceptions (out of 72):**
  - `AVIFTest/forest_house.glb` (`EXT_texture_avif`, unsupported): no pure-Rust zero-`unsafe` AV1 decoder is shipped.
  - `ShadowmappableMesh.glb` (invalid): contains literal `NaN` values in its `NORMAL` accessor.
  - `LittlestTokyo.glb` and `PrimaryIonDrive.glb` (strict mode only): duplicate adjacent animation timestamps; both pass with `allow_duplicate_key_times = true`.
  - `windmill_2/windmill.obj` (`--exercise` only): sidecar `windmill_diffuse.tga` is truncated by `431` bytes (`12,582,499` B vs expected `12,582,930` B for 2048×2048 24bpp).
- **`ktx-rs` opt-in boundary:** `draco-core 2.6.0` (default ON) is `Apache-2.0` with `unsafe_code = "forbid"` (`[previous audit #17, #22]`). `ktx-rs 4.4.4` is **opt-in only** (`--features ktx2`, NOT default) because it uses `unsafe_code = "deny"` rather than `forbid` crate-wide (0 `unsafe` hits in BasisLZ/ETC1S/KTX2 decoder paths; 133 hits in optional GPU-loader/ASTC encoder modules not compiled by Tria.rs `[previous audit #17, #22]`).
- **Studio invalid-file message quirk:** When rejecting arbitrary corrupt bytes with a `.glb` extension, the loader falls back to OBJ parsing and displays `"Could not load asset: invalid asset: OBJ contains no faces"`. Recovery is clean (`0` page errors, previous scene remains rendered).
- **Unverified hardware & browsers:** Real physical GPUs on **macOS (Metal)**, **Linux (Vulkan/Wayland)**, and **iOS/Android mobile devices**, plus **Firefox** and **Safari**, remain unverified. Narrow `390×844` testing checks responsive CSS layout only.
- **Dependency security audit:** `cargo-audit` was `NOT_RUN` (not installed). GitHub Actions CI workflows have not been executed remotely.
- **Prior v0.3.0-alpha.1 note:** Historical evidence files (`core.json`, `gpu.json`, `chrome-134.json`, `chrome-159.json`, etc.) remain under `docs/evidence/` for traceability; v1.0.0 evidence uses the `v1_*` and `verifier_*` prefixes.
