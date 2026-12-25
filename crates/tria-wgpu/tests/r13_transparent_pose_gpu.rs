//! Native full and forced Tier1 actual transparency with direct, unsorted
//! frame inputs: GPU painter order must use the pose rather than the rest mesh.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SkinPalette};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

#[derive(Clone, Copy, Debug)]
enum Pose {
    Morph,
    Skin,
    Baked,
}
fn fixture(rest: f32, delta: f32, pose: Pose, red_first: bool, layer: u32) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    f.clear = [0., 0., 0., 1.];
    f.layer_mask = layer;
    if matches!(pose, Pose::Skin) {
        f.skin_palettes
            .push(SkinPalette::new(vec![Mat4::from_translation(
                Vec3::Z * delta,
            )]));
    }
    let mut scene = Scene::new();
    for red in [red_first, !red_first] {
        let mut mesh = MeshData::plane(1., 1.).unwrap();
        let count = mesh.vertices().len();
        if red {
            match pose {
                Pose::Morph => {
                    mesh = mesh
                        .with_morph_targets(vec![MorphTarget {
                            position_deltas: vec![[0., 0., delta]; count],
                            ..Default::default()
                        }])
                        .unwrap()
                }
                Pose::Skin => {
                    mesh = mesh
                        .with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
                        .unwrap()
                }
                Pose::Baked => (),
            }
        }
        let z = if red {
            rest + if matches!(pose, Pose::Baked) {
                delta
            } else {
                0.
            }
        } else {
            0.5
        };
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
        .unwrap()
        .with_layer_mask(if red { 1 } else { 2 });
        if red && matches!(pose, Pose::Morph) {
            draw = draw.with_morph_weights(vec![1.]);
        }
        if red && matches!(pose, Pose::Skin) {
            draw = draw.with_skin(0);
        }
        f.draws.push(draw);
    }
    // Do NOT call Frame::sort. Exercise GPU's independent blended re-sort.
    f
}
#[test]
#[ignore = "requires WebGPU adapter"]
fn transparent_gpu_morph_and_skin_crossings_match_baked_and_keep_tie_order() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut count = 0;
        for pose in [Pose::Morph, Pose::Skin] {
            for (rest, delta) in [(0.75, -0.5), (0.25, 0.5), (0.25, 0.25), (0.25, 0.)] {
                for red_first in [true, false] {
                    let layers: &[u32] = if rest == 0.75 { &[3, 1, 2] } else { &[3] };
                    for &layer in layers {
                        let baked = fixture(rest, delta, Pose::Baked, red_first, layer);
                        let dynamic = fixture(rest, delta, pose, red_first, layer);
                        let expected = gpu.render_to_rgba(&baked, 64, 64).unwrap().rgba;
                        let actual = gpu.render_to_rgba(&dynamic, 64, 64).unwrap().rgba;
                        let differing =
                            actual.iter().zip(&expected).filter(|(a, b)| a != b).count();
                        assert_eq!(
                            differing,
                            0,
                            "{} {pose:?} rest={rest} delta={delta} red_first={red_first} layer={layer}",
                            gpu.backend_label()
                        );
                        let pixel = &expected[4 * (32 * 64 + 32)..][..4];
                        assert_ne!(pixel, [0, 0, 0, 255], "nonblank geometry control");
                        if layer == 3 {
                            let target = rest + delta;
                            let red_last = if target == 0.5 {
                                !red_first
                            } else {
                                target < 0.5
                            };
                            if red_last {
                                assert!(
                                    pixel[0] > pixel[2].saturating_add(30),
                                    "expected red on top: {pixel:?}"
                                );
                            } else {
                                assert!(
                                    pixel[2] > pixel[0].saturating_add(30),
                                    "expected blue on top: {pixel:?}"
                                );
                            }
                        } else if layer == 1 {
                            assert!(pixel[0] > 100 && pixel[2] < 3);
                        } else {
                            assert!(pixel[2] > 100 && pixel[0] < 3);
                        }
                        count += 1;
                    }
                }
            }
        }
        eprintln!(
            "{}: {count} exact GPU pose vs baked painter orders",
            gpu.backend_label()
        );
    }
}
