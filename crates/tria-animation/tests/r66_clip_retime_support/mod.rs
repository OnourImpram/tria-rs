//! Independent R66 authored retiming fixture. No scene/external channel ownership.
use tria_animation::{AnimationError, Clip, Interpolation, Playback, Property, Sample, Track};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene};

pub type Retimer = fn(&Clip, f32) -> Result<Clip, AnimationError>;
const SCALES: [f32; 4] = [0.5, 1.0, 1.5, 2.0];

fn cubic_vec() -> Vec<Vec3> {
    vec![
        Vec3::new(7.0, -9.0, -0.0),
        Vec3::new(2.0, 1.0, 4.0),
        Vec3::new(3.0, 0.0, -0.0),
        Vec3::new(-1.0, 0.0, 0.0),
        Vec3::new(6.0, 1.0, 4.0),
        Vec3::new(11.0, 13.0, -0.0),
    ]
}

fn fixture() -> (Scene, Clip, [NodeId; 7]) {
    let mut scene = Scene::new();
    let ids = std::array::from_fn(|i| scene.add_root(Node::new(format!("R66 node {i}"))).unwrap());
    let times = vec![1.0, 3.0];
    let tracks = vec![
        Track::rotation(
            ids[4],
            times.clone(),
            vec![
                Quat::new(-2.0, 3.0, 0.0, -0.0), // unused incoming derivative
                Quat::new(1.0, 0.0, 0.0, 0.0),
                Quat::new(0.0, 0.0, 0.0, 1.0),
                Quat::new(1.0, 0.0, 0.0, 0.0),
                Quat::new(0.0, 0.0, 0.0, 1.0),
                Quat::new(3.0, -4.0, 0.0, -0.0), // unused outgoing derivative
            ],
            Interpolation::CubicSpline,
        )
        .unwrap(),
        Track::translation(
            ids[0],
            times.clone(),
            vec![Vec3::new(2.0, 1.0, 4.0), Vec3::new(6.0, 1.0, 4.0)],
            Interpolation::Linear,
        )
        .unwrap(),
        Track::translation(
            ids[1],
            vec![0.0, 1.0, 3.0],
            vec![
                Vec3::new(10.0, 0.0, 0.0),
                Vec3::new(20.0, 0.0, 0.0),
                Vec3::new(30.0, 0.0, 0.0),
            ],
            Interpolation::Step,
        )
        .unwrap(),
        Track::translation(
            ids[2],
            times.clone(),
            cubic_vec(),
            Interpolation::CubicSpline,
        )
        .unwrap(),
        Track::scale(
            ids[3],
            times.clone(),
            cubic_vec(),
            Interpolation::CubicSpline,
        )
        .unwrap(),
        Track::rotation(
            ids[5],
            times.clone(),
            vec![Quat::new(1.0, 0.0, 0.0, 0.0), Quat::new(0.0, 0.0, 0.0, 1.0)],
            Interpolation::Linear,
        )
        .unwrap(),
        Track::rotation(
            ids[6],
            times,
            vec![
                Quat::new(1.0, 0.0, 0.0, 0.0),
                Quat::new(-1.0, -0.0, 0.0, 0.0),
            ],
            Interpolation::Linear,
        )
        .unwrap(),
    ];
    // The clip intentionally has time before first keys and an explicit
    // extra one-second hold after the final key.
    let clip = Clip::new("authored R66", tracks)
        .unwrap()
        .with_duration(4.0)
        .unwrap();
    (scene, clip, ids)
}

fn raw_bits(clip: &Clip) -> Vec<u32> {
    let mut result = vec![clip.duration().to_bits()];
    for t in clip.tracks() {
        result.extend(t.times().iter().map(|v| v.to_bits()));
        result.extend(t.values().iter().flatten().map(|v| v.to_bits()));
    }
    result
}

// Old public separate constructors provide a genuine healthy manual retime
// for these exact unit quaternion keys. This is not the desired API and
// does not pretend to reject every possible invalid input.
#[allow(dead_code)] // used by the separate legacy target, not desired
pub fn legacy_manual(clip: &Clip, scale: f32) -> Result<Clip, AnimationError> {
    let mut tracks = Vec::new();
    for t in clip.tracks() {
        let times = t
            .times()
            .iter()
            .map(|v| (f64::from(*v) * f64::from(scale)) as f32)
            .collect();
        let data = t.values().iter().enumerate().map(|(i, value)| {
            if t.interpolation() == Interpolation::CubicSpline && i % 3 != 1 {
                value.map(|v| (f64::from(v) / f64::from(scale)) as f32)
            } else {
                *value
            }
        });
        let new = match t.property() {
            Property::Translation => Track::translation(
                t.target(),
                times,
                data.map(|v| Vec3::new(v[0], v[1], v[2])).collect(),
                t.interpolation(),
            )?,
            Property::Scale => Track::scale(
                t.target(),
                times,
                data.map(|v| Vec3::new(v[0], v[1], v[2])).collect(),
                t.interpolation(),
            )?,
            Property::Rotation => Track::rotation(
                t.target(),
                times,
                data.map(|v| Quat::new(v[0], v[1], v[2], v[3])).collect(),
                t.interpolation(),
            )?,
        };
        tracks.push(new);
    }
    Clip::new(clip.name(), tracks)?
        .with_duration((f64::from(clip.duration()) * f64::from(scale)) as f32)
}

fn check_raw(old: &Clip, new: &Clip, scale: f32) {
    assert_eq!(new.name(), old.name());
    assert_eq!(
        new.duration().to_bits(),
        ((f64::from(old.duration()) * f64::from(scale)) as f32).to_bits()
    );
    assert_eq!(new.tracks().len(), old.tracks().len());
    for (a, b) in old.tracks().iter().zip(new.tracks()) {
        assert_eq!(
            (a.target(), a.property(), a.interpolation()),
            (b.target(), b.property(), b.interpolation())
        );
        assert_eq!(a.times().len(), b.times().len());
        for (&x, &y) in a.times().iter().zip(b.times()) {
            assert_eq!(
                ((f64::from(x) * f64::from(scale)) as f32).to_bits(),
                y.to_bits()
            );
        }
        assert_eq!(a.values().len(), b.values().len());
        for (i, (x, y)) in a.values().iter().zip(b.values()).enumerate() {
            let want = if a.interpolation() == Interpolation::CubicSpline && i % 3 != 1 {
                x.map(|v| (f64::from(v) / f64::from(scale)) as f32)
            } else {
                *x
            };
            assert_eq!(want.map(f32::to_bits), y.map(f32::to_bits));
        }
    }
    if scale == 1.0 {
        assert_eq!(raw_bits(old), raw_bits(new));
    }
}

// The linear and Hermite witnesses are dyadic independent expected values.
// Translation and local scale have the same authored scalar curve on X.
fn expected_vector(sample: Sample, property: Property, expected: [f32; 3], tolerance: f32) {
    let v = match (sample, property) {
        (Sample::Translation(v), Property::Translation) | (Sample::Scale(v), Property::Scale) => v,
        _ => panic!("wrong sampled property"),
    };
    for (a, b) in v.to_array().into_iter().zip(expected) {
        if tolerance == 0.0 {
            assert_eq!(a.to_bits(), b.to_bits());
        } else {
            assert!((a - b).abs() <= tolerance, "component = {a}, wanted = {b}");
        }
    }
}

fn at(clip: &Clip, id: NodeId, prop: Property, time: f32, playback: Playback) -> Sample {
    clip.sample(time, playback).unwrap().get(id, prop).unwrap()
}

fn step(clip: &Clip, id: NodeId, time: f32, expected: f32) {
    expected_vector(
        at(clip, id, Property::Translation, time, Playback::Once),
        Property::Translation,
        [expected, 0.0, 0.0],
        0.0,
    );
}

pub fn vectors(phase: &str, retime: Retimer) {
    let (mut scene, source, ids) = fixture();
    let snapshot = raw_bits(&source);
    // Direct f64 Hermite oracle:
    // H(1/4)=3.5625, H(1/2)=5, H(3/4)=5.9375.
    // Changing only the time span 2 -> 4 incorrectly gives 4.5, 6, 6.5.
    for scale in SCALES {
        let clip = retime(&source, scale).unwrap();
        check_raw(&source, &clip, scale);
        // 1.5 maps the dyadic times exactly, but inverse tangent 2/3 is rounded.
        let tol = if scale == 1.5 { 2.0e-6 } else { 0.0 };
        for (time, linear, hermite) in [
            (0.0, 2.0, 2.0),
            (1.0, 2.0, 2.0),
            (1.5, 3.0, 3.5625),
            (2.0, 4.0, 5.0),
            (2.5, 5.0, 5.9375),
            (3.0, 6.0, 6.0),
            (4.0, 6.0, 6.0),
        ] {
            expected_vector(
                at(&source, ids[0], Property::Translation, time, Playback::Once),
                Property::Translation,
                [linear, 1.0, 4.0],
                0.0,
            );
            expected_vector(
                at(&source, ids[2], Property::Translation, time, Playback::Once),
                Property::Translation,
                [hermite, 1.0, 4.0],
                0.0,
            );
            expected_vector(
                at(&source, ids[3], Property::Scale, time, Playback::Once),
                Property::Scale,
                [hermite, 1.0, 4.0],
                0.0,
            );
            expected_vector(
                at(
                    &clip,
                    ids[0],
                    Property::Translation,
                    time * scale,
                    Playback::Once,
                ),
                Property::Translation,
                [linear, 1.0, 4.0],
                0.0,
            );
            expected_vector(
                at(
                    &clip,
                    ids[2],
                    Property::Translation,
                    time * scale,
                    Playback::Once,
                ),
                Property::Translation,
                [hermite, 1.0, 4.0],
                tol,
            );
            expected_vector(
                at(&clip, ids[3], Property::Scale, time * scale, Playback::Once),
                Property::Scale,
                [hermite, 1.0, 4.0],
                tol,
            );
        }
        step(&source, ids[1], 0.0, 10.0);
        step(&source, ids[1], f32::from_bits(1.0_f32.to_bits() - 1), 10.0);
        step(&source, ids[1], 1.0, 20.0);
        step(&source, ids[1], f32::from_bits(3.0_f32.to_bits() - 1), 20.0);
        step(&source, ids[1], 3.0, 30.0);
        step(&source, ids[1], 4.0, 30.0);
        step(&clip, ids[1], 0.0, 10.0);
        step(&clip, ids[1], f32::from_bits(scale.to_bits() - 1), 10.0);
        step(&clip, ids[1], scale, 20.0);
        step(
            &clip,
            ids[1],
            f32::from_bits((3.0 * scale).to_bits() - 1),
            20.0,
        );
        step(&clip, ids[1], 3.0 * scale, 30.0);
        step(&clip, ids[1], 4.0 * scale, 30.0);
        // Application writes the original target node, preserving the intended
        // local pose without introducing a fresh node or reference-frame conversion.
        clip.apply(&mut scene, 2.0 * scale, Playback::Once).unwrap();
        expected_vector(
            Sample::Translation(scene.node(ids[2]).unwrap().transform().translation()),
            Property::Translation,
            [5.0, 1.0, 4.0],
            tol,
        );
        expected_vector(
            Sample::Scale(scene.node(ids[3]).unwrap().transform().scale()),
            Property::Scale,
            [5.0, 1.0, 4.0],
            tol,
        );
        assert_eq!(snapshot, raw_bits(&source));
        println!(
            "R66_RETIME_VECTOR phase={phase} factor={:08x} samples=21 step=6 key_bits=exact cubic_derivatives=checked scene=analytic prior_direct=true source_unchanged=true",
            scale.to_bits()
        );
    }
}

fn basis(sample: Sample, want: Vec3) {
    let Sample::Rotation(q) = sample else {
        panic!("wrong rotation sample");
    };
    let actual = q.rotate_vec3(Vec3::X).unwrap();
    assert!(
        (actual - want).length() <= 3.0e-6,
        "basis = {actual:?}, wanted = {want:?}"
    );
}

pub fn rotations(phase: &str, retime: Retimer) {
    let (mut scene, source, ids) = fixture();
    let snapshot = raw_bits(&source);
    let h = std::f32::consts::FRAC_1_SQRT_2;
    for scale in SCALES {
        let clip = retime(&source, scale).unwrap();
        check_raw(&source, &clip, scale);
        for (time, want) in [
            (1.0, Vec3::X),
            (1.5, Vec3::new(h, h, 0.0)),
            (2.0, Vec3::Y),
            (2.5, Vec3::new(-h, h, 0.0)),
            (3.0, -Vec3::X),
        ] {
            basis(
                at(&source, ids[5], Property::Rotation, time, Playback::Once),
                want,
            );
            basis(
                at(&source, ids[6], Property::Rotation, time, Playback::Once),
                Vec3::X,
            );
            basis(
                at(
                    &clip,
                    ids[5],
                    Property::Rotation,
                    time * scale,
                    Playback::Once,
                ),
                want,
            );
            basis(
                at(
                    &clip,
                    ids[6],
                    Property::Rotation,
                    time * scale,
                    Playback::Once,
                ),
                Vec3::X,
            );
        }
        // Hermite at u=.5 from q0=(1,0,0,0), q1=(0,0,0,1),
        // duration2, out0=(0,0,0,1), in1=(1,0,0,0): raw w=.25,z=.75.
        // Independent normalized rotation of +X is (-.8,.6,0).
        // Changing only times instead of derivatives would rotate +X to -X at scale2.
        for (time, playback) in [
            (2.0, Playback::Once),
            (6.0, Playback::Repeat),
            (6.0, Playback::PingPong),
            (-2.0, Playback::Repeat),
            (-2.0, Playback::PingPong),
        ] {
            basis(
                at(&source, ids[4], Property::Rotation, time, playback),
                Vec3::new(-0.8, 0.6, 0.0),
            );
            basis(
                at(&clip, ids[4], Property::Rotation, time * scale, playback),
                Vec3::new(-0.8, 0.6, 0.0),
            );
        }
        for (time, playback, want) in [
            (0.0, Playback::Once, Vec3::X),
            (5.0, Playback::Once, -Vec3::X),
            (8.0, Playback::Repeat, Vec3::X),
            (8.0, Playback::PingPong, Vec3::X),
        ] {
            basis(
                at(&source, ids[4], Property::Rotation, time, playback),
                want,
            );
            basis(
                at(&clip, ids[4], Property::Rotation, time * scale, playback),
                want,
            );
        }
        clip.apply(&mut scene, 2.0 * scale, Playback::Once).unwrap();
        basis(
            Sample::Rotation(scene.node(ids[4]).unwrap().transform().rotation()),
            Vec3::new(-0.8, 0.6, 0.0),
        );
        assert_eq!(snapshot, raw_bits(&source));
        println!(
            "R66_RETIME_ROTATION phase={phase} factor={:08x} basis=independent linear=5 antipodal=5 cubic_playback=9 hold=analytic scene=analytic key_bits=exact prior_direct=true source_unchanged=true",
            scale.to_bits()
        );
    }
}

// New API-only negative guard. Each error must leave the source entirely
// unchanged; the old manual route is deliberately not used for negatives.
#[allow(dead_code)]
pub fn domain(retime: Retimer) {
    let (_, source, _) = fixture();
    let original = source.clone();
    let bits = raw_bits(&source);
    for scale in [0.0, -0.0, -1.0, f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        assert!(retime(&source, scale).is_err());
        assert_eq!(source, original);
        assert_eq!(raw_bits(&source), bits);
    }
    println!("R66_RETIME_DOMAIN invalid_factors=6 atomic=true");
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("R66 domain")).unwrap();
    let stationary =
        || Track::translation(id, vec![0.0], vec![Vec3::X], Interpolation::Step).unwrap();
    let duration = Clip::new("duration only", vec![stationary()])
        .unwrap()
        .with_duration(f32::MAX)
        .unwrap();
    let tiny = Clip::new(
        "tiny adjacent keys",
        vec![
            Track::translation(
                id,
                vec![f32::from_bits(1), f32::from_bits(2)],
                vec![Vec3::ZERO, Vec3::X],
                Interpolation::Linear,
            )
            .unwrap(),
        ],
    )
    .unwrap()
    .with_duration(1.0)
    .unwrap();
    let tangent = |d: f32| {
        Clip::new(
            "derivative domain",
            vec![
                Track::translation(
                    id,
                    vec![1.0, 2.0],
                    vec![
                        Vec3::ZERO,
                        Vec3::X,
                        Vec3::new(d, 0.0, 0.0),
                        Vec3::ZERO,
                        Vec3::X,
                        Vec3::ZERO,
                    ],
                    Interpolation::CubicSpline,
                )
                .unwrap(),
            ],
        )
        .unwrap()
    };
    for (case, bad, factor) in [
        ("duration_overflow", duration, 2.0),
        ("key_collapse", tiny, 0.25),
        ("derivative_overflow", tangent(4.0), f32::MIN_POSITIVE),
        ("derivative_underflow", tangent(f32::from_bits(1)), 2.0),
    ] {
        let snapshot = raw_bits(&bad);
        let before = bad.clone();
        assert!(retime(&bad, factor).is_err(), "{case} must reject");
        assert_eq!(bad, before);
        assert_eq!(snapshot, raw_bits(&bad));
        println!("R66_RETIME_RANGE case={case} rejected=true atomic=true");
    }
    let zero = Clip::new("zero duration", vec![stationary()]).unwrap();
    let snapshot = raw_bits(&zero);
    for scale in SCALES {
        let result = retime(&zero, scale).unwrap();
        check_raw(&zero, &result, scale);
        assert_eq!(result.duration(), 0.0);
        expected_vector(
            at(&result, id, Property::Translation, 20.0, Playback::PingPong),
            Property::Translation,
            [1.0, 0.0, 0.0],
            0.0,
        );
    }
    assert_eq!(snapshot, raw_bits(&zero));
    println!(
        "R66_RETIME_ZERO duration=zero factors=4 key_bits=exact sample=exact source_unchanged=true"
    );
}
