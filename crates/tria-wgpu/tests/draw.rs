//! More directional lights must look the same on the CPU and the GPU.
//! Needs an adapter. Run with cargo test --test draw -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Frame, Material, ShadingModel, SoftwareFramebuffer, Stage, encode_png,
};
use tria_scene::{Node, NodeId};
use tria_wgpu::{Options, Renderer};

const WIDTH: u32 = 320;
const HEIGHT: u32 = 200;

fn renderer() -> Renderer {
    let renderer = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 0,
        ..Default::default()
    }))
    .unwrap();
    eprintln!("GPU test adapter {:?}", renderer.adapter_info());
    renderer
}

fn add(stage: &mut Stage, mesh: MeshData, material: Material, at: Vec3) -> NodeId {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("object");
    node.transform_mut().set_translation(at);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    node
}

fn floor(stage: &mut Stage) {
    let gray = Material {
        base_color: [0.6, 0.6, 0.62, 1.0],
        roughness: 0.7,
        ..Default::default()
    };
    let floor = MeshData::cuboid(12.0, 1.0, 12.0).unwrap();
    add(stage, floor, gray, Vec3::Y * -0.5);
}

fn frame(stage: &Stage) -> Frame {
    let eye = Vec3::new(1.0, 3.5, 6.5);
    let view = Mat4::look_at_rh(eye, Vec3::new(0.0, 0.6, 0.0), Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, WIDTH as f32 / HEIGHT as f32, 0.1, 60.0).unwrap();
    stage
        .extract_with_camera(view, projection, eye, true)
        .unwrap()
}

/// Mean absolute difference per channel. Writes both pictures when `TRIA_IMAGES` is set.
fn difference(gpu: &mut Renderer, name: &str, frame: &Frame) -> f64 {
    let mut cpu = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    cpu.render(frame).unwrap();
    let image = gpu.render_to_rgba(frame, WIDTH, HEIGHT).unwrap();
    if let Ok(folder) = std::env::var("TRIA_IMAGES") {
        let folder = std::path::Path::new(&folder);
        for (side, pixels) in [("cpu", cpu.rgba8()), ("gpu", &image.rgba[..])] {
            let png = encode_png(WIDTH, HEIGHT, pixels).unwrap();
            std::fs::write(folder.join(format!("{name}-{side}.png")), png).unwrap();
        }
    }
    let pairs = cpu.rgba8().iter().zip(&image.rgba).enumerate();
    let colors = pairs.filter(|(i, _)| i % 4 != 3);
    let sum: u64 = colors.map(|(_, (a, b))| u64::from(a.abs_diff(*b))).sum();
    let mean = sum as f64 / f64::from(WIDTH * HEIGHT * 3);
    eprintln!("{name}: mean difference {mean:.4} of 255");
    mean
}

#[test]
#[ignore = "requires a hardware or software GPU adapter"]
fn directional_lights_match() {
    let mut stage = Stage::default();
    floor(&mut stage);
    for (i, shading_model) in [
        ShadingModel::Standard,
        ShadingModel::Physical,
        ShadingModel::Toon { steps: 3 },
        ShadingModel::Unlit,
    ]
    .into_iter()
    .enumerate()
    {
        let material = Material {
            base_color: [0.9, 0.7, 0.5, 1.0],
            roughness: 0.3,
            shading_model,
            clearcoat: if i == 1 { 0.8 } else { 0.0 },
            ..Default::default()
        };
        let ball = MeshData::uv_sphere(0.7, 48, 32).unwrap();
        let at = Vec3::new(-2.4 + 1.6 * i as f32, 0.7, 0.0);
        add(&mut stage, ball, material, at);
    }
    let light = |x, y, z, color| DirectionalLight {
        direction: Vec3::new(x, y, z),
        color,
        intensity: 2.5,
    };
    stage.lights.directionals = vec![
        light(3.0, 1.0, 1.0, [1.0, 0.3, 0.2]),
        light(-2.0, 0.5, 2.0, [0.2, 0.4, 1.0]),
        light(0.0, 1.0, -3.0, [0.3, 1.0, 0.4]),
    ];
    stage.lights.sun.as_mut().unwrap().color = [0.5; 3];
    // Between other lights in the buffer.
    stage.lights.points.push(tria_render::PointLight {
        position: Vec3::new(0.0, 2.0, 2.0),
        color: [1.0; 3],
        intensity: 4.0,
        range: 9.0,
    });
    stage.lights.rects.push(tria_render::RectAreaLight {
        position: Vec3::new(0.0, 1.0, 3.0),
        ..Default::default()
    });

    let mut gpu = renderer();
    let mean = difference(&mut gpu, "directionals", &frame(&stage));
    assert!(mean < 1.5, "mean difference {mean}");
    // The same picture with the sun as one of the extra lights.
    let with_sun = frame(&stage);
    let sun = stage.lights.sun.take().unwrap();
    stage.lights.directionals.insert(
        0,
        DirectionalLight {
            direction: sun.direction * 5.0,
            color: sun.color,
            intensity: 1.0,
        },
    );
    let without = frame(&stage);
    let draw = |gpu: &mut Renderer, frame| gpu.render_to_rgba(frame, WIDTH, HEIGHT).unwrap();
    let (a, b) = (
        draw(&mut gpu, &with_sun).rgba,
        draw(&mut gpu, &without).rgba,
    );
    let most = a.iter().zip(&b).map(|(a, b)| a.abs_diff(*b)).max();
    assert!(most <= Some(1), "{most:?}");
}
