//! Additive read-only finite swept-sphere primitive occupancy, not TOI or CCD.
mod r68_swept_sphere_support;
use r68_swept_sphere_support::*;
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

fn observe(
    world: &PhysicsWorld,
    start: Vec3,
    end: Vec3,
    radius: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<BodyId> {
    // The sole deliberate old missing-method compile diagnostic.
    world.overlap_swept_sphere_primitives_filtered(start, end, radius, include)
}

#[test]
fn r68_swept_sphere_closed_geometry_reversal_and_split() {
    for c in CASES {
        c.assert_reference();
        let (start, end) = c.path();
        let midpoint = start * 0.5 + end * 0.5;
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let body = c.body();
            let far = RigidBody::static_sphere(body.position + Vec3::Z * 32., 0.25);
            let id = if reverse {
                world.add_body(far);
                world.add_body(body)
            } else {
                let id = world.add_body(body);
                world.add_body(far);
                id
            };
            let expected = if c.expected { vec![id] } else { vec![] };
            let before = snapshot(&world);
            for (a, b) in [(start, end), (end, start)] {
                let mut callbacks = Vec::new();
                assert_eq!(
                    observe(&world, a, b, c.radius, |id, body| {
                        assert_eq!(Some(body), world.body(id));
                        callbacks.push(id);
                        true
                    }),
                    expected,
                    "{}",
                    c.name
                );
                assert_eq!(callbacks, expected, "{} callback admission/order", c.name);
            }
            let left = observe(&world, start, midpoint, c.radius, |_, _| true);
            let right = observe(&world, midpoint, end, c.radius, |_, _| true);
            let mut union = left;
            union.extend(right);
            union.sort_unstable();
            union.dedup();
            assert_eq!(union, expected, "{} split invariance", c.name);
            if c.radius == 0. {
                assert_eq!(observe(&world, start, end, -0.0, |_, _| true), expected);
            }
            assert_eq!(snapshot(&world), before);
        }
        c.emit("RESULT");
    }
    println!(
        "R68_SWEEP_CLOSED_SUMMARY rows=24 insertion_orders=2 reversal=true split_union=true callbacks_exact=true state_exact=true signed_zero_radius=true"
    );
}

#[test]
fn r68_swept_sphere_roles_order_filter_current_poses() {
    let start = Vec3::X * (-4.);
    let end = Vec3::X * 4.;
    for reverse in [false, true] {
        let mut sleeper = RigidBody::dynamic_box(Vec3::Y * 0.625, Vec3::splat(0.25), 1.);
        sleeper.is_sleeping = true;
        let entries = [
            (
                "fixed",
                RigidBody::static_sphere(Vec3::new(-2., 0.625, 0.), 0.25),
            ),
            ("plane", RigidBody::static_plane(Vec3::Y, 0.)),
            ("sleeper", sleeper),
            (
                "sensor",
                RigidBody::sensor_sphere(Vec3::new(1.5, 0.625, 0.), 0.25),
            ),
            ("miss", RigidBody::static_sphere(Vec3::Y * 2., 0.25)),
            (
                "kinematic",
                RigidBody::kinematic_capsule(Vec3::new(2., 1., 0.), 0.25, 0.5),
            ),
            (
                "sensor-box",
                RigidBody::sensor_box(Vec3::new(3., 0.625, 0.), Vec3::splat(0.25)),
            ),
        ];
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mesh = MeshData::cuboid(2., 2., 2.).unwrap();
        if reverse {
            world
                .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
        }
        let mut ids = Vec::new();
        for i in 0..entries.len() {
            let (name, body) = entries[if reverse { entries.len() - 1 - i } else { i }];
            ids.push((name, world.add_body(body)));
        }
        if !reverse {
            world
                .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
        }
        let id = |name| ids.iter().find(|(n, _)| *n == name).unwrap().1;
        let mut expected = vec![
            id("fixed"),
            id("sleeper"),
            id("sensor"),
            id("kinematic"),
            id("sensor-box"),
        ];
        expected.sort_unstable();
        let before = snapshot(&world);
        let mut callbacks = Vec::new();
        assert_eq!(
            observe(&world, start, end, 0.5, |id, body| {
                assert!(!matches!(
                    body.shape,
                    ColliderShape::Plane { .. } | ColliderShape::Mesh(_)
                ));
                callbacks.push(id);
                true
            }),
            expected
        );
        assert_eq!(callbacks, expected);
        let mut filtered = vec![id("fixed"), id("kinematic")];
        filtered.sort_unstable();
        callbacks.clear();
        assert_eq!(
            observe(&world, end, start, 0.5, |candidate, body| {
                callbacks.push(candidate);
                candidate != id("sleeper") && !body.is_sensor
            }),
            filtered
        );
        assert_eq!(callbacks, expected);
        callbacks.clear();
        assert!(
            observe(&world, start, end, 0.5, |candidate, _| {
                callbacks.push(candidate);
                false
            })
            .is_empty()
        );
        assert_eq!(callbacks, expected);
        assert_eq!(snapshot(&world), before);
        world.body_mut(id("fixed")).unwrap().position = Vec3::Y * 8.;
        world.body_mut(id("miss")).unwrap().position = Vec3::Y * 0.625;
        expected.retain(|&b| b != id("fixed"));
        expected.push(id("miss"));
        expected.sort_unstable();
        let edited = snapshot(&world);
        assert_eq!(observe(&world, start, end, 0.5, |_, _| true), expected);
        assert_eq!(snapshot(&world), edited);
        println!(
            "R68_SWEEP_ROLES reverse={reverse} all=5 filtered=2 callbacks=5 sensors=true sleeping=true kinematic=true planes_meshes_excluded=true immediate_edit=true state_exact=true"
        );
    }
}

#[test]
fn r68_swept_sphere_invalid_and_stepped_state() {
    let (world, sensor, actor) = stepped_world();
    let before = snapshot(&world);
    let start = -Vec3::X * 2.;
    let end = Vec3::X * 2.;
    let mut calls = Vec::new();
    assert_eq!(
        observe(&world, start, end, 0.25, |id, _| {
            calls.push(id);
            true
        }),
        vec![sensor, actor]
    );
    assert_eq!(calls, vec![sensor, actor]);
    calls.clear();
    for (a, b, r) in [
        (Vec3::new(f32::NAN, 0., 0.), end, 0.5),
        (Vec3::new(0., f32::INFINITY, 0.), end, 0.5),
        (start, Vec3::new(0., 0., f32::NAN), 0.5),
        (start, Vec3::new(f32::NEG_INFINITY, 0., 0.), 0.5),
        (start, end, -1.),
        (start, end, f32::NAN),
        (start, end, f32::INFINITY),
    ] {
        assert!(
            observe(&world, a, b, r, |id, _| {
                calls.push(id);
                true
            })
            .is_empty()
        );
    }
    assert!(calls.is_empty());
    assert_eq!(snapshot(&world), before);
    assert!(
        observe(&PhysicsWorld::new(Vec3::ZERO), start, end, 0.5, |id, _| {
            calls.push(id);
            true
        })
        .is_empty()
    );
    assert!(calls.is_empty());
    let mut invalid = PhysicsWorld::new(Vec3::ZERO);
    let good = invalid.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.25));
    let mut bad = RigidBody::static_sphere(Vec3::ZERO, 0.25);
    bad.shape = ColliderShape::Sphere { radius: -0.25 };
    invalid.add_body(bad);
    bad.shape = ColliderShape::Sphere { radius: f32::NAN };
    let nan = invalid.add_body(bad);
    bad.shape = ColliderShape::Sphere { radius: 0.25 };
    bad.position.x = f32::INFINITY;
    let inf = invalid.add_body(bad);
    let mut bad_box = RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.25));
    bad_box.rotation = Quat::new(0., 0., 0., 0.);
    invalid.add_body(bad_box);
    bad_box.rotation = Quat::IDENTITY;
    bad_box.shape = ColliderShape::Box {
        half_extents: Vec3::new(0.25, -0.25, 0.25),
    };
    invalid.add_body(bad_box);
    let mut bad_cap = RigidBody::dynamic_capsule(Vec3::ZERO, 0.25, 0.5, 0.);
    bad_cap.shape = ColliderShape::Capsule {
        radius: 0.25,
        half_height: -0.5,
    };
    invalid.add_body(bad_cap);
    assert_eq!(
        observe(&invalid, start, end, 0.5, |id, _| {
            calls.push(id);
            true
        }),
        vec![good]
    );
    assert_eq!(calls, vec![good]);
    assert_eq!(invalid.bodies().len(), 7);
    assert!(
        matches!(invalid.body(nan).unwrap().shape,ColliderShape::Sphere{radius} if radius.is_nan())
    );
    assert_eq!(
        invalid.body(inf).unwrap().position.x.to_bits(),
        f32::INFINITY.to_bits()
    );
    assert!(invalid.last_contacts().is_empty() && invalid.trigger_overlaps().is_empty());
    println!(
        "R68_SWEEP_INVALID invalid_queries=7 callback_calls=0 invalid_primitives=6 empty=true contacts=true triggers=true accumulator=true state_exact=true"
    );
}

#[test]
fn r68_swept_sphere_zero_segment_retains_exact_static_wide() {
    let h = 2.0_f32.powi(80);
    let mut rows = 0;
    for capsule in [false, true] {
        for sign in [-1., 1.] {
            for body_radius in [h * 0.5, h] {
                let mut world = PhysicsWorld::new(Vec3::ZERO);
                let position = Vec3::X * (sign * h);
                let body = if capsule {
                    RigidBody::dynamic_capsule(position, body_radius, 0., 0.)
                } else {
                    RigidBody::static_sphere(position, body_radius)
                };
                let id = world.add_body(body);
                let before = snapshot(&world);
                let cases = if body_radius == h * 0.5 {
                    [
                        (Vec3::ZERO, h * 0.5, true),
                        (Vec3::X * sign, h * 0.5, true),
                        (-Vec3::X * sign, h * 0.5, false),
                        (Vec3::Y, h * 0.5, false),
                        (-Vec3::Y, h * 0.5, false),
                    ]
                } else {
                    [
                        (-Vec3::X * sign, 1., true),
                        (-Vec3::X * (2. * sign), 1., false),
                        (Vec3::ZERO, 1., true),
                        (-Vec3::X * sign + Vec3::Y, 1., false),
                        (-Vec3::X * sign - Vec3::Y, 1., false),
                    ]
                };
                for (p, r, hit) in cases {
                    let expected = if hit { vec![id] } else { vec![] };
                    let mut old_calls = Vec::new();
                    let mut new_calls = Vec::new();
                    assert_eq!(
                        world.overlap_sphere_primitives_filtered(p, r, |id, _| {
                            old_calls.push(id);
                            true
                        }),
                        expected
                    );
                    assert_eq!(
                        observe(&world, p, p, r, |id, _| {
                            new_calls.push(id);
                            true
                        }),
                        expected
                    );
                    assert_eq!(old_calls, new_calls);
                    assert_eq!(new_calls, expected);
                    rows += 1;
                }
                assert_eq!(snapshot(&world), before);
            }
        }
    }
    assert_eq!(rows, 40);
    // Ordinary exact point contact and signed-zero radius as well.
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = world.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
    for (p, expected) in [
        (Vec3::X, vec![id]),
        (Vec3::X * f32::from_bits(1.0_f32.to_bits() + 1), vec![]),
    ] {
        assert_eq!(
            world.overlap_sphere_primitives_filtered(p, -0.0, |_, _| true),
            expected
        );
        assert_eq!(observe(&world, p, p, -0.0, |_, _| true), expected);
    }
    println!(
        "R68_SWEEP_ZERO wide_rows=40 ordinary_rows=2 exact_static=true callback_order=true signed_zero=true state_exact=true"
    );
}
