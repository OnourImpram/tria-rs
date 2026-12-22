//! Spot and point light shadows and area lights must look the same on the CPU and the GPU.
//! Needs an adapter. Run with cargo test --test lights -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    AddressMode, CsmSettings, Frame, LightShadow, Material, PointLight, RectAreaLight,
    ShadingModel, SoftwareFramebuffer, SpotLight, Stage, Sun, Texture, encode_png,
};
use tria_scene::Node;
use tria_wgpu::{Options, Renderer};

const WIDTH: u32 = 320;
const HEIGHT: u32 = 200;

fn renderer(shadow_size: u32) -> Renderer {
    let renderer = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size,
        ..Default::default()
    }))
    .unwrap();
    eprintln!("GPU test adapter {:?}", renderer.adapter_info());
    renderer
}

fn add(stage: &mut Stage, mesh: MeshData, material: Material, at: Vec3) {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("object");
    node.transform_mut().set_translation(at);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
}

/// Floor, spheres from smooth metal to rough plastic, a box and a fence with holes.
fn scene() -> Stage {
    let mut stage = Stage::default();
    stage.lights.sun = None;
    add(
        &mut stage,
        MeshData::cuboid(16.0, 1.0, 16.0).unwrap(),
        Material {
            base_color: [0.7, 0.7, 0.72, 1.0],
            roughness: 0.35,
            ..Default::default()
        },
        Vec3::Y * -0.5,
    );
    for i in 0..4_u8 {
        let step = f32::from(i);
        add(
            &mut stage,
            MeshData::uv_sphere(0.6, 48, 32).unwrap(),
            Material {
                base_color: [0.9, 0.5, 0.25, 1.0],
                metallic: if i < 2 { 1.0 } else { 0.0 },
                roughness: 0.12 + 0.27 * step,
                clearcoat: if i == 3 { 1.0 } else { 0.0 },
                clearcoat_roughness: 0.1,
                sheen_color: if i == 2 { [0.2, 0.1, 0.3] } else { [0.0; 3] },
                sheen_roughness: 0.5,
                shading_model: if i == 3 {
                    ShadingModel::Physical
                } else {
                    ShadingModel::Standard
                },
                ..Default::default()
            },
            Vec3::new(-2.4 + 1.6 * step, 0.6, 0.4),
        );
    }
    add(
        &mut stage,
        MeshData::cuboid(0.5, 2.0, 0.5).unwrap(),
        Material::default(),
        Vec3::new(-0.8, 1.0, -1.6),
    );
    let holes = (0..16_u8)
        .flat_map(|i| {
            [
                230,
                230,
                230,
                if (i % 4 + i / 4) % 2 == 0 { 255 } else { 0 },
            ]
        })
        .collect();
    let holes = Texture::new(4, 4, holes)
        .unwrap()
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    add(
        &mut stage,
        MeshData::plane(1.6, 1.6).unwrap(),
        Material {
            texture: Some(Arc::new(holes)),
            alpha_cutoff: Some(0.5),
            double_sided: true,
            ..Default::default()
        },
        Vec3::new(1.4, 0.9, -1.2),
    );
    stage
}

fn spot(position: Vec3, target: Vec3, color: [f32; 3]) -> SpotLight {
    SpotLight {
        position,
        direction: target - position,
        color,
        intensity: 60.0,
        range: 20.0,
        inner_angle: 0.35,
        outer_angle: 0.55,
    }
}

fn shadow(light: usize) -> LightShadow {
    LightShadow {
        light,
        ..Default::default()
    }
}

fn frame(stage: &Stage) -> Frame {
    let eye = Vec3::new(1.0, 4.0, 7.0);
    let view = Mat4::look_at_rh(eye, Vec3::new(0.0, 0.5, 0.0), Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, WIDTH as f32 / HEIGHT as f32, 0.1, 60.0).unwrap();
    let mut frame = stage
        .extract_with_camera(view, projection, eye, true)
        .unwrap();
    frame.ambient = [0.02; 3];
    frame
}

/// Mean absolute difference per channel. Writes both pictures when `TRIA_IMAGES` is set.
fn difference(gpu: &mut Renderer, name: &str, frame: &Frame) -> f64 {
    let mut cpu = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    cpu.render(frame).unwrap();
    let image = gpu.render_to_rgba(frame, WIDTH, HEIGHT).unwrap();
    if let Ok(folder) = std::env::var("TRIA_IMAGES") {
        for (kind, pixels) in [("cpu", cpu.rgba8()), ("gpu", image.rgba.as_slice())] {
            let png = encode_png(WIDTH, HEIGHT, pixels).unwrap();
            std::fs::write(format!("{folder}/{name}-{kind}.png"), png).unwrap();
        }
    }
    let pairs = cpu.rgba8().iter().zip(&image.rgba).enumerate();
    let colors = pairs.filter(|(i, _)| i % 4 != 3);
    let sum: u64 = colors.map(|(_, (a, b))| u64::from(a.abs_diff(*b))).sum();
    let mean = sum as f64 / f64::from(WIDTH * HEIGHT * 3);
    let lit = cpu.pixels().iter().filter(|p| p[0] > 60).count();
    eprintln!("{name}: mean difference {mean:.3} of 255, {lit} lit pixels");
    assert!(lit > 4000, "{name} is almost dark");
    mean
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn local_shadows_and_area_lights_agree_with_cpu() {
    let mut gpu = renderer(1024);
    let mut results = Vec::new();

    // Four spots, the largest number with a shadow.
    let mut stage = scene();
    stage.lights.spots = vec![
        spot(Vec3::new(5.0, 6.0, 3.0), Vec3::ZERO, [1.0, 0.6, 0.4]),
        spot(Vec3::new(-5.0, 5.0, 3.0), Vec3::ZERO, [0.3, 0.5, 1.0]),
        spot(
            Vec3::new(1.0, 5.0, -5.0),
            Vec3::new(1.0, 0.0, 0.0),
            [0.9; 3],
        ),
        spot(
            Vec3::new(-2.0, 7.0, 0.0),
            Vec3::new(-2.0, 0.0, 0.0),
            [0.5; 3],
        ),
    ];
    let plain = frame(&stage);
    results.push((
        "spots without shadow",
        difference(&mut gpu, "spots-off", &plain),
    ));
    stage.lights.spot_shadows = (0..4).map(shadow).collect();
    let shaded = frame(&stage);
    results.push(("four spots", difference(&mut gpu, "spots", &shaded)));
    let before = gpu.render_to_rgba(&plain, WIDTH, HEIGHT).unwrap();
    let after = gpu.render_to_rgba(&shaded, WIDTH, HEIGHT).unwrap();
    assert!(before.rgba != after.rgba, "the shadows do nothing");
    assert_eq!(before.stats.shadow_draws, 7);
    assert_eq!(after.stats.shadow_draws, 5 * 7);

    // Cascades, one and two spots, and both point lights share one array. Some of these
    // counts are multiples of 6, which the GL backend would turn into a cube map.
    stage.lights.sun = Some(Sun {
        direction: Vec3::new(0.4, 0.8, -0.3),
        color: [0.6; 3],
    });
    stage.lights.points = vec![
        PointLight {
            position: Vec3::new(0.0, 1.8, 1.6),
            color: [1.0, 0.8, 0.5],
            intensity: 6.0,
            range: 12.0,
        },
        PointLight {
            position: Vec3::new(3.0, 2.0, -2.5),
            color: [0.4, 1.0, 0.6],
            intensity: 8.0,
            range: 12.0,
        },
    ];
    for (cascades, spots, points) in [(2, 0, 1), (3, 1, 1), (4, 2, 0), (4, 4, 2)] {
        stage.csm = Some(CsmSettings {
            cascade_count: cascades,
            resolution: 512,
            max_distance: 30.0,
            ..Default::default()
        });
        stage.lights.spot_shadows = (0..spots).map(shadow).collect();
        stage.lights.point_shadows = (0..points).map(shadow).collect();
        let name = format!("mixed-{cascades}-{spots}-{points}");
        results.push(("mixed", difference(&mut gpu, &name, &frame(&stage))));
    }

    // Area lights: a soft box above, a strip across the horizon and one seen from behind.
    let mut stage = scene();
    stage.lights.rects = vec![
        RectAreaLight {
            position: Vec3::new(0.0, 3.0, -2.0),
            orientation: Quat::from_axis_angle(Vec3::X, -2.4).unwrap(),
            width: 3.0,
            height: 1.0,
            color: [1.0, 0.95, 0.9],
            intensity: 6.0,
        },
        RectAreaLight {
            position: Vec3::new(4.0, 0.3, 0.0),
            orientation: Quat::from_axis_angle(Vec3::Y, 1.570_796_4).unwrap(),
            width: 4.0,
            height: 2.0,
            color: [0.2, 0.4, 1.0],
            intensity: 3.0,
        },
        RectAreaLight {
            position: Vec3::new(0.0, 2.0, 0.0),
            orientation: Quat::from_axis_angle(Vec3::X, 1.570_796_4).unwrap(),
            intensity: 50.0,
            ..Default::default()
        },
    ];
    results.push(("area lights", difference(&mut gpu, "area", &frame(&stage))));

    // Without a default shadow map the local shadows still get one.
    let mut gpu = renderer(0);
    stage.lights.spots = vec![spot(Vec3::new(5.0, 6.0, 3.0), Vec3::ZERO, [1.0; 3])];
    stage.lights.spot_shadows = vec![shadow(0)];
    results.push(("size 0", difference(&mut gpu, "size-0", &frame(&stage))));

    for (name, mean) in results {
        assert!(mean < 1.5, "{name}: mean difference {mean:.3} of 255");
    }
}
