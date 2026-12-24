//! Directional lights, shadow switches, wide lines and sprites must look the same on the CPU and the GPU.
//! Needs an adapter. Run with cargo test --test draw -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, CsmSettings, DirectionalLight, Fog, Frame, LightShadow, LineStyle, Material,
    NodeShadows, PointLight, PointStyle, RectAreaLight, ShadingModel, SizeUnit,
    SoftwareFramebuffer, SpotLight, Stage, Texture, encode_png,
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

fn vertices(points: impl IntoIterator<Item = Vec3>) -> Vec<Vertex> {
    let vertex = |position| Vertex {
        position,
        normal: Vec3::Y,
        uv: [0.0; 2],
    };
    points.into_iter().map(vertex).collect()
}

/// A coil that climbs, one line through all points, red below and blue above.
fn coil(points: u32) -> MeshData {
    let at = |i: u32| {
        let t = i as f32 / (points - 1) as f32;
        let turn = t * 18.0;
        Vec3::new(turn.cos() * 0.7, t * 2.0, turn.sin() * 0.7)
    };
    let indices = (1..points).flat_map(|i| [i - 1, i]).collect();
    let mut mesh = MeshData::from_lines(vertices((0..points).map(at)), indices).unwrap();
    let colors = (0..points).map(|i| i as f32 / (points - 1) as f32);
    let colors = colors.map(|t| [1.0 - t, 0.3, t, 1.0]).collect();
    mesh.set_colors(Some(colors)).unwrap();
    mesh
}

#[test]
#[ignore = "requires a hardware or software GPU adapter"]
fn wide_lines_match() {
    let mut stage = Stage::default();
    floor(&mut stage);
    // Neither changes a line.
    stage.lights.fog = Fog::Exp2 {
        color: [0.5; 3],
        density: 0.05,
    };
    let styles = [
        LineStyle {
            width: 5.0,
            ..Default::default()
        },
        LineStyle {
            width: 0.12,
            units: SizeUnit::World,
            ..Default::default()
        },
        LineStyle {
            width: 4.0,
            dash: 0.3,
            gap: 0.15,
            dash_offset: 0.1,
            ..Default::default()
        },
    ];
    let mut mesh = coil(120);
    for (i, line) in styles.into_iter().enumerate() {
        let material = Material {
            base_color: [1.0, 1.0, 1.0, if i == 1 { 0.5 } else { 1.0 }],
            emissive: [0.0, if i == 2 { 0.4 } else { 0.0 }, 0.0],
            line: Some(line),
            ..Default::default()
        };
        add(
            &mut stage,
            mesh.clone(),
            material,
            Vec3::X * (i as f32 * 2.0 - 2.0),
        );
        // Sharp corners once.
        mesh = if i == 0 { coil(18) } else { coil(60) };
    }
    // The edges of a box behind glass, and a line that leaves the view on both sides.
    let edges = MeshData::cuboid(1.0, 1.0, 1.0).unwrap().edges(0.1).unwrap();
    let thick = |width| Material {
        base_color: [1.0, 0.8, 0.1, 1.0],
        line: Some(LineStyle {
            width,
            ..Default::default()
        }),
        ..Default::default()
    };
    add(&mut stage, edges, thick(3.0), Vec3::new(1.0, 0.5, 2.0));
    let ends = [Vec3::new(-90.0, 0.1, 1.0), Vec3::new(30.0, 0.1, 9.0)];
    let long = MeshData::from_lines(vertices(ends), vec![0, 1]).unwrap();
    add(&mut stage, long, thick(7.0), Vec3::ZERO);
    let glass = Material {
        base_color: [0.3, 0.6, 1.0, 0.4],
        unlit: true,
        double_sided: true,
        ..Default::default()
    };
    let pane = MeshData::plane(1.6, 1.6).unwrap();
    add(&mut stage, pane, glass, Vec3::new(1.0, 0.8, 3.0));

    let mut gpu = renderer();
    let mean = difference(&mut gpu, "wide-lines", &frame(&stage));
    assert!(mean < 1.5, "mean difference {mean}");
}

#[test]
#[ignore = "requires a hardware or software GPU adapter"]
fn styled_lines_sample_constant_and_one_dimensional_uvs() {
    // A zero-area UV footprint is common for a colored line or a line
    // sampling a palette texel. It must not be read as black/NaN even with
    // the default linear/anisotropic sampler. A rank-one UV gradient and
    // nearest sampling are positive controls.
    use tria_render::TextureFilter;
    let base = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255])
        .unwrap()
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    let linear = Arc::new(base.clone());
    let nearest = Arc::new(base.with_filter(TextureFilter::Nearest));

    let mut stage = Stage::default();
    let cases = [
        (None, [0.0, 0.0], [0.0, 0.0], [0., 0., 1., 1.]),
        (Some(linear.clone()), [0.25, 0.5], [0.25, 0.5], [1.; 4]),
        (Some(linear.clone()), [0.75, 0.5], [0.75, 0.5], [1.; 4]),
        (Some(linear), [-0.5, 0.5], [1.5, 0.5], [1.; 4]),
        (Some(nearest), [0.75, 0.5], [0.75, 0.5], [1.; 4]),
    ];
    for (i, (texture, a, b, base_color)) in cases.into_iter().enumerate() {
        let y = 0.8 - i as f32 * 0.4;
        let mesh = MeshData::from_lines(
            vec![
                Vertex {
                    position: Vec3::new(-0.8, y, 0.3),
                    normal: Vec3::Z,
                    uv: a,
                },
                Vertex {
                    position: Vec3::new(0.8, y, 0.3),
                    normal: Vec3::Z,
                    uv: b,
                },
            ],
            vec![0, 1],
        )
        .unwrap();
        let material = Material {
            texture,
            base_color,
            line: Some(LineStyle {
                width: 9.,
                ..Default::default()
            }),
            ..Default::default()
        };
        add(&mut stage, mesh, material, Vec3::ZERO);
    }
    let f = stage.extract(Mat4::IDENTITY, Vec3::Z, true).unwrap();
    let mut cpu = SoftwareFramebuffer::new(WIDTH, HEIGHT).unwrap();
    cpu.render(&f).unwrap();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let image = gpu.render_to_rgba(&f, WIDTH, HEIGHT).unwrap();
        let (pixels, remainder) = image.rgba.as_chunks::<4>();
        assert!(remainder.is_empty());
        let red = [255, 0, 0, 255];
        let green = [0, 255, 0, 255];
        let blue = [0, 0, 255, 255];
        for (x, y, expected) in [
            (160, 20, blue),
            (160, 60, red),
            (160, 100, green),
            (64, 140, red),
            (256, 140, green),
            (160, 180, green),
        ] {
            let index = (y * WIDTH + x) as usize;
            assert_eq!(cpu.pixels()[index], expected, "CPU pixel {x},{y}");
            assert_eq!(
                pixels[index],
                expected,
                "{} pixel {x},{y}",
                gpu.backend_label()
            );
        }
    }
}

#[test]
#[ignore = "requires a hardware or software GPU adapter"]
fn sprites_and_sized_points_match() {
    // A disc with soft edges and a white corner that shows which way is up.
    let texel = |i: usize| {
        let [x, y] = [i % 32, i / 32].map(|v| (v as f32 - 15.5) / 16.0);
        let alpha = (1.0 - x.hypot(y)).clamp(0.0, 0.25) * 4.0;
        let corner = x < 0.0 && y < 0.0;
        let green = if corner { 255 } else { (y * 60.0 + 80.0) as u8 };
        [255, green, 40, (alpha * 255.0) as u8]
    };
    let clamp = AddressMode::ClampToEdge;
    let disc = Texture::new(32, 32, (0..32 * 32).flat_map(texel).collect()).unwrap();
    let disc = Arc::new(disc.with_address_modes(clamp, clamp));

    let mut stage = Stage::default();
    floor(&mut stage);
    let sprite = |point, blend| Material {
        texture: Some(disc.clone()),
        blend,
        alpha_cutoff: (!blend).then_some(0.5),
        point: Some(point),
        ..Default::default()
    };
    let dot = || MeshData::from_points(vertices([Vec3::ZERO]), vec![0]).unwrap();
    let standing = PointStyle {
        size: [1.0, 1.5],
        anchor: [0.5, 1.0],
        ..Default::default()
    };
    for i in 0..4 {
        let at = Vec3::new(i as f32 - 2.0, 0.0, 1.5 - i as f32 * 1.5);
        add(&mut stage, dot(), sprite(standing, i % 2 == 1), at);
    }
    let marker = PointStyle {
        size: [40.0, 24.0],
        units: SizeUnit::Pixels,
        rotation: 0.6,
        ..Default::default()
    };
    add(
        &mut stage,
        dot(),
        sprite(marker, true),
        Vec3::new(2.0, 1.5, 0.0),
    );
    // A cloud of squares whose size falls with the distance, and one that is always 3 pixels.
    let spread = |i: u32, k: f32| (i as f32 * k).fract() - 0.5;
    let cloud = (0..400).map(|i| {
        let at = Vec3::new(spread(i, 0.618), spread(i, 0.324), spread(i, 0.755));
        at * 2.5 + Vec3::Y * 1.5
    });
    let cloud = MeshData::from_points(vertices(cloud), (0..400).collect()).unwrap();
    for (units, size, x) in [(SizeUnit::World, 0.06, -0.8), (SizeUnit::Pixels, 3.0, 1.4)] {
        let material = Material {
            base_color: [0.2, 0.9, 0.5, 1.0],
            point: Some(PointStyle {
                size: [size; 2],
                units,
                ..Default::default()
            }),
            ..Default::default()
        };
        add(&mut stage, cloud.clone(), material, Vec3::X * x);
    }

    let mut gpu = renderer();
    let mean = difference(&mut gpu, "sprites", &frame(&stage));
    assert!(mean < 1.5, "mean difference {mean}");
}
