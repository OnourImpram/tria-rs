# Tria.rs

[![CI](https://github.com/OnourImpram/tria-rs/actions/workflows/ci.yml/badge.svg)](https://github.com/OnourImpram/tria-rs/actions/workflows/ci.yml)
![Rust 2024](https://img.shields.io/badge/Rust-2024%20Edition-orange)
![License](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue)

Tria.rs is a 3D engine in safe Rust for native programs, the browser and servers without a GPU. [Engine showcase](https://onourimpram.github.io/tria-rs/) · [Live Studio](https://onourimpram.github.io/tria-rs/studio/) · [Changelog](CHANGELOG.md) · [Türkçe](BASLA.md)

You build a `Stage` with nodes, meshes, materials and lights, and take a `Frame` from it. A frame is a snapshot that does not change. The CPU renderer and the GPU renderer read the same frame, so you can test a scene without a GPU and then draw it with one. All crates of the project forbid `unsafe` code. Their dependencies may use it.

![Materials, cascaded shadows, environment light and bloom, drawn by version 1.0.0](docs/evidence/images/v1_pbr_csm_ibl_bloom.png)

## Run it

**Without a GPU.** This writes a scene file, lists what the camera sees and draws a picture:

```sh
cargo run -p tria -- new > scene.json
cargo run -p tria -- check scene.json
cargo run -p tria -- render scene.json scene.png --size 1280x720
```

**In a window**, on Vulkan, Metal or DirectX 12:

```sh
cargo run --manifest-path crates/tria-wgpu/Cargo.toml --features window --example viewer
```

**In a browser**, with WebGPU, or WebGL2 where there is no WebGPU. The [web package](packages/tria-web/README.md) has a complete page and three.js code next to its Tria.rs form:

```ts
import { GpuRenderer, initTria, TriaEngine } from "@tria-rs/web/gpu";

await initTria();
const engine = new TriaEngine(canvas.width, canvas.height);
engine.scene.addPrimitive("ball", "sphere", engine.materials.create({ baseColor: [0.9, 0.4, 0.2, 1] }));
const renderer = await GpuRenderer.create(canvas);
renderer.render(engine);
```

**Your first local GLB.** [Install a verified local package, render a known fixture, then preview your own model](docs/FIRST_LOCAL_GLB.md). The CPU recipe needs no browser, GPU or public npm registry.

**Work with geometry and scene data.** [World-width lines and sprites](docs/WORLD_SPRITE_SUBVIEWS.md), [off-center impulses](docs/OFF_CENTER_IMPULSE_RELIABILITY.md), and [PLY import](docs/ASSETS.md) describe the supported native paths and their limits. In the [asset-capable Web SDK](packages/tria-web/README.md#manual-model-morph-weights), a loaded model exposes checked current morph-weight snapshots and edits for supported nodes. Studio's JSON export reports the scene elements it cannot represent, rather than silently presenting a partial snapshot as lossless.

**Same scene, two paths.** [Run the deterministic CPU/WebGPU example](docs/SAME_SCENE.md) to render shared cubes at the same physical resolution, with actual image controls and queue-fenced browser measurement. A pinned Three.js comparator is optional and explicitly unmeasured unless supplied and verified.

**Compare and learn.** [Measured Three.js r188 comparison](docs/R44_SCOPED_COMPARISON.md) reports the accepted software-WebGPU workload, including where the reference is faster. [Two executable CPU Studio recipes](docs/STUDIO_SCENE_RECIPES.md) show how to reproduce material and physics examples.

**By an AI agent.** `tria mcp` serves the scene tools over the Model Context Protocol: read the schema, check a scene, render it to a PNG, export a GLB. [AGENTS.md](AGENTS.md) is the guide for agents, and its examples are tests.

## Use it from Rust

The declared minimum Rust version is 1.88. See [dependency reproducibility](docs/DEPENDENCY_REPRODUCIBILITY.md) for the tested toolchains and scope. Take the crates from a copy of this repository:

```toml
[dependencies]
tria = { path = "../tria-rs/crates/tria" }
tria-wgpu = { path = "../tria-rs/crates/tria-wgpu" } # only for the GPU
```

With `default-features = false`, `tria` needs nothing but the standard library, and has no glTF import, physics, text or shader graph.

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

The [GPU guide](crates/tria-wgpu/README.md) shows how the same `frame` goes to a window, a texture or an image.

[Render independent CPU camera panels into one framebuffer](docs/CPU_RENDER_VIEWPORT.md) with explicit top-left rectangles that replace local color and depth while preserving every outside pixel.

[Compose contained native GPU display viewports](docs/GPU_DISPLAY_VIEWPORT.md) and [apply bounded native CPU world section volumes](docs/CPU_WORLD_CLIPPING.md). For static mesh inspection, [query ordered object-space triangle contacts](docs/ORDERED_OBJECT_SPACE_TRIANGLE_RAY_CONTACTS.md) directly or through a BVH.

[Render invisible native CPU depth-only occluders](docs/CPU_DEPTH_ONLY_DRAWS.md), or [bind an independent native GPU green opacity map](docs/GPU_OPACITY_MASKS.md) to eligible MASK draws. Both are explicit, bounded render operations, not global material mutations.

[Accumulate bounded native CPU additive mesh draws](docs/CPU_ADDITIVE_MESH_BLENDING.md), [render native GPU depth-only occluders](docs/GPU_DEPTH_ONLY_DRAWS.md), or [query raw indexed point pixels](docs/RAW_POINT_PICKING.md) without treating the query as visible-owner compositing. [UV-chart tangents](docs/UV_CHART_TANGENT_GENERATION.md) describe the recovery of reliably represented small atlas charts; [native PCD import](docs/ASSETS.md#native-ordinary-pcd-point-cloud-import) describes its bounded local point-cloud contract. Studio exposes native Translate, Rotate and Scale gizmo controls, including the effective Local axes required for Scale.

[Native scalar height bump maps](docs/CPU_BUMP_MAPS.md), [strict planar polygon crossings](docs/POLYGON_BOUNDARY_VALIDATION.md), [native full-tier material uploads](docs/GPU_MATERIAL_TABLE.md), and bounded [DDS DXT5/BC3 decoding](docs/ASSETS.md) describe separate rendering and asset scopes. Both [Web entries](packages/tria-web/README.md) can read owned stored geometry attributes within a byte cap. Studio reports advanced post-effect requests separately from effective support on the last completed frame; CPU and WebGL2 limitations are explicit.

[Native CPU normalized depth offsets](docs/CPU_DEPTH_OFFSETS.md), [sampled tube frame recovery](docs/SAMPLED_TUBE_TRANSPORT.md), [native single-batch splat preparation](docs/MIXED_SPLAT_DEPTH_ORDER.md) and bounded [compressed PCD](docs/ASSETS.md#native-ordinary-pcd-point-cloud-import) are separate scoped improvements. Both [Web entries](packages/tria-web/README.md) expose owned decoded texture rectangle edits within a resident-byte cap, without a GPU subimage-upload claim. Studio supports one explicit undoable local translation for eligible selected static local GLB nodes.

[Independent native CPU environment yaw](docs/CPU_ENVIRONMENT_YAW.md) separates HDR panorama and IBL orientation, and [world ray-point residual recovery](docs/WIDENED_OBJECT_SPACE_RAY_HITS.md) preserves nearest-hit ordering and public distance. [Native GPU point-shadow batch face admission](docs/GPU_POINT_SHADOW_FACE_BATCHES.md) conservatively skips proven outside groups: the pinned software-Vulkan regression retained 96 complete images byte-for-byte, with indexed shadow submissions reduced from 5,358 to 966 across its cases, not a physical GPU, frame-time or VRAM measurement. Both [Web entries](packages/tria-web/README.md) expose `camera.fromScreen` for physical pixels and explicit clip depth, plus bounded owned local binary STL export. Studio can frame an eligible selected static local GLB mesh and return to the previous view without changing the scene or edit history.

[Explicit native CPU object-space normal maps](docs/CPU_OBJECT_NORMAL_MAPS.md) use bounded independent UV/chart sampling and the represented inverse transpose. Native [path-extrusion section transport](docs/THREEJS_REFERENCE.md) retains initial-up and degenerate fallback policy while correcting represented asymmetric turns. The native GPU raw splat path converts stored XYZW rotations to its scalar-first math convention. The paired software-Vulkan fixture observes 30 targeted changes with 84 primary and 79 adjacent buffers retained exactly on the same host; the first cross-host historical anchor comparison remains a recorded failure, not a generic pixel-parity or physical-GPU claim. Both [Web entries](packages/tria-web/README.md) expose authored local/world normal conversion and bounded caller-owned PCD point geometry import. Studio supports one explicit undoable name edit for eligible selected visible nodes in supported static local GLB scenes, retaining duplicate-name identity and scene content.

[Borrowed native CPU clearcoat maps](docs/CPU_CLEARCOAT_MAPS.md), [native GPU straight-alpha additive blending](docs/GPU_ADDITIVE_MESH_BLENDING.md), and [represented spherical ray entry recovery](docs/PHYSICS_ORDERED_RAYCAST.md) expose bounded, explicit contracts. Both [Web entries](packages/tria-web/README.md) provide owned active camera view matrices for full/cropped physical viewports and bounded current-mesh OBJ export. Studio finds a node by name and moves keyboard/touch focus to the existing row without filtering, selecting or editing the scene.

[Native CPU dielectric specular maps](docs/CPU_SPECULAR_MAPS.md), [native GPU environment-lighting yaw](docs/GPU_ENVIRONMENT_LIGHTING_YAW.md) and [exact represented translated convex grids](docs/CONVEX_HULL_TRANSLATED_GRID.md) have independent, bounded contracts. Native OBJ import rejects proper projected polygon crossings before triangulation. Both [Web entries](packages/tria-web/README.md#source-triangle-vertices-and-posed-barycentric-weights) expose original indexed triangle vertices and posed barycentric weights for an owned geometric draw-hit query. [Studio](docs/STUDIO_GIZMO_POINTER_CANCEL.md) protects the initiating pointer's transform drag and restores the drag-start transform on supported cancellation without changing edit history.

[Native CPU sheen roughness and color maps](docs/CPU_SHEEN_MAPS.md), [native sampled opaque depth capture](docs/GPU_OPAQUE_DEPTH_CAPTURE.md), and [exact represented closest-surface zero membership](docs/LOCAL_CLOSEST_SURFACE_POINT.md) provide bounded explicit contracts. Native image import supports the admitted grayscale TGA profile with an independent alpha channel. Both [Web entries](packages/tria-web/README.md) expose owned geometric closest-surface results; [Studio](docs/STUDIO_LOCAL_IBL_RESTORE.md) can restore the original lighting after local HDR replacement without changing scene edit history.

[Borrowed native CPU anisotropy maps](docs/CPU_ANISOTROPY_MAPS.md), [bounded native BMP24 import](docs/ASSETS.md), and [certified represented smooth-normal residuals](docs/RECOMPUTED_SMOOTH_NORMALS.md) extend independent material, asset and geometry scopes. Native Full GPU rendering can skip an unchanged complete cluster-index upload using a bounded host mirror, without a physical GPU performance claim. The asset-capable [Web model API](packages/tria-web/README.md#retained-model-animation-actions) exposes retained animation actions, including outgoing fades. [Studio local visibility](docs/STUDIO_LOCAL_VISIBILITY.md) hides or shows an eligible authored node without detaching it, editing its descendants or losing the selected identity.

[Native CPU clearcoat-layer normal maps](docs/CPU_CLEARCOAT_NORMAL_MAPS.md), [bounded native BC1 decoding](docs/ASSETS.md), and certified recovery of previously unresolved finite homogeneous point conversions extend independent material, asset and math scopes. [Native GPU Full4 minimum-sample depth capture](docs/GPU_OPAQUE_DEPTH_CAPTURE.md) is explicitly separate from ordinary color resolve; the existing Full1 route remains unchanged. Both [Web SDK entries](packages/tria-web/README.md) can regenerate stored base tangents within a caller-supplied payload cap. Studio supports scene-local imported clip preview policies without seeking or editing history.


[Borrowed native CPU iridescence factor maps](docs/CPU_IRIDESCENCE_MAPS.md) independently sample strength R and thickness G with explicit charts; the existing scalar lobe is retained. Native GPU Full material rendering can explicitly sample packed linear RG clearcoat factors under the admitted draw, texture and target limits. A narrowly certified quaternion rotation retry handles selected finite represented results when the ordinary arithmetic was unresolved. Both [Web SDK entries](packages/tria-web/README.md) expose bounded local binary PCD export and owned authored hierarchy visibility snapshots. Studio supports explicit undoable positive local scale for eligible selected static local GLB nodes, rejecting nonfinite or noninvertible subtree transforms before editing. These are scoped contracts, not universal Three.js parity.

Round 90 extends these explicit scopes with native CPU absorption of captured screen transmission, exceptional represented finite bounding-sphere arithmetic, tightly packed native DDS BGR24/BGRA32 decoding, owned stored texture metadata on both Web entries, native Full GPU specular intensity/color maps, and one undoable authored local rotation in Studio. See the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) for precise admission and validation boundaries.

Round 95 adds [explicit native CPU view-depth fog](docs/CPU_VIEW_DEPTH_FOG.md), conservative finite uniform Catmull–Rom recovery, bounded ASCII XYZ point import, owned selected vertex-attribute ranges in both Web entries, native Full GPU anisotropy maps, and explicit Studio restoration of imported local transforms. See the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) for the precise profiles, limitations and evidence.

Round 96 adds [explicit native CPU indexed face flat shading](docs/CPU_FLAT_SHADING.md), certified exceptional finite force/torque accumulation, bounded local legacy VTK triangle import, owned reverse resource-use snapshots in both Web entries, explicit native GPU view-depth fog, and Studio local-import Retry/Dismiss controls. Each feature has a bounded supported scope; see the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) for details.

Round 99 adds [conservative CPU local-light candidate lists](docs/CPU_LOCAL_LIGHT_LISTS.md), [native nearest-surface bound pruning](docs/LOCAL_CLOSEST_SURFACE_POINT.md), [native Full1/Full4 vertex displacement](crates/tria-wgpu/README.md#explicit-native-vertex-displacement-maps), bounded static branch GLB export and owned authored hierarchy snapshots on both Web SDK entries, and [Studio local textured glTF import](docs/STUDIO_LOCAL_TEXTURED_GLTF.md). Each is a bounded tested contract. Operation counts are not timing or physical GPU results; see the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md).

Round 98 focuses on concrete scene workflows and unnecessary rendering work. The explicit [native CPU static frustum path](docs/CPU_STATIC_FRUSTUM_CULLING.md) can avoid preparing dense, provably off-screen static draws without changing the retained render path. Native Full1/Full4 [world-space clip volumes](crates/tria-wgpu/README.md#explicit-native-world-space-section-volumes) keep the intersection or union of bounded half-spaces; the collider importer recovers selected exceptional finite face normals. Native and asset-capable Web glTF import can select an authored scene ordinal, both CPU-capable Web entries can atomically author a checked world transform, and Studio exposes readiness for the existing local static GLB export. Each is a bounded contract, not general Three.js API or performance equivalence; see the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md).

Round 97 adds [explicit native CPU punctual incident lighting](docs/CPU_PUNCTUAL_LIGHTING.md), conservative finite center-of-mass impulse recovery, bounded native single-model [MagicaVoxel VOX import](docs/ASSETS.md), [native Full1/Full4 indexed flat shading](crates/tria-wgpu/README.md#explicit-native-indexed-flat-shading), and Studio's read-only next Undo/Redo preview. Both Web SDK entries expose atomic single-node part-batch replacement and caller-owned VOX geometry import; their admitted contract-case evidence joins the original execution to the targeted README-only recovery without claiming a new full suite. See the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) for exact scopes and separate release gates.

Round 93 extends these scopes with [explicit native CPU vertex displacement snapshots](docs/CPU_DISPLACEMENT_MAPS.md), finite Mat4 composition recovery, bounded organized PCD import, stored RGBA range editing on both Web entries, separate native GPU indirect IBL visibility, and explicit Studio meshless group framing. The [feature matrix](docs/THREEJS_REFERENCE.md) distinguishes their supported profiles from general Three.js parity.

Round 92 develops independently scoped native CPU indirect-light occlusion, explicit native GPU diffuse roughness, finite Mat3 inverse recovery, bounded Magics STL export, authored Web part replacement, and Studio hierarchy disclosure. See the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) for their contracts and verified limits.

Round 91 adds [borrowed native CPU diffuse roughness](docs/CPU_DIFFUSE_ROUGHNESS.md), strict bounded ordinary PLY connectivity, certified finite native look-at recovery, owned authored Web part binding snapshots, explicit native Full1 GPU screen-transmission absorption, and undoable authored linear base RGB editing in Studio. These are separate scoped contracts; the [feature matrix](docs/THREEJS_REFERENCE.md) and [change history](CHANGELOG.md) describe the measured boundaries.

`LoopRunner` calls a game in fixed steps, whatever the frame rate is:

```rust
use tria::{physics::BodyId, prelude::*};

struct Falling {
    scene: BuiltScene,
    ball: NodeId,
    world: PhysicsWorld,
    body: BodyId,
}

impl GameLoop for Falling {
    fn fixed_update(&mut self, fixed_dt: f32, _input: &InputState) {
        self.world.step(fixed_dt);
    }

    fn render(&mut self, _alpha: f32, _width: u32, _height: u32) -> Result<Frame, AppError> {
        let body = self.world.body(self.body);
        if let (Some(body), Some(mut node)) = (body, self.scene.stage.scene.node_mut(self.ball)) {
            node.transform_mut().set_translation(body.position);
        }
        self.scene.frame()
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut builder = SceneBuilder::new().size(320, 180);
    let mesh = MeshData::uv_sphere(0.5, 32, 16)?;
    let ball = builder.add_mesh("ball", mesh, Material::default(), Transform::IDENTITY)?;
    let mut world = PhysicsWorld::new(Vec3::new(0.0, -9.81, 0.0));
    world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
    let body = world.add_body(RigidBody::dynamic_sphere(Vec3::Y * 3.0, 0.5, 1.0));
    let mut game = Falling { scene: builder.build()?, ball, world, body };

    let mut runner = LoopRunner::new(1.0 / 60.0);
    let input = InputState::default();
    for _ in 0..120 {
        let (_frame, _steps) = runner.step_frame(&mut game, 1.0 / 60.0, &input, 320, 180)?;
    }
    // Two seconds later the ball lies on the ground.
    let height = game.world.body(body).ok_or("no body")?.position.y;
    assert!((height - 0.5).abs() < 0.05);
    Ok(())
}
```

[apps/showcase-game](apps/showcase-game/src/lib.rs) is a complete small game: `cargo run --release --manifest-path apps/showcase-game/Cargo.toml -- --out marble.ppm`.

## What works today

| Area | |
|---|---|
| Materials | Metallic-roughness with five maps, clearcoat, sheen, iridescence, specular, anisotropy, toon, matcap, unlit, shader graphs that compile to WGSL |
| Light | Sun with up to four shadow cascades, any number of point, spot and directional lights, shadows for 4 spots and 2 points, rectangular area lights, HDR environments, fog, explicit bounded [CPU](docs/CPU_BAKED_LIGHTMAPS.md) and [full-tier native GPU](docs/GPU_BAKED_LIGHTMAPS.md) baked diffuse lightmaps |
| Image effects | Ambient occlusion, bloom, depth of field, camera motion blur, outlines, film grain, six tone maps with exposure, FXAA. On WebGPU and native GPUs also temporal smoothing, screen-space reflections, light shafts in fog and 4x MSAA |
| Geometry | Built-in shapes, shapes with holes, bevels, extrusion along curves, convex hulls, text from fonts, terrain, simplification, wide and dashed lines, sprites, particles, Gaussian splats ([bounded raw viewport footprint admission](docs/RAW_SPLAT_VIEWPORT_FOOTPRINT.md)); bounded native [world-metric closest-surface queries](docs/LOCAL_CLOSEST_SURFACE_POINT.md) on static indexed meshes |
| Files | Bounded glTF/GLB and OBJ import; STL, PLY, HDR, EXR, PNG, JPEG, WebP and TGA; optional native KTX2. GLB, OBJ, STL, PLY, PNG and native JSON export. [Supported extensions, limits and round-trip boundaries](docs/ASSETS.md) |
| Motion | Clips, blending, skins and morph targets on the CPU or GPU, inverse kinematics, springs |
| Physics and sound | Rigid bodies, joints, static triangle meshes, sensors, rays, and a 3D sound mixer that gives you samples to play |
| Tools | Orbit, trackball, arcball, fly and drag controls, a transform gizmo, undo, picking, `inspect` for a report of a scene in text |

Native [BlendTree1D distinct finite intervals](docs/BLEND_TREE_DISTINCT_INTERVALS.md) preserve authored interpolation keys and endpoint behavior.

The web package has scenes, models, materials, lights, mesh ray picking, geometric viewport pixel picking, nearest/linear texture filters, orbit controls and image effects. Native [prepared viewport picking](docs/PREPARED_PIXEL_PICKING.md) indexes a snapshot for repeated queries. Native [particle pixel coverage picking](docs/PARTICLE_PIXEL_PICKING.md) selects the locally covered billboard instance separately from mesh picking; it does not determine framebuffer ownership. Its physics includes ground, spheres, boxes, capsules, fixed triangle terrain, ray queries and ball, hinge and distance joints. Sound, simplification, drag controls and the gizmo are in Rust only. Bounded caller-owned simple TrueType text geometry is available on both Web entries; full native typography remains a separate API. Both CPU-capable Web SDK entries also accept bounded HDR lighting environments, expose explicit stage-wide draw-layer masks and checked local/world point conversion, and can export GLB snapshots through the [documented SDK APIs](packages/tria-web/README.md). This does not imply Web HDR background display or every native asset export feature.

## What three.js has and Tria.rs does not

three.js is older, larger and better tested on real devices, and it has far more examples. Use it if you need one of these:

- WebXR and headset support. Native Rust provides cube and off-axis stereo camera views, not automatic environment capture.
- Loaders for FBX, USD, COLLADA, 3MF, SVG and many more, and AVIF images.
- General refraction and authored optical volumes. Default `transmission` uses the environment approximation; explicit native [CPU](docs/CPU_SCREEN_REFRACTION.md) and [full single-sample HDR GPU](docs/WEBGPU_SCREEN_REFRACTION.md) smooth screen-space profiles support a bounded subset, not Web scene refraction, rough transmission or dispersion.
- Global illumination: `SSGINode`, light probe grids, scene/material-integrated light maps and baking tools. Explicit bounded native [CPU](docs/CPU_BAKED_LIGHTMAPS.md) and [full-tier GPU](docs/GPU_BAKED_LIGHTMAPS.md) baked diffuse bindings are available; they do not bake maps or add Web or GLB material fields.
- A shading language that covers materials, effects and compute shaders (TSL). Tria.rs has a smaller shader graph for materials, and no compute shaders of your own.
- Full picking coverage for splats, particles and every line/point style. Native posed triangles, styled line and sprite geometry, [raw-point pixel picks](docs/RAW_POINT_PICKING.md) and [bounded raw line/point ray queries](docs/RAW_WORLD_RADIUS_PICKING.md) are available. Both Web SDK entries expose the bounded raw world-radius query through `engine.pickRawRay` and the raw indexed point pixel query through `engine.pickRawPointPixel`. These are geometric queries, not framebuffer-owner results. Shader displacement and alpha coverage are not reflected.
- Indirect draws and occlusion queries of the GPU. Tria.rs culls on the CPU.
- Mirrors, automatic cube render targets, general sky/background materials, arbitrary render-target material graphs, decals and lens flares. Native [explicit HDR environment backgrounds](docs/ENVIRONMENT_BACKGROUND.md) support a bounded panorama profile. Native [display captures on unlit monitors](docs/GPU_DISPLAY_CAPTURE.md) reuse completed GPU display color on explicitly bound static draws, not a Web or general render-target material API.
- General blend modes, stencil, clipping planes, custom depth settings and arbitrary texture filter combinations. Native [CPU triangle world cutaways](docs/CPU_WORLD_CLIPPING.md) support a single explicit plane or a bounded intersection/union of up to six planes per draw; texture sampling has bounded [native CPU minification options](docs/CPU_TEXTURE_MIP_SAMPLING.md). Native explicit [perspective transparent draw-center ordering](docs/PERSPECTIVE_TRANSPARENCY_DEPTH_ORDER.md) is not general order-independent transparency.

For asset interchange rather than API replacement, see the [Three.js GLB to Tria CPU bridge recipe](docs/THREEJS_GLB_BRIDGE.md), with an exact-pinned exporter and actual installed-package acceptance gate.

[docs/THREEJS_REFERENCE.md](docs/THREEJS_REFERENCE.md) compares both, feature by feature. The [current WASM benchmark](docs/WEB_BENCHMARK.md) is reproducible and does not infer competitor scores. What Tria.rs adds is the CPU renderer, the text report of a scene, the command and MCP server, physics without another library, and native programs without a JavaScript engine.

Speed was compared in [the historical paired report](docs/THREEJS_V1_BENCHMARK_REPORT.md). It covers scene updates and math in WebAssembly, not drawing. Tria.rs won some workloads and lost others. To measure the current checked-in WASM instead, run `node scripts/benchmark-web.mjs`; [the benchmark protocol](docs/WEB_BENCHMARK.md) explains the workload boundaries and repeatable checks.

## What is tested where

| Path | How |
|---|---|
| Core crates and CPU renderer | `python3 scripts/check.py --group core`, on Linux, Windows and macOS in CI |
| GPU renderer against the CPU renderer | `cargo test --manifest-path crates/tria-wgpu/Cargo.toml -- --ignored --test-threads=1`. Round 3 ran 31 parity scenes on Mesa software Vulkan, with separate Full and Tier 1 material checks; see [evidence](docs/evidence/round3-vulkan-parity.json). |
| WebGPU, Vulkan and DirectX 12 | Also in [CI](.github/workflows/ci.yml): the same GPU tests on software drivers, and the demo and the web package in Chromium on Linux. Metal tests run if the CI machine has an adapter |
| WebGL2 in browsers | CI opens the demo in Chromium, Firefox and WebKit, and the web package in Chromium |
| Web package | `npm test` in `packages/tria-web`, without a browser |
| Real graphics cards and phones | Version 1.0.0 ran on one NVIDIA card, see the [validation report](docs/VALIDATION_REPORT.md). Nothing newer is recorded |

Before a change, read [CONTRIBUTING.md](CONTRIBUTING.md). The [release validation](docs/RELEASE_VALIDATION.md) describes the canvas-only, per-scene and package-consumer checks. [WebGPU recovery](docs/WEBGPU_LIFECYCLE.md) documents the real-device-loss lifecycle test and a reproducible software Chromium profile.

## Build the demo

The demo is one HTML file that needs no network. It draws with WebGPU, WebGL2 or the CPU. Add `#webgl2` or `#cpu` to its address to choose.

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.105 --locked
python3 scripts/studio.py          # writes dist/Tria-Studio.html
```

## Documents

- [Architecture](docs/ARCHITECTURE.md), [decisions](docs/decisions), [plans](docs/ROADMAP.md), [security](SECURITY.md)
- [GPU renderer](crates/tria-wgpu/README.md), [files and limits](docs/ASSETS.md), [scene, animation and picking](docs/SCENE_AND_ANIMATION.md)
- Records of older versions: [validation](docs/VALIDATION_REPORT.md) and [benchmarks](docs/THREEJS_V1_BENCHMARK_REPORT.md) of 1.0.0, [math compared with three.js](docs/NUMERICAL_VALIDATION.md), [measurements](docs/BENCHMARK_PROTOCOL.md) and [test models](docs/ASSET_CORPUS.md) of 0.3

## License

The code and the test models are [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), as you like. Dependencies keep their licences. The notices are in [docs/STUDIO-LICENSES.txt](docs/STUDIO-LICENSES.txt) for the demo and in [THIRD_PARTY.txt](packages/tria-web/THIRD_PARTY.txt) for the web package.
