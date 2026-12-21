# Tria.rs

**1.0.0** · Rust 2024 · MIT or Apache-2.0 · [Türkçe başlangıç](BASLA.md)

Tria is an 18-crate pure-Rust 3D engine and renderer with zero first-party `unsafe` code (`forbid(unsafe_code)` across all 19 manifests). It builds editable scenes and extracts owned frames for a deterministic CPU reference rasterizer, a native `wgpu` renderer (Vulkan/DX12/Metal), or a browser WebGPU canvas, alongside built-in CSM shadows, Clustered Forward+ PBR, split-sum IBL, 3D Gaussian Splatting, rigid-body physics, particles, spatial audio, QEM LOD, and a typed WGSL shader graph. The Rust API has no JavaScript runtime dependency.

![The original Atlas sample running in Studio](docs/evidence/images/studio.png)

Build or open **dist/Tria-Studio.html** to run the offline 10-scene Rust/WASM Studio (glTF PBR Gallery, Physical PBR Matrix, 4-Cascade CSM, Clustered Forward+ 64 Lights, GPU Skinning/Morph/IK, 6-DOF Physics Sandbox, 3D Gaussian Splatting, Live Shader Graph, Deterministic Particles, and SDF/fBm Terrain + QEM LOD + Octree). It loads local `.glb`/`.gltf`/`.obj`/`.ply` models and exports PNGs and canonical JSON scenes with zero external requests.

## Use the API

The source distribution supports path dependencies. For a project beside the extracted folder, add the following to its manifest.

```toml
[dependencies]
tria = { path = "../tria-rs/crates/tria" }
# Add this when creating a device or surface.
tria-wgpu = { path = "../tria-rs/crates/tria-wgpu" }
```

The default facade enables asset loading. Use `default-features = false` on `tria` to keep only the standard-library-based foundation and renderer. The graphics backend has its own manifest. Path dependencies resolve using the consuming application's Cargo config. To build an external app without registry access, point its Cargo source replacement at the absolute path to the bundled vendor directory.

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
    let frame = stage.frame(camera.view_projection_matrix()?, eye)?;
    let mut image = SoftwareFramebuffer::new(512, 512).ok_or("bad dimensions")?;
    image.render(&frame)?;
    image.write_ppm("copper.ppm")?;
    let hit = frame.picker()?.pick(camera.ray_from_ndc(0.0, 0.0)?);
    assert_eq!(hit.map(|h| h.node), Some(id));
    Ok(())
}
```

Use `Imported::glb(&bytes)?` to create a stage from a binary glTF file. The following path samples a clip from its rest geometry on each call. It preserves the previous frame on success and rolls back scene transforms if deformation fails.

```rust
use tria::prelude::*;

fn pose(model: &mut Imported, seconds: f32) -> Result<(), tria::ImportError> {
    if model.motion.clips().len() != 0 {
        model.motion.sample(&mut model.stage, 0, seconds, Playback::Repeat)?;
    }
    Ok(())
}
```

## Run examples

From the project root with the pinned Rust toolchain, use the following commands. Append `--offline` to the Cargo options when working with the vendored distribution.

```sh
cargo run --locked --release -p tria --example atlas -- atlas.ppm
cargo run --locked -p tria-animation --example skinned_strip
cargo run --locked -p tria-assets --example inspect_asset -- crates/tria-assets/fixtures/gallery.glb --exercise
cargo run --locked --manifest-path crates/tria-wgpu/Cargo.toml --features demo --example offscreen -- scene.ppm
cargo run --locked --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
cargo run --locked --manifest-path apps/studio/Cargo.toml --release --example capture -- captures
```

The final command renders all three comparison scenes, checks image agreement and writes CPU and GPU PNGs. The fourth Studio scene is covered by the motion and Studio tests. For camera, shadow and surface configuration see [the backend guide](crates/tria-wgpu/README.md).

## Build and verify

Python utilities require Python 3.11+. Studio's build uses the matching wasm-bindgen **CLI**. Install build tools outside any directory that replaces the Cargo registry with vendored dependencies. The distribution bundles the Wasm application and its library dependencies. Install the CLI separately only to rebuild the application.

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
python3 scripts/studio.py
python3 scripts/check.py --adapter --window
python3 scripts/consumer.py
```

Omit `--window` on a headless host and `--adapter` if there is no GPU or Vulkan software driver. A root `cargo test --workspace` exercises eight packages. The GPU and Studio manifests are independent workspaces. The check script covers all three. For the viewer test install Playwright, its Chromium browser or set `CHROME_BIN`, then run `node scripts/browser-smoke.cjs`. CI includes the exact commands. Software adapter flags in the tests apply only to disposable browser profiles.

## Evidence and scope

- [Validation report](docs/VALIDATION_REPORT.md) and [measurement protocol](docs/BENCHMARK_PROTOCOL.md)
- [Three.js v1 Benchmark Report](docs/THREEJS_V1_BENCHMARK_REPORT.md) and [v2.0 Expansion Plan](docs/V2_EXPANSION_PLAN.md)
- [Three.js coverage matrix](docs/THREEJS_REFERENCE.md) and [numerical comparisons](docs/NUMERICAL_VALIDATION.md)
- [Scene editing, animation and picking](docs/SCENE_AND_ANIMATION.md)
- [Asset loading and limits](docs/ASSETS.md) and [corpus outcomes](docs/ASSET_CORPUS.md)
- [Architecture](docs/ARCHITECTURE.md), [decisions](docs/decisions), [release boundaries](docs/ROADMAP.md) and [contribution guide](CONTRIBUTING.md)

Tria is distributed as source and a locally runnable Studio build. The public API can still change. The comparison matrix records unsupported capabilities. No package publication or remote CI run is implied by this archive.

Original Tria code and generated fixtures are available under either [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE). Dependencies retain their own terms. See the [registry inventory](docs/DEPENDENCIES.csv) and [Studio notices](docs/STUDIO-LICENSES.txt). The Three.js reference archive is an external test input.
