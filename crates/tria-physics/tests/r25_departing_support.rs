//! Sleeping loads must not stay suspended when a commanded support moves away.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;

fn material(body: &mut RigidBody) {
    body.material.restitution = 0.;
    body.material.friction = 0.;
}
fn sphere(position: Vec3, radius: f32) -> RigidBody {
    let mut body = RigidBody::try_dynamic(position, ColliderShape::Sphere { radius }, 1.).unwrap();
    material(&mut body);
    body
}
fn deck(x: f32, half_width: f32, moving: bool) -> RigidBody {
    let mut body = RigidBody::static_box(
        Vec3::new(x, -0.5, 0.),
        Vec3::new(half_width, 0.5, half_width),
    )
    .with_kinematic(moving);
    material(&mut body);
    body
}
fn settle(w: &mut PhysicsWorld, checks: &[BodyId]) {
    for _ in 0..360 {
        w.step(DT);
    }
    for &id in checks {
        assert!(w.body(id).unwrap().is_sleeping, "did not settle {id:?}");
    }
}

#[test]
fn departing_kinematic_support_matches_explicit_wake_in_both_id_orders() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::default();
        let (support, load) = if reverse {
            let load = w.add_body(sphere(Vec3::Y * 0.5, 0.5));
            (w.add_body(deck(0., 2., true)), load)
        } else {
            (
                w.add_body(deck(0., 2., true)),
                w.add_body(sphere(Vec3::Y * 0.5, 0.5)),
            )
        };
        // Unrelated dormant body, dormant body overlapped by a moving
        // sensor, and dormant body whose AABB overlaps a moving solid's
        // corner but whose actual spherical geometry misses.
        let others: [BodyId; 3] = std::array::from_fn(|i| {
            let x = 10. * (i + 1) as f32;
            w.add_body(deck(x, 2., false));
            w.add_body(sphere(Vec3::new(x, 0.5, 0.), 0.5))
        });
        let sensor = w.add_body(
            RigidBody::sensor_box(Vec3::new(20., 0.5, 0.), Vec3::splat(0.8)).with_kinematic(true),
        );
        let near = w.add_body(RigidBody::kinematic_box(
            Vec3::new(30.58, 0.48, 0.58),
            Vec3::splat(0.1),
        ));
        settle(&mut w, &[load, others[0], others[1], others[2]]);
        let old = *w.body(load).unwrap();
        let old_others = others.map(|id| *w.body(id).unwrap());
        let penetration = 0.5 - old.position.y;
        assert!(penetration > 0. && penetration < 2. * DT);
        assert!(
            old.world_aabb()
                .unwrap()
                .touches(w.body(support).unwrap().world_aabb().unwrap())
        );
        assert!(
            w.body(others[2])
                .unwrap()
                .world_aabb()
                .unwrap()
                .touches(w.body(near).unwrap().world_aabb().unwrap())
        );
        // Stationary support/sensor/near miss must not wake any load.
        for _ in 0..30 {
            w.step(DT);
            assert_eq!(*w.body(load).unwrap(), old);
        }
        for id in [support, sensor, near] {
            w.body_mut(id).unwrap().velocity = -Vec3::Y * 2.;
        }
        let mut control = w.clone();
        control.body_mut(load).unwrap().wake();
        for step in 0..60 {
            w.step(DT);
            control.step(DT);
            let actual = w.body(load).unwrap();
            if step == 0 {
                let awake = control.body(load).unwrap();
                println!(
                    "reverse={reverse}, old y={}, pen={penetration}, actual first y={}, sleep={}, awake first y={}, vy={}",
                    old.position.y,
                    actual.position.y,
                    actual.is_sleeping,
                    awake.position.y,
                    awake.velocity.y
                );
                assert!(!actual.is_sleeping);
                assert!(actual.position.y < old.position.y);
                assert!(
                    !actual
                        .world_aabb()
                        .unwrap()
                        .touches(w.body(support).unwrap().world_aabb().unwrap())
                );
                assert!(
                    w.trigger_overlaps()
                        .contains(&(sensor.min(others[1]), sensor.max(others[1])))
                );
            }
            assert_eq!(
                w.bodies(),
                control.bodies(),
                "step {step}, reverse={reverse}"
            );
            assert_eq!(w.last_contacts(), control.last_contacts());
            assert_eq!(w.trigger_overlaps(), control.trigger_overlaps());
            for (i, id) in others.into_iter().enumerate() {
                assert_eq!(*w.body(id).unwrap(), old_others[i]);
            }
        }
        let final_y = w.body(load).unwrap().position.y;
        let travel = w.body(support).unwrap().position.y + 0.5;
        println!(
            "reverse={reverse}, deck travel={travel}, load travel={}",
            final_y - old.position.y
        );
        assert!(travel < -1.99 && final_y - old.position.y < -1.9);
        // Both worlds can sleep again after stopping, and a second departure
        // must wake the load without relying on a stale contact snapshot.
        for id in [support, sensor, near] {
            w.body_mut(id).unwrap().velocity = Vec3::ZERO;
            control.body_mut(id).unwrap().velocity = Vec3::ZERO;
        }
        for _ in 0..180 {
            w.step(DT);
            control.step(DT);
        }
        assert_eq!(w.bodies(), control.bodies());
        assert!(w.body(load).unwrap().is_sleeping);
        let resting_y = w.body(load).unwrap().position.y;
        w.body_mut(support).unwrap().velocity = -Vec3::Y * 2.;
        control.body_mut(support).unwrap().velocity = -Vec3::Y * 2.;
        control.body_mut(load).unwrap().wake();
        w.step(DT);
        control.step(DT);
        assert_eq!(w.bodies(), control.bodies());
        assert!(w.body(load).unwrap().position.y < resting_y);
        assert!(!w.body(load).unwrap().is_sleeping);
    }
}

#[test]
fn departing_support_wakes_whole_sleeping_joint_island_before_substeps() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::default();
        let support = w.add_body(deck(-1., 0.5, true));
        w.add_body(deck(1., 0.5, false));
        let (a, b) = if reverse {
            let b = w.add_body(sphere(Vec3::new(1., 0.2, 0.), 0.2));
            (w.add_body(sphere(Vec3::new(-1., 0.2, 0.), 0.2)), b)
        } else {
            (
                w.add_body(sphere(Vec3::new(-1., 0.2, 0.), 0.2)),
                w.add_body(sphere(Vec3::new(1., 0.2, 0.), 0.2)),
            )
        };
        w.join_distance(a, b, Vec3::new(-1., 0.2, 0.), Vec3::new(1., 0.2, 0.))
            .unwrap();
        settle(&mut w, &[a, b]);
        w.body_mut(support).unwrap().velocity = -Vec3::Y * 2.;
        let mut control = w.clone();
        control.body_mut(a).unwrap().wake();
        control.body_mut(b).unwrap().wake();
        for step in 0..60 {
            w.step(DT);
            control.step(DT);
            if step == 0 {
                assert!(!w.body(a).unwrap().is_sleeping);
                assert!(!w.body(b).unwrap().is_sleeping);
            }
            assert_eq!(
                w.bodies(),
                control.bodies(),
                "step {step}, reverse={reverse}"
            );
            assert_eq!(w.last_contacts(), control.last_contacts());
        }
    }
}

#[test]
fn departing_kinematic_mesh_uses_same_discrete_old_pose_wake() {
    let mut w = PhysicsWorld::default();
    let mesh = tria_geometry::MeshData::cuboid(4., 1., 4.).unwrap();
    let support = w
        .add_static_mesh(&mesh, Vec3::new(0., -0.5, 0.), Quat::IDENTITY)
        .unwrap();
    let body = w.body_mut(support).unwrap();
    body.is_kinematic = true;
    material(body);
    let load = w.add_body(sphere(Vec3::Y * 0.5, 0.5));
    settle(&mut w, &[load]);
    let y = w.body(load).unwrap().position.y;
    w.body_mut(support).unwrap().velocity = -Vec3::Y * 2.;
    let mut control = w.clone();
    control.body_mut(load).unwrap().wake();
    for step in 0..60 {
        w.step(DT);
        control.step(DT);
        assert_eq!(w.bodies(), control.bodies(), "step {step}");
        assert_eq!(w.last_contacts(), control.last_contacts());
    }
    assert!(w.body(load).unwrap().position.y < y - 1.9);
}
