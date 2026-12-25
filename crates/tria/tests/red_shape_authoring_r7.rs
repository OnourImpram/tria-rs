//! Synthetic native shape key identity witness.
#![cfg(feature = "assets")]
use tria::{export::GlbExport, geometry::MorphTarget, prelude::*};
#[test]
fn authored_morph_target_names_survive_glb() {
    let mut stage = Stage::default();
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    let n = mesh.vertices().len();
    let names = ["Gülümse \"wide\"", "Blink.L"];
    mesh.set_morph_targets(
        names
            .iter()
            .enumerate()
            .map(|(i, nm)| MorphTarget {
                name: Some(nm.to_string()),
                position_deltas: vec![[0., 0., 0.1 * (i + 1) as f32]; n],
                ..Default::default()
            })
            .collect(),
    )
    .unwrap();
    let handle = stage.meshes.insert(mesh);
    let mat = stage.materials.insert(Material::default());
    let node = stage.scene.add_root(Node::new("face")).unwrap();
    stage.attach(node, handle, mat).unwrap();
    let bytes = GlbExport::new(&stage).to_bytes().unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    let actual: Vec<_> = asset.meshes[0].primitives[0]
        .mesh
        .morph_targets()
        .iter()
        .map(|t| t.name.as_deref())
        .collect();
    assert_eq!(actual, names.map(Some));
}

use tria::{
    animation::{Clip, Interpolation, Track},
    export::MorphWeightTrack,
};

fn stage_with_targets(names: [Option<&str>; 2]) -> (Stage, NodeId) {
    let mut stage = Stage::default();
    let mesh = mesh_with_targets(names);
    let handle = stage.meshes.insert(mesh);
    let mat = stage.materials.insert(Material::default());
    let node = stage.scene.add_root(Node::new("two targets")).unwrap();
    stage.attach(node, handle, mat).unwrap();
    (stage, node)
}
fn mesh_with_targets(names: [Option<&str>; 2]) -> MeshData {
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    let n = mesh.vertices().len();
    mesh.set_morph_targets(
        names
            .iter()
            .enumerate()
            .map(|(i, name)| MorphTarget {
                name: name.map(str::to_string),
                position_deltas: vec![[0., 0., 0.1 * (i + 1) as f32]; n],
                ..Default::default()
            })
            .collect(),
    )
    .unwrap();
    mesh
}

#[test]
fn names_are_mesh_level_and_empty_slots_do_not_shift_indices() {
    let (stage, _) = stage_with_targets([None, Some("Blink")]);
    let back = tria::assets::load_glb(&GlbExport::new(&stage).to_bytes().unwrap()).unwrap();
    let names: Vec<_> = back.meshes[0].primitives[0]
        .mesh
        .morph_targets()
        .iter()
        .map(|t| t.name.as_deref())
        .collect();
    assert_eq!(names, [None, Some("Blink")]);

    let (mut stage, node) = stage_with_targets([None, Some("Blink")]);
    let material = stage.node_bindings(node)[0].material;
    let another = stage
        .meshes
        .insert(mesh_with_targets([Some("Smile"), None]));
    stage.attach(node, another, material).unwrap();
    let back = tria::assets::load_glb(&GlbExport::new(&stage).to_bytes().unwrap()).unwrap();
    for p in &back.meshes[0].primitives {
        let names: Vec<_> = p
            .mesh
            .morph_targets()
            .iter()
            .map(|t| t.name.as_deref())
            .collect();
        assert_eq!(names, [Some("Smile"), Some("Blink")]);
    }
    let conflicting = stage
        .meshes
        .insert(mesh_with_targets([Some("Different"), None]));
    stage.attach(node, conflicting, material).unwrap();
    assert!(matches!(
        GlbExport::new(&stage).to_bytes(),
        Err(tria::export::ExportError::Invalid {
            field: "morph_targets",
            ..
        })
    ));
}

#[test]
fn native_morph_only_and_mixed_animation_preserve_curves_and_duration() {
    let (stage, node) = stage_with_targets([Some("Smile"), Some("Blink")]);
    let times = [0.0, 1.0];
    for interpolation in [
        Interpolation::Step,
        Interpolation::Linear,
        Interpolation::CubicSpline,
    ] {
        let values = if interpolation == Interpolation::CubicSpline {
            // Two keys, two weights; each key has incoming, value, outgoing.
            vec![0., 0., 0., 0.25, 1., 0., -1., 0.5, 1., 0.75, 9., 9.]
        } else {
            vec![0., 0.25, 1., 0.75]
        };
        let track = MorphWeightTrack {
            target: node,
            times: &times,
            target_count: 2,
            interpolation,
            values: &values,
        };

        let standalone = GlbExport::new(&stage)
            .animation("morph only", None, [track])
            .to_bytes()
            .unwrap();
        let asset = tria::assets::load_glb(&standalone).unwrap();
        let a = &asset.animations[0];
        assert_eq!(a.name, "morph only");
        assert!(a.clip(&asset.instantiate().unwrap()).unwrap().is_none());
        let raw = a.morph_channels().next().unwrap();
        assert_eq!(
            (raw.times, raw.values, raw.interpolation),
            (&times[..], &values[..], interpolation)
        );
        let expected = match interpolation {
            Interpolation::Step => [0., 0.25],
            Interpolation::Linear => [0.5, 0.5],
            Interpolation::CubicSpline => [0.75, 0.4375],
        };
        let mid = a.weights(0, 0.5).unwrap().unwrap();
        assert!((mid[0] - expected[0]).abs() < 1e-5 && (mid[1] - expected[1]).abs() < 1e-5);

        let transform = Track::translation(
            node,
            vec![0., 0.5],
            vec![Vec3::ZERO, Vec3::X],
            Interpolation::Linear,
        )
        .unwrap();
        let clip = Clip::new("transforms", vec![transform])
            .unwrap()
            .with_duration(3.)
            .unwrap();
        let mixed = GlbExport::new(&stage)
            .animation("mixed", Some(&clip), [track])
            .to_bytes()
            .unwrap();
        let asset = tria::assets::load_glb(&mixed).unwrap();
        let a = &asset.animations[0];
        assert_eq!((a.name.as_str(), a.duration), ("mixed", 3.));
        let raw = a.morph_channels().next().unwrap();
        assert_eq!(raw.times, &[0., 1., 3.]);
        assert_eq!(raw.interpolation, interpolation);
        assert_eq!(a.weights(0, 0.5).unwrap(), Some(mid.clone()));
        assert_eq!(
            a.weights_at(0, 2.5, Playback::Repeat).unwrap(),
            Some(vec![1., 0.75])
        );
        assert_eq!(a.weights_at(0, 3.5, Playback::Repeat).unwrap(), Some(mid));
        let instance = asset.instantiate().unwrap();
        let transforms = a.clip(&instance).unwrap().unwrap();
        let track = transforms.tracks()[0].clone();
        assert_eq!(
            track.sample(2.5).unwrap(),
            tria::animation::Sample::Translation(Vec3::X)
        );
        assert_eq!(asset.animations.len(), 1);
    }
}

#[test]
fn mixed_duration_extends_shorter_trs_and_weight_channels_without_new_animation() {
    let (stage, node) = stage_with_targets([None, None]);
    let transform = Track::translation(
        node,
        vec![0., 0.5],
        vec![Vec3::ZERO, Vec3::X],
        Interpolation::Step,
    )
    .unwrap();
    let clip = Clip::new("short", vec![transform]).unwrap();
    let track = MorphWeightTrack {
        target: node,
        times: &[0., 2.],
        target_count: 2,
        interpolation: Interpolation::Linear,
        values: &[0., 0., 1., 1.],
    };
    let bytes = GlbExport::new(&stage)
        .animation("long weights", Some(&clip), [track])
        .to_bytes()
        .unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    assert_eq!(asset.animations.len(), 1);
    let a = &asset.animations[0];
    assert_eq!(a.duration, 2.);
    let c = a.clip(&asset.instantiate().unwrap()).unwrap().unwrap();
    assert_eq!(c.tracks()[0].times(), &[0., 0.5, 2.]);
    assert_eq!(
        c.tracks()[0].sample(1.5).unwrap(),
        tria::animation::Sample::Translation(Vec3::X)
    );
}

#[test]
fn malformed_weight_tracks_fail_before_writing_a_glb() {
    let (stage, node) = stage_with_targets([None, None]);
    let track = MorphWeightTrack {
        target: node,
        times: &[0., 1.],
        target_count: 2,
        interpolation: Interpolation::Linear,
        values: &[0., 0., 1., 1.],
    };
    let bad = [
        MorphWeightTrack {
            times: &[],
            ..track
        },
        MorphWeightTrack {
            times: &[0., 0.],
            ..track
        },
        MorphWeightTrack {
            times: &[1., 0.],
            ..track
        },
        MorphWeightTrack {
            times: &[0., f32::NAN],
            ..track
        },
        MorphWeightTrack {
            times: &[-0.1, 1.],
            ..track
        },
        MorphWeightTrack {
            target_count: 0,
            ..track
        },
        MorphWeightTrack {
            target_count: 1,
            values: &[0., 1.],
            ..track
        },
        MorphWeightTrack {
            values: &[0., 0., 1.],
            ..track
        },
        MorphWeightTrack {
            values: &[0., 0., 1., f32::INFINITY],
            ..track
        },
        MorphWeightTrack {
            interpolation: Interpolation::CubicSpline,
            ..track
        },
    ];
    for track in bad {
        assert!(matches!(
            GlbExport::new(&stage)
                .animation("invalid", None, [track])
                .to_bytes(),
            Err(tria::export::ExportError::Invalid { .. })
        ));
    }
    assert!(matches!(
        GlbExport::new(&stage)
            .animation("duplicate", None, [track, track])
            .to_bytes(),
        Err(tria::export::ExportError::Invalid { .. })
    ));
    let mut stage = stage;
    let bare = stage.scene.add_root(Node::new("no mesh")).unwrap();
    assert!(
        GlbExport::new(&stage)
            .animation(
                "invalid",
                None,
                [MorphWeightTrack {
                    target: bare,
                    ..track
                }]
            )
            .to_bytes()
            .is_err()
    );
    stage.scene.remove_subtree(bare).unwrap();
    assert!(matches!(
        GlbExport::new(&stage)
            .animation(
                "missing",
                None,
                [MorphWeightTrack {
                    target: bare,
                    ..track
                }]
            )
            .to_bytes(),
        Err(tria::export::ExportError::MissingNode(_))
    ));
}

#[test]
fn single_cubic_weight_key_holds_and_absent_channels_are_not_invented() {
    let (stage, node) = stage_with_targets([None, None]);
    let track = MorphWeightTrack {
        target: node,
        times: &[0.],
        target_count: 2,
        interpolation: Interpolation::CubicSpline,
        values: &[9., 9., 0.2, 0.8, 9., 9.],
    };
    let bytes = GlbExport::new(&stage)
        .animation("single", None, [track])
        .animation("empty", None, [])
        .to_bytes()
        .unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    assert_eq!(asset.animations.len(), 1);
    let a = &asset.animations[0];
    assert_eq!(a.weights(0, 1.).unwrap(), Some(vec![0.2, 0.8]));
    let ch = a.morph_channels().next().unwrap();
    assert_eq!(ch.interpolation, Interpolation::Step);
    assert_eq!(ch.values, &[0.2, 0.8]);
}

#[test]
fn blender_fixture_morph_only_roundtrip_preserves_exact_keys() {
    let source = tria::assets::load_glb(include_bytes!(
        "../../tria-assets/fixtures/blender_shape_keys.glb"
    ))
    .unwrap();
    let instance = source.instantiate().unwrap();
    assert_eq!(source.animations.len(), 1);
    let animation = &source.animations[0];
    assert!(animation.clip(&instance).unwrap().is_none());
    let p = &source.meshes[0].primitives[0];
    assert_eq!(p.mesh.triangle_count(), 2);
    let source_channel = animation.morph_channels().next().unwrap();
    assert_eq!(source_channel.target_count, 2);
    let node = instance.nodes[source_channel.node].unwrap();
    let nodes = instance.nodes.clone();
    let mut stage = Stage::new(instance.scene);
    let mesh = stage.meshes.insert(p.mesh.clone());
    let mat = stage.materials.insert(Material::default());
    stage.attach(node, mesh, mat).unwrap();
    stage.set_node_morph_weights(node, source.meshes[0].weights.clone());
    let bytes = GlbExport::new(&stage)
        .asset_animation(animation, &nodes)
        .unwrap()
        .to_bytes()
        .unwrap();
    let back = tria::assets::load_glb(&bytes).unwrap();
    assert_eq!(back.animations.len(), 1);
    let roundtrip = &back.animations[0];
    assert_eq!(
        (roundtrip.name.as_str(), roundtrip.duration),
        (animation.name.as_str(), animation.duration)
    );
    let returned = roundtrip.morph_channels().next().unwrap();
    assert_eq!(
        (returned.times, returned.values, returned.interpolation),
        (
            source_channel.times,
            source_channel.values,
            source_channel.interpolation
        )
    );
    let names: Vec<_> = back.meshes[0].primitives[0]
        .mesh
        .morph_targets()
        .iter()
        .map(|t| t.name.as_deref())
        .collect();
    assert_eq!(names, [Some("Gülümse \"wide\""), Some("Blink.L")]);
    for frame in [1, 13, 25] {
        let t = frame as f32 / 24.;
        assert_eq!(
            roundtrip.weights(returned.node, t).unwrap(),
            animation.weights(source_channel.node, t).unwrap()
        );
    }
    let without_mapping = GlbExport::new(&stage)
        .asset_animation(animation, &[])
        .unwrap()
        .to_bytes()
        .unwrap();
    assert!(
        tria::assets::load_glb(&without_mapping)
            .unwrap()
            .animations
            .is_empty()
    );
}

#[test]
fn imported_ribbon_mixed_skin_and_weight_clip_preserves_vertex_motion() {
    const RIBBON: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let asset = tria::assets::load_glb(RIBBON).unwrap();
    let instance = asset.instantiate().unwrap();
    let nodes = instance.nodes.clone();
    let skin = asset.skins[0].bind(&instance).unwrap();
    let mesh_node = nodes[1].unwrap();
    let mut stage = Stage::new(instance.scene);
    let mat = stage.materials.insert(Material::default());
    for (id, i) in instance.bindings {
        let mesh = &asset.meshes[i];
        for p in &mesh.primitives {
            let handle = stage.meshes.insert(p.mesh.clone());
            stage.attach(id, handle, mat).unwrap();
        }
        stage.set_node_morph_weights(id, mesh.weights.clone());
    }
    let bytes = GlbExport::new(&stage)
        .skin(mesh_node, &skin)
        .asset_animation(&asset.animations[0], &nodes)
        .unwrap()
        .to_bytes()
        .unwrap();
    let mut original = Imported::glb(RIBBON).unwrap();
    let mut returned = Imported::glb(&bytes).unwrap();
    assert_eq!(
        original.motion.clips().collect::<Vec<_>>(),
        returned.motion.clips().collect::<Vec<_>>()
    );
    for t in [0., 0.25, 0.5, 0.75, 1.] {
        original
            .motion
            .sample(&mut original.stage, 0, t, Playback::Once)
            .unwrap();
        returned
            .motion
            .sample(&mut returned.stage, 0, t, Playback::Once)
            .unwrap();
        let a = original
            .stage
            .extract(Mat4::IDENTITY, Vec3::Z, false)
            .unwrap();
        let b = returned
            .stage
            .extract(Mat4::IDENTITY, Vec3::Z, false)
            .unwrap();
        assert_eq!(a.draws.len(), b.draws.len());
        let a = a.draws[0].mesh.vertices();
        let b = b.draws[0].mesh.vertices();
        assert_eq!(a.len(), b.len());
        for (a, b) in a.iter().zip(b) {
            assert!(
                (a.position - b.position).length() < 1e-5,
                "time {t}: {:?} vs {:?}",
                a.position,
                b.position
            );
        }
    }
}
