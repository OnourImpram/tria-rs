//! Joint-island wake propagation must precede the first constraint solve.
use tria_math::Vec3;
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;

fn sphere(position: Vec3) -> RigidBody {
    let mut b =
        RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: 0.2 }, 1.).unwrap();
    b.linear_damping = 0.;
    b.angular_damping = 0.;
    b.material.friction = 0.;
    b.material.restitution = 0.;
    b
}
fn pair(w: &mut PhysicsWorld, reverse: bool) -> [BodyId; 2] {
    let (a, b) = if reverse {
        let b = w.add_body(sphere(Vec3::X * 2.));
        (w.add_body(sphere(Vec3::ZERO)), b)
    } else {
        (
            w.add_body(sphere(Vec3::ZERO)),
            w.add_body(sphere(Vec3::X * 2.)),
        )
    };
    w.join_distance(a, b, Vec3::ZERO, Vec3::X * 2.).unwrap();
    [a, b]
}
fn settle(w: &mut PhysicsWorld, ids: &[BodyId]) {
    for _ in 0..180 {
        w.step(DT);
    }
    for &id in ids {
        assert!(w.body(id).unwrap().is_sleeping, "did not settle {id:?}");
    }
}
fn same(w: &PhysicsWorld, control: &PhysicsWorld, step: usize) {
    assert_eq!(w.bodies(), control.bodies(), "step {step}");
    assert_eq!(w.last_contacts(), control.last_contacts(), "step {step}");
    assert_eq!(
        w.trigger_overlaps(),
        control.trigger_overlaps(),
        "step {step}"
    );
}

#[test]
fn external_impulse_and_force_wake_free_joint_island_before_constraints() {
    for reverse in [false, true] {
        for force in [false, true] {
            for stationary_kinematic in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                let [a, b] = pair(&mut w, reverse);
                // Branches held by the same immovable body are separate
                // islands. A stationary kinematic anchor is no different.
                let anchor = w.add_body(
                    RigidBody::static_sphere(Vec3::Y * 10., 0.1)
                        .with_kinematic(stationary_kinematic),
                );
                let c = w.add_body(sphere(Vec3::new(-2., 10., 0.)));
                let d = w.add_body(sphere(Vec3::new(2., 10., 0.)));
                w.join_distance(anchor, c, Vec3::Y * 10., Vec3::new(-2., 10., 0.))
                    .unwrap();
                w.join_distance(anchor, d, Vec3::Y * 10., Vec3::new(2., 10., 0.))
                    .unwrap();
                let sensor = w.add_body(
                    RigidBody::sensor_sphere(Vec3::new(2., 10., 0.), 0.5).with_kinematic(true),
                );
                settle(&mut w, &[a, b, c, d]);
                let old_d = *w.body(d).unwrap();
                let mut control = w.clone();
                control.body_mut(b).unwrap().wake();
                for world in [&mut w, &mut control] {
                    if force {
                        world.body_mut(a).unwrap().apply_force(Vec3::X * 60.);
                    } else {
                        world.body_mut(a).unwrap().apply_impulse(Vec3::X);
                    }
                    world.body_mut(c).unwrap().apply_impulse(Vec3::Z);
                    world.body_mut(sensor).unwrap().velocity = Vec3::Y * 0.03;
                    world.step(DT);
                }
                let actual = [a, b].map(|id| w.body(id).unwrap().velocity.x);
                let expected = [a, b].map(|id| control.body(id).unwrap().velocity.x);
                println!(
                    "reverse={reverse} force={force} stationary_kinematic={stationary_kinematic}: actual={actual:?}, manual={expected:?}, momentum={}",
                    actual[0] + actual[1]
                );
                assert!(expected.iter().all(|v| (*v - 0.5).abs() < 1e-5));
                assert!(actual.iter().all(|v| (*v - 0.5).abs() < 1e-5));
                assert_eq!(*w.body(d).unwrap(), old_d);
                assert!(
                    w.trigger_overlaps()
                        .contains(&(d.min(sensor), d.max(sensor)))
                );
                same(&w, &control, 0);
                for step in 1..20 {
                    w.step(DT);
                    control.step(DT);
                    same(&w, &control, step);
                    assert_eq!(*w.body(d).unwrap(), old_d);
                }
            }
        }
    }
}

#[test]
fn energetic_contact_wakes_whole_joint_island_before_contact_joint_iterations() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let [a, b] = pair(&mut w, reverse);
        settle(&mut w, &[a, b]);
        let mut actor = sphere(-Vec3::X * 0.5);
        actor.velocity = Vec3::X * 12.;
        let c = w.add_body(actor);
        let mut control = w.clone();
        for id in [a, b] {
            control.body_mut(id).unwrap().wake();
        }
        w.step(DT);
        control.step(DT);
        let actual = [a, b, c].map(|id| w.body(id).unwrap().velocity.x);
        let expected = [a, b, c].map(|id| control.body(id).unwrap().velocity.x);
        println!(
            "reverse={reverse}: contact actual={actual:?}, manual={expected:?}, momentum={}",
            actual.iter().sum::<f32>()
        );
        assert_eq!(w.last_contacts().len(), 1);
        assert!(actual.iter().all(|v| (*v - 4.).abs() < 2e-4));
        assert!((actual.iter().sum::<f32>() - 12.).abs() < 2e-5);
        same(&w, &control, 0);
        for step in 1..20 {
            w.step(DT);
            control.step(DT);
            same(&w, &control, step);
        }
    }
}

#[test]
fn commanded_kinematic_joint_wakes_sleeping_load_and_connected_peer_before_substeps() {
    for reverse in [false, true] {
        for chain in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let anchor = RigidBody::static_sphere(Vec3::ZERO, 0.2).with_kinematic(true);
            let (a, k) = if reverse {
                let a = w.add_body(sphere(Vec3::X * 2.));
                (a, w.add_body(anchor))
            } else {
                let k = w.add_body(anchor);
                (w.add_body(sphere(Vec3::X * 2.)), k)
            };
            w.join_distance(k, a, Vec3::ZERO, Vec3::X * 2.).unwrap();
            let mut loads = vec![a];
            if chain {
                let b = w.add_body(sphere(Vec3::X * 4.));
                w.join_distance(a, b, Vec3::X * 2., Vec3::X * 4.).unwrap();
                loads.push(b);
            }
            settle(&mut w, &loads);
            w.body_mut(k).unwrap().velocity = -Vec3::X * 2.;
            let mut control = w.clone();
            for &id in &loads {
                control.body_mut(id).unwrap().wake();
            }
            w.step(DT);
            control.step(DT);
            let length = w
                .body(a)
                .unwrap()
                .position
                .distance(w.body(k).unwrap().position);
            let v = w.body(a).unwrap().velocity.x;
            println!("reverse={reverse} chain={chain}: length={length}, load vx={v}");
            if !chain {
                assert!((length - 2.).abs() < 1e-5);
                assert!((v + 2.).abs() < 1e-5);
            }
            assert!(loads.iter().all(|id| !w.body(*id).unwrap().is_sleeping));
            same(&w, &control, 0);
            for step in 1..30 {
                w.step(DT);
                control.step(DT);
                same(&w, &control, step);
            }
        }
    }
}
