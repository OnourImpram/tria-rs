//! The CPU and the GPU renderer draw depth of field, motion blur, grain and outlines alike. Needs
//! an adapter, so run with cargo test --test post -- --ignored. With `TRIA_POST_OUT` set to a
//! folder the images are written there, the CPU on the left.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria::{prelude::*, render::encode_png};
use tria_wgpu::{Options, Renderer};

const SIZE: (u32, u32) = (300, 200);

/// Mean absolute difference per color channel, out of 255. Smooth edges get some more.
const LIMITS: [f64; 2] = [1.5, 4.0];

fn add(stage: &mut Stage, mesh: MeshData, material: Material, position: Vec3) -> NodeId {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("");
    node.transform_mut().set_translation(position);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    node
}

fn color(r: f32, g: f32, b: f32) -> Material {
    Material {
        base_color: [r, g, b, 1.0],
        roughness: 0.6,
        ..Default::default()
    }
}

/// Four objects in a row that leads away from the camera, on a wide floor.
fn stage() -> (Stage, [NodeId; 4]) {
    let mut stage = Stage::default();
    let down = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
    let plane = MeshData::plane(40.0, 40.0)
        .unwrap()
        .transformed(Mat4::from_quat(down).unwrap())
        .unwrap();
    add(&mut stage, plane, color(0.6, 0.6, 0.62), Vec3::ZERO);
    let ball = || MeshData::uv_sphere(0.7, 48, 32).unwrap();
    let cube = || MeshData::cuboid(1.1, 1.4, 1.1).unwrap();
    let nodes = [
        (ball(), color(0.9, 0.25, 0.1), Vec3::new(-1.3, 0.7, 2.4)),
        (cube(), color(0.1, 0.5, 0.9), Vec3::new(0.0, 0.7, 0.0)),
        (ball(), color(0.2, 0.8, 0.3), Vec3::new(1.0, 0.7, -1.6)),
        (cube(), color(0.95, 0.8, 0.2), Vec3::new(2.6, 0.7, -6.0)),
    ]
    .map(|(mesh, material, at)| add(&mut stage, mesh, material, at));
    (stage, nodes)
}

const EYE: Vec3 = Vec3::new(0.0, 1.8, 6.0);

fn perspective(eye: Vec3, target: Vec3) -> Mat4 {
    let aspect = SIZE.0 as f32 / SIZE.1 as f32;
    PerspectiveCamera::new(eye, target, Vec3::Y, 0.8, aspect, 0.1, 100.0)
        .and_then(|camera| camera.view_projection_matrix())
        .unwrap()
}

fn main_view() -> Mat4 {
    perspective(EYE, Vec3::new(0.3, 0.7, 0.0))
}

fn orthographic() -> Mat4 {
    let view = Mat4::look_at_rh(EYE, Vec3::new(0.3, 0.7, 0.0), Vec3::Y).unwrap();
    Mat4::orthographic_rh_zo(-3.6, 3.6, -2.4, 2.4, 0.1, 60.0)
        .unwrap()
        .mul_mat4(view)
}

struct Case {
    name: &'static str,
    frame: Frame,
}

fn case(name: &'static str, stage: &Stage, view: Mat4) -> Case {
    let frame = stage.frame(view, EYE).unwrap();
    Case { name, frame }
}

fn assert_alike(cases: &[Case]) {
    let mut report = Vec::new();
    for (sample_count, force_tier1) in [(1, false), (1, true), (4, false)] {
        let options = Options {
            sample_count,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        };
        let mut gpu = pollster::block_on(Renderer::headless(options)).unwrap();
        for case in cases {
            let mut cpu = SoftwareFramebuffer::new(SIZE.0, SIZE.1).unwrap();
            cpu.render(&case.frame).unwrap();
            let actual = gpu.render_to_rgba(&case.frame, SIZE.0, SIZE.1).unwrap();
            let (cpu, gpu_pixels) = (cpu.rgba8(), &actual.rgba);
            let sum: f64 = cpu
                .as_chunks::<4>()
                .0
                .iter()
                .zip(gpu_pixels.as_chunks::<4>().0)
                .flat_map(|(a, b)| (0..3).map(|k| f64::from(a[k].abs_diff(b[k]))))
                .sum();
            let mean = sum / f64::from(SIZE.0 * SIZE.1 * 3);
            let label = format!("{} x{}", gpu.backend_label(), gpu.sample_count());
            eprintln!("{label:24} {:18} {mean:.3}", case.name);
            if let Some(folder) = std::env::var_os("TRIA_POST_OUT") {
                let row = SIZE.0 as usize * 4;
                let both: Vec<u8> = cpu
                    .chunks_exact(row)
                    .zip(gpu_pixels.chunks_exact(row))
                    .flat_map(|(a, b)| [a, b].concat())
                    .collect();
                let png = encode_png(SIZE.0 * 2, SIZE.1, &both).unwrap();
                let file = format!("{}-{sample_count}-{force_tier1}.png", case.name);
                std::fs::write(std::path::Path::new(&folder).join(file), png).unwrap();
            }
            let limit = LIMITS[usize::from(gpu.sample_count() > 1)];
            report.push((case.name, mean, mean < limit));
        }
    }
    assert!(report.iter().all(|r| r.2), "mean differences: {report:?}");
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn depth_of_field_agrees() {
    let (mut stage, _) = stage();
    stage.post_process = PostProcessConfig {
        dof_enabled: true,
        dof_focus_distance: 6.2,
        dof_aperture: 0.04,
        dof_max_blur: 0.05,
        tone_map: ToneMapMode::Aces,
        ..Default::default()
    };
    let mut cases = vec![
        case("middle", &stage, main_view()),
        case("orthographic", &stage, orthographic()),
    ];
    stage.post_process.dof_focus_distance = 14.0;
    cases.push(case("far", &stage, main_view()));
    stage.post_process.dof_focus_distance = 3.6;
    cases.push(case("near", &stage, main_view()));
    stage.post_process.ssao_enabled = true;
    stage.post_process.bloom_enabled = true;
    cases.push(case("near_ao_bloom", &stage, main_view()));
    assert_alike(&cases);
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn motion_blur_and_grain_agree() {
    let (mut stage, _) = stage();
    stage.post_process.motion_blur_enabled = true;
    stage.post_process.motion_blur_shutter = 1.0;
    let mut cases = vec![case("still", &stage, main_view())];
    let target = Vec3::new(0.3, 0.7, 0.0);
    for (name, eye, target) in [
        ("pan", EYE, target + Vec3::X * 0.3),
        ("dolly", EYE + Vec3::Z * 0.4, target),
        ("truck", EYE + Vec3::X * 0.3, target),
    ] {
        stage
            .record_temporal_history(perspective(eye, target))
            .unwrap();
        cases.push(case(name, &stage, main_view()));
    }
    stage.post_process = PostProcessConfig {
        film_grain: 0.6,
        ..Default::default()
    };
    stage.time = 2.5;
    cases.push(case("grain", &stage, main_view()));
    assert_alike(&cases);
}

/// A disc cut out of a square by its alpha.
fn cutout() -> Material {
    let texels = (0..64 * 64).flat_map(|i| {
        let (x, y) = ((i % 64) as f32 - 31.5, (i / 64) as f32 - 31.5);
        let alpha = if x.hypot(y) < 26.0 { 255 } else { 0 };
        [255, 255, 255, alpha]
    });
    let texture = Texture::new(64, 64, texels.collect())
        .unwrap()
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    Material {
        texture: Some(Arc::new(texture)),
        alpha_cutoff: Some(0.5),
        double_sided: true,
        ..color(0.8, 0.3, 0.7)
    }
}

#[test]
#[ignore = "requires a GPU or software adapter"]
fn outlines_agree() {
    let (mut stage, nodes) = stage();
    // The blue cube hides a part of the green ball and that a part of the yellow cube.
    for node in [nodes[2], nodes[3]] {
        stage.set_node_selected(node, true).unwrap();
    }
    let mut cases = Vec::new();
    for (name, width) in [
        ("thin", 1.0),
        ("default", 2.0),
        ("wide", 7.5),
        ("widest", 16.0),
    ] {
        stage.post_process.outline_width = width;
        cases.push(case(name, &stage, main_view()));
    }
    stage.post_process.outline_width = 3.0;
    let glass = Material {
        base_color: [0.3, 0.8, 0.9, 0.35],
        ..color(0.0, 0.0, 0.0)
    };
    let ball = MeshData::uv_sphere(0.5, 32, 24).unwrap();
    let ball = add(&mut stage, ball, glass, Vec3::new(1.6, 1.6, 1.0));
    let sign = MeshData::plane(1.2, 1.2).unwrap();
    let sign = add(&mut stage, sign, cutout(), Vec3::new(-0.6, 1.9, 0.6));
    stage.set_node_selected(ball, true).unwrap();
    stage.set_node_selected(sign, true).unwrap();
    cases.push(case("glass_and_cutout", &stage, main_view()));
    cases.push(case("orthographic_line", &stage, orthographic()));
    let target = Vec3::new(0.3, 0.7, 0.0);
    stage
        .record_temporal_history(perspective(EYE + Vec3::Z * 0.4, target))
        .unwrap();
    stage.post_process = PostProcessConfig {
        dof_enabled: true,
        dof_focus_distance: 6.2,
        dof_aperture: 0.04,
        motion_blur_enabled: true,
        film_grain: 0.3,
        ssao_enabled: true,
        bloom_enabled: true,
        vignette: 0.2,
        tone_map: ToneMapMode::Aces,
        ..stage.post_process
    };
    cases.push(case("everything", &stage, main_view()));
    assert_alike(&cases);
}

/// What the masks need from the renderer: skins, morphs, mirrored models, custom shaders and
/// images of any size.
#[test]
#[ignore = "requires a GPU or software adapter"]
fn outlines_follow_the_drawn_shape() {
    let (graph, output) = tria_shader::presets::marble();
    let shader = graph.compile_wgsl(output).unwrap();
    let shader = CustomShaderSource::new("marble", shader.wgsl);
    let mut gpu = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 0,
        ..Default::default()
    }))
    .unwrap();
    for kind in ["skin", "morph", "mirror", "shader"] {
        let mut stage = Stage::default();
        stage.post_process.outline_width = 3.0;
        stage.post_process.outline_color = [1.0, 0.0, 0.0, 1.0];
        let mut mesh = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
        let mut material = Material {
            base_color: [0.0, 0.3, 0.3, 1.0],
            unlit: true,
            ..Default::default()
        };
        let count = mesh.vertices().len();
        match kind {
            "skin" => {
                mesh.set_joints(Some(vec![[0; 4]; count])).unwrap();
                mesh.set_weights(Some(vec![[1.0, 0.0, 0.0, 0.0]; count]))
                    .unwrap();
            }
            "morph" => {
                let target = MorphTarget {
                    position_deltas: vec![[0.8, 0.0, 0.0]; count],
                    ..Default::default()
                };
                mesh.set_morph_targets(vec![target]).unwrap();
            }
            "shader" => {
                let handle = stage.register_shader(shader.clone());
                material.unlit = false;
                material.shading_model = ShadingModel::CustomShader(handle);
            }
            _ => {}
        }
        let skin = (kind == "skin").then_some(0);
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(material);
        let node = stage.scene.add_root(Node::new(kind)).unwrap();
        stage.attach_skinned(node, mesh, material, skin).unwrap();
        match kind {
            "skin" => {
                let moved = Mat4::from_translation(Vec3::new(0.7, 0.4, 0.0));
                stage.skin_palettes = vec![SkinPalette::new(vec![moved])];
            }
            "morph" => stage.set_node_morph_weights(node, vec![1.0]),
            "mirror" => {
                let mut node = stage.scene.node_mut(node).unwrap();
                node.transform_mut().set_scale(Vec3::new(-1.5, 0.7, 1.0));
            }
            _ => {}
        }
        stage.set_node_selected(node, true).unwrap();
        let frame = stage.frame(main_view(), EYE).unwrap();
        let mut cpu = SoftwareFramebuffer::new(SIZE.0, SIZE.1).unwrap();
        cpu.render(&frame).unwrap();
        let image = gpu.render_to_rgba(&frame, SIZE.0, SIZE.1).unwrap().rgba;
        let line = |p: &[u8; 4]| *p == [255, 0, 0, 255];
        let expected = cpu.pixels().iter().filter(|p| line(p)).count();
        let pairs = cpu.pixels().iter().zip(image.as_chunks::<4>().0);
        let wrong = pairs.filter(|(a, b)| line(a) != line(b)).count();
        eprintln!("{kind}: {expected} pixels of outline, {wrong} differ");
        assert!(expected > 300, "{kind}: {expected}");
        assert!(wrong * 50 < expected, "{kind}: {wrong} of {expected}");
    }

    let (mut stage, nodes) = stage();
    stage.set_node_selected(nodes[1], true).unwrap();
    stage.post_process = PostProcessConfig {
        dof_enabled: true,
        motion_blur_enabled: true,
        ..PostProcessConfig::cinematic()
    };
    let frame = stage.frame(main_view(), EYE).unwrap();
    for (width, height) in [(1, 1), (2, 3), (131, 65)] {
        gpu.render_to_rgba(&frame, width, height).unwrap();
    }
}
