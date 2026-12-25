//! Independent R46 post-rebase numerical and transactional controls.
//! The sign witness distinguishes represented nonzero half-turn residuals
//! from exactly zero, rather than asserting an arbitrary tolerance policy.

use tria_animation::{
    AnimationError, Clip, Interpolation, Layer, Mixer, Playback, Pose, Property, Sample, Track,
};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, Transform};

fn node(scene: &mut Scene, transform: Transform) -> NodeId {
    let mut node = Node::new("target");
    *node.transform_mut() = transform;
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

fn rotation_clip(id: NodeId, q: Quat) -> Clip {
    Clip::new(
        "rotation",
        vec![Track::rotation(id, vec![0.], vec![q], Interpolation::Step).unwrap()],
    )
    .unwrap()
}

fn translation(id: NodeId, v: Vec3) -> Track {
    Track::translation(id, vec![0.], vec![v], Interpolation::Step).unwrap()
}

fn sizing(id: NodeId, v: Vec3) -> Track {
    Track::scale(id, vec![0.], vec![v], Interpolation::Step).unwrap()
}

fn rotation(pose: &Pose, id: NodeId) -> Quat {
    let Some(Sample::Rotation(q)) = pose.get(id, Property::Rotation) else {
        panic!("missing rotation");
    };
    q
}

fn vector_bits(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn local_bits(scene: &Scene, id: NodeId) -> [u32; 10] {
    let local = scene.node(id).unwrap().transform();
    let t = local.translation();
    let r = local.rotation();
    let s = local.scale();
    [t.x, t.y, t.z, r.w, r.x, r.y, r.z, s.x, s.y, s.z].map(f32::to_bits)
}

#[test]
fn small_represented_relative_scalar_is_not_an_exact_half_turn() {
    let tiny = 2.0_f32.powi(-30);
    let mut mismatches = Vec::new();
    for case in [0_i32, 1, -1] {
        for antipode in [1.0_f32, -1.0] {
            let mut scene = Scene::new();
            let x = if case == 0 { 0. } else { tiny };
            let id = node(
                &mut scene,
                Transform::new(Vec3::ZERO, Quat::new(1., x, 1., 0.), Vec3::ONE),
            );
            let base = rotation_clip(id, Quat::IDENTITY);
            let addition = rotation_clip(
                id,
                Quat::new(antipode, antipode * case as f32 * tiny, -antipode, 0.),
            );
            let mixer = Mixer::new(&scene, &[&base, &addition]).unwrap();
            let r = rotation(mixer.rest_pose(), id);
            let s = rotation(&addition.sample(0., Playback::Once).unwrap(), id);

            // Independent exact represented-dot sign proof: the two large
            // f64 products are exact, opposite, and cancel algebraically.
            // The only other product is an exact dyadic nonzero residual.
            assert_eq!(r.w, r.y);
            assert_eq!(s.w, -s.y);
            assert_eq!(r.z, 0.);
            assert_eq!(s.z, 0.);
            let large = f64::from(r.w) * f64::from(s.w);
            let opposite = f64::from(r.y) * f64::from(s.y);
            let residual = f64::from(r.x) * f64::from(s.x);
            assert_eq!(large, -opposite);
            assert_eq!(residual == 0., case == 0);
            assert_eq!(large + residual + opposite, 0.);
            if case != 0 {
                assert_eq!(
                    (residual * f64::from(antipode)).is_sign_positive(),
                    case > 0
                );
                assert!(residual.abs() < 1.0e-16);
            }
            if case >= 0 {
                // For exact zero and the positive residual, the relative X
                // vector component is exactly zero and relative Y dominates.
                assert_eq!(
                    f64::from(r.w) * f64::from(s.x),
                    f64::from(r.x) * f64::from(s.w)
                );
            }
            // With the authored positive-w representation the relative Y is
            // negative. A positive nonzero scalar therefore keeps the -Y
            // shortest arc, whereas a negative scalar flips it. Exactly zero
            // selects +Y by the documented half-turn tie convention.
            let relative_y = f64::from(r.w) * f64::from(s.y) - f64::from(r.y) * f64::from(s.w);
            assert!(relative_y * f64::from(antipode) < -0.9);
            let expected = if case > 0 { Vec3::Z } else { -Vec3::Z };
            let pose = mixer
                .sample_with_additive(&[layer(&base, 1.)], &[layer(&addition, 0.5)])
                .unwrap();
            let actual = rotation(&pose, id).rotate_vec3(Vec3::X).unwrap();
            let agrees = (actual - expected).length() < 2.0e-5;
            println!(
                "R46_REDTEAM_SIGN case={case} antipode={antipode} residual={residual:e} naive=0 expected_z={} actual_z={} agrees={agrees}",
                expected.z, actual.z
            );
            if !agrees {
                mismatches.push((case, antipode, expected, actual));
            }
        }
    }
    assert!(
        mismatches.is_empty(),
        "represented relative half-turn sign mismatch: {mismatches:?}"
    );
}

#[test]
fn subnormal_reference_quaternions_and_signed_scale_offsets() {
    let tiny = f32::from_bits(1);
    let max = f32::MAX;
    for sign in [1.0_f32, -1.0] {
        let mut scene = Scene::new();
        let id = node(
            &mut scene,
            Transform::new(
                Vec3::ZERO,
                Quat::new(0., sign * tiny, 0., 0.),
                Vec3::new(max, -max, 0.),
            ),
        );
        let s = core::f32::consts::FRAC_1_SQRT_2;
        let base = rotation_clip(id, Quat::new(s, 0., 0., s));
        // A tiny quaternion representing Z180, relative to X180, is
        // a local Y180; canonical fractional half-turn becomes +Y90.
        let addition = rotation_clip(id, Quat::new(0., 0., 0., sign * tiny));
        let scale_value = Vec3::new(sign * tiny, -sign * tiny, -2.);
        let scale_clip = Clip::new("scale", vec![sizing(id, scale_value)]).unwrap();
        let mixer = Mixer::new(&scene, &[&base, &addition, &scale_clip]).unwrap();
        let addons = [layer(&addition, 0.5), layer(&scale_clip, 1.)];
        let pose = mixer
            .sample_with_additive(&[layer(&base, 1.)], &addons)
            .unwrap();
        let q = rotation(&pose, id);
        for (axis, expected) in [(Vec3::X, -Vec3::Z), (Vec3::Y, -Vec3::X), (Vec3::Z, Vec3::Y)] {
            assert!((q.rotate_vec3(axis).unwrap() - expected).length() < 2.0e-5);
        }
        let Some(Sample::Scale(actual)) = pose.get(id, Property::Scale) else {
            panic!("missing scale");
        };
        assert_eq!(vector_bits(actual), vector_bits(scale_value));
        mixer
            .apply_with_additive(&mut scene, &[layer(&base, 1.)], &addons)
            .unwrap();
        assert_eq!(
            vector_bits(scene.node(id).unwrap().transform().scale()),
            vector_bits(scale_value)
        );
    }
    println!("R46_REDTEAM_SUBNORMAL rest_rotation=2 basis=6 signed_scale=6 zero_rest_scale=2");
}

fn dyadic(v: [i32; 3], denom: f32) -> Vec3 {
    Vec3::new(
        v[0] as f32 / denom,
        v[1] as f32 / denom,
        v[2] as f32 / denom,
    )
}

#[test]
fn seeded_sparse_vector_permutations_match_independent_integer_oracle() {
    let mut seed = 0x7264_3631_u32;
    let mut next = || {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        seed
    };
    let orders = [
        [0, 1, 2],
        [0, 2, 1],
        [1, 0, 2],
        [1, 2, 0],
        [2, 0, 1],
        [2, 1, 0],
    ];
    for _ in 0..64 {
        let mut v = || core::array::from_fn::<_, 3, _>(|_| (next() % 65) as i32 - 32);
        let [rt, rs, bt, bs, ot0, os1, ot2, os2] = core::array::from_fn::<_, 8, _>(|_| v());
        let weights = core::array::from_fn::<_, 3, _>(|_| (next() % 5) as i32);
        let mut scene = Scene::new();
        let id = node(
            &mut scene,
            Transform::new(dyadic(rt, 4.), Quat::IDENTITY, dyadic(rs, 4.)),
        );
        let base = Clip::new(
            "base",
            vec![translation(id, dyadic(bt, 4.)), sizing(id, dyadic(bs, 4.))],
        )
        .unwrap();
        let a = Clip::new("translation", vec![translation(id, dyadic(ot0, 4.))]).unwrap();
        let b = Clip::new("scale", vec![sizing(id, dyadic(os1, 4.))]).unwrap();
        let c = Clip::new(
            "both",
            vec![
                translation(id, dyadic(ot2, 4.)),
                sizing(id, dyadic(os2, 4.)),
            ],
        )
        .unwrap();
        let mixer = Mixer::new(&scene, &[&base, &a, &b, &c]).unwrap();
        // Inputs are integer quarters and weights integer quarters. Compute
        // the exact final numerators in sixteenths without a float mixer.
        let t = core::array::from_fn(|i| {
            2 * (rt[i] + bt[i]) + weights[0] * (ot0[i] - rt[i]) + weights[2] * (ot2[i] - rt[i])
        });
        let s = core::array::from_fn(|i| {
            2 * (rs[i] + bs[i]) + weights[1] * (os1[i] - rs[i]) + weights[2] * (os2[i] - rs[i])
        });
        let addons = [
            layer(&a, weights[0] as f32 / 4.),
            layer(&b, weights[1] as f32 / 4.),
            layer(&c, weights[2] as f32 / 4.),
        ];
        for order in orders {
            let pose = mixer
                .sample_with_additive(&[layer(&base, 0.5)], &order.map(|i| addons[i]))
                .unwrap();
            assert_eq!(
                pose.get(id, Property::Translation),
                Some(Sample::Translation(dyadic(t, 16.)))
            );
            assert_eq!(
                pose.get(id, Property::Scale),
                Some(Sample::Scale(dyadic(s, 16.)))
            );
            assert_eq!(pose.channels().len(), 2);
        }
    }
    println!("R46_REDTEAM_VECTOR seed=0x72643631 scenes=64 orders=384 exact_channels=768");
}

#[test]
fn invalid_reference_time_curve_and_uncaptured_current_property_are_atomic() {
    let invalid = [
        Transform::new(Vec3::new(f32::NAN, 0., 0.), Quat::IDENTITY, Vec3::ONE),
        Transform::new(Vec3::ZERO, Quat::new(0., 0., 0., 0.), Vec3::ONE),
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(f32::INFINITY, 1., 1.)),
    ];
    for local in invalid {
        let mut scene = Scene::new();
        let id = node(&mut scene, local);
        let c = Clip::new("capture", vec![translation(id, Vec3::X)]).unwrap();
        let before = local_bits(&scene, id);
        let revision = scene.revision();
        assert!(matches!(
            Mixer::new(&scene, &[&c]),
            Err(AnimationError::InvalidPose)
        ));
        assert_eq!(scene.revision(), revision);
        assert_eq!(local_bits(&scene, id), before);
    }
    let mut scene = Scene::new();
    let a = node(&mut scene, Transform::IDENTITY);
    let b = node(&mut scene, Transform::IDENTITY);
    let base = Clip::new("base", vec![translation(a, Vec3::X)]).unwrap();
    let valid = Clip::new("valid additive", vec![translation(b, Vec3::Y)]).unwrap();
    let q0 = Quat::new(0., 0., 0., 0.);
    let zero_curve = Clip::new(
        "zero midpoint",
        vec![
            Track::rotation(
                b,
                vec![0., 1.],
                vec![q0, Quat::IDENTITY, q0, q0, Quat::new(-1., 0., 0., 0.), q0],
                Interpolation::CubicSpline,
            )
            .unwrap(),
        ],
    )
    .unwrap();
    assert_eq!(
        zero_curve.sample(0.5, Playback::Once),
        Err(AnimationError::InvalidPose)
    );
    let mixer = Mixer::new(&scene, &[&base, &valid, &zero_curve]).unwrap();
    let overrides = [layer(&base, 1.)];
    let active = layer(&valid, 0.5);
    let unchanged = |scene: &mut Scene, layers: &[Layer<'_>], err| {
        let before = [local_bits(scene, a), local_bits(scene, b)];
        let revision = scene.revision();
        assert_eq!(
            mixer.apply_with_additive(scene, &overrides, layers),
            Err(err)
        );
        assert_eq!([local_bits(scene, a), local_bits(scene, b)], before);
        assert_eq!(scene.revision(), revision);
    };
    for playback in [Playback::Once, Playback::Repeat, Playback::PingPong] {
        for time in [f32::INFINITY, f32::NEG_INFINITY, f32::NAN] {
            unchanged(
                &mut scene,
                &[
                    active,
                    Layer {
                        time,
                        playback,
                        ..active
                    },
                ],
                AnimationError::InvalidTime,
            );
            assert_eq!(
                mixer.sample_with_additive(
                    &overrides,
                    &[Layer {
                        time,
                        playback,
                        weight: 0.,
                        ..active
                    }]
                ),
                mixer.sample(&overrides)
            );
        }
    }
    unchanged(
        &mut scene,
        &[
            active,
            Layer {
                time: 0.5,
                ..layer(&zero_curve, 1.)
            },
        ],
        AnimationError::InvalidPose,
    );
    // Scale is uncaptured. The previous valid captured pose cannot be
    // transactionally committed into a newly invalid untracked property.
    scene
        .node_mut(b)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::new(f32::NAN, 1., 1.));
    assert!(mixer.sample_with_additive(&overrides, &[active]).is_ok());
    unchanged(&mut scene, &[active], AnimationError::InvalidPose);
    println!(
        "R46_REDTEAM_ATOMIC invalid_rest=3 active_nonfinite_time=9 ignored_zero_time=9 invalid_curve=1 invalid_current=1"
    );
}
