//! The CPU and the GPU renderer draw every material model alike. Needs an adapter, so run with
//! cargo test --test materials -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria::{geometry::compute_tangents, prelude::*, render::TextureTransform};
use tria_wgpu::{Options, Renderer};

const SIZE: (u32, u32) = (240, 160);

/// Mean absolute difference per color channel, out of 255.
const LIMIT: f64 = 1.5;

fn add(stage: &mut Stage, mesh: MeshData, material: Material, position: Vec3) {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("");
    node.transform_mut().set_translation(position);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
}

/// A ball on a floor.
fn scene(floor: Material, ball: Material) -> Stage {
    let mut stage = Stage::default();
    let down = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
    let plane = MeshData::plane(8.0, 8.0)
        .unwrap()
        .transformed(Mat4::from_quat(down).unwrap())
        .unwrap();
    add(&mut stage, plane, floor, Vec3::ZERO);
    let sphere = MeshData::uv_sphere(0.8, 64, 40).unwrap();
    add(&mut stage, sphere, ball, Vec3::new(0.0, 0.9, 0.0));
    stage
}

/// Gives the ball of a [`stage`] the tangents that an importer computes.
fn with_tangents(mut stage: Stage) -> Stage {
    let ball = stage.scene.roots()[1];
    let mesh = stage.node_bindings(ball)[0].mesh;
    let mut sphere = MeshData::clone(stage.meshes.get(mesh).unwrap());
    let tangents = compute_tangents(&sphere);
    let tangents = tangents.iter().map(|t| [t.x, t.y, t.z, t.w]).collect();
    sphere.set_tangents(Some(tangents)).unwrap();
    stage.meshes.replace(mesh, sphere);
    stage
}

/// A ball with this material on a gray floor.
fn stage(ball: Material) -> Stage {
    let gray = Material {
        base_color: [0.6, 0.6, 0.62, 1.0],
        roughness: 0.8,
        ..Default::default()
    };
    scene(gray, ball)
}

fn camera() -> PerspectiveCamera {
    let aspect = SIZE.0 as f32 / SIZE.1 as f32;
    PerspectiveCamera::new(
        Vec3::new(1.4, 1.7, 2.6),
        Vec3::new(0.2, 0.8, 0.0),
        Vec3::Y,
        0.8,
        aspect,
        1.0,
        8.0,
    )
    .unwrap()
}

fn cpu(stage: &Stage) -> SoftwareFramebuffer {
    let camera = camera();
    let frame = stage
        .frame(camera.view_projection_matrix().unwrap(), camera.eye())
        .unwrap();
    let mut image = SoftwareFramebuffer::new(SIZE.0, SIZE.1).unwrap();
    image.render(&frame).unwrap();
    image
}

/// A lit sphere with a warm key light on the upper left and a blue rim on the lower right.
fn matcap() -> Arc<Texture> {
    let texels = (0..64 * 64).flat_map(|i| {
        let x = (i % 64) as f32 / 31.5 - 1.0;
        let y = (i / 64) as f32 / 31.5 - 1.0;
        let warm = (0.6 - 0.4 * x - 0.5 * y).clamp(0.0, 1.0);
        let cold = (0.5 * x + 0.5 * y).clamp(0.0, 1.0);
        [warm, warm * 0.7, 0.3 * warm + cold, 1.0].map(|c| (c * 255.0).min(255.0) as u8)
    });
    Arc::new(Texture::new(64, 64, texels.collect()).unwrap())
}

/// One wide bump along U and V, which the mipmaps of the GPU change little.
fn normal_map() -> Arc<Texture> {
    let texels = (0..64 * 64).flat_map(|i| {
        let wave = |t: i32| ((t as f32 * std::f32::consts::TAU / 64.0).sin() * 40.0) as i32;
        [
            (128 + wave(i % 64)) as u8,
            (128 + wave(i / 64)) as u8,
            230,
            255,
        ]
    });
    let texture = Texture::new(64, 64, texels.collect()).unwrap();
    Arc::new(texture.with_color_space(ColorSpace::Linear))
}

fn assert_alike(cases: Vec<(&str, Stage)>) {
    let flat = |red| Material {
        base_color: [red, 0.0, 0.0, 1.0],
        unlit: true,
        ..Default::default()
    };
    let mask = cpu(&scene(flat(0.0), flat(1.0)));
    let mut report = Vec::new();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (name, stage) in &cases {
            let camera = camera();
            let frame = stage
                .frame(camera.view_projection_matrix().unwrap(), camera.eye())
                .unwrap();
            let expected = cpu(stage);
            let actual = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
            let (mut all, mut ball, mut covered) = (0.0, 0.0, 0.0);
            for ((a, b), mask) in expected
                .pixels()
                .iter()
                .zip(actual.as_chunks::<4>().0)
                .zip(mask.pixels())
            {
                let sum = (0..3).map(|k| f64::from(a[k].abs_diff(b[k]))).sum::<f64>();
                all += sum;
                if mask[0] == 255 {
                    ball += sum;
                    covered += 3.0;
                }
            }
            all /= 3.0 * expected.pixels().len() as f64;
            ball /= covered;
            eprintln!(
                "{:12} {name:16} image {all:.3} ball {ball:.3}",
                gpu.backend_label()
            );
            report.push((*name, all, ball));
        }
    }
    let worst = report.iter().filter(|r| r.1 >= LIMIT || r.2 >= LIMIT);
    assert_eq!(worst.count(), 0, "image and ball: {report:?}");
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn specular_strength_and_color_agree() {
    let glossy = |specular, specular_color, metallic| Material {
        base_color: [0.1, 0.12, 0.2, 1.0],
        metallic,
        roughness: 0.35,
        ior: 1.8,
        specular,
        specular_color,
        ..Default::default()
    };
    let mut studio = stage(glossy(0.4, [1.0, 0.4, 0.1], 0.0));
    studio.environment = Some(IblData::procedural_studio(1.0));
    let metal = |roughness| {
        let mut metal = stage(Material {
            base_color: [0.95, 0.8, 0.5, 1.0],
            metallic: 1.0,
            roughness,
            ..Default::default()
        });
        metal.environment = Some(IblData::procedural_studio(1.0));
        metal
    };
    assert_alike(vec![
        ("mirror", metal(0.0)),
        ("metal", metal(0.35)),
        ("rough metal", metal(0.9)),
        ("off", stage(glossy(0.0, [1.0; 3], 0.0))),
        ("tinted", stage(glossy(1.0, [4.0, 1.0, 0.2], 0.0))),
        ("half metal", stage(glossy(0.5, [0.2, 0.4, 1.0], 0.5))),
        ("environment", studio),
    ]);
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn stylized_models_agree() {
    let model = |shading_model| Material {
        base_color: [0.9, 0.45, 0.25, 1.0],
        shading_model,
        ..Default::default()
    };
    let mut lamps = stage(model(ShadingModel::Toon { steps: 4 }));
    lamps.lights.points.push(PointLight {
        position: Vec3::new(-1.5, 1.4, 1.2),
        color: [0.3, 0.6, 1.0],
        intensity: 8.0,
        range: 8.0,
    });
    lamps.environment = Some(IblData::procedural_studio(1.0));
    let mut window = stage(model(ShadingModel::Toon { steps: 3 }));
    window.lights.sun = None;
    window.lights.rects.push(RectAreaLight {
        position: Vec3::new(1.4, 1.6, 1.4),
        orientation: Quat::from_axis_angle(Vec3::Y, std::f32::consts::FRAC_PI_4).unwrap(),
        width: 1.5,
        height: 1.0,
        intensity: 6.0,
        ..Default::default()
    });
    let mut filmic = stage(model(ShadingModel::Normal));
    filmic.post_process.tone_map = ToneMapMode::Aces;
    assert_alike(vec![
        ("toon", stage(model(ShadingModel::Toon { steps: 3 }))),
        ("toon lamps", lamps),
        ("toon window", window),
        (
            "matcap",
            stage(Material {
                matcap_texture: Some(matcap()),
                emissive_texture: Some(normal_map()),
                ..model(ShadingModel::Matcap)
            }),
        ),
        ("matcap ramp", stage(model(ShadingModel::Matcap))),
        ("normal", stage(model(ShadingModel::Normal))),
        ("normal filmic", filmic),
        (
            "normal map",
            stage(Material {
                normal_texture: Some(normal_map()),
                ..model(ShadingModel::Normal)
            }),
        ),
        (
            "with tangents",
            with_tangents(stage(Material {
                normal_texture: Some(normal_map()),
                ..model(ShadingModel::Normal)
            })),
        ),
        ("depth", stage(model(ShadingModel::Depth))),
    ]);
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn anisotropic_highlights_agree() {
    let brushed = |anisotropy, anisotropy_rotation| Material {
        base_color: [0.8, 0.6, 0.4, 1.0],
        metallic: 1.0,
        roughness: 0.4,
        anisotropy,
        anisotropy_rotation,
        ..Default::default()
    };
    let mut studio = stage(brushed(0.7, 0.4));
    studio.environment = Some(IblData::procedural_studio(1.0));
    let bumpy = Material {
        normal_texture: Some(normal_map()),
        ..brushed(0.8, 0.0)
    };
    assert_alike(vec![
        ("along", stage(brushed(1.0, 0.0))),
        ("across", stage(brushed(0.8, std::f32::consts::FRAC_PI_2))),
        ("bumpy", stage(bumpy)),
        ("studio", studio),
    ]);
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn tone_maps_agree() {
    let mapped = |tone_map, exposure| {
        let mut stage = stage(Material {
            base_color: [0.9, 0.35, 0.08, 1.0],
            roughness: 0.35,
            emissive: [0.0, 0.02, 0.3],
            ..Default::default()
        });
        stage.post_process.tone_map = tone_map;
        stage.post_process.exposure = exposure;
        stage
    };
    // The brighter picture reaches the shoulder of each curve.
    assert_alike(vec![
        ("aces", mapped(ToneMapMode::Aces, 1.0)),
        ("agx", mapped(ToneMapMode::AgX, 1.0)),
        ("cineon", mapped(ToneMapMode::Cineon, 1.0)),
        ("cineon bright", mapped(ToneMapMode::Cineon, 4.0)),
        ("neutral", mapped(ToneMapMode::Neutral, 1.0)),
        ("neutral bright", mapped(ToneMapMode::Neutral, 4.0)),
    ]);
}

/// Read back flat patches, not an image average: even if both backends develop the
/// same color error the independent reference and its single sRGB encode still fail.
#[test]
#[ignore = "requires an adapter supporting an HDR render target"]
fn agx_hdr_patches_match_reference_on_both_backends() {
    use tria_wgpu::wgpu::TextureFormat;

    let mut cpu = SoftwareFramebuffer::new(8, 8).unwrap();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(
            gpu.hdr_format(),
            TextureFormat::Rgba16Float,
            "a linear passthrough fallback does not exercise the AgX shader"
        );
        for (clear, exposure, expected) in [
            ([0.18, 0.18, 0.18, 1.0], 1.0, [128_u8, 128, 128, 255]),
            ([1.0, 0.125, 0.0025, 1.0], 4.0, [254, 191, 152, 255]),
            ([0.0, 1.0, 0.0, 1.0], 4.0, [201, 240, 173, 255]),
            ([0.0, 0.00125, 1.0, 1.0], 8.0, [168, 198, 255, 255]),
        ] {
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
            frame.clear = clear;
            frame.post_process.tone_map = ToneMapMode::AgX;
            frame.post_process.exposure = exposure;
            cpu.render(&frame).unwrap();
            let mapped = gpu.render_to_rgba(&frame, 8, 8).unwrap().rgba;
            assert_eq!(mapped.len(), 8 * 8 * 4);
            let (gpu_pixels, tail) = mapped.as_chunks::<4>();
            assert!(tail.is_empty());
            for (cpu_pixel, gpu_pixel) in cpu.pixels().iter().zip(gpu_pixels) {
                assert_eq!(*cpu_pixel, expected, "CPU, patch {clear:?}");
                for (actual, gold) in gpu_pixel.iter().zip(expected) {
                    // Input is stored in rgba16float; output is normalized to RGBA8.
                    assert!(
                        actual.abs_diff(gold) <= 1,
                        "{}: {clear:?} gives {gpu_pixel:?}, expected {expected:?}",
                        gpu.backend_label()
                    );
                }
            }
        }
    }
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn nearest_and_linear_samplers_keep_separate_cache_entries() {
    let texture = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255]).unwrap();
    let point = Arc::new(
        texture
            .clone()
            .with_filter(TextureFilter::Nearest)
            .with_mipmaps(),
    );
    let linear = Arc::new(texture);
    let eye = Vec3::Z * 10.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.1, 20.0).unwrap();
    let mut cases = Vec::new();
    for minified in [false, true] {
        let mut stage = Stage::default();
        for (x, texture) in [(-1.0, point.clone()), (1.0, linear.clone())] {
            let material = Material {
                texture: Some(texture),
                unlit: true,
                base_color_uv: if minified && x < 0.0 {
                    TextureTransform {
                        scale: [31.0, 1.0],
                        offset: [0.123, 0.0],
                        ..Default::default()
                    }
                } else {
                    TextureTransform::default()
                },
                ..Default::default()
            };
            add(
                &mut stage,
                MeshData::plane(2.0, 4.0).unwrap(),
                material,
                Vec3::X * x,
            );
        }
        cases.push(
            stage
                .extract_with_camera(view, projection, eye, true)
                .unwrap(),
        );
    }
    let mut cpu = SoftwareFramebuffer::new(80, 80).unwrap();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        eprintln!("nearest test adapter: {}", gpu.backend_label());
        for (case_id, frame) in cases.iter().enumerate() {
            cpu.render(frame).unwrap();
            let actual = gpu.render_to_rgba(frame, 80, 80).unwrap().rgba;
            assert_eq!(actual.len(), 80 * 80 * 4);
            let idx = |x: usize| 39 * 80 + x;
            let expected = |x: usize| {
                let u = (x as f32 + 0.5) / 40.0;
                let u = if case_id == 1 { u * 31.0 + 0.123 } else { u };
                if u.rem_euclid(1.0) < 0.5 {
                    [255, 0, 0, 255]
                } else {
                    [0, 255, 0, 255]
                }
            };
            for x in 1..39 {
                let gold = expected(x);
                assert_eq!(cpu.pixels()[idx(x)], gold, "CPU point at {x}");
                assert_eq!(
                    actual[4 * idx(x)..4 * idx(x) + 4],
                    gold,
                    "{} point at {x}",
                    gpu.backend_label()
                );
            }
            for x in 41..79 {
                let p = cpu.pixels()[idx(x)];
                assert!(
                    actual[4 * idx(x)..4 * idx(x) + 4]
                        .iter()
                        .zip(p)
                        .all(|(a, b)| a.abs_diff(b) <= 2),
                    "{} default linear sampling at {x}",
                    gpu.backend_label()
                );
            }
            let middle = &actual[4 * idx(59)..4 * idx(59) + 4];
            assert!(
                middle[0] > 100 && middle[1] > 100,
                "linear sampler must still interpolate"
            );
        }
    }
}
