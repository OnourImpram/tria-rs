//! R55: immutable native track remapping for independently authored subtree copies.
use tria_animation::{AnimationError, Clip, Interpolation, Layer, Mixer, Playback, Sample, Track};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, Transform};

fn node(name: &str, t: Vec3, s: Vec3) -> Node {
    let mut node = Node::new(name);
    *node.transform_mut() = Transform::new(t, Quat::IDENTITY, s);
    node
}

fn root(scene: &mut Scene, name: &str) -> NodeId {
    scene.add_root(Node::new(name)).unwrap()
}

fn linear(target: NodeId) -> Track {
    Track::translation(
        target,
        vec![0.0, 2.0],
        vec![Vec3::ZERO, Vec3::X * 4.0],
        Interpolation::Linear,
    )
    .unwrap()
}

fn bits(sample: Sample) -> [u32; 4] {
    match sample {
        Sample::Translation(v) | Sample::Scale(v) => [v.x, v.y, v.z, 0.0],
        Sample::Rotation(q) => [q.w, q.x, q.y, q.z],
    }
    .map(f32::to_bits)
}

fn same_raw(a: &Track, b: &Track) {
    assert_eq!(a.property(), b.property());
    assert_eq!(a.interpolation(), b.interpolation());
    assert_eq!(a.times().len(), b.times().len());
    assert!(
        a.times()
            .iter()
            .zip(b.times())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
    assert_eq!(a.values().len(), b.values().len());
    assert!(
        a.values()
            .iter()
            .zip(b.values())
            .all(|(x, y)| x.map(f32::to_bits) == y.map(f32::to_bits))
    );
}

fn get(map: &[(NodeId, NodeId)], source: NodeId) -> NodeId {
    map.iter().find(|p| p.0 == source).unwrap().1
}

#[test]
fn raw_keys_and_samples_are_identical_for_all_channel_modes() {
    let mut s = Scene::new();
    let sources = [
        root(&mut s, "same"),
        root(&mut s, "same"),
        root(&mut s, "same"),
    ];
    let copies = [
        root(&mut s, "same"),
        root(&mut s, "same"),
        root(&mut s, "same"),
    ];
    let unused = root(&mut s, "unanimated");
    let unused_copy = root(&mut s, "unanimated");
    let tiny = f32::from_bits(1);
    let times = vec![-0.0, 2.0];
    let q = Quat::new(1.0, 1.0, 1.0, -0.0);
    let q2 = Quat::new(-1.0, -1.0, -1.0, 0.0);
    let tangent = Quat::new(-0.0, tiny, -0.625, 0.125);
    let mut tracks = Vec::new();
    for (i, mode) in [
        Interpolation::Step,
        Interpolation::Linear,
        Interpolation::CubicSpline,
    ]
    .into_iter()
    .enumerate()
    {
        let tr = if mode == Interpolation::CubicSpline {
            vec![
                Vec3::new(-0.0, tiny, 0.0),
                Vec3::new(1.0, -0.0, tiny),
                Vec3::X,
                Vec3::Y,
                Vec3::new(6.0, -0.0, tiny),
                Vec3::ZERO,
            ]
        } else {
            vec![
                Vec3::new(1.0, -0.0, tiny),
                Vec3::new(f32::MAX / 4.0, -0.0, -tiny),
            ]
        };
        let sc = if mode == Interpolation::CubicSpline {
            vec![
                Vec3::ZERO,
                Vec3::new(-2.0, 0.0, 1.0),
                Vec3::X,
                Vec3::ZERO,
                Vec3::new(-4.0, 2.0, 1.0),
                Vec3::ZERO,
            ]
        } else {
            vec![Vec3::new(-2.0, -0.0, 1.0), Vec3::new(-4.0, 2.0, 1.0)]
        };
        let rot = if mode == Interpolation::CubicSpline {
            vec![tangent, q, tangent, tangent, Quat::IDENTITY, tangent]
        } else {
            vec![q, q2]
        };
        tracks.push(Track::rotation(sources[i], times.clone(), rot, mode).unwrap());
        tracks.push(Track::translation(sources[i], times.clone(), tr, mode).unwrap());
        tracks.push(Track::scale(sources[i], times.clone(), sc, mode).unwrap());
    }
    // Deliberately noncanonical source/mapping order and an unused pair.
    tracks.reverse();
    let clip = Clip::new("all modes — raw", tracks)
        .unwrap()
        .with_duration(4.0)
        .unwrap();
    let original = clip.clone();
    let map = [
        (unused, unused_copy),
        (sources[2], copies[2]),
        (sources[0], copies[0]),
        (sources[1], copies[1]),
    ];
    let before_rev = s.revision();
    let copy = clip.remap_targets(&map).unwrap();
    assert_eq!(s.revision(), before_rev);
    assert_eq!(clip, original);
    assert_eq!(copy.name(), clip.name());
    assert_eq!(copy.duration().to_bits(), clip.duration().to_bits());
    assert_eq!(copy.tracks().len(), 9);
    for (a, b) in clip.tracks().iter().zip(copy.tracks()) {
        assert_eq!(b.target(), get(&map, a.target()));
        same_raw(a, b);
    }
    let mut compared = 0;
    for mode in [Playback::Once, Playback::Repeat, Playback::PingPong] {
        for time in [
            -9.0, -4.0, -0.25, -0.0, 0.25, 0.75, 1.0, 1.75, 2.0, 3.5, 4.0, 4.25, 8.0, 9.0,
        ] {
            let a = clip.sample(time, mode).unwrap();
            let b = copy.sample(time, mode).unwrap();
            assert_eq!(a.channels().len(), b.channels().len());
            for (target, prop, sample) in a.channels() {
                let destination = get(&map, target);
                assert_eq!(bits(sample), bits(b.get(destination, prop).unwrap()));
                assert!(b.get(target, prop).is_none());
                compared += 1;
            }
        }
    }
    assert_eq!(compared, 378);
    let identity = sources.map(|id| (id, id));
    let same = clip.remap_targets(&identity).unwrap();
    for (a, b) in clip.tracks().iter().zip(same.tracks()) {
        same_raw(a, b);
        assert_eq!(a.target(), b.target());
    }
    assert_eq!(same, clip);
    println!(
        "R55_REMAP_RAW tracks=9 sample_channels={compared} identity=exact unused_pair=accepted"
    );
}

#[test]
fn duplicated_hierarchy_can_play_independently_direct_override_and_additive() {
    let mut scene = Scene::new();
    let source_parent = scene
        .add_root(node("place source", Vec3::X * 8.0, Vec3::ONE))
        .unwrap();
    let destination_parent = scene
        .add_root(node("place copy", Vec3::X * -8.0, Vec3::ONE))
        .unwrap();
    let group = scene.add_child(source_parent, Node::new("same")).unwrap();
    let body = scene
        .add_child(group, node("same", Vec3::Y, Vec3::new(-2.0, 1.0, 1.0)))
        .unwrap();
    let unanimated = scene
        .add_child(body, node("same", Vec3::Z, Vec3::ONE))
        .unwrap();
    let unrelated = root(&mut scene, "same");
    let copy_map = scene
        .duplicate_subtree(group, Some(destination_parent))
        .unwrap();
    assert_eq!(copy_map.len(), 3);
    let (cg, cb, cu) = (
        get(&copy_map, group),
        get(&copy_map, body),
        get(&copy_map, unanimated),
    );
    let clip = Clip::new(
        "travel",
        vec![
            linear(group),
            Track::scale(
                body,
                vec![0.0, 2.0],
                vec![Vec3::new(-2.0, 1.0, 1.0), Vec3::new(-4.0, 1.0, 1.0)],
                Interpolation::Linear,
            )
            .unwrap(),
            Track::rotation(
                body,
                vec![0.0, 2.0],
                vec![Quat::IDENTITY, Quat::new(0.0, 0.0, 0.0, 1.0)],
                Interpolation::Linear,
            )
            .unwrap(),
        ],
    )
    .unwrap()
    .with_duration(4.0)
    .unwrap();
    let copy = clip.remap_targets(&copy_map).unwrap();
    let mixer = Mixer::new(&scene, &[&clip, &copy]).unwrap();
    let source_mixer = Mixer::new(&scene, &[&clip]).unwrap();
    let copy_mixer = Mixer::new(&scene, &[&copy]).unwrap();
    let untouched = [unanimated, cu, unrelated].map(|id| *scene.node(id).unwrap().transform());
    let check = |sc: &Scene, a: f32, b: f32| {
        assert_eq!(
            sc.node(group).unwrap().transform().translation(),
            Vec3::X * a
        );
        assert_eq!(sc.node(cg).unwrap().transform().translation(), Vec3::X * b);
        assert_eq!(
            sc.world_matrix(group).unwrap().transform_point(Vec3::ZERO),
            Some(Vec3::X * (8.0 + a))
        );
        assert_eq!(
            sc.world_matrix(cg).unwrap().transform_point(Vec3::ZERO),
            Some(Vec3::X * (-8.0 + b))
        );
        for (id, local) in [unanimated, cu, unrelated].into_iter().zip(untouched) {
            assert_eq!(sc.node(id).unwrap().transform(), &local);
        }
    };
    clip.apply(&mut scene, 0.5, Playback::Once).unwrap();
    copy.apply(&mut scene, 1.5, Playback::Once).unwrap();
    check(&scene, 1.0, 3.0);
    assert_eq!(
        scene.node(body).unwrap().transform().scale(),
        Vec3::new(-2.5, 1.0, 1.0)
    );
    assert_eq!(
        scene.node(cb).unwrap().transform().scale(),
        Vec3::new(-3.5, 1.0, 1.0)
    );
    let rot = scene
        .node(body)
        .unwrap()
        .transform()
        .rotation()
        .rotate_vec3(Vec3::X)
        .unwrap();
    assert!((rot.x - 0.5_f32.sqrt()).abs() < 2e-6 && (rot.y - 0.5_f32.sqrt()).abs() < 2e-6);
    let layers = [
        Layer {
            clip: &clip,
            time: 1.5,
            playback: Playback::Once,
            weight: 1.0,
        },
        Layer {
            clip: &copy,
            time: 0.5,
            playback: Playback::Once,
            weight: 1.0,
        },
    ];
    source_mixer.apply(&mut scene, &[layers[0]]).unwrap();
    copy_mixer.apply(&mut scene, &[layers[1]]).unwrap();
    check(&scene, 3.0, 1.0);
    // The existing global override weight policy includes captured rest for
    // channels absent from the other layer; remap does not alter that policy.
    mixer.apply(&mut scene, &layers).unwrap();
    check(&scene, 1.5, 0.5);
    let additive = Layer {
        clip: &clip,
        time: 1.0,
        playback: Playback::Once,
        weight: 0.5,
    };
    mixer
        .apply_with_additive(&mut scene, &[layers[1]], &[additive])
        .unwrap();
    check(&scene, 1.0, 1.0);
    println!(
        "R55_REMAP_SUBTREE direct=1/3 independent_override=3/1 shared_override=1.5/0.5 additive=1/1 unanimated=3"
    );
}

#[test]
fn invalid_mapping_and_stale_or_foreign_destinations_are_atomic() {
    let mut source = Scene::new();
    let a = root(&mut source, "same");
    let b = root(&mut source, "same");
    let unused = root(&mut source, "same");
    let mut destination = Scene::new();
    let x = root(&mut destination, "same");
    let y = root(&mut destination, "same");
    let z = root(&mut destination, "same");
    let clip = Clip::new("pair", vec![linear(a), linear(b)])
        .unwrap()
        .with_duration(7.0)
        .unwrap();
    let original = clip.clone();
    let old_source = source.world_nodes().unwrap();
    let old_destination = destination.world_nodes().unwrap();
    let old_revs = (source.revision(), destination.revision());
    let invalid = [
        (
            vec![(a, x), (a, y), (b, z)],
            format!("DuplicateSource({a:?})"),
        ),
        (
            vec![(a, x), (a, x), (b, y)],
            format!("DuplicateSource({a:?})"),
        ),
        (vec![(a, x), (b, x)], format!("DuplicateDestination({x:?})")),
        (
            vec![(a, x), (b, y), (unused, y)],
            format!("DuplicateDestination({y:?})"),
        ),
        (vec![(a, x)], format!("MissingMapping({b:?})")),
        (vec![], format!("MissingMapping({a:?})")),
        (
            vec![(a, x), (b, y), (unused, z), (unused, z)],
            format!("DuplicateSource({unused:?})"),
        ),
    ];
    for (map, expected) in invalid {
        let error = clip.remap_targets(&map).unwrap_err();
        assert_eq!(format!("{error:?}"), expected);
        assert_eq!(clip, original);
        assert_eq!(source.world_nodes().unwrap(), old_source);
        assert_eq!(destination.world_nodes().unwrap(), old_destination);
        assert_eq!((source.revision(), destination.revision()), old_revs);
    }
    let copy = clip.remap_targets(&[(a, x), (b, y), (unused, z)]).unwrap();
    copy.apply(&mut destination, 1.0, Playback::Once).unwrap();
    assert_eq!(
        destination.node(x).unwrap().transform().translation(),
        Vec3::X * 2.0
    );
    assert_eq!(
        destination.node(y).unwrap().transform().translation(),
        Vec3::X * 2.0
    );
    assert_eq!(
        destination.node(z).unwrap().transform().translation(),
        Vec3::ZERO
    );
    assert_eq!(source.world_nodes().unwrap(), old_source);
    assert_eq!(source.revision(), old_revs.0);
    destination.remove_subtree(y).unwrap();
    let before = destination.world_nodes().unwrap();
    let rev = destination.revision();
    assert_eq!(
        copy.apply(&mut destination, 2.0, Playback::Once),
        Err(AnimationError::MissingTarget(y))
    );
    assert_eq!(
        copy.apply(&mut destination, f32::NAN, Playback::Repeat),
        Err(AnimationError::InvalidTime)
    );
    assert_eq!(destination.world_nodes().unwrap(), before);
    assert_eq!(destination.revision(), rev);
    assert!(matches!(
        copy.apply(&mut source, 2.0, Playback::Once),
        Err(AnimationError::MissingTarget(_))
    ));
    assert_eq!(source.world_nodes().unwrap(), old_source);
    println!("R55_REMAP_INVALID mapping_rejections=7 cross_scene=2 stale_and_foreign_atomic=3");
}

#[test]
fn remapping_preserves_invalid_cubic_sampling_without_partial_commit() {
    let mut s = Scene::new();
    let a = root(&mut s, "translation");
    let b = root(&mut s, "rotation");
    let x = root(&mut s, "translation copy");
    let y = root(&mut s, "rotation copy");
    let zero = Quat::new(0.0, 0.0, 0.0, 0.0);
    let q = Track::rotation(
        b,
        vec![0.0, 1.0],
        vec![
            zero,
            Quat::IDENTITY,
            zero,
            zero,
            Quat::new(-1.0, 0.0, 0.0, 0.0),
            zero,
        ],
        Interpolation::CubicSpline,
    )
    .unwrap();
    let clip = Clip::new("zero crossing", vec![linear(a), q]).unwrap();
    let copy = clip.remap_targets(&[(a, x), (b, y)]).unwrap();
    let before = s.world_nodes().unwrap();
    let rev = s.revision();
    assert_eq!(
        clip.sample(0.5, Playback::Once),
        Err(AnimationError::InvalidPose)
    );
    assert_eq!(
        copy.sample(0.5, Playback::Once),
        Err(AnimationError::InvalidPose)
    );
    assert_eq!(
        copy.apply(&mut s, 0.5, Playback::Once),
        Err(AnimationError::InvalidPose)
    );
    assert_eq!(s.world_nodes().unwrap(), before);
    assert_eq!(s.revision(), rev);
    copy.apply(&mut s, 1.0, Playback::Once).unwrap();
    assert_eq!(s.node(x).unwrap().transform().translation(), Vec3::X * 2.0);
    println!(
        "R55_REMAP_CUBIC_ERROR legacy_invalid=preserved atomic_invalid=preserved endpoint=valid"
    );
}
