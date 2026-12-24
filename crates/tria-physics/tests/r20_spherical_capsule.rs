//! A zero-height capsule has spherical discrete geometry and contact arms.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

#[derive(Clone, Copy, Debug)]
enum Fixture {
    Sphere,
    ZeroCapsule,
    LongCapsule,
    Box,
    Mesh,
}

const FIXTURES: [Fixture; 5] = [
    Fixture::Sphere,
    Fixture::ZeroCapsule,
    Fixture::LongCapsule,
    Fixture::Box,
    Fixture::Mesh,
];

fn case(
    fixture: Fixture,
    base: Vec3,
    reverse: bool,
    capsule: bool,
    friction: f32,
    sensor: bool,
) -> (PhysicsWorld, BodyId, Vec3) {
    let u = 2048_f32.next_up() - 2048.;
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let (position, normal) = match fixture {
        Fixture::Sphere | Fixture::ZeroCapsule => (
            base + Vec3::new(3. * u, 4. * u, 0.),
            Vec3::new(0.6, 0.8, 0.),
        ),
        Fixture::LongCapsule => (
            base + Vec3::new(3. * u, 0., 4. * u),
            Vec3::new(0.6, 0., 0.8),
        ),
        Fixture::Box => {
            let p = Vec3::new(10. * u, 11. * u, 0.);
            (
                base + p,
                (p - Vec3::new(0.0021, 0.0021, 0.)).try_normalize().unwrap(),
            )
        }
        Fixture::Mesh => {
            let p = Vec3::new(6. * u, 2. * u, 0.);
            (base + p, (p - Vec3::X * 0.0021).try_normalize().unwrap())
        }
    };
    let shape = if capsule {
        ColliderShape::Capsule {
            radius: 0.001,
            half_height: 0.,
        }
    } else {
        ColliderShape::Sphere { radius: 0.001 }
    };
    let mut actor = RigidBody::try_dynamic(position, shape, 1.).unwrap();
    actor.rotation = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let tangent = if matches!(fixture, Fixture::LongCapsule) {
        Vec3::Y
    } else {
        Vec3::Z
    };
    actor.velocity = -normal
        + if friction > 0. {
            tangent * 0.4
        } else {
            Vec3::ZERO
        };
    actor.material.restitution = 0.;
    actor.material.friction = friction;
    actor.linear_damping = 0.;
    actor.angular_damping = 0.;
    let add_fixed = |w: &mut PhysicsWorld| {
        let id = match fixture {
            Fixture::Sphere => w.add_body(RigidBody::static_sphere(base, 0.001)),
            Fixture::ZeroCapsule => w.add_body(RigidBody::dynamic_capsule(base, 0.001, 0., 0.)),
            Fixture::LongCapsule => w.add_body(RigidBody::dynamic_capsule(base, 0.001, 0.5, 0.)),
            Fixture::Box => w.add_body(RigidBody::static_box(base, Vec3::splat(0.0021))),
            Fixture::Mesh => {
                let mesh = MeshData::from_positions(
                    vec![
                        Vec3::new(0.0021, 0., -0.01),
                        Vec3::new(0.0021, 0., 0.01),
                        Vec3::new(0.02, 0., 0.),
                    ],
                    vec![0, 1, 2],
                )
                .unwrap();
                w.add_static_mesh(&mesh, base, Quat::IDENTITY).unwrap()
            }
        };
        let b = w.body_mut(id).unwrap();
        b.material.restitution = 0.;
        b.material.friction = friction;
        b.is_sensor = sensor;
    };
    let id = if reverse {
        let id = w.add_body(actor);
        add_fixed(&mut w);
        id
    } else {
        add_fixed(&mut w);
        w.add_body(actor)
    };
    (w, id, actor.velocity)
}

fn assert_same_body_state(a: &RigidBody, b: &RigidBody) {
    assert!(matches!(a.shape, ColliderShape::Sphere { .. }));
    assert!(matches!(
        b.shape,
        ColliderShape::Capsule {
            half_height: 0.0,
            ..
        }
    ));
    assert_eq!(a.position, b.position);
    assert_eq!(a.velocity, b.velocity);
    assert_eq!(a.rotation, b.rotation);
    assert_eq!(a.angular_velocity, b.angular_velocity);
    assert_eq!(a.inv_inertia_local, b.inv_inertia_local);
    assert_eq!(a.is_sleeping, b.is_sleeping);
}

#[test]
fn spherical_capsule_uses_sphere_radial_arms_and_real_friction_torque() {
    let mut max_linear = 0.0_f32;
    let mut max_spin = 0.0_f32;
    let mut cases = 0;
    for fixture in FIXTURES {
        for base in [Vec3::ZERO, Vec3::splat(2048.), Vec3::splat(-2048.)] {
            for reverse in [false, true] {
                for friction in [0., 0.25] {
                    let (mut a, ia, _) = case(fixture, base, reverse, false, friction, false);
                    let (mut b, ib, _) = case(fixture, base, reverse, true, friction, false);
                    a.step(1e-12);
                    b.step(1e-12);
                    assert_eq!(a.last_contacts().len(), 1, "{fixture:?}");
                    assert_eq!(a.last_contacts(), b.last_contacts(), "{fixture:?}");
                    let (a, b) = (a.body(ia).unwrap(), b.body(ib).unwrap());
                    assert_same_body_state(a, b);
                    if friction == 0. {
                        max_linear = max_linear.max(b.velocity.length());
                        max_spin = max_spin.max(b.angular_velocity.length());
                        assert!(
                            b.velocity.length() < 1e-5 && b.angular_velocity.length() < 0.001,
                            "{fixture:?} base={base:?} order={reverse}, body={b:?}"
                        );
                    } else {
                        assert!(
                            b.angular_velocity.length() > 1.,
                            "real tangential torque was lost"
                        );
                    }
                    cases += 1;
                }
            }
        }
    }
    println!("{cases} paired response cases; radial max speed={max_linear}, spin={max_spin}");
    assert_eq!(cases, 60);
}

#[test]
fn spherical_capsule_and_sphere_generate_the_same_discrete_sensor_events() {
    for fixture in FIXTURES {
        for base in [Vec3::ZERO, Vec3::splat(2048.)] {
            for reverse in [false, true] {
                let (mut a, ia, velocity_a) = case(fixture, base, reverse, false, 0., true);
                let (mut b, ib, velocity_b) = case(fixture, base, reverse, true, 0., true);
                a.step(1e-12);
                b.step(1e-12);
                assert_eq!(a.trigger_overlaps().len(), 1, "{fixture:?}");
                assert_eq!(a.trigger_overlaps(), b.trigger_overlaps());
                assert!(a.last_contacts().is_empty() && b.last_contacts().is_empty());
                let (a, b) = (a.body(ia).unwrap(), b.body(ib).unwrap());
                assert_same_body_state(a, b);
                assert_eq!(a.velocity, velocity_a);
                assert_eq!(b.velocity, velocity_b);
                assert_eq!(b.angular_velocity, Vec3::ZERO);
            }
        }
    }
}

#[test]
fn capsule_with_positive_half_height_retains_non_spherical_contacts() {
    for (half, expected) in [(0., false), (0.5, true)] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_body(RigidBody::static_sphere(Vec3::Y * 0.55, 0.1));
        w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.1, half, 1.));
        w.step(1e-12);
        assert_eq!(!w.last_contacts().is_empty(), expected);
    }
}

#[test]
fn ordinary_rotated_spherical_capsule_ray_distance_and_point_match_sphere() {
    for base in [Vec3::ZERO, Vec3::splat(2048.)] {
        let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
        let mut a = PhysicsWorld::new(Vec3::ZERO);
        let mut b = a.clone();
        let mut sphere = RigidBody::static_sphere(base, 0.1);
        sphere.rotation = turn;
        let mut capsule = RigidBody::dynamic_capsule(base, 0.1, 0., 0.);
        capsule.rotation = turn;
        a.add_body(sphere);
        b.add_body(capsule);
        for i in 0..100 {
            let offset = Vec3::new(-1., (i as f32 - 50.) * 0.002, 0.025);
            let ray = Vec3::X * 7.;
            let p = a.raycast(base + offset, ray, 2.);
            let q = b.raycast(base + offset, ray, 2.);
            assert_eq!(
                p.map(|h| (h.distance, h.point)),
                q.map(|h| (h.distance, h.point))
            );
            if let (Some(p), Some(q)) = (p, q) {
                assert!(p.normal.distance(q.normal) < 1e-6);
            }
        }
        let pa = a.raycast(base, Vec3::Z, 0.).unwrap();
        let pb = b.raycast(base, Vec3::Z, 0.).unwrap();
        assert_eq!((pa.distance, pa.point), (0., base));
        assert_eq!((pa.distance, pa.point), (pb.distance, pb.point));
        // At the exact center any representative outward direction is
        // allowed; the query is not specifying an exit surface.
        assert!((pb.normal.length() - 1.).abs() < 1e-6);
    }
}
