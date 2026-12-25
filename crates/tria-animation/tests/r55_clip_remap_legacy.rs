//! Existing Track reconstruction and playback remain available before R55.
use tria_animation::{Clip, Interpolation, Playback, Property, Sample, Track};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, Scene};

#[test]
fn legacy_reconstruction_and_playback_are_unchanged() {
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("source")).unwrap();
    let other = scene.add_root(Node::new("copy")).unwrap();
    let q = Track::rotation(
        id,
        vec![-0.0, 2.0],
        vec![Quat::new(1.0, 1.0, 1.0, -0.0), Quat::IDENTITY],
        Interpolation::Linear,
    )
    .unwrap();
    let reconstructed = Track::rotation(
        other,
        q.times().to_vec(),
        q.values()
            .iter()
            .map(|&a| Quat::new(a[0], a[1], a[2], a[3]))
            .collect(),
        q.interpolation(),
    )
    .unwrap();
    // Constructor normalization is intentional. This records why exact
    // validated-key copying is useful, not a defect in reconstruction.
    let source_bits = q.values()[0].map(f32::to_bits);
    let rebuilt_bits = reconstructed.values()[0].map(f32::to_bits);
    assert_eq!(
        source_bits,
        [0x3f13cd3a, 0x3f13cd3a, 0x3f13cd3a, 0x80000000]
    );
    assert_eq!(
        rebuilt_bits,
        [0x3f13cd3b, 0x3f13cd3b, 0x3f13cd3b, 0x80000000]
    );
    let t = Track::translation(
        id,
        vec![0.0, 2.0],
        vec![Vec3::ZERO, Vec3::X * 4.0],
        Interpolation::Linear,
    )
    .unwrap();
    let c = Clip::new("old", vec![q, t])
        .unwrap()
        .with_duration(4.0)
        .unwrap();
    for (time, mode, want) in [
        (1.0, Playback::Once, 2.0),
        (3.0, Playback::Once, 4.0),
        (4.0, Playback::Repeat, 0.0),
        (5.0, Playback::PingPong, 4.0),
    ] {
        assert_eq!(
            c.sample(time, mode).unwrap().get(id, Property::Translation),
            Some(Sample::Translation(Vec3::X * want))
        );
    }
    c.apply(&mut scene, 1.0, Playback::Once).unwrap();
    assert_eq!(
        scene.node(id).unwrap().transform().translation(),
        Vec3::X * 2.0
    );
    assert_eq!(
        scene.node(other).unwrap().transform().translation(),
        Vec3::ZERO
    );
    println!(
        "R55_LEGACY rotation_source={source_bits:08x?} rebuilt={rebuilt_bits:08x?} playback=4"
    );
}
