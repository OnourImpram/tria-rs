//! Animation moves transparent nonintersecting geometry through depth.
//! Its painter order must match the same final pose baked as static geometry.
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, Material, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::{Node, NodeId};

#[derive(Clone, Copy, Debug)]
enum Pose {
    Morph,
    Skin,
    Baked,
}
fn fixture(rest: f32, delta: f32, pose: Pose, red_first: bool) -> (Stage, NodeId) {
    let mut stage = Stage::default();
    if matches!(pose, Pose::Skin) {
        stage
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::from_translation(
                Vec3::Z * delta,
            )]));
    }
    let mut red_node = None;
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
        let material = Material {
            unlit: true,
            base_color: if red {
                [1., 0., 0., 0.5]
            } else {
                [0., 0., 1., 0.5]
            },
            ..Default::default()
        };
        let id = stage
            .scene
            .add_root(Node::new(if red { "red" } else { "blue" }))
            .unwrap();
        let z = if red {
            rest + if matches!(pose, Pose::Baked) {
                delta
            } else {
                0.
            }
        } else {
            0.5
        };
        stage
            .scene
            .node_mut(id)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::Z * z);
        let mesh = stage.meshes.insert(mesh);
        let material = stage.materials.insert(material);
        stage
            .attach_skinned(
                id,
                mesh,
                material,
                (red && matches!(pose, Pose::Skin)).then_some(0),
            )
            .unwrap();
        stage.set_node_layer_mask(id, if red { 1 } else { 2 });
        if red {
            red_node = Some(id);
            if matches!(pose, Pose::Morph) {
                stage.set_node_morph_weights(id, vec![1.]);
            }
        }
    }
    (stage, red_node.unwrap())
}
fn red(draw: &tria_render::Draw) -> bool {
    draw.material.base_color[0] > 0.5
}
fn order(f: &Frame) -> Vec<bool> {
    f.draws.iter().map(red).collect()
}
fn image(f: &Frame) -> SoftwareFramebuffer {
    let mut im = SoftwareFramebuffer::new(64, 64).unwrap();
    im.render(f).unwrap();
    im
}
fn make_frame(stage: &Stage, cull: bool) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::ZERO, cull).unwrap();
    f.clear = [0., 0., 0., 1.];
    f
}
fn insertion_sort(mut frame: Frame, red_first: bool) -> Frame {
    // Restore input insertion order so Frame::sort is independently exercised,
    // even when the Stage extractor already sorted the same draws.
    frame.draws.sort_by_key(|draw| red(draw) != red_first);
    frame.sort();
    frame
}

#[test]
fn transparent_morph_and_skin_sort_match_baked_at_both_crossings_and_ties() {
    let mut failures = Vec::new();
    for pose in [Pose::Morph, Pose::Skin] {
        for (rest, delta) in [(0.75, -0.5), (0.25, 0.5), (0.25, 0.25)] {
            for red_first in [false, true] {
                let (mut dynamic, _) = fixture(rest, delta, pose, red_first);
                let (mut baked, _) = fixture(rest, delta, Pose::Baked, red_first);
                for layer in [3, 1, 2] {
                    dynamic.layer_mask = layer;
                    baked.layer_mask = layer;
                    for cull in [false, true] {
                        let actual = make_frame(&dynamic, cull);
                        let expected = make_frame(&baked, cull);
                        let actual_direct = insertion_sort(actual.clone(), red_first);
                        let expected_direct = insertion_sort(expected.clone(), red_first);
                        let [a, b, ad, bd] =
                            [&actual, &expected, &actual_direct, &expected_direct].map(image);
                        let stage_ok = order(&actual) == order(&expected) && a == b;
                        let frame_ok = order(&actual_direct) == order(&expected_direct) && ad == bd;
                        assert_eq!(order(&expected), order(&expected_direct));
                        if layer == 3 && !cull {
                            println!(
                                "{pose:?} rest={rest} delta={delta} first_red={red_first}: order Stage={:?} Frame={:?} baked={:?}; center actual={:?} expected={:?}",
                                order(&actual),
                                order(&actual_direct),
                                order(&expected),
                                a.pixels()[32 * 64 + 32],
                                b.pixels()[32 * 64 + 32]
                            );
                            let target = rest + delta;
                            let red_near = if target == 0.5 {
                                !red_first
                            } else {
                                target < 0.5
                            };
                            let expected_pixel = if red_near {
                                [188, 0, 137, 255]
                            } else {
                                [137, 0, 188, 255]
                            };
                            assert_eq!(
                                b.pixels()[32 * 64 + 32],
                                expected_pixel,
                                "nontrivial analytic blend control"
                            );
                        }
                        if !stage_ok || !frame_ok {
                            failures.push((
                                pose, rest, delta, red_first, layer, cull, stage_ok, frame_ok,
                            ));
                        }
                    }
                }
            }
        }
    }
    assert!(
        failures.is_empty(),
        "posed layer order/pixels mismatched baked references: {failures:?}"
    );
}

#[test]
fn public_skin_palette_edits_and_morph_weight_edits_reorder_settled_stage() {
    for pose in [Pose::Morph, Pose::Skin] {
        let (mut stage, red) = fixture(0.25, 0.5, pose, true);
        let (baked_far, _) = fixture(0.25, 0.5, Pose::Baked, true);
        let (baked_near, _) = fixture(0.25, 0., Pose::Baked, true);
        let reference_far = image(&make_frame(&baked_far, true));
        let reference_near = image(&make_frame(&baked_near, true));
        assert_ne!(reference_far, reference_near);
        for i in 0..4 {
            let far = i % 2 == 0;
            match pose {
                Pose::Morph => stage.set_node_morph_weights(red, vec![if far { 1. } else { 0. }]),
                Pose::Skin => {
                    stage.skin_palettes[0].matrices[0] =
                        Mat4::from_translation(Vec3::Z * if far { 0.5 } else { 0. })
                }
                Pose::Baked => unreachable!(),
            }
            let expected = if far { &reference_far } else { &reference_near };
            for cull in [false, true] {
                assert!(
                    image(&make_frame(&stage, cull)) == *expected,
                    "{pose:?} edit {i} cull={cull}"
                );
            }
        }
    }
}

#[test]
fn pose_center_is_only_requested_for_position_deformed_transparent_draws() {
    use std::sync::Arc;
    use tria_render::Draw;
    use tria_scene::Scene;

    let node = Scene::new().add_root(Node::new("center contract")).unwrap();
    let frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    let mesh = MeshData::plane(1., 1.).unwrap();
    let count = mesh.vertices().len();
    let posed = Arc::new(
        mesh.clone()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0., 0., 0.5]; count],
                ..Default::default()
            }])
            .unwrap(),
    );
    let normal_only = Arc::new(
        mesh.with_morph_targets(vec![MorphTarget {
            normal_deltas: vec![[1., 0., 0.]; count],
            ..Default::default()
        }])
        .unwrap(),
    );
    let blend = Arc::new(Material {
        base_color: [1., 1., 1., 0.5],
        ..Default::default()
    });
    let make = |mesh: Arc<MeshData>, mat: Arc<Material>, weight| {
        Draw::new(node, mesh, mat, Mat4::IDENTITY)
            .unwrap()
            .with_morph_weights(vec![weight])
    };
    assert_eq!(
        frame.posed_transparency_center(&make(posed.clone(), blend.clone(), 1.)),
        Some(Vec3::Z * 0.5)
    );
    assert_eq!(
        frame.posed_transparency_center(&make(posed.clone(), blend.clone(), 0.)),
        None
    );
    assert_eq!(
        frame.posed_transparency_center(&make(posed, Arc::new(Material::default()), 1.)),
        None
    );
    assert_eq!(
        frame.posed_transparency_center(&make(normal_only, blend, 1.)),
        None
    );
}
