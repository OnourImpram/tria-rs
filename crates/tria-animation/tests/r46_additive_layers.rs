//! R46 native additive layers: independent scalar and basis-vector oracles.
//! Existing override playback tests are a separate runtime-positive baseline;
//! only these two thin wrappers require the proposed additive mixer methods.

use tria_animation::{
    AnimationError, Clip, Interpolation, Layer, Mixer, Playback, Pose, Property, Sample, Track,
};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, Transform};

fn sample(
    mixer: &Mixer,
    override_layers: &[Layer<'_>],
    additive_layers: &[Layer<'_>],
) -> Result<Pose, AnimationError> {
    mixer.sample_with_additive(override_layers, additive_layers)
}

fn apply(
    mixer: &Mixer,
    scene: &mut Scene,
    override_layers: &[Layer<'_>],
    additive_layers: &[Layer<'_>],
) -> Result<(), AnimationError> {
    mixer.apply_with_additive(scene, override_layers, additive_layers)
}

fn node(scene: &mut Scene, local: Transform) -> NodeId {
    let mut node = Node::new("target");
    *node.transform_mut() = local;
    scene.add_root(node).unwrap()
}

fn layer(clip: &Clip, weight: f32) -> Layer<'_> {
    Layer {
        clip,
        time: 0.,
        playback: Playback::Once,
        weight,
    }
}

fn translation(id: NodeId, value: Vec3) -> Track {
    Track::translation(id, vec![0.], vec![value], Interpolation::Step).unwrap()
}

fn scale(id: NodeId, value: Vec3) -> Track {
    Track::scale(id, vec![0.], vec![value], Interpolation::Step).unwrap()
}

fn rotation(id: NodeId, value: Quat) -> Track {
    Track::rotation(id, vec![0.], vec![value], Interpolation::Step).unwrap()
}

fn clip(name: &str, tracks: Vec<Track>) -> Clip {
    Clip::new(name, tracks).unwrap()
}

fn pose_bits(pose: &Pose) -> Vec<(NodeId, Property, [u32; 4])> {
    pose.channels()
        .map(|(id, property, sample)| {
            let components = match sample {
                Sample::Translation(v) | Sample::Scale(v) => [v.x, v.y, v.z, 0.],
                Sample::Rotation(q) => [q.w, q.x, q.y, q.z],
            };
            (id, property, components.map(f32::to_bits))
        })
        .collect()
}

fn close(actual: Vec3, expected: Vec3) {
    assert!(
        (actual - expected).length() < 2.0e-5,
        "rotated basis: actual={actual:?}, expected={expected:?}"
    );
}

fn basis(pose: &Pose, id: NodeId, expected: [Vec3; 3]) {
    let Some(Sample::Rotation(q)) = pose.get(id, Property::Rotation) else {
        panic!("missing rotation");
    };
    assert!(q.dot(q).is_finite() && (q.dot(q) - 1.).abs() < 2.0e-5);
    for (axis, expected) in [Vec3::X, Vec3::Y, Vec3::Z].into_iter().zip(expected) {
        close(q.rotate_vec3(axis).unwrap(), expected);
    }
}

#[test]
fn sparse_vector_layers_use_captured_rest_and_add_without_normalization() {
    let mut scene = Scene::new();
    let rest = Vec3::new(10., 20., -3.);
    let id = node(
        &mut scene,
        Transform::new(rest, Quat::IDENTITY, Vec3::new(-2., 3., 4.)),
    );
    let other = node(
        &mut scene,
        Transform::new(Vec3::new(7., 8., 9.), Quat::IDENTITY, Vec3::ONE),
    );
    let untouched = node(
        &mut scene,
        Transform::new(Vec3::new(4., 5., 6.), Quat::IDENTITY, Vec3::ONE),
    );
    let motion = clip("base", vec![translation(id, Vec3::new(14., 20., -3.))]);
    let first = clip("first", vec![translation(id, Vec3::new(10., 24., -1.))]);
    let second = clip("second", vec![translation(id, Vec3::new(14., 16., -3.))]);
    let sizing = clip(
        "size",
        vec![
            scale(id, Vec3::new(2., 1., 6.)),
            translation(other, Vec3::new(9., 4., 9.)),
        ],
    );
    let mixer = Mixer::new(&scene, &[&motion, &first, &second, &sizing]).unwrap();
    let captured = pose_bits(mixer.rest_pose());
    let override_layers = [layer(&motion, 0.5)];
    let legacy = mixer.sample(&override_layers).unwrap();
    assert_eq!(
        legacy.get(id, Property::Translation),
        Some(Sample::Translation(Vec3::new(12., 20., -3.)))
    );
    let pose = sample(&mixer, &override_layers, &[layer(&first, 0.5)]).unwrap();
    assert_eq!(
        pose.get(id, Property::Translation),
        Some(Sample::Translation(Vec3::new(12., 22., -2.)))
    );
    assert_eq!(
        pose.get(id, Property::Scale),
        legacy.get(id, Property::Scale)
    );
    assert_eq!(
        pose.get(other, Property::Translation),
        legacy.get(other, Property::Translation)
    );
    assert_eq!(pose.get(untouched, Property::Translation), None);

    let overlays = [
        layer(&first, 0.75),
        layer(&second, 0.75),
        layer(&sizing, 0.5),
    ];
    let pose = sample(&mixer, &override_layers, &overlays).unwrap();
    // Explicit dyadic sums: (12,20,-3) + .75*(0,4,2) + .75*(4,-4,0).
    assert_eq!(
        pose.get(id, Property::Translation),
        Some(Sample::Translation(Vec3::new(15., 20., -1.5)))
    );
    assert_eq!(
        pose.get(id, Property::Scale),
        Some(Sample::Scale(Vec3::new(0., 2., 5.)))
    );
    assert_eq!(
        pose.get(other, Property::Translation),
        Some(Sample::Translation(Vec3::new(8., 6., 9.)))
    );
    // Mutate current local state after capture; repeated apply must use the
    // captured reference, including signed and zero component scale.
    scene
        .node_mut(id)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(101., -2., 3.));
    scene
        .node_mut(other)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(-101., 2., 3.));
    let untouched_local = *scene.node(untouched).unwrap().transform();
    for _ in 0..16 {
        apply(&mixer, &mut scene, &override_layers, &overlays).unwrap();
        let local = scene.node(id).unwrap().transform();
        assert_eq!(local.translation(), Vec3::new(15., 20., -1.5));
        assert_eq!(local.scale(), Vec3::new(0., 2., 5.));
        assert_eq!(
            scene.node(other).unwrap().transform().translation(),
            Vec3::new(8., 6., 9.)
        );
        assert_eq!(*scene.node(untouched).unwrap().transform(), untouched_local);
        assert_eq!(pose_bits(mixer.rest_pose()), captured);
        assert_eq!(
            pose_bits(&sample(&mixer, &override_layers, &overlays).unwrap()),
            pose_bits(&pose)
        );
    }
    println!("R46_ADDITIVE_VECTOR dyadic=8 sparse=exact repeated=16 signed_zero_scale=exact");
}

#[test]
fn empty_zero_and_exact_neutral_additives_preserve_legacy_bits() {
    let mut scene = Scene::new();
    let rest_rotation = Quat::new(0., 1., 0., 0.);
    let id = node(
        &mut scene,
        Transform::new(Vec3::new(2., 3., 4.), rest_rotation, Vec3::new(-2., 1., 3.)),
    );
    let unknown = node(&mut scene, Transform::IDENTITY);
    let base = clip(
        "override",
        vec![
            translation(id, Vec3::new(6., 7., 8.)),
            rotation(id, Quat::new(0.5, 0.5, 0.5, 0.5)),
            scale(id, Vec3::new(0., 3., 5.)),
        ],
    );
    let neutral = clip(
        "neutral",
        vec![
            translation(id, Vec3::new(2., 3., 4.)),
            rotation(id, Quat::new(0., -1., 0., 0.)),
            scale(id, Vec3::new(-2., 1., 3.)),
        ],
    );
    let foreign_channel = clip("not captured", vec![translation(unknown, Vec3::X)]);
    let mixer = Mixer::new(&scene, &[&base, &neutral]).unwrap();
    for weight in [0., 0.25, 1., 2.] {
        let overrides = [layer(&base, weight)];
        let expected = pose_bits(&mixer.sample(&overrides).unwrap());
        for additives in [
            vec![],
            vec![Layer {
                time: f32::NAN,
                ..layer(&foreign_channel, 0.)
            }],
            vec![layer(&neutral, 1.)],
            vec![layer(&neutral, 0.25), layer(&neutral, 0.75)],
        ] {
            assert_eq!(
                pose_bits(&sample(&mixer, &overrides, &additives).unwrap()),
                expected
            );
        }
    }
    println!("R46_ADDITIVE_NEUTRAL legacy_weights=4 cases=16 bits=exact");
}

#[test]
fn local_rotation_delta_is_right_composed_relative_to_nonidentity_rest() {
    let mut scene = Scene::new();
    let s = core::f32::consts::FRAC_1_SQRT_2;
    let id = node(
        &mut scene,
        Transform::new(Vec3::ZERO, Quat::new(s, s, 0., 0.), Vec3::ONE),
    );
    let base = clip("Z90", vec![rotation(id, Quat::new(s, 0., 0., s))]);
    // Authored rest X90 followed by local Y90 = (1/2,1/2,1/2,1/2).
    // No quaternion product or interpolation is used to construct the oracle.
    let overlay = clip(
        "X90 then local Y90",
        vec![rotation(id, Quat::new(0.5, 0.5, 0.5, 0.5))],
    );
    let mixer = Mixer::new(&scene, &[&base, &overlay]).unwrap();
    let override_layers = [layer(&base, 1.)];
    basis(
        &mixer.sample(&override_layers).unwrap(),
        id,
        [Vec3::Y, -Vec3::X, Vec3::Z],
    );
    for (weight, expected) in [
        (1., [-Vec3::Z, -Vec3::X, Vec3::Y]),
        (0.5, [Vec3::new(0., s, -s), -Vec3::X, Vec3::new(0., s, s)]),
    ] {
        let result = sample(&mixer, &override_layers, &[layer(&overlay, weight)]).unwrap();
        basis(&result, id, expected);
    }
    println!("R46_ADDITIVE_LOCAL_ROTATION nonidentity_rest=1 full_and_half=2 basis=6");
}

#[test]
fn rotation_overlays_are_ordered_and_half_turn_antipodes_agree() {
    let mut scene = Scene::new();
    let id = node(&mut scene, Transform::IDENTITY);
    let s = core::f32::consts::FRAC_1_SQRT_2;
    let x = clip("X90", vec![rotation(id, Quat::new(s, s, 0., 0.))]);
    let y = clip("Y90", vec![rotation(id, Quat::new(s, 0., s, 0.))]);
    let half_turn = clip("X180", vec![rotation(id, Quat::new(0., 1., 0., 0.))]);
    let antipode = clip(
        "negative X180",
        vec![rotation(id, Quat::new(0., -1., 0., 0.))],
    );
    let mixer = Mixer::new(&scene, &[&x, &y, &half_turn, &antipode]).unwrap();
    basis(
        &sample(&mixer, &[], &[layer(&x, 1.), layer(&y, 1.)]).unwrap(),
        id,
        [Vec3::Y, Vec3::Z, Vec3::X],
    );
    basis(
        &sample(&mixer, &[], &[layer(&y, 1.), layer(&x, 1.)]).unwrap(),
        id,
        [-Vec3::Z, Vec3::X, -Vec3::Y],
    );
    for c in [&half_turn, &antipode] {
        basis(
            &sample(&mixer, &[], &[layer(c, 0.5)]).unwrap(),
            id,
            [Vec3::X, Vec3::Z, -Vec3::Y],
        );
        basis(
            &sample(&mixer, &[], &[layer(c, 1.)]).unwrap(),
            id,
            [Vec3::X, -Vec3::Y, -Vec3::Z],
        );
    }
    println!("R46_ADDITIVE_ORDER order_cases=2 half_turn_cases=4 basis=18");
}

#[test]
fn additive_layers_reuse_playback_and_cubic_sampling() {
    let mut scene = Scene::new();
    let id = node(
        &mut scene,
        Transform::new(Vec3::new(3., 2., 5.), Quat::IDENTITY, Vec3::ONE),
    );
    let curve = clip(
        "linear",
        vec![
            Track::translation(
                id,
                vec![0., 2.],
                vec![Vec3::new(3., 2., 5.), Vec3::new(7., 2., 5.)],
                Interpolation::Linear,
            )
            .unwrap(),
        ],
    );
    let cubic = clip(
        "cubic",
        vec![
            Track::translation(
                id,
                vec![1., 5.],
                vec![
                    Vec3::ZERO,
                    Vec3::new(3., 2., 5.),
                    Vec3::Y,
                    Vec3::ZERO,
                    Vec3::new(3., 2., 5.),
                    Vec3::ZERO,
                ],
                Interpolation::CubicSpline,
            )
            .unwrap(),
        ],
    );
    let mixer = Mixer::new(&scene, &[&curve, &cubic]).unwrap();
    for (time, playback, expected_x) in [
        (-0.5, Playback::Once, 3.),
        (2., Playback::Once, 5.),
        (2., Playback::Repeat, 3.),
        (-0.5, Playback::Repeat, 4.5),
        (-0.5, Playback::PingPong, 3.5),
        (2.5, Playback::PingPong, 4.5),
    ] {
        let pose = sample(
            &mixer,
            &[],
            &[Layer {
                time,
                playback,
                ..layer(&curve, 0.5)
            }],
        )
        .unwrap();
        assert_eq!(
            pose.get(id, Property::Translation),
            Some(Sample::Translation(Vec3::new(expected_x, 2., 5.)))
        );
    }
    // h10(.5)=1/8, derivative Y=1, duration 4; overlay weight .5.
    let pose = sample(
        &mixer,
        &[],
        &[Layer {
            time: 3.,
            ..layer(&cubic, 0.5)
        }],
    )
    .unwrap();
    assert_eq!(
        pose.get(id, Property::Translation),
        Some(Sample::Translation(Vec3::new(3., 2.25, 5.)))
    );
    println!("R46_ADDITIVE_PLAYBACK linear=6 cubic=1 exact=7");
}

#[test]
fn additive_errors_leave_scene_revision_pose_and_rest_unchanged() {
    let mut scene = Scene::new();
    let a = node(&mut scene, Transform::IDENTITY);
    let b = node(&mut scene, Transform::IDENTITY);
    let unknown = node(&mut scene, Transform::IDENTITY);
    let base = clip("base", vec![translation(a, Vec3::X)]);
    let overlay = clip(
        "two nodes",
        vec![translation(a, Vec3::Y), translation(b, Vec3::Z)],
    );
    let foreign_channel = clip("unknown", vec![translation(unknown, Vec3::X)]);
    let mixer = Mixer::new(&scene, &[&base, &overlay]).unwrap();
    let overrides = [layer(&base, 1.)];
    let active = layer(&overlay, 0.5);
    let captured = pose_bits(mixer.rest_pose());
    let atomic = |scene: &mut Scene, additives: &[Layer<'_>], error| {
        let before = scene.world_nodes().unwrap();
        let revision = scene.revision();
        assert_eq!(apply(&mixer, scene, &overrides, additives), Err(error));
        assert_eq!(scene.world_nodes().unwrap(), before);
        assert_eq!(scene.revision(), revision);
        assert_eq!(pose_bits(mixer.rest_pose()), captured);
    };
    for invalid in [-1., 1.25, f32::INFINITY, f32::NEG_INFINITY, f32::NAN] {
        let addons = [active, layer(&overlay, invalid)];
        assert_eq!(
            sample(&mixer, &overrides, &addons),
            Err(AnimationError::InvalidWeight)
        );
        atomic(&mut scene, &addons, AnimationError::InvalidWeight);
    }
    let invalid_time = [
        active,
        Layer {
            time: f32::NAN,
            ..active
        },
    ];
    assert_eq!(
        sample(&mixer, &overrides, &invalid_time),
        Err(AnimationError::InvalidTime)
    );
    atomic(&mut scene, &invalid_time, AnimationError::InvalidTime);
    let invalid_channel = [active, layer(&foreign_channel, 1.)];
    assert_eq!(
        sample(&mixer, &overrides, &invalid_channel),
        Err(AnimationError::UnknownChannel)
    );
    atomic(&mut scene, &invalid_channel, AnimationError::UnknownChannel);
    apply(&mixer, &mut scene, &overrides, &[active]).unwrap();
    assert_eq!(
        scene.node(a).unwrap().transform().translation(),
        Vec3::new(1., 0.5, 0.)
    );
    assert_eq!(
        scene.node(b).unwrap().transform().translation(),
        Vec3::Z * 0.5
    );
    scene.remove_subtree(b).unwrap();
    atomic(&mut scene, &[active], AnimationError::MissingTarget(b));
    println!(
        "R46_ADDITIVE_ATOMIC invalid_weights=5 invalid_time=1 unknown_channel=1 stale_target=1 commit=2"
    );
}

#[test]
fn widened_vector_accumulation_narrows_only_representable_final_pose() {
    let mut scene = Scene::new();
    let max = f32::MAX;
    let id = node(
        &mut scene,
        Transform::new(Vec3::new(-max, 0., 0.), Quat::IDENTITY, Vec3::ONE),
    );
    let high = clip(
        "positive endpoint",
        vec![translation(id, Vec3::new(max, 0., 0.))],
    );
    let mixer = Mixer::new(&scene, &[&high]).unwrap();
    let captured = pose_bits(mixer.rest_pose());
    assert_eq!(
        sample(&mixer, &[], &[layer(&high, 0.5)])
            .unwrap()
            .get(id, Property::Translation),
        Some(Sample::Translation(Vec3::ZERO))
    );
    apply(&mixer, &mut scene, &[], &[layer(&high, 0.5)]).unwrap();
    assert_eq!(
        scene.node(id).unwrap().transform().translation(),
        Vec3::ZERO
    );
    let before = scene.world_nodes().unwrap();
    let revision = scene.revision();
    assert_eq!(
        sample(&mixer, &[layer(&high, 1.)], &[layer(&high, 1.)]),
        Err(AnimationError::InvalidPose)
    );
    assert_eq!(
        apply(&mixer, &mut scene, &[layer(&high, 1.)], &[layer(&high, 1.)]),
        Err(AnimationError::InvalidPose)
    );
    assert_eq!(scene.world_nodes().unwrap(), before);
    assert_eq!(scene.revision(), revision);
    assert_eq!(pose_bits(mixer.rest_pose()), captured);
    // The current X=0 is a new capture; +MAX plus additive +MAX and -MAX
    // has a representable final pose although sequential f32 would overflow.
    let low = clip(
        "negative endpoint",
        vec![translation(id, Vec3::new(-max, 0., 0.))],
    );
    let mixer = Mixer::new(&scene, &[&high, &low]).unwrap();
    for additives in [
        [layer(&high, 1.), layer(&low, 1.)],
        [layer(&low, 1.), layer(&high, 1.)],
    ] {
        assert_eq!(
            sample(&mixer, &[layer(&high, 1.)], &additives)
                .unwrap()
                .get(id, Property::Translation),
            Some(Sample::Translation(Vec3::new(max, 0., 0.)))
        );
    }
    println!("R46_ADDITIVE_WIDE cancel_delta=1 staged_final=2 overflow_atomic=1");
}
