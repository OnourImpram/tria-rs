# Studio scene recipes

The ten built-in Studio scenes use the same Rust `Exhibit` scene construction
and frame extraction as the native examples. The gallery links below are
interactive examples, not claims of equivalence to every renderer or Three.js
example. The source links are deliberately pinned to accepted R43 main
[`5eb70815`](https://github.com/OnourImpram/tria-rs/commit/5eb7081541b8d589fe745fd1b38f6885406d786a);
they identify the actual original scene builders, rather than moving line
numbers on main.

| Scene | ID | Open Studio | Accepted scene builder |
|---|--:|---|---|
| glTF PBR gallery | 0 | [The Orrery](https://onourimpram.github.io/tria-rs/studio/?scene=gltf-pbr-gallery) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L367-L398) |
| Physical PBR matrix | 1 | [Materials](https://onourimpram.github.io/tria-rs/studio/?scene=physical-pbr-matrix) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L400-L529) |
| Cascaded shadows | 2 | [CSM](https://onourimpram.github.io/tria-rs/studio/?scene=csm-shadows) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L531-L703) |
| 64-light cluster | 3 | [Lighting](https://onourimpram.github.io/tria-rs/studio/?scene=clustered-64-lights) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L705-L864) |
| Skinning, morph and IK | 4 | [Animation](https://onourimpram.github.io/tria-rs/studio/?scene=gpu-skin-morph-ik) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L866-L1017) |
| Physics sandbox | 5 | [Rigid bodies](https://onourimpram.github.io/tria-rs/studio/?scene=physics-sandbox) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L1019-L1189) |
| Gaussian splats | 6 | [3DGS](https://onourimpram.github.io/tria-rs/studio/?scene=gaussian-splatting) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L1191-L1247) |
| Live shader graph | 7 | [Graph](https://onourimpram.github.io/tria-rs/studio/?scene=live-shader-graph) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L1390-L1476) |
| Deterministic particles | 8 | [Particles](https://onourimpram.github.io/tria-rs/studio/?scene=deterministic-particles) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L1506-L1585) |
| Terrain and LOD | 9 | [Terrain](https://onourimpram.github.io/tria-rs/studio/?scene=terrain-lod-octree) | [Rust source](https://github.com/OnourImpram/tria-rs/blob/5eb7081541b8d589fe745fd1b38f6885406d786a/apps/studio/src/scenes.rs#L1587-L1790) |

## Two native CPU recipes

Run from a checkout containing [the example](../apps/studio/examples/scene_recipe.rs),
using the repository's supported Rust toolchain and lockfile. No new crate,
manifest feature, external model, or GPU adapter is required. Cargo may acquire
the existing locked dependencies for the first build. All outputs are 160×120
RGBA8; the raw files hold 76,800 bytes each. Specify a **new** directory whose
parent exists. Existing paths (file, directory, symlink) are refused rather than
overwritten. This is not a transactional filesystem API.

### Materials: change the sunlight

```sh
cargo run --locked --manifest-path apps/studio/Cargo.toml --example scene_recipe -- physical-pbr-matrix recipe-pbr
```

1. `Exhibit::new(1)` builds five rows of seven spheres, with EON copper
   roughness, clearcoat, sheen, iridescence and transmission parameters.
2. Call `frame_sized` at time 0.35 with the scene's default camera.
3. Render using `SoftwareFramebuffer`, then hold camera and scene time fixed
   and change sun azimuth from −0.28 to 0.90 radians.

Inspect `before.png` and `after.png`. The geometry draws and depth coverage should
stay constant while color changes. This is a CPU light-response exercise, not
proof of identical GPU material effects or refractive rendering.

### Motion: drop and step bodies

```sh
cargo run --locked --manifest-path apps/studio/Cargo.toml --example scene_recipe -- physics-sandbox recipe-physics
```

1. Open Exhibit 5 and capture the initial 12-body world (including the plane).
2. Drop sphere, box and capsule through `drop_physics_body(0/1/2)` and verify
   cumulative 13/14/15 body counts plus their named scene nodes.
3. Capture the freshly spawned scene at the original time. Advance ten ordered
   timestamps separated by 1/60 second; each reaches the existing physics
   integration path in `frame_sized`. Capture the last frame.

Inspect `before.png`, `spawned.png`, and `after.png`. The third capture demonstrates
a change after stepping independently of the new geometry introduced by spawning.
The result is not a cross-engine physics or simulation performance benchmark.

## Verify

```sh
cargo test --locked --manifest-path apps/studio/Cargo.toml --example scene_recipe -- --test-threads=1
cargo test --locked --manifest-path apps/studio/Cargo.toml --lib all_ten_showcase_scenes_render_non_blank_and_export_json
cargo test --locked --manifest-path apps/studio/Cargo.toml --lib physics_sandbox_steps_and_drops_bodies
cargo clippy --locked --manifest-path apps/studio/Cargo.toml --example scene_recipe -- -D warnings
```

The example tests compare complete recipe RGBA bytes against independent
same-build direct Exhibit/framebuffer calls and exercise invalid-slug and
existing-output sentinel controls. Both recipe commands emit `receipt.txt`,
PNG and raw RGBA for each captured frame. Exact pixel hashes are build/platform
observations, not a universal cross-platform identity requirement.

Actual local R44 preintegration run, Rust 1.101.0, accepted R43 engine source:

| Capture | Depth-covered pixels | Draw records | Raw RGBA SHA-256 |
|---|--:|--:|---|
| PBR before | 11,837 | 36 | `f491d11046e2115d3c5b67896d22daede910670135fb4661c5fd26b5ff0b8c63` |
| PBR after | 11,837 | 36 | `addec286ba64401d113affd00183dc7061510ce839f2204ce5af49fb433f1130` |
| Physics before | 11,461 | 12 | `ed3557534f2cee81eb4151cc7fa32d13089000587e12f7995ee5aab457fb1dea` |
| Physics spawned | 11,682 | 15 | `b0f9fb03900ee70040ee66a6a5cdfca544a08e33dfbb53d21ca832a4257e23d4` |
| Physics after | 11,753 | 15 | `1648f688f49f29206eeb3e51134b96ca1494cdebe260cfa6081891622132e8d5` |

15,962 PBR pixels changed, 602 initial-to-spawn physics pixels changed, and
8,622 spawn-to-stepped physics pixels changed. Each generated PNG independently
decoded to the corresponding full raw RGBA bytes. Three new tests and both
retained Studio controls passed. See [scope and matching paths](../apps/studio/examples/scene_recipe.rs).
