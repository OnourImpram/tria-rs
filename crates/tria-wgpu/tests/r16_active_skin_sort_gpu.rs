//! Native adapter interaction regression for active-joint-only transparent
//! sort centers, including warm palette edits on unchanged draw resources.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SkinPalette};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

fn fixture(
    rest: f32,
    weights: [f32; 4],
    joints: [u16; 4],
    palette: &[f32],
    baked: Option<f32>,
    red_first: bool,
) -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    frame.clear = [0., 0., 0., 1.];
    if baked.is_none() {
        frame.skin_palettes.push(SkinPalette::new(
            palette
                .iter()
                .map(|&z| Mat4::from_translation(Vec3::Z * z))
                .collect(),
        ));
    }
    let mut scene = Scene::new();
    for red in [red_first, !red_first] {
        let z = if red { baked.unwrap_or(rest) } else { 0.5 };
        let mut mesh = MeshData::plane(1., 1.).unwrap();
        let skinned = red && baked.is_none();
        if skinned {
            let count = mesh.vertices().len();
            mesh = mesh
                .with_skinning(vec![joints; count], vec![weights; count])
                .unwrap();
        }
        let mut draw = Draw::new(
            scene
                .add_root(Node::new(if red { "red" } else { "blue" }))
                .unwrap(),
            Arc::new(mesh),
            Arc::new(Material {
                unlit: true,
                base_color: if red {
                    [1., 0., 0., 0.5]
                } else {
                    [0., 0., 1., 0.5]
                },
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::Z * z),
        )
        .unwrap();
        if skinned {
            draw = draw.with_skin(0);
        }
        frame.draws.push(draw);
    }
    frame
}
fn exact(a: &[u8], b: &[u8], label: &str) {
    assert_eq!(a.len(), b.len());
    assert_eq!(
        a.iter().zip(b).filter(|(a, b)| a != b).count(),
        0,
        "{label}"
    );
}
#[test]
#[ignore = "requires WebGPU adapter"]
fn inactive_skin_joints_and_rest_fallback_keep_transparent_gpu_order() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (label, rest, w, joints, palette) in [
            ("zero fallback", 0.25, [0.; 4], [0; 4], vec![1.]),
            ("tiny fallback", 0.25, [1e-6, 0., 0., 0.], [0; 4], vec![1.]),
            (
                "active identity, unused moved",
                0.25,
                [1., 0., 0., 0.],
                [0, 1, 1, 1],
                vec![0., 1.],
            ),
            (
                "active clamped, unused moved",
                0.25,
                [1., 0., 0., 0.],
                [u16::MAX, 0, 0, 0],
                vec![1., 0.],
            ),
            (
                "active moved, unused opposite",
                0.75,
                [1., 0., 0., 0.],
                [0, 1, 1, 1],
                vec![-0.5, 1.],
            ),
            (
                "active palette control",
                0.75,
                [1., 0., 0., 0.],
                [0; 4],
                vec![-0.5],
            ),
        ] {
            for red_first in [false, true] {
                let actual = gpu
                    .render_to_rgba(&fixture(rest, w, joints, &palette, None, red_first), 64, 64)
                    .unwrap()
                    .rgba;
                let expected = gpu
                    .render_to_rgba(
                        &fixture(rest, w, joints, &palette, Some(0.25), red_first),
                        64,
                        64,
                    )
                    .unwrap()
                    .rgba;
                exact(
                    &actual,
                    &expected,
                    &format!("{label}, first_red={red_first}"),
                );
                let center = 4 * (32 * 64 + 32);
                assert!(
                    expected[center] > expected[center + 2].saturating_add(30),
                    "must actually draw translucent red in front"
                );
            }
        }
        let near = gpu
            .render_to_rgba(
                &fixture(0.25, [0.; 4], [0; 4], &[], Some(0.25), true),
                64,
                64,
            )
            .unwrap()
            .rgba;
        let far = gpu
            .render_to_rgba(
                &fixture(0.25, [0.; 4], [0; 4], &[], Some(0.75), true),
                64,
                64,
            )
            .unwrap()
            .rgba;
        assert_ne!(near, far);
        let mut frame = fixture(0.25, [1., 0., 0., 0.], [0, 1, 1, 1], &[0., 1.], None, true);
        for i in 0..6 {
            let moved = i % 2 == 1;
            frame.skin_palettes[0].matrices[0] =
                Mat4::from_translation(Vec3::Z * if moved { 0.5 } else { 0. });
            frame.skin_palettes[0].matrices[1] = Mat4::from_translation(Vec3::Z * (10. + i as f32));
            let actual = gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba;
            exact(
                &actual,
                if moved { &far } else { &near },
                "warm palette edit, no mesh/weight mutation",
            );
        }
        let mut frame = fixture(0.75, [0.; 4], [0; 4], &[10.], None, true);
        let mesh = Arc::make_mut(&mut frame.draws[0].mesh);
        mesh.set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0., 0., -0.5]; mesh.vertices().len()],
            ..Default::default()
        }])
        .unwrap();
        frame.draws[0].morph_weights = vec![1.];
        let actual = gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba;
        exact(&actual, &near, "active morph with inactive skin");
        eprintln!(
            "{}: all inactive/active joint ordering and warm palette edit baked controls exact",
            gpu.backend_label()
        );
    }
}
