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
```

Work in this loop: write the scene, run `check`, fix what `findings` says, then `render`.

- Exit code 0 is fine, 1 an invalid scene or file, 2 wrong usage, 3 findings with `--strict`.
- Each node has a `status`: `visible`, `covered`, `behind_camera`, `too_far`, `off_left`,
  `off_right`, `off_top`, `off_bottom`, `hidden`,
  `collapsed` (scale 0) or `group`. `coverage` is its share of the
  image after occlusion, and `screen` its rectangle in pixels.
- `nothing_visible` includes a camera that shows every object. Copy its numbers.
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

`SceneDocument::from_stage` turns a stage back into a scene file, meshes included. Textures,
custom shaders, skins, morph targets, HDR images, particles and splats do not fit into one.
`SceneDocument::from_stage_with_left_out` lists what was left out, each with a `code` and
a `path` such as `materials[2]`.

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
    let frame = stage.frame(camera.view_projection_matrix()?, camera.eye())?;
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
`MeshData`, `MeshPhysicalMaterial` is `Material`, `WebGLRenderer` is `SoftwareFramebuffer` or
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
