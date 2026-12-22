//! The same frame gives the same picture on the CPU and on the GPU with default options.
//! Needs an adapter, so run with cargo test --test parity -- --ignored --nocapture.
//! Set `TRIA_IMAGES` to a folder to keep both pictures of every scene.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria::prelude::*;
use tria::render::{EnvironmentLighting, HemisphereLight, encode_png};
use tria_wgpu::{Options, Renderer};

const SIZE: (u32, u32) = (240, 160);

fn add(stage: &mut Stage, mesh: MeshData, material: Material, position: Vec3) -> NodeId {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("");
    node.transform_mut().set_translation(position);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    node
}

fn scale(stage: &mut Stage, node: NodeId, scale: Vec3) {
    let mut node = stage.scene.node_mut(node).unwrap();
    node.transform_mut().set_scale(scale);
}

fn clay() -> Material {
    Material {
        base_color: [0.8, 0.5, 0.3, 1.0],
        roughness: 0.4,
        ..Default::default()
    }
}

/// A ball of this material on a gray floor.
fn ball(material: Material) -> Stage {
    let mut stage = Stage::default();
    let down = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
    let floor = MeshData::plane(8.0, 8.0).unwrap();
    let floor = floor.transformed(Mat4::from_quat(down).unwrap()).unwrap();
    let gray = Material {
        base_color: [0.6, 0.6, 0.62, 1.0],
        roughness: 0.8,
        ..Default::default()
    };
    add(&mut stage, floor, gray, Vec3::ZERO);
    let sphere = MeshData::uv_sphere(0.8, 48, 32).unwrap();
    add(&mut stage, sphere, material, Vec3::new(0.0, 0.9, 0.0));
    stage
}

/// A clay ball on a gray floor, changed by `edit`.
fn with(edit: impl FnOnce(&mut Stage)) -> Stage {
    let mut stage = ball(clay());
    edit(&mut stage);
    stage
}

fn metal(roughness: f32) -> Material {
    Material {
        base_color: [0.95, 0.8, 0.5, 1.0],
        metallic: 1.0,
        roughness,
        ..Default::default()
    }
}

/// A material under an environment map.
fn outdoors(material: Material, environment: IblData) -> Stage {
    let mut stage = ball(material);
    stage.environment = Some(environment);
    stage
}

fn studio() -> IblData {
    IblData::procedural_studio(1.0)
}

/// Bright windows in a dim room, as an image.
fn room() -> IblData {
    let (width, height) = (64, 32);
    let texels = (0..width * height).flat_map(|i| {
        let (x, y) = (i % width, i / width);
        if y > 7 && y < 15 && x % 16 < 6 {
            [4.0, 3.6, 3.0]
        } else {
            [0.25, 0.22, 0.2 + 0.01 * y as f32]
        }
    });
    IblData::from_equirectangular_hdr(width, height, texels.collect(), 1.0).unwrap()
}

/// Checkers with soft edges. A picture with sharp ones shows the mipmaps, which only the GPU
/// uses.
fn checkers() -> Arc<Texture> {
    let texels = (0..64 * 64).flat_map(|i| {
        let wave = |t: i32| (t as f32 * std::f32::consts::TAU / 32.0).sin();
        let mix = 0.5 + 0.5 * wave(i % 64) * wave(i / 64);
        [230.0 * mix, 80.0 + 100.0 * mix, 160.0 - 100.0 * mix, 255.0].map(|c| c as u8)
    });
    Arc::new(Texture::new(64, 64, texels.collect()).unwrap())
}

/// Waves along U and V.
fn bumps() -> Arc<Texture> {
    let texels = (0..64 * 64).flat_map(|i| {
        let wave = |t: i32| (128.0 + 40.0 * (t as f32 * std::f32::consts::TAU / 32.0).sin()) as u8;
        [wave(i % 64), wave(i / 64), 230, 255]
    });
    let texture = Texture::new(64, 64, texels.collect()).unwrap();
    Arc::new(texture.with_color_space(ColorSpace::Linear))
}

fn post(edit: impl FnOnce(&mut PostProcessConfig)) -> Stage {
    with(|stage| edit(&mut stage.post_process))
}

/// Name, scene, and the largest mean difference per color channel out of 255.
fn scenes() -> Vec<(&'static str, Stage, f64)> {
    let layered = Material {
        base_color: [0.6, 0.1, 0.1, 1.0],
        clearcoat: 1.0,
        clearcoat_roughness: 0.1,
        sheen_color: [0.3, 0.2, 0.4],
        sheen_roughness: 0.4,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    };
    let glass = Material {
        base_color: [0.7, 0.9, 1.0, 1.0],
        transmission: 0.9,
        roughness: 0.1,
        ..Default::default()
    };
    let window = RectAreaLight {
        position: Vec3::new(1.6, 1.8, 1.6),
        orientation: Quat::from_axis_angle(Vec3::Y, std::f32::consts::FRAC_PI_4).unwrap(),
        width: 1.5,
        height: 1.0,
        intensity: 5.0,
        ..Default::default()
    };
    let toon = Material {
        shading_model: ShadingModel::Toon { steps: 3 },
        ..clay()
    };
    vec![
        ("clay", ball(clay()), 0.3),
        ("metal", ball(metal(0.2)), 0.3),
        ("layers", ball(layered), 0.3),
        ("glass", ball(glass.clone()), 0.3),
        (
            "blended",
            ball(Material {
                base_color: [0.2, 0.5, 1.0, 0.4],
                blend: true,
                ..Default::default()
            }),
            0.3,
        ),
        (
            "texture",
            ball(Material {
                texture: Some(checkers()),
                ..Default::default()
            }),
            0.3,
        ),
        (
            "normal map",
            ball(Material {
                normal_texture: Some(bumps()),
                ..clay()
            }),
            0.3,
        ),
        (
            "lamps",
            with(|stage| {
                stage.lights.sun = None;
                stage.lights.points.push(PointLight {
                    position: Vec3::new(1.5, 1.5, 1.0),
                    color: [1.0, 0.6, 0.3],
                    intensity: 6.0,
                    range: 8.0,
                });
                stage.lights.spots.push(SpotLight {
                    position: Vec3::new(-1.5, 3.0, 1.0),
                    direction: Vec3::new(0.5, -1.0, -0.3),
                    color: [0.5, 0.7, 1.0],
                    intensity: 20.0,
                    range: 9.0,
                    inner_angle: 0.2,
                    outer_angle: 0.45,
                });
                stage.lights.spot_shadows.push(LightShadow::default());
            }),
            0.3,
        ),
        (
            "window",
            with(|stage| {
                stage.lights.sun = None;
                stage.lights.rects.push(window);
            }),
            0.3,
        ),
        (
            "toon window",
            {
                let mut stage = ball(toon);
                stage.lights.sun = None;
                stage.lights.rects.push(window);
                stage
            },
            0.3,
        ),
        (
            "hemisphere",
            with(|stage| {
                stage.lights.hemisphere = Some(HemisphereLight {
                    sky_color: [0.4, 0.6, 1.0],
                    ground_color: [0.3, 0.2, 0.1],
                    intensity: 1.0,
                });
                stage.lights.environment = Some(EnvironmentLighting::studio(0.5));
            }),
            0.3,
        ),
        (
            "fog",
            with(|stage| {
                stage.lights.fog = Fog::Exp2 {
                    color: [0.5, 0.6, 0.7],
                    density: 0.15,
                };
            }),
            0.3,
        ),
        (
            "cascades",
            with(|stage| {
                stage.csm = Some(CsmSettings {
                    max_distance: 20.0,
                    resolution: 512,
                    ..Default::default()
                });
            }),
            0.3,
        ),
        ("studio clay", outdoors(clay(), studio()), 0.3),
        ("studio mirror", outdoors(metal(0.0), studio()), 0.3),
        ("studio metal", outdoors(metal(0.45), studio()), 0.3),
        ("room metal", outdoors(metal(0.3), room()), 0.3),
        ("room rough", outdoors(metal(0.8), room()), 0.3),
        ("room glass", outdoors(glass, room()), 0.3),
        (
            "aces",
            post(|p| {
                p.tone_map = ToneMapMode::Aces;
                p.exposure = 1.5;
            }),
            0.3,
        ),
        ("agx", post(|p| p.tone_map = ToneMapMode::AgX), 0.3),
        (
            "bloom",
            post(|p| {
                p.bloom_enabled = true;
                p.bloom_threshold = 0.3;
                p.bloom_intensity = 0.8;
            }),
            0.3,
        ),
        (
            "occlusion",
            post(|p| {
                p.ssao_enabled = true;
                p.ssao_intensity = 1.5;
            }),
            0.3,
        ),
        ("fxaa", post(|p| p.fxaa_enabled = true), 0.3),
        (
            "fxaa grain",
            post(|p| {
                p.fxaa_enabled = true;
                p.film_grain = 0.9;
            }),
            0.3,
        ),
        (
            "low sun",
            with(|stage| {
                let height = 8_f32.to_radians();
                stage.lights.sun = Some(Sun {
                    direction: Vec3::new(-height.cos(), height.sin(), 0.3),
                    color: [8.0; 3],
                });
                stage.csm = Some(CsmSettings::default());
            }),
            0.3,
        ),
        (
            "holey opaque image",
            ball(Material {
                texture: Some(Arc::new(Texture::new(1, 1, vec![220, 140, 60, 0]).unwrap())),
                ..Default::default()
            }),
            0.3,
        ),
        (
            "scales",
            with(|stage| {
                let cube = MeshData::cuboid(0.8, 0.8, 0.8).unwrap();
                let cube = add(stage, cube, clay(), Vec3::new(1.4, 0.5, 0.9));
                scale(stage, cube, Vec3::new(-1.0, 0.8, 1.0));
                let egg = MeshData::uv_sphere(0.6, 32, 16).unwrap();
                let egg = add(stage, egg, clay(), Vec3::new(-1.4, 0.8, 0.5));
                scale(stage, egg, Vec3::new(0.3, 1.3, 0.7));
            }),
            0.3,
        ),
        (
            "instances",
            with(|stage| {
                let cube = MeshData::cuboid(0.12, 0.12, 0.12).unwrap();
                let first = add(stage, cube, clay(), Vec3::new(-3.0, 0.1, -3.0));
                let binding = stage.node_bindings(first)[0];
                for i in 1..400_u16 {
                    let mut node = Node::new("");
                    let [x, y, z] = [i % 20, i % 7, i / 20].map(f32::from);
                    let at = Vec3::new(x * 0.3 - 3.0, 0.1 + y * 0.1, z * 0.3 - 3.0);
                    node.transform_mut().set_translation(at);
                    let node = stage.scene.add_root(node).unwrap();
                    stage.attach(node, binding.mesh, binding.material).unwrap();
                }
            }),
            0.3,
        ),
        (
            "lines and points",
            with(|stage| {
                let sphere = MeshData::uv_sphere(0.7, 12, 8).unwrap();
                let bright = Material {
                    unlit: true,
                    ..Default::default()
                };
                let wires = sphere.wireframe().unwrap();
                add(stage, wires, bright.clone(), Vec3::new(1.5, 0.9, 0.0));
                let vertices = sphere.vertices().to_vec();
                let all = (0..vertices.len() as u32).collect();
                let dots = MeshData::from_points(vertices, all).unwrap();
                add(stage, dots, bright, Vec3::new(-1.6, 0.9, 0.0));
            }),
            1.6,
        ),
        (
            "glowing lines",
            with(|stage| {
                let glowing = |alpha| Material {
                    base_color: [0.1, 0.1, 0.1, alpha],
                    emissive: [0.2, 0.5, 1.0],
                    ..Default::default()
                };
                let sphere = MeshData::uv_sphere(0.7, 12, 8).unwrap();
                let wires = sphere.wireframe().unwrap();
                add(stage, wires.clone(), glowing(1.0), Vec3::new(1.5, 0.9, 0.0));
                add(stage, wires, glowing(0.3), Vec3::new(-1.6, 0.9, 0.0));
            }),
            1.6,
        ),
    ]
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn cpu_and_gpu_draw_the_same_picture() {
    let mut gpu = pollster::block_on(Renderer::headless(Options::default())).unwrap();
    println!("{} on {}", gpu.backend_label(), gpu.adapter_info().name);
    println!(
        "{:18} {:>7} {:>7} {:>10}",
        "scene", "mean", "limit", "over 16"
    );
    let aspect = SIZE.0 as f32 / SIZE.1 as f32;
    let (eye, target) = (Vec3::new(2.0, 1.9, 3.8), Vec3::new(0.0, 0.6, 0.0));
    let camera = PerspectiveCamera::new(eye, target, Vec3::Y, 0.8, aspect, 0.1, 50.0).unwrap();
    let mut failed = Vec::new();
    for (name, stage, limit) in scenes() {
        let (view, projection) = (camera.view_matrix(), camera.projection_matrix());
        let frame = stage
            .extract_with_camera(view.unwrap(), projection.unwrap(), eye, true)
            .unwrap();
        let mut cpu = SoftwareFramebuffer::new(SIZE.0, SIZE.1).unwrap();
        cpu.render(&frame).unwrap();
        let image = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap();
        if let Ok(folder) = std::env::var("TRIA_IMAGES") {
            for (kind, pixels) in [("cpu", cpu.rgba8()), ("gpu", image.rgba.as_slice())] {
                let png = encode_png(SIZE.0, SIZE.1, pixels).unwrap();
                std::fs::write(format!("{folder}/{name}-{kind}.png"), png).unwrap();
            }
        }
        let (mut sum, mut alpha, mut far) = (0_u64, 0_u64, 0_u32);
        for (a, b) in cpu.pixels().iter().zip(image.rgba.as_chunks::<4>().0) {
            let apart = [0, 1, 2].map(|k| a[k].abs_diff(b[k]));
            alpha += u64::from(a[3].abs_diff(b[3]));
            sum += apart.iter().map(|d| u64::from(*d)).sum::<u64>();
            far += u32::from(apart.iter().any(|d| *d > 16));
        }
        let pixels = f64::from(SIZE.0 * SIZE.1);
        let mean = (sum as f64 / pixels / 3.0).max(alpha as f64 / pixels);
        let share = f64::from(far) / pixels * 100.0;
        println!("{name:18} {mean:7.3} {limit:7.2} {share:8.2} %");
        if mean > limit {
            failed.push(name);
        }
    }
    assert!(failed.is_empty(), "too different: {failed:?}");
}
