//! Track validation, interpolation, blending and transactional update tests.

use tria_animation::{
    AnimationError, Clip, Interpolation, Layer, Mixer, Playback, Property, Sample, Track,
};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene};

fn setup() -> (Scene, NodeId) {
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("target")).unwrap();
    (scene, id)
}

fn linear(id: NodeId) -> Track {
    Track::translation(
        id,
        vec![0.0, 2.0],
        vec![Vec3::ZERO, Vec3::X * 4.0],
        Interpolation::Linear,
    )
    .unwrap()
}

#[test]
fn invalid_keys_and_duplicate_channels_are_rejected() {
    let (_, id) = setup();
    for times in [
        vec![],
        vec![-1.0],
        vec![1.0, 1.0],
        vec![2.0, 1.0],
        vec![f32::NAN],
    ] {
        assert_eq!(
            Track::translation(id, times, vec![], Interpolation::Step),
            Err(AnimationError::InvalidKeyTimes)
        );
    }
    for invalid in [
        Track::rotation(
            id,
            vec![0.0],
            vec![Quat::new(0.0, 0.0, 0.0, 0.0)],
            Interpolation::Linear,
        ),
        Track::translation(id, vec![0.0], vec![Vec3::X], Interpolation::CubicSpline),
        Track::scale(
            id,
            vec![0.0],
            vec![Vec3::ONE * f32::INFINITY],
            Interpolation::Step,
        ),
    ] {
        assert_eq!(invalid, Err(AnimationError::InvalidKeyValues));
    }
    assert_eq!(Clip::new("empty", vec![]), Err(AnimationError::EmptyClip));
    assert_eq!(
        Clip::new("duplicate", vec![linear(id), linear(id)]),
        Err(AnimationError::DuplicateChannel)
    );
}

#[test]
fn endpoint_step_repeat_pingpong_and_negative_time_have_defined_results() {
    let (_, id) = setup();
    let step = Track::scale(
        id,
        vec![0.25, 1.0],
        vec![Vec3::ONE, Vec3::ONE * 3.0],
        Interpolation::Step,
    )
    .unwrap();
    assert_eq!(step.sample(0.99).unwrap(), Sample::Scale(Vec3::ONE));
    assert_eq!(step.sample(1.0).unwrap(), Sample::Scale(Vec3::ONE * 3.0));
    let clip = Clip::new("motion", vec![linear(id), step]).unwrap();
    for (time, mode, x) in [
        (-0.5, Playback::Once, 0.0),
        (2.0, Playback::Once, 4.0),
        (2.0, Playback::Repeat, 0.0),
        (-0.5, Playback::Repeat, 3.0),
        (-0.5, Playback::PingPong, 1.0),
        (2.5, Playback::PingPong, 3.0),
        (4.5, Playback::PingPong, 1.0),
    ] {
        let pose = clip.sample(time, mode).unwrap();
        assert_eq!(
            pose.get(id, Property::Translation),
            Some(Sample::Translation(Vec3::X * x))
        );
    }
    assert_eq!(
        clip.sample(f32::NAN, Playback::Repeat),
        Err(AnimationError::InvalidTime)
    );
    let constant = Track::translation(id, vec![0.0], vec![Vec3::Y], Interpolation::Linear).unwrap();
    let still = Clip::new("still", vec![constant]).unwrap();
    assert_eq!(
        still
            .sample(1.0, Playback::Repeat)
            .unwrap()
            .get(id, Property::Translation),
        Some(Sample::Translation(Vec3::Y))
    );
}

#[test]
fn cubic_derivatives_scale_with_interval_and_zero_rotation_paths_fail() {
    let (_, id) = setup();
    let v = Vec3::X;
    let z = Vec3::ZERO;
    let curve = Track::translation(
        id,
        vec![1.0, 5.0],
        vec![z, z, v, z, z, z],
        Interpolation::CubicSpline,
    )
    .unwrap();
    // h10(0.5) = 1/8, duration 4, derivative 1.
    assert_eq!(curve.sample(3.0).unwrap(), Sample::Translation(v * 0.5));
    let zero = Quat::new(0.0, 0.0, 0.0, 0.0);
    let opposed = Quat::new(-1.0, 0.0, 0.0, 0.0);
    let curve = Track::rotation(
        id,
        vec![0.0, 1.0],
        vec![zero, Quat::IDENTITY, zero, zero, opposed, zero],
        Interpolation::CubicSpline,
    )
    .unwrap();
    assert_eq!(curve.sample(0.5), Err(AnimationError::InvalidPose));
    let short = Track::rotation(
        id,
        vec![0.0, 1.0],
        vec![Quat::IDENTITY, opposed],
        Interpolation::Linear,
    )
    .unwrap();
    assert_eq!(short.sample(0.5).unwrap(), Sample::Rotation(Quat::IDENTITY));
}

#[test]
fn pose_commit_is_atomic_for_stale_or_foreign_targets() {
    let (mut scene, id) = setup();
    let second = scene.add_root(Node::new("second")).unwrap();
    let clip = Clip::new("pair", vec![linear(id), linear(second)]).unwrap();
    scene.remove_subtree(second).unwrap();
    let initial = scene.world_nodes().unwrap();
    assert_eq!(
        clip.apply(&mut scene, 1.0, Playback::Once),
        Err(AnimationError::MissingTarget(second))
    );
    assert_eq!(initial, scene.world_nodes().unwrap());
    let (mut other, _) = setup();
    assert_eq!(
        clip.apply(&mut other, 1.0, Playback::Once),
        Err(AnimationError::MissingTarget(id))
    );
}

#[test]
fn mixer_blends_rest_sparse_layers_and_antipodes_without_feedback() {
    let (mut scene, id) = setup();
    let move_clip = Clip::new("motion", vec![linear(id)]).unwrap();
    let opposite = Quat::new(-1.0, 0.0, 0.0, 0.0);
    let rotation = Track::rotation(id, vec![0.0], vec![opposite], Interpolation::Linear).unwrap();
    let spin_clip = Clip::new("spin", vec![rotation]).unwrap();
    let mixer = Mixer::new(&scene, &[&move_clip, &spin_clip]).unwrap();
    let movement = Layer {
        clip: &move_clip,
        time: 2.0,
        playback: Playback::Once,
        weight: 0.25,
    };
    let spin = Layer {
        clip: &spin_clip,
        weight: 0.5,
        ..movement
    };
    for _ in 0..10 {
        mixer.apply(&mut scene, &[movement, spin]).unwrap();
        let transform = scene.node(id).unwrap().transform();
        assert_eq!(transform.translation(), Vec3::X);
        assert_eq!(transform.rotation().w.abs(), 1.0);
    }
    mixer
        .apply(
            &mut scene,
            &[
                Layer {
                    weight: 2.0,
                    ..movement
                },
                Layer {
                    weight: 2.0,
                    ..spin
                },
            ],
        )
        .unwrap();
    assert_eq!(
        scene.node(id).unwrap().transform().translation(),
        Vec3::X * 2.0
    );
    let before = scene.world_nodes().unwrap();
    assert_eq!(
        mixer.apply(
            &mut scene,
            &[Layer {
                weight: -1.0,
                ..movement
            }]
        ),
        Err(AnimationError::InvalidWeight)
    );
    assert_eq!(before, scene.world_nodes().unwrap());
    mixer.apply(&mut scene, &[]).unwrap();
    assert_eq!(
        scene.node(id).unwrap().transform().translation(),
        Vec3::ZERO
    );
    let restricted = Mixer::new(&scene, &[&move_clip]).unwrap();
    assert_eq!(
        restricted.sample(&[spin]),
        Err(AnimationError::UnknownChannel)
    );
}

#[test]
fn extended_duration_holds_last_transform_through_longer_morph_channel() {
    let (_, id) = setup();
    let clip = Clip::new("extend", vec![linear(id)]).unwrap();
    assert_eq!(
        clip.clone().with_duration(0.5),
        Err(AnimationError::InvalidTime)
    );
    let clip = clip.with_duration(4.0).unwrap();
    assert_eq!(clip.duration(), 4.0);
    let at = |time| {
        clip.sample(time, Playback::Repeat)
            .unwrap()
            .get(id, Property::Translation)
    };
    assert_eq!(at(3.0), Some(Sample::Translation(Vec3::X * 4.0)));
    assert_eq!(at(4.0), Some(Sample::Translation(Vec3::ZERO)));
    assert_eq!(Playback::Repeat.sample_time(-0.5, clip.duration()), Ok(3.5));
    assert_eq!(
        Playback::Once.sample_time(0.5, -1.0),
        Err(AnimationError::InvalidTime)
    );
}

#[test]
fn channels_come_in_node_order_whatever_the_order_of_the_tracks() {
    let mut scene = Scene::new();
    let [a, b] = [0; 2].map(|_| scene.add_root(Node::new("node")).unwrap());
    let still = Interpolation::Step;
    let at = |node, x| Track::translation(node, vec![0.], vec![Vec3::X * x], still).unwrap();
    let size = |node, x| Track::scale(node, vec![0.], vec![Vec3::ONE * x], still).unwrap();
    let both = Clip::new("both", vec![size(b, 3.), at(b, 2.), size(a, 4.), at(a, 1.)]).unwrap();
    let one = Clip::new("one", vec![at(b, 6.)]).unwrap();
    let pose = both.sample(0., Playback::Once).unwrap();
    let keys: Vec<_> = pose
        .channels()
        .map(|(node, what, _)| (node, what))
        .collect();
    let (place, scale) = (Property::Translation, Property::Scale);
    assert_eq!(keys, [(a, place), (a, scale), (b, place), (b, scale)]);
    assert_eq!(pose.get(b, place), Some(Sample::Translation(Vec3::X * 2.)));
    assert_eq!(pose.get(b, Property::Rotation), None);

    let layer = |clip, weight| Layer {
        clip,
        time: 0.,
        playback: Playback::Once,
        weight,
    };
    let mixer = Mixer::new(&scene, &[&one, &both]).unwrap();
    let mixed = mixer
        .sample(&[layer(&one, 0.5), layer(&both, 0.5)])
        .unwrap();
    assert_eq!(mixed.get(b, place), Some(Sample::Translation(Vec3::X * 4.)));
    assert_eq!(
        mixed.get(a, place),
        Some(Sample::Translation(Vec3::X * 0.5))
    );
    assert_eq!(mixed.get(a, scale), Some(Sample::Scale(Vec3::ONE * 2.5)));
    let small = Mixer::new(&scene, &[&one]).unwrap();
    let unknown = small.sample(&[layer(&both, 1.)]);
    assert_eq!(unknown, Err(AnimationError::UnknownChannel));
    // The copy of a clip sorts by its own nodes.
    let swapped = both.remap_targets(&[(a, b), (b, a)]).unwrap();
    let pose = swapped.sample(0., Playback::Once).unwrap();
    assert_eq!(pose.get(a, scale), Some(Sample::Scale(Vec3::ONE * 3.)));
    assert_eq!(pose.channels().next().unwrap().0, a);
}
