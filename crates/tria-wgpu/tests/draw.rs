//! Directional lights, shadow switches, wide lines and sprites must look the same on the CPU and the GPU.
//! Needs an adapter. Run with cargo test --test draw -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, DirectionalLight, Frame, LightShadow, Material, NodeShadows, PointLight,
    RectAreaLight, ShadingModel, SoftwareFramebuffer, SpotLight, Stage, encode_png,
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
    stage.lights.points.push(PointLight {
        position: Vec3::new(0.0, 2.0, 2.0),
        color: [1.0; 3],
        intensity: 4.0,
        range: 9.0,
    });
    stage.lights.rects.push(RectAreaLight {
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

#[test]
#[ignore = "requires a hardware or software GPU adapter"]
fn shadow_switches_match() {
    let mut stage = Stage::default();
    floor(&mut stage);
    // Equal boxes, which only the switches keep out of one batch.
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(0.7, 1.4, 0.7).unwrap());
    let material = stage.materials.insert(Material::default());
    for (i, (cast, receive)) in [(true, true), (false, true), (true, false), (false, false)]
        .into_iter()
        .enumerate()
    {
        let mut node = Node::new("box");
        let at = Vec3::new(-2.4 + 1.6 * i as f32, 0.7, 0.0);
        node.transform_mut().set_translation(at);
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, material).unwrap();
        let shadows = NodeShadows { cast, receive };
        stage.set_node_shadows(node, shadows).unwrap();
    }
    let sun = stage.lights.sun.as_mut().unwrap();
    // Low, so that the boxes shade each other.
    sun.direction = Vec3::new(-0.9, 0.6, 0.35);
    sun.color = [2.0; 3];
    stage.csm = Some(CsmSettings {
        max_distance: 20.0,
        ..Default::default()
    });
    stage.lights.spots.push(SpotLight {
        position: Vec3::new(4.0, 3.0, 3.0),
        direction: Vec3::new(-1.0, -0.7, -0.7),
        color: [1.0, 0.7, 0.5],
        intensity: 40.0,
        range: 20.0,
        inner_angle: 0.5,
        outer_angle: 0.7,
    });
    stage.lights.points.push(PointLight {
        position: Vec3::new(0.0, 2.5, -2.0),
        color: [0.5, 0.7, 1.0],
        intensity: 12.0,
        range: 20.0,
    });
    let mut gpu = renderer();
    let soft = frame(&stage);
    stage.lights.spot_shadows.push(LightShadow::default());
    stage.lights.point_shadows.push(LightShadow::default());
    let hard = frame(&stage);
    let mean = difference(&mut gpu, "shadow-switches", &hard);
    assert!(mean < 1.5, "mean difference {mean}");
    // Floor, and one batch with the two boxes that cast, in 4 cascades and 7 more maps.
    let stats = |gpu: &mut Renderer, frame| gpu.render_to_rgba(frame, WIDTH, HEIGHT).unwrap().stats;
    assert_eq!(stats(&mut gpu, &soft).shadow_draws, 2 * 4);
    assert_eq!(stats(&mut gpu, &hard).shadow_draws, 2 * 11);
    // The switches change the picture on the GPU.
    let nodes: Vec<NodeId> = stage.scene.roots().to_vec();
    for node in nodes {
        stage
            .set_node_shadows(node, NodeShadows::default())
            .unwrap();
    }
    let all = frame(&stage);
    let draw = |gpu: &mut Renderer, frame| gpu.render_to_rgba(frame, WIDTH, HEIGHT).unwrap().rgba;
    assert!(draw(&mut gpu, &all) != draw(&mut gpu, &hard));
}
