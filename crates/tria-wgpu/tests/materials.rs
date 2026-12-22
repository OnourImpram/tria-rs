//! The CPU and the GPU renderer draw every material model alike. Needs an adapter, so run with
//! cargo test --test materials -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria::prelude::*;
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
    assert_alike(vec![
        ("off", stage(glossy(0.0, [1.0; 3], 0.0))),
        ("tinted", stage(glossy(1.0, [4.0, 1.0, 0.2], 0.0))),
        ("half metal", stage(glossy(0.5, [0.2, 0.4, 1.0], 0.5))),
        ("environment", studio),
    ]);
}
