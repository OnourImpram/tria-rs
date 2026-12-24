> Record of version 1.0.0, 21 December 2026, against three.js 0.187.0. Later changes were not measured here. The historical `batch_sweep_bench.mjs` pairing driver is not included in this checkout; use [the current WASM kernel benchmark](WEB_BENCHMARK.md) for repeatable single-engine measurements. Some statements about three.js do not hold for r188, which has Gaussian splats and clustered lighting as addons. The current state is in the [README](../README.md) and in the [comparison with three.js](THREEJS_REFERENCE.md).

# Tria.rs v1.0.0 vs Three.js 0.187.0 (`REVISION=188dev`) · Benchmark & Parity Report

**Run date:** 2026-12-21  
**Reference oracle:** Three.js `three.core.js` (`REVISION=188dev`, `1,495,291` B, SHA-256 `98ad28e430b47b048669d627730fc53e2d45e386e990e3d2207cf6fd399e15cc`)  
**Host:** Windows 11 Pro `10.0.26300`, Intel Core Ultra 9 275HX (`24C/24T`), RTX 5080 Laptop GPU, `rustc 1.97.1`, `Node v24.14.0`

## 1. Architecture Matrix

| Capability | Three.js `0.187.0` (`188dev`) | Tria.rs `1.0.0` |
|---|---|---|
| Core language & memory safety | JavaScript / TypeScript (GC heap) | Pure Rust (`18` crates, `0` non-comment `unsafe`, `19/19` manifests `forbid(unsafe_code)`) |
| GPU backends | WebGL2 / WebGPU | `wgpu 24.0.5` (Vulkan, DX12, WebGPU 4× MSAA; Metal/GLES via wgpu, unverified here) |
| CPU reference rasterizer | None built-in | Deterministic `SoftwareFramebuffer` (PSNR `60.79 dB`, SSIM `1.0000`, `max_diff=3` vs RTX 5080 Vulkan & DX12) |
| Frame graph / transient aliasing | Manual pass orchestration | `CompiledGraph` + `TransientPool` physically aliasing `ssao_raw` and `bloom_mip_0` |
| Shadows | ShadowMap / CSM plugin | Built-in `tria-shadows` 4-cascade texel-snapped CSM (`3×3` PCF) |
| Dynamic lights | Forward / Tiled nodes | Clustered Forward+ 3D froxel grid (`64`–`128` dynamic lights verified) |
| Physical PBR | Standard/Physical shader chunks | 5-map textures + TBN, clearcoat, sheen, iridescence, transmission/IOR, EON diffuse, split-sum IBL + SH9 |
| Custom shaders | TSL / GLSL strings | `tria-shader` typed DAG → WGSL (`naga 24` validated, 7 presets incl. vertex displacement) |
| Skinning, morphs & IK | Skeleton/Morph + CCDIK/FABRIK addons | `tria-animation` GPU skin palettes, morph targets, 2-bone IK, FABRIK, 1D blend trees, springs |
| Rigid-body physics | External (Rapier/Ammo) | Built-in `tria-physics` deterministic 6-DOF (15-axis OBB SAT, capsules, sleep/wake, raycast) |
| 3D Gaussian Splatting | External community viewers | Built-in `tria-splats` anisotropic EWA 3DGS + ASCII/Binary LE `.ply` (SH deg 1–3) |
| Mesh simplification & culling | External simplify/BVH | Built-in `tria-lod` Garland-Heckbert `f64` QEM + `Octree` frustum culling + hysteresis |
| Particles & spatial audio | External / WebAudio wrapper | Built-in `tria-particles` (6 presets) & `tria-audio` (azimuth pan, Woodworth ITD, Doppler, `tanh` limiter) |
| Serialization | `ObjectLoader` JSON | `tria::serialize` canonical deterministic RFC 8259 JSON (`v1.0.0`, zero extra deps) |
| Offline Studio | Online docs/editor | Single-file `dist/Tria-Studio.html` (`6.02 MB`, 10 real Rust/WASM scenes, 0 external requests) |

## 2. Differential Oracle Parity (`Three.js 0.187.0` Vectors)

All vectors generated deterministically with seeded primary (`187`), held-out (`2026`), and perturbed (`9001`) splits against `three.core.js`.

| Suite | Passed / Total | Max Error | Notes |
|---|---:|---:|---|
| `Mat4` multiply | `150 / 150` | `4.93e-6` (rel) | Column-major TRS composition |
| `Mat4` inverse | `150 / 150` | `5.36e-6` (rel) | Includes perturbed near-edge scales |
| `Mat4` `lookAt` rotation | `150 / 150` | `5.96e-7` (abs) | Upper-left 3×3 vs transposed view rotation |
| `Quat` `from_axis_angle` / `inv` | `153 / 153` | `1.04e-7` (abs) | Scalar-first `Quat(w,x,y,z)` vs `[x,y,z,w]` JSON |
| `Quat` multiply | `153 / 153` | `1.49e-7` (abs) | Double-cover sign-invariant |
| `Quat` `slerp` | `153 / 153` | `1.19e-7` (abs) | Includes antipodal & edge cases |
| `Euler` `to_quat` (6 orders) | `180 / 180` | `1.19e-7` (abs) | All 6 orders incl. gimbal lock |
| `Euler` round-trip via `Quat` | `180 / 180` | `1.10e-6` (abs) | Reconstructed quaternion equivalence |
| `CubicBezierCurve3` | `600 / 600` | `1.07e-6` (rel) | `10` curves × `60` samples |
| `packed_bezier1d_600` (WASM) | **`600 / 600`** | `Object.is` exact | Bit-for-bit IEEE-754 `f64` parity in `tria_wasm` |
| `PerspectiveCamera` WebGPU VP | `30 / 30` | `3.23e-6` (rel) | Right-handed `[0, 1]` depth range |
| `Scene` 10k flat traversal | exact | `0.00e0` | `(-5000.000, -5000.000, -200000.000)` |
| `CatmullRomCurve3` | `377 / 615` | `5.01e-1` (rel) | **`369 / 369`** on `centripetal_open` (`3.04e-6`), `centripetal_closed` (`6.14e-6`), `chordal_open` (`2.92e-6`); **gap:** `catmullrom_open_t03` (`3/123`, `3.15e-1`) and `catmullrom_closed_t07` (`5/123`, `5.01e-1`) because `tria_math::CatmullRomType` lacks Three.js's custom `tension` parameter |
| `PBR_GGX` (`f32` vs `f64`) | `62 / 64` | `6.81e-4` (rel `D_GGX`) | `max_V=1.51e-7`, `max_F=5.96e-8`; 2 `f32` precision misses at sharp GGX peaks (`rough=0.076, dotNH=0.999963, a2=3.335e-5` → `rel=6.81e-4`; `rough=0.084, dotNH=0.999723, a2=4.900e-5` → `rel=1.51e-4`). `tria_render::evaluate_physical_brdf` intentionally uses EON diffuse rather than raw Lambert |

## 3. 72-Asset Three.js Corpus Sweep (`three.js-dev.zip`)

Archive: `378,711,180` B, SHA-256 `a0c306829305cd4a2a38dea1e9befb10a5f95314274250894680e3f3005053a7` (`47` `.glb`, `16` `.gltf`, `9` `.obj`). Evidence: [v1_corpus_sweep.json](evidence/v1_corpus_sweep.json).

| Configuration | Strict Static | Strict Exercise | `allow_dup_ts` Static | `allow_dup_ts` Exercise | `check_glb` (47 GLBs, strict) |
|---|---:|---:|---:|---:|---:|
| v0.5.0 baseline `[#4, #22]` | `53/72` (`18` unsup, `1` inv) | `52/72` (`19` unsup, `1` inv) | — | — | `27/47` |
| **v1.0.0 default** (`draco` ON, `ktx2` OFF) | **`65/72`** (`4` unsup, `3` inv, `0` fail) | **`64/72`** (`4` unsup, `3` inv, `1` fail) | **`67/72`** (`4` unsup, `1` inv, `0` fail) | **`66/72`** (`4` unsup, `1` inv, `1` fail) | **`40/47`** (`7` err) |
| **v1.0.0 `draco + ktx2`** | **`68/72`** (`1` unsup, `3` inv, `0` fail) | **`67/72`** (`1` unsup, `3` inv, `1` fail) | **`70/72`** (`1` unsup, `1` inv, `0` fail) | **`69/72`** (`1` unsup, `1` inv, `1` fail) | **`43/47`** (`4` err) |

Zero crashes on all rejected inputs. Remaining non-OK items under `draco + ktx2`:
- `AVIFTest/forest_house.glb`: `EXT_texture_avif` (unsupported; no pure-Rust zero-`unsafe` AV1 decoder)
- `ShadowmappableMesh.glb`: literal `NaN` in `NORMAL` accessor (correctly rejected as invalid)
- `LittlestTokyo.glb`, `PrimaryIonDrive.glb`: duplicate adjacent animation timestamps (strict rejection; pass with `allow_duplicate_key_times = true`)
- `windmill_2/windmill.obj` (`--exercise` only): `windmill_diffuse.tga` truncated by `431` B (`12,582,499` vs expected `12,582,930` B)

## 4. Five-Trial Alternating-Order Paired Benchmarks (`Three.js 0.187.0` vs `Tria.rs v1.0.0` WASM)

Run via `batch_sweep_bench.mjs --mode pair --min-ms 300 --expose-gc` on Node `v24.14.0` using `packages/tria-web/bench_runner.mjs` (`tria_wasm_bg.wasm` `527,364` B, `+simd128`). Qualification rule: median speedup `>= 1.05×` AND `>= 4/5` wins. Full samples: [v1_paired_bench.json](evidence/v1_paired_bench.json).

| Workload | Three.js JS median [min..max] | Tria.rs WASM median [min..max] | Median Speedup | Wins | Qualifies |
|---|---:|---:|---:|---:|---|
| `scene_traversal_10k_flat` | `0.676 ms` `[0.547..0.994]` | `0.535 ms` `[0.504..0.664]` | **`1.34×`** | **5/5** | **YES** |
| `scene_traversal_10k_hier` (depth 4) | `1.690 ms` `[1.256..2.233]` | `0.895 ms` `[0.819..1.038]` | **`1.84×`** | **5/5** | **YES** |
| `instance_updates_10k` | `0.571 ms` `[0.478..0.611]` | `0.314 ms` `[0.244..0.335]` | **`1.94×`** | **5/5** | **YES** |
| `particle_step_100k` | `0.551 ms` `[0.257..0.718]` | `0.506 ms` `[0.243..0.748]` | `1.06×` | `3/5` | NO (subnormal drag variance) |
| `curve_1d_600_sweep` (batch `1..600`) | `14.7–23.6 ns/item` | `36.6–262.2 ns/item` | `0.08×–0.50×` | `0/5` | NO (`recommended_size = null`) |
| `cubic_bezier3d_600` | `4.195 ns/item` `[4.076..4.513]` | `65.803 ns/item` `[56.755..66.204]` | `0.068×` | `0/5` | NO |

**Why small-kernel batches lose across JS↔WASM:** The harness packs fresh `Float64Array` input buffers in JS on every pass before crossing the WASM boundary (`600 × 13 = 7,800` doubles for `cubic_bezier3d_600`). V8 JIT executes pure JS math inline with zero copy overhead, so WASM wins decisively when state lives persistently inside Rust linear memory (`scene_traversal_10k_*`, `instance_updates_10k`), and loses on per-pass JS-to-WASM packed micro-evaluations.

## 5. Native Rust Release Benchmarks (`rustc 1.97.1 --release`)

Measured outside JS/WASM boundary overhead (5 trials, Intel Core Ultra 9 275HX):

| Workload | Median | Range `[min..max]` | Note |
|---|---:|---:|---|
| `scene_traversal_10k_flat` | **`0.2507 ms`** | `[0.2250..0.2814]` | `2.70×` faster than Three.js JS median (`0.676 ms`) |
| `scene_traversal_10k_hier` | **`0.6320 ms`** | `[0.5601..0.6507]` | `2.67×` faster than Three.js JS median (`1.690 ms`) |
| `instance_updates_10k` | **`0.0414 ms`** | `[0.0410..0.0441]` | `13.8×` faster than Three.js JS median (`0.571 ms`, zero memcpy) |
| `particle_step_100k` (`ParticleSystem::step`) | `1.8915 ms` | `[1.8623..1.9119]` | Full RNG respawn, lifetime, color, & force fields (heavier workload than WASM/JS SoA loop) |
| `physics_20box_step` (6-DOF stack + ground) | **`0.0609 ms/step`** | `[0.0594..0.0677]` | Deterministic OBB SAT + sequential impulse solver |
