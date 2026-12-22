# Guide for coding agents

Tria.rs is a 3D engine in safe Rust. You can build a scene, render it without a GPU or a
window, and get a text report of what the camera sees. Every Rust block here is a test.

## Check a scene without looking at it

```sh
cargo run -p tria -- new > scene.json              # a small scene to start from
cargo run -p tria -- schema                        # every field with meaning, default, range
cargo run -p tria -- check scene.json --json       # what is visible, and likely mistakes
cargo run -p tria -- render scene.json out.png --size 1280x720 --json
cargo run -p tria -- export scene.json scene.glb   # for Blender, three.js or an engine
cargo run -p tria -- check model.glb --json        # also render, and .gltf with its files
```

Work in this loop: write the scene, run `check`, fix what `findings` says, then `render`.

- Exit code 0 is fine, 1 an invalid scene or file, 2 wrong usage, 3 findings with `--strict`.
- Each node has a `status`: `visible`, `covered`, `behind_camera`, `too_far`, `off_left`,
  `off_right`, `off_top`, `off_bottom`, `hidden`, `facing_away` (only back faces),
  `collapsed` (scale 0) or `group`. `coverage` is its share of the
  image after occlusion, and `screen` its rectangle in pixels.
- `nothing_visible` includes a camera that was tried and works. Copy all its numbers, `near`
  and `far` too when given.
- `checksum` is equal for equal images on one machine and build. Across machines compare
  images with `SoftwareFramebuffer::compare` and a tolerance.

Only `nodes` is required in a scene. Everything else has a default:

```json
{"camera": {"eye": [3, 2, 5]}, "materials": [{"base_color": [0.9, 0.3, 0.1, 1]}],
 "nodes": [{"name": "ball", "primitive": "sphere", "material": 0}]}
```

A node shows a built-in shape (`primitive`) or your own geometry (`mesh`, an index into
`meshes`). A mesh needs only `positions`, one flat list of x, y, z. Nodes with the same shape
and material are drawn as instances.

Materials have four special looks (`shading`), brushed metal, tinted reflections and image
files. A file is a relative path inside the folder of the scene:

```json
{"camera": {"eye": [0, 1, 7]}, "materials": [
  {"base_color": [0.2, 0.5, 0.9, 1], "shading": "toon", "toon_steps": 3},
  {"base_color": [0.9, 0.9, 0.9, 1], "metallic": 1, "roughness": 0.35, "anisotropy": 0.8},
  {"base_color": [0.6, 0.1, 0.1, 1], "specular": 0.6, "specular_color": [1, 0.8, 0.5]},
  {"base_color_texture": {"file": "textures/wood.png", "scale": [2, 2]}}],
 "nodes": [{"primitive": "sphere", "material": 0, "translation": [-2, 0, 0]},
  {"primitive": "sphere", "material": 1, "translation": [-0.7, 0, 0]},
  {"primitive": "sphere", "material": 2, "translation": [0.7, 0, 0]},
  {"primitive": "box", "material": 3, "translation": [2, 0, 0]}]}
```

`matcap` (with `matcap_texture`), `normal` and `depth` ignore the lights. `csm` turns on sun
shadows. `directionals` are more lights like the sun, without shadows. Up to 4 spots and 2 points cast shadows with `cast_shadow`.
A node with `"cast_shadow": false` darkens nothing, one with `"receive_shadow": false` is never
darkened. A rectangle in `rects`
shines along its local -Z and casts none:

```json
{"camera": {"eye": [3, 4, 8]}, "sun": null,
 "spots": [{"position": [0, 5, 2], "direction": [0, -1, -0.4], "intensity": 60,
            "cast_shadow": {}}],
 "rects": [{"position": [-3, 1.5, 0], "rotation": [0, -0.7071068, 0, 0.7071068],
            "width": 2, "height": 2, "intensity": 4}],
 "nodes": [{"name": "floor", "primitive": "plane", "scale": [3, 3, 1],
            "rotation": [-0.7071068, 0, 0, 0.7071068]},
  {"name": "ball", "primitive": "sphere", "translation": [0, 0.5, 0]}]}
```

Lines are one pixel wide until the material has a `line` with a `width` in pixels or world
units, and `dash` and `gap` in world units. The primitive `point` is a sprite: `point` in its
material gives it a `size`, and it shows `base_color_texture` turned to the camera. The points of
a mesh take the same setting. Neither is changed by lights, fog or shadows:

```json
{"camera": {"eye": [0, 2, 7]}, "materials": [
  {"base_color": [1, 0.7, 0.1, 1], "line": {"width": 4, "dash": 0.3, "gap": 0.1}},
  {"base_color": [0.3, 0.8, 1, 1], "point": {"size": [0.5, 1.5], "anchor": [0.5, 1]}},
  {"base_color": [1, 0.2, 0.2, 1], "point": {"size": [12, 12], "units": "pixels"}}],
 "meshes": [{"topology": "lines", "positions": [-3, 0, 0, 0, 2, 0, 3, 0, 0],
             "indices": [0, 1, 1, 2]}],
 "nodes": [{"name": "path", "mesh": 0, "material": 0},
  {"name": "post", "primitive": "point", "material": 1, "translation": [-1.5, 0, 0]},
  {"name": "marker", "primitive": "point", "material": 2, "translation": [0, 2, 0]}]}
```

`SceneDocument::from_stage` turns a stage back into a scene file, meshes included. Textures,
custom shaders, skins, morph targets, HDR images, particles and splats do not fit into one.
In Rust, a scene with image files needs `into_stage_with`, which asks you for the bytes.
`SceneDocument::from_stage_with_left_out` lists what was left out, each with a `code` and
a `path` such as `materials[2]`.

## Use it as an MCP server

`tria mcp` gives an AI agent these tools over the Model Context Protocol, without a GPU, a
window, files or network: `scene_schema`, `scene_example`, `check_scene`, `render_scene`
(returns a PNG) and `export_scene` (returns a GLB). Build it with
`cargo build --release -p tria`, then add it to the client, for example in `.mcp.json`:

```text
{"mcpServers": {"tria": {"command": "/path/to/target/release/tria", "args": ["mcp"]}}}
```

Pass the scene as the argument `scene`, and `width` and `height` up to 2048. Mistakes in a
scene come back as a result with `isError: true` and the text of the fix.

## The same in Rust

```rust
use tria::{inspect::inspect, prelude::*};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::uv_sphere(1.0, 32, 16)?);
    let copper = stage.materials.insert(Material {
        base_color: [0.9, 0.45, 0.2, 1.0],
        metallic: 1.0,
        roughness: 0.3,
        ..Default::default()
    });
    let mut ball = Node::new("ball");
    ball.transform_mut().set_translation(Vec3::new(0.0, 1.0, 0.0));
    let ball = stage.scene.add_root(ball)?;
    stage.attach(ball, mesh, copper)?;

    let (width, height) = (320, 180);
    let camera = PerspectiveCamera::new(
        Vec3::new(3.0, 2.0, 5.0),       // eye
        Vec3::Y,                        // target
        Vec3::Y,                        // up
        0.8,                            // vertical field of view in radians
        width as f32 / height as f32,
        0.1,
        100.0,
    )?;

    // Text first: is the ball where it should be?
    let report = inspect(&stage, camera, width, height)?;
    assert_eq!(report.nodes[0].status.name(), "visible");
    assert!(report.findings.is_empty(), "{report}");

    // Then pixels. A frame is an immutable snapshot of the stage.
    // View and projection apart, or the shadow cascades of `stage.csm` cannot follow the camera.
    let (view, projection) = (camera.view_matrix()?, camera.projection_matrix()?);
    let frame = stage.extract_with_camera(view, projection, camera.eye(), true)?;
    let mut image = SoftwareFramebuffer::new(width, height).ok_or("bad size")?;
    image.render(&frame)?;
    image.write_png(std::env::temp_dir().join("ball.png"))?;
    Ok(())
}
```

## Conventions

| Topic | Rule |
|---|---|
| Axes | Right-handed, +Y up. Cameras and lights look along local -Z. |
| Units | Your own length unit. Angles are radians, times seconds. |
| Colors | Linear RGB in materials, lights and vertex colors. `Color::from_hex(0xff8800)` converts from sRGB. |
| Rotation | `Quat::new(w, x, y, z)` in Rust, `[x, y, z, w]` in scene files and glTF. |
| Matrices | Column major. `a * b` applies `b` first. |
| Faces | Counter-clockwise is the front. Back faces are culled unless `double_sided`. |
| UV | Origin at the top left. |
| Planes | `MeshData::plane` stands upright and faces +Z. Turn it by -90 degrees about X for a floor. |
| Sun | `Sun::direction` points from the surface towards the sun. |
| Clip depth | 0 at the near plane, 1 at the far plane. |

## Errors name the field and the fix

```rust
use tria::prelude::*;
let error = Material { roughness: 1.4, ..Default::default() }.validate().unwrap_err();
assert_eq!(error.code(), "invalid_material");
assert_eq!(
    error.to_string(),
    "invalid material: `roughness` is 1.4, expected a number from 0 to 1"
);

let error = SceneDocument::from_json(r#"{"nodes": [{"primitve": "box"}]}"#).unwrap_err();
assert!(error.to_string().contains("did you mean `primitive`?"));
```

Branch on `code()`, not on the text.

## Where things are

| Crate | Holds |
|---|---|
| `tria` | Facade and `prelude`, scene files, `inspect`, `export`, the `tria` command |
| `tria-math`, `tria-scene`, `tria-camera` | Vectors, node tree, cameras and controls |
| `tria-geometry` | Primitives, shapes with holes, hulls, edges, picking, STL, PLY, OBJ |
| `tria-render` | `Stage`, `Frame`, materials, lights, culling, CPU renderer, PNG, image comparison |
| `tria-wgpu` | GPU renderer for Vulkan, Metal, DirectX 12, WebGPU and WebGL2 |
| `tria-assets`, `tria-animation` | glTF and OBJ import, clips, skins, IK |
| `tria-wasm`, `packages/tria-web` | JavaScript package |

`tria-wgpu`, `tria-wasm`, `apps/studio` and `apps/showcase-game` are workspaces of their own,
so pass `--manifest-path`. From three.js: `Object3D` is `Node`, `BufferGeometry` is
`MeshData`, `MeshPhysicalMaterial` is `Material`, `MeshToonMaterial` and the matcap, normal
and depth materials are its `shading_model`, `WebGLRenderer` is `SoftwareFramebuffer` or
the renderer in `tria-wgpu`, `Raycaster` is `Frame::picker`.

## Before you hand in a change

```sh
python3 scripts/check.py --group core    # format, clippy, tests, docs, wasm build
```

- Start with a test that fails. For a rendering change compare images before and after.
- Both renderers read the same `Frame`. If you add a field, handle it in `tria-render` and in
  `tria-wgpu`, or say in the field's docs that one of them ignores it.
- Core crates use the standard library only and forbid `unsafe`. Ask before adding a package.
- A scene file field needs its name in `crates/tria/src/serialize/fields.rs`, a row in
  `serialize/schema.rs` and its default in `serialize/sample.json`. Then run
  `cargo run -p tria -- schema > docs/scene.schema.json`.
- State measured numbers with machine, size and command. Do not copy old ones.
