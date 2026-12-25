//! A mesh may temporarily carry only one independently editable skin stream.
//! Direct GPU draws, camera culling and the CPU pose must agree on rest fallback.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

#[derive(Clone, Copy, Debug)]
enum Streams {
    Paired,
    RemovedJoints,
    RemovedWeights,
    RemovedBoth,
    RestoredJoints,
    RestoredWeights,
}

impl Streams {
    fn paired(self) -> bool {
        matches!(
            self,
            Self::Paired | Self::RestoredJoints | Self::RestoredWeights
        )
    }

    fn mesh(self) -> MeshData {
        let mesh = MeshData::plane(1., 1.).unwrap();
        let n = mesh.vertices().len();
        let joints = vec![[0; 4]; n];
        let weights = vec![[1., 0., 0., 0.]; n];
        let mut mesh = mesh.with_skinning(joints.clone(), weights.clone()).unwrap();
        if matches!(
            self,
            Self::RemovedJoints | Self::RemovedBoth | Self::RestoredJoints
        ) {
            mesh.set_joints(None).unwrap();
            assert!(mesh.active_skin_joints().is_empty());
            assert_eq!(mesh.weights(), Some(weights.as_slice()));
        }
        if matches!(
            self,
            Self::RemovedWeights | Self::RemovedBoth | Self::RestoredWeights
        ) {
            mesh.set_weights(None).unwrap();
            assert!(mesh.active_skin_joints().is_empty());
        }
        if matches!(self, Self::RestoredJoints) {
            mesh.set_joints(Some(joints)).unwrap();
        }
        if matches!(self, Self::RestoredWeights) {
            mesh.set_weights(Some(weights)).unwrap();
        }
        mesh.validate().unwrap();
        assert_eq!(
            mesh.joints().is_some() && mesh.weights().is_some(),
            self.paired()
        );
        assert_eq!(!mesh.active_skin_joints().is_empty(), self.paired());
        mesh
    }
}

fn stage(rest: Vec3, delta: Vec3, streams: Option<Streams>, wall: bool) -> Stage {
    let mut stage = Stage::default();
    if streams.is_some() {
        stage
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::from_translation(delta)]));
    }
    for red in [true, false] {
        if !red && !wall {
            continue;
        }
        let node = stage
            .scene
            .add_root(Node::new(if red { "red pose" } else { "opaque blue wall" }))
            .unwrap();
        stage
            .scene
            .node_mut(node)
            .unwrap()
            .transform_mut()
            .set_translation(if red { rest } else { Vec3::Z * 0.5 });
        let skin = if red { streams } else { None };
        let mesh = stage
            .meshes
            .insert(skin.map_or_else(|| MeshData::plane(1., 1.).unwrap(), Streams::mesh));
        let material = stage.materials.insert(Material {
            base_color: if red {
                [1., 0., 0., 0.5]
            } else {
                [0., 0., 1., 1.]
            },
            unlit: true,
            ..Default::default()
        });
        stage
            .attach_skinned(node, mesh, material, skin.map(|_| 0))
            .unwrap();
        stage
            .set_node_shadows(
                node,
                NodeShadows {
                    cast: false,
                    receive: false,
                },
            )
            .unwrap();
    }
    stage
}

fn frame(stage: &Stage, cull: bool) -> Frame {
    let mut frame = stage.extract(Mat4::IDENTITY, Vec3::ZERO, cull).unwrap();
    frame.clear = [0., 0., 0., 1.];
    frame.validate().unwrap();
    frame
}

fn cpu(frame: &Frame) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
    image.render(frame).unwrap();
    image
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn unpaired_skin_stream_removal_matches_baked_rest_and_culling() {
    let mut failures = Vec::new();
    let center = 4 * (32 * 64 + 32);
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (label, rest, delta, wall) in [
            // Positive weights with missing joints must NOT implicitly select
            // palette joint zero and move the red plane behind the wall.
            ("opaque depth", Vec3::Z * 0.25, Vec3::Z * 0.5, true),
            // The rest plane is wholly outside the view; a real paired skin
            // moves it on camera. An unpaired one must stay outside in both
            // extracted and unculled GPU paths.
            (
                "camera culling",
                Vec3::new(2., 0., 0.25),
                -Vec3::X * 2.,
                false,
            ),
        ] {
            for streams in [
                Streams::Paired,
                Streams::RemovedJoints,
                Streams::RemovedWeights,
                Streams::RemovedBoth,
                Streams::RestoredJoints,
                Streams::RestoredWeights,
            ] {
                let paired = streams.paired();
                let dynamic = stage(rest, delta, Some(streams), wall);
                let reference = stage(
                    if paired { rest + delta } else { rest },
                    Vec3::ZERO,
                    None,
                    wall,
                );
                for cull in [false, true] {
                    let dynamic = frame(&dynamic, cull);
                    let reference = frame(&reference, cull);
                    let count = if wall {
                        2
                    } else {
                        usize::from(!cull || paired)
                    };
                    assert_eq!(dynamic.draws.len(), count);
                    assert_eq!(reference.draws.len(), count);
                    assert!(
                        cpu(&dynamic) == cpu(&reference),
                        "CPU rest/pose control {label} {streams:?} cull={cull}"
                    );
                    let expected = gpu.render_to_rgba(&reference, 64, 64).unwrap().rgba;
                    let pixel = &expected[center..center + 4];
                    if wall && paired {
                        assert_eq!(
                            pixel,
                            [0, 0, 255, 255],
                            "paired skin truly behind opaque wall"
                        );
                    } else if wall {
                        assert!(
                            pixel[0] > 100 && pixel[2] > 100,
                            "rest red truly in front of wall: {pixel:?}"
                        );
                    } else if paired {
                        assert!(
                            pixel[0] > 100 && pixel[2] == 0,
                            "paired pose truly visible: {pixel:?}"
                        );
                    } else {
                        assert_eq!(pixel, [0, 0, 0, 255], "rest plane truly off camera");
                    }
                    let actual = gpu.render_to_rgba(&dynamic, 64, 64).unwrap().rgba;
                    let differing = actual
                        .as_chunks::<4>()
                        .0
                        .iter()
                        .zip(expected.as_chunks::<4>().0)
                        .filter(|(a, b)| a != b)
                        .count();
                    eprintln!(
                        "{} {label} {streams:?} cull={cull}: CPU=baked; actual {:?}, expected {pixel:?}, differing_pixels={differing}",
                        gpu.backend_label(),
                        &actual[center..center + 4]
                    );
                    if differing != 0 {
                        failures.push((force_tier1, label, streams, cull, differing));
                    }
                }
            }
        }
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "GPU posed/rest fallback diverged from baked and CPU: {failures:?}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn shared_palette_stays_live_for_paired_draws_and_reattachment() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let plain = Arc::new(MeshData::plane(0.32, 0.32).unwrap());
        let joints = vec![[0; 4]; plain.vertices().len()];
        let weights = vec![[1., 0., 0., 0.]; plain.vertices().len()];
        let paired = (*plain)
            .clone()
            .with_skinning(joints.clone(), weights)
            .unwrap();
        let mut unpaired = paired.clone();
        unpaired.set_joints(None).unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
        frame.clear = [0., 0., 0., 1.];
        frame
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        let rest = [Vec3::new(-0.5, 0., 0.25), Vec3::new(0.5, 0., 0.25)];
        let mut scene = Scene::new();
        for (i, mesh) in [paired, unpaired].into_iter().enumerate() {
            frame.draws.push(
                Draw::new(
                    scene.add_root(Node::new("shared live palette")).unwrap(),
                    Arc::new(mesh),
                    Arc::new(Material {
                        unlit: true,
                        base_color: if i == 0 {
                            [0., 1., 0., 1.]
                        } else {
                            [1., 0., 0., 1.]
                        },
                        ..Default::default()
                    }),
                    Mat4::from_translation(rest[i]),
                )
                .unwrap()
                .with_skin(0),
            );
        }
        let mut previous = None;
        let mut right_paired = false;
        for (offset, reattach) in [
            (0., None),
            (0.4, None),
            (-0.4, None),
            (-0.4, Some(true)),
            (0.4, None),
            (0.4, Some(false)),
        ] {
            let translation = Vec3::Y * offset;
            frame.skin_palettes[0].matrices[0] = Mat4::from_translation(translation);
            if let Some(reattach) = reattach {
                Arc::make_mut(&mut frame.draws[1].mesh)
                    .set_joints(reattach.then(|| joints.clone()))
                    .unwrap();
                right_paired = reattach;
            }
            let mut baked = frame.clone();
            baked.skin_palettes.clear();
            for (i, draw) in baked.draws.iter_mut().enumerate() {
                draw.mesh = plain.clone();
                draw.skin_index = None;
                draw.set_model(Mat4::from_translation(
                    rest[i]
                        + if i == 0 || right_paired {
                            translation
                        } else {
                            Vec3::ZERO
                        },
                ))
                .unwrap();
            }
            assert!(
                cpu(&frame) == cpu(&baked),
                "CPU warm palette and attachment control"
            );
            let actual = gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba;
            let expected = gpu.render_to_rgba(&baked, 64, 64).unwrap().rgba;
            assert_eq!(
                actual
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .zip(expected.as_chunks::<4>().0)
                    .filter(|(a, b)| a != b)
                    .count(),
                0,
                "same shared palette, offset={offset}, reattach={reattach:?}"
            );
            assert!(actual.as_chunks::<4>().0.contains(&[0, 255, 0, 255]));
            assert!(actual.as_chunks::<4>().0.contains(&[255, 0, 0, 255]));
            if let Some(previous) = previous {
                assert_ne!(
                    actual, previous,
                    "an actual palette or stream change must move pixels"
                );
            }
            eprintln!(
                "{} shared live palette offset={offset} right_paired={right_paired}: exact baked CPU/GPU",
                gpu.backend_label()
            );
            previous = Some(actual);
        }
        gpu.check_errors().unwrap();
    }
}
