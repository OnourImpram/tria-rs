# Tria.rs

[![CI](https://github.com/OnourImpram/tria-rs/actions/workflows/ci.yml/badge.svg)](https://github.com/OnourImpram/tria-rs/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live%20Studio%20Demo-GitHub%20Pages-e89b2c)](https://onourimpram.github.io/tria-rs/)
![Rust 2024](https://img.shields.io/badge/Rust-2024%20Edition-orange)
![Unsafe Free](https://img.shields.io/badge/first--party%20unsafe-0%20(forbid)-brightgreen)
![License](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue)

**1.0.0** · Pure-Rust 3D Engine & WebGPU / WebGL2 / CPU Renderer · [Live Studio Demo](https://onourimpram.github.io/tria-rs/) ([WebGL2 Tier 1](https://onourimpram.github.io/tria-rs/#webgl2) · [CPU/WASM Tier 2](https://onourimpram.github.io/tria-rs/#cpu)) · [Türkçe başlangıç](BASLA.md)

Tria.rs is a 19-crate pure-Rust 3D engine, asset pipeline, and multi-tier renderer with zero first-party `unsafe` code (`forbid(unsafe_code)` across all 21 manifests). Authoring scenes are decoupled from immutable owned `Frame` snapshots that render identically on native GPUs (Vulkan, DX12, Metal), browser **WebGPU** (Tier 0), browser **WebGL2 / GLES 3.00** (Tier 1), and a built-in deterministic **CPU reference rasterizer** (Tier 2).

![Tria.rs PBR, 4-Cascade CSM, Split-Sum IBL, and HDR Bloom](docs/evidence/images/v1_pbr_csm_ibl_bloom.png)

## Visual Showcase

| Live Shader Graph, 3D Gaussian Splatting & Particles | CPU vs RTX 5080 Vulkan/DX12 Parity (`PSNR 60.79 dB`) |
|---|---|
| ![Tria.rs Shader Graph, 3DGS, and Particles](docs/evidence/images/v1_shaders_splats_particles.png) | ![Tria.rs CPU vs GPU Parity](docs/evidence/images/v1_cpu_gpu_parity.png) |

![Tria Studio offline 10-scene Rust/WASM application](docs/evidence/images/studio.png)

## 3-Tier Rendering Architecture

| Tier | Backends | Transport & Lighting | Verified Parity |
|---|---|---|---|
| **Tier 0 (`WebGpuFull`)** | Vulkan, DX12, Metal, Browser WebGPU | SSBO Clustered Forward+ (`64` to `128+` lights), 4-cascade CSM, SH9 + 6-face GGX specular cubemap IBL, multi-mip `R32Float` Hi-Z Depth Pyramid + SSR, 3D compute Volumetric Froxel Fog, `Rg16Float` Velocity + YCoCg Variance-Clipped TAA (`PersistentPingPong`), hardware BC7/ETC2/ASTC passthrough, 4× MSAA, depth SSAO, Bloom, ACES/AgX/Reinhard, FXAA | Reference GPU tier (`4× MSAA` & `1×`) |
| **Tier 1 (`WebGl2Downlevel`)** | Browser WebGL2 (`GLES 3.00`), Downlevel GL | Single-source WGSL composer (`0` SSBOs, `<= 12` fragment textures, `<= 3` UBOs/stage), shared 6-face GGX cubemap IBL, 2D-wrapped `Rgba32Float` `textureLoad` data tables (`width <= 2048`), byte-offset instance slicing (`first_instance = 0`), automatic `Rgba16Float` / `Rgba8Unorm` negotiation, graceful `Fog::Exp2` fallback for volumetric fog | **Bit-exact `MAE = 0.0000`, `PSNR = 99.00 dB`** vs Tier 0 (`1×` matched, 64-light CSM+IBL+Bloom+FXAA) |
| **Tier 2 (`SoftwareFramebuffer`)** | Pure-Rust CPU (Native & WASM) | Deterministic zero-dependency CPU rasterizer & raycast picker | **`PSNR = 60.79 dB`, `SSIM = 1.0000`** vs RTX 5080 Vulkan & DX12 |

In the browser, `apps/studio` cascades cleanly across **`WebGPU -> WebGL2 -> CPU/WASM`** using pristine `<canvas>` cloning (preventing `getContext("webgpu")` poisoning) with `webglcontextlost` / `webglcontextrestored` lifecycle recovery.

## Built-In Subsystems & Verified Benchmarks vs Three.js `0.187.0` (`188dev`)

Full protocol, raw JSON samples, and caveats live in [docs/THREEJS_V1_BENCHMARK_REPORT.md](docs/THREEJS_V1_BENCHMARK_REPORT.md).

| Area | Tria.rs Measurement | Notes |
|---|---|---|
| **Memory safety** | `0` first-party `unsafe` blocks | `forbid(unsafe_code)` across all 21 Cargo manifests |
| **Math & curve oracle parity** | `Mat4`, `Quat`, `Euler`, `CubicBezier`, `CatmullRom` (`615/615` incl. `tension`), `PerspectiveCamera`, `Scene 10k` | Differential vectors verified against Three.js `three.core.js` (`<= 5.4e-6`) |
| **Asset & format pipeline** | `65/72` default (`draco`), **`68/72`** strict / **`70/72`** lenient (`draco+ktx2`) + `.exr`, `EXT_texture_avif`, `KTX2` BC7/ETC2/ASTC GPU passthrough, `tria-text` (`skrifa` 3D typography, `0` `ttf-parser`) | `.glb`, `.gltf`, `.obj`, 3DGS `.ply`, Radiance `.hdr`, OpenEXR `.exr`, `.ttf`/`.otf` 3D extrusion |
| **10k scene traversal (hier, depth 4)** | **`1.84×` faster** in WASM (`0.895 ms` vs `1.690 ms`), **`2.67×`** native (`0.632 ms`) | 5/5 alternating-order paired wins (`Node v24`, `+simd128`) |
| **10k instance matrix updates** | **`1.94×` faster** in WASM (`0.314 ms` vs `0.571 ms`), **`13.8×`** native (`0.041 ms`) | 5/5 paired wins; state lives in linear memory (small JS-packed curve batches remain faster in V8 JS) |
| **6-DOF rigid-body physics & 10-min soak** | Built-in `tria-physics` (`0.061 ms/step` 20-box stack); 36,000-frame `showcase-game` soak in `0.653 s` (`p99 = 22.4 µs`) | 15-axis OBB SAT, spheres, capsules, kinematic platforms, sensors, raycast; zero NaNs/panics |
| **Rendering & world stack** | `tria-shadows`, `tria-shader` (DAG to WGSL + RFC 8259 JSON + safe SVG node editor), `tria-splats` (3DGS EWA), `tria-lod` (QEM + Octree), `tria-particles` (up to `1M` stress cap), `tria-audio` (3D spatial + WebAudio `AudioWorklet`), `tria-text`, `tria-animation` (GPU skin/morph/IK) | Wired end-to-end and enforced by `scripts/wiring_gate.py` |
| **Editor core** | `tria-extras`: `TransformGizmo` (Translate/Rotate/Scale, grazing guards, shear-free orthonormal parent basis, physics lock) + Tombstone `EditHistory` Undo/Redo + XSS-free SVG Shader Node Editor | Live in `apps/studio` (`2.79 MiB` self-contained HTML vs `8.0 MiB` cap; `G`/`E`/`S` gizmo, `X` World/Local, `Ctrl+Z`/`Ctrl+Y` undo/redo, `Delete` soft-delete, WebAudio toggle) |
| **Cross-platform CI matrix** | Linux (`ubuntu-24.04`), Windows (`windows-latest`), macOS/iOS (`macos-latest`) | **6/6 green**: Vulkan `llvmpipe`, DX12 WARP, Metal, `aarch64-apple-ios` / sim, Chromium WebGPU & ANGLE WebGL2, Firefox WebGL2, Apple WebKit WebGPU & WebGL2 |

## Check and render a scene from the command line

```sh
cargo run -p tria -- new > scene.json
cargo run -p tria -- render scene.json scene.png --size 1280x720
```

No GPU, window or script is needed. The report says what the camera sees and names likely mistakes. Coding agents find a tested guide in [AGENTS.md](AGENTS.md).

## Quick Start (Rust API)

Add `tria` (and `tria-wgpu` when targeting GPU/surfaces) as path dependencies:

```toml
[dependencies]
tria = { path = "../tria-rs/crates/tria" }
tria-wgpu = { path = "../tria-rs/crates/tria-wgpu" }
```

Use `default-features = false` on `tria` for a lean stdlib-only core without asset decoders.

```rust
use tria::prelude::*;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut stage = Stage::default();
    let id = stage.scene.add_root(Node::new("Copper"))?;
    let shape = stage.meshes.insert(MeshData::uv_sphere(1.0, 48, 24)?);
    let paint = stage.materials.insert(Material {
        base_color: [0.8, 0.28, 0.08, 1.0],
        metallic: 0.7,
        roughness: 0.32,
        ..Default::default()
    });
    stage.attach(id, shape, paint)?;
    let eye = Vec3::Z * 4.0;
    let camera = PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 1.0, 1.0, 0.1, 100.0)?;
    let (view, projection) = (camera.view_matrix()?, camera.projection_matrix()?);
    let frame = stage.extract_with_camera(view, projection, eye, true)?;
    let mut image = SoftwareFramebuffer::new(512, 512).ok_or("bad dimensions")?;
    image.render(&frame)?;
    image.write_ppm("copper.ppm")?;
    let hit = frame.picker()?.pick(camera.ray_from_ndc(0.0, 0.0)?);
    assert_eq!(hit.map(|h| h.node), Some(id));
    Ok(())
}
```

For fixed-timestep games, implement `tria::app::GameLoop` and drive it with `LoopRunner`:

```rust
use tria::prelude::*;
```

See the complete playable vertical slice in [apps/showcase-game/src/lib.rs](apps/showcase-game/src/lib.rs) (3D Marble Obstacle Course with kinematic moving bridge, capsule bumpers, coin/checkpoint/goal sensor triggers, particle trails, and 3D spatial audio).

## Run Examples, Studio & Showcase Game

```sh
# Core CPU & asset examples
cargo run --locked --release -p tria --example atlas -- atlas.ppm
cargo run --locked -p tria-animation --example skinned_strip
cargo run --locked -p tria-assets --example inspect_asset -- crates/tria-assets/fixtures/gallery.glb --exercise

# GPU offscreen render, live window viewer, and CPU/GPU parity capture
cargo run --locked --manifest-path crates/tria-wgpu/Cargo.toml --features demo --example offscreen -- scene.ppm
cargo run --locked --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
cargo run --locked --manifest-path apps/studio/Cargo.toml --release --example capture -- captures

# Playable 3D Marble Obstacle Course vertical slice (10-minute 36,000-frame 60 FPS soak + CLI render)
cargo run --locked --release --manifest-path apps/showcase-game/Cargo.toml -- --soak-seconds 600 --out marble.ppm

# Build self-contained offline Studio (WebGPU + WebGL2 + CPU/WASM)
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
python3 scripts/studio.py
```

Open `dist/Tria-Studio.html` in any modern browser (append `#webgl2` to test the Tier 1 WebGL2 / GLES 3.00 pipeline directly, or `#cpu` for the Rust/WASM CPU rasterizer).

### In JavaScript and TypeScript

[`packages/tria-web`](packages/tria-web/README.md) draws a scene on a canvas with WebGPU, or WebGL2 where there is no WebGPU:

```ts
import { GpuRenderer, initTria, TriaEngine } from "@tria-rs/web/gpu";

await initTria();
const engine = new TriaEngine(canvas.width, canvas.height);
engine.scene.addPrimitive("ball", "sphere", engine.materials.create({ baseColor: [0.9, 0.4, 0.2, 1] }));
const renderer = await GpuRenderer.create(canvas);
renderer.render(engine);
```

`python3 scripts/web_sources.py --build` rebuilds its two WebAssembly modules after a change in Rust, and without `--build` tells whether they are current.

## Verify Everything Locally

```sh
python3 scripts/check.py --group all --adapter --window
python3 scripts/wiring_gate.py
python3 scripts/test_wiring_gate.py
python3 scripts/consumer.py
```

Omit `--window` on a headless host and `--adapter` if no GPU or software Vulkan driver is installed. For end-to-end browser testing across WebGPU and WebGL2, run `node scripts/browser-smoke.cjs` (set `TRIA_HASH=#webgl2` or `TRIA_BROWSER=firefox|webkit`).

## Documentation & Evidence

- [v2.0 Expansion Plan](docs/V2_EXPANSION_PLAN.md) & [Wave 0 Naga WebGL2 Spike](docs/evidence/wave0_naga_webgl2_spike.md)
- [Three.js v1 Benchmark & Parity Report](docs/THREEJS_V1_BENCHMARK_REPORT.md)
- [Validation Report](docs/VALIDATION_REPORT.md) & [Measurement Protocol](docs/BENCHMARK_PROTOCOL.md)
- [Three.js Coverage Matrix](docs/THREEJS_REFERENCE.md) & [Numerical Comparisons](docs/NUMERICAL_VALIDATION.md)
- [Scene Editing, Animation & Picking](docs/SCENE_AND_ANIMATION.md)
- [Asset Loading & Limits](docs/ASSETS.md) & [Corpus Outcomes](docs/ASSET_CORPUS.md)
- [Architecture](docs/ARCHITECTURE.md), [Backend Guide](crates/tria-wgpu/README.md), [Decisions](docs/decisions), [Roadmap](docs/ROADMAP.md), and [Contributing](CONTRIBUTING.md)

## License

Original Tria.rs code and generated fixtures are dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE). Third-party dependencies retain their respective licenses; see [docs/DEPENDENCIES.csv](docs/DEPENDENCIES.csv) and [docs/STUDIO-LICENSES.txt](docs/STUDIO-LICENSES.txt).
