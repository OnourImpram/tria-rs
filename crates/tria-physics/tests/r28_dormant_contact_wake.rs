//! Energetic impacts must not leave contacting dormant dynamics as fixed.
use tria_math::Vec3;
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;

fn ball(position: Vec3) -> RigidBody {
    let mut body =
        RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: 0.2 }, 1.).unwrap();
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    body.material.friction = 0.;
    body.material.restitution = 0.;
    body
}
fn bodies_at(w: &mut PhysicsWorld, positions: &[Vec3], reverse: bool) -> Vec<BodyId> {
    let mut ids = vec![BodyId(0); positions.len()];
    for i in 0..positions.len() {
        let role = if reverse { positions.len() - 1 - i } else { i };
        ids[role] = w.add_body(ball(positions[role]));
    }
    ids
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
fn momentum(w: &PhysicsWorld, ids: &[BodyId], striker: BodyId) -> f32 {
    w.body(striker).unwrap().velocity.x
        + ids
            .iter()
            .map(|&id| w.body(id).unwrap().velocity.x)
            .sum::<f32>()
}

#[test]
fn energetic_hit_wakes_discrete_contact_chain_before_solver() {
    for length in [2, 3, 4] {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let positions: Vec<_> = (0..length).map(|i| Vec3::X * (i as f32 * 0.395)).collect();
            let ids = bodies_at(&mut w, &positions, reverse);
            // This body's box overlaps the front sleeper's box, but the
            // actual spherical shapes miss. It is not in the wake component.
            let corner = w.add_body(ball(Vec3::new(0., 0.29, 0.29)));
            let far = w.add_body(ball(Vec3::Y * 10.));
            let sensor = w.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 0.6).with_kinematic(true));
            let mut sleepers = ids.clone();
            sleepers.extend([corner, far]);
            settle(&mut w, &sleepers);
            for edge in ids.windows(2) {
                let a = w.body(edge[0]).unwrap();
                let b = w.body(edge[1]).unwrap();
                let overlap = 0.4 - a.position.distance(b.position);
                assert!(overlap > 0. && overlap < 0.01, "bad old overlap {overlap}");
            }
            let old_corner = *w.body(corner).unwrap();
            let old_far = *w.body(far).unwrap();
            assert!(
                w.body(ids[0])
                    .unwrap()
                    .world_aabb()
                    .unwrap()
                    .touches(old_corner.world_aabb().unwrap())
            );
            assert!(
                w.body(ids[0])
                    .unwrap()
                    .position
                    .distance(old_corner.position)
                    > 0.4
            );
            w.body_mut(sensor).unwrap().velocity = Vec3::Y * 0.03;
            // Quiet dormant overlap and a moving sensor alone must not
            // create a dynamic wake, nor any solid contact snapshot.
            let mut quiet = w.clone();
            for _ in 0..60 {
                quiet.step(DT);
            }
            assert!(quiet.last_contacts().is_empty());
            for &id in &sleepers {
                assert_eq!(quiet.body(id), w.body(id));
            }
            // A separate energetic moving sphere has overlapping AABBs
            // at the end pose but misses the actual spherical geometry.
            let mut miss = w.clone();
            let mut near = ball(Vec3::new(
                w.body(ids[0]).unwrap().position.x - 0.5,
                -0.35,
                -0.25,
            ));
            near.velocity = Vec3::X * 12.;
            let near = miss.add_body(near);
            miss.step(DT);
            assert!(
                miss.body(near)
                    .unwrap()
                    .world_aabb()
                    .unwrap()
                    .touches(miss.body(ids[0]).unwrap().world_aabb().unwrap())
            );
            assert!(miss.last_contacts().is_empty());
            for &id in &sleepers {
                assert_eq!(miss.body(id), w.body(id));
            }
            let mut actor = ball(w.body(ids[0]).unwrap().position - Vec3::X * 0.5);
            actor.velocity = Vec3::X * 12.;
            let striker = w.add_body(actor);
            // An explicit wake-all control is the independent contact and
            // inertia oracle. The solver is still iterative, not an assumed
            // exact instantaneous velocity equalization for long chains.
            let mut control = w.clone();
            for &id in &ids {
                control.body_mut(id).unwrap().wake();
            }
            w.step(DT);
            control.step(DT);
            let speeds = |world: &PhysicsWorld| {
                let mut actual = vec![world.body(striker).unwrap().velocity.x];
                actual.extend(ids.iter().map(|id| world.body(*id).unwrap().velocity.x));
                actual
            };
            println!(
                "length={length} reverse={reverse}: contacts={}/{}, actual={:?}, manual={:?}, momentum={}",
                w.last_contacts().len(),
                control.last_contacts().len(),
                speeds(&w),
                speeds(&control),
                momentum(&w, &ids, striker)
            );
            assert_eq!(w.last_contacts().len(), length);
            assert!((momentum(&w, &ids, striker) - 12.).abs() < 2e-5);
            assert!(ids.iter().all(|id| !w.body(*id).unwrap().is_sleeping));
            assert_eq!(*w.body(corner).unwrap(), old_corner);
            assert_eq!(*w.body(far).unwrap(), old_far);
            assert!(
                w.trigger_overlaps()
                    .contains(&(ids[0].min(sensor), ids[0].max(sensor)))
            );
            same(&w, &control, 0);
            for step in 1..6 {
                w.step(DT);
                control.step(DT);
                same(&w, &control, step);
            }
        }
    }
}

#[test]
fn dormant_contact_wake_closure_traverses_explicit_joint_members() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        // First overlap B-C, then a distant explicit constraint C-D,
        // then D-E. Binary-exact anchor positions make the wake oracle
        // independent of incidental joint position roundoff. The closure needs both contact and joint
        // membership, not a spatial proxy for a distant linked body.
        let ids = bodies_at(
            &mut w,
            &[
                Vec3::ZERO,
                Vec3::X * 0.3984375,
                Vec3::X * 2.,
                Vec3::X * 2.3984375,
            ],
            reverse,
        );
        w.join_distance(ids[1], ids[2], Vec3::X * 0.3984375, Vec3::X * 2.)
            .unwrap();
        settle(&mut w, &ids);
        let mut actor = ball(w.body(ids[0]).unwrap().position - Vec3::X * 0.5);
        actor.velocity = Vec3::X * 12.;
        let striker = w.add_body(actor);
        let mut control = w.clone();
        for &id in &ids {
            control.body_mut(id).unwrap().wake();
        }
        w.step(DT);
        control.step(DT);
        println!(
            "joint bridge reverse={reverse}: contacts={}/{}, momentum={}",
            w.last_contacts().len(),
            control.last_contacts().len(),
            momentum(&w, &ids, striker)
        );
        assert_eq!(w.last_contacts().len(), 3);
        assert!(ids.iter().all(|id| !w.body(*id).unwrap().is_sleeping));
        assert!((momentum(&w, &ids, striker) - 12.).abs() < 2e-5);
        same(&w, &control, 0);
        for step in 1..6 {
            w.step(DT);
            control.step(DT);
            same(&w, &control, step);
        }
    }
}

#[test]
fn restored_dormant_contact_resets_only_its_naturally_resting_impact_source() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let [b, c, d] = if reverse {
            let d = w.add_body(ball(Vec3::X * 10.));
            let c = w.add_body(ball(-Vec3::Y * 0.3984375));
            let b = w.add_body(ball(Vec3::ZERO));
            [b, c, d]
        } else {
            [
                w.add_body(ball(Vec3::ZERO)),
                w.add_body(ball(-Vec3::Y * 0.3984375)),
                w.add_body(ball(Vec3::X * 10.)),
            ]
        };
        settle(&mut w, &[b, c, d]);
        let actor = |position| {
            let mut body =
                RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: 0.2 }, 0.01)
                    .unwrap();
            body.linear_damping = 0.;
            body.angular_damping = 0.;
            body.material.friction = 0.;
            body.material.restitution = 0.;
            body
        };
        let a = w.add_body(actor(Vec3::Y * 0.401));
        let e = w.add_body(actor(Vec3::new(10., 0.401, 0.)));
        for _ in 0..12 {
            w.step(DT);
        }
        let before_a = w.body(a).unwrap().sleep_timer;
        let before_e = w.body(e).unwrap().sleep_timer;
        assert!((before_a - 0.2).abs() < 1e-6);
        assert_eq!(before_a, before_e);
        assert!([b, c, d].iter().all(|id| w.body(*id).unwrap().is_sleeping));
        assert!(w.last_contacts().is_empty());
        w.gravity = -Vec3::Y * 9.81;
        w.step(DT);
        assert_eq!(w.last_contacts().len(), 3);
        assert!([b, c, d].iter().all(|id| !w.body(*id).unwrap().is_sleeping));
        for id in [a, b, c, d, e] {
            assert!(w.body(id).unwrap().velocity.length() < 0.08);
        }
        assert_eq!(w.body(a).unwrap().sleep_timer, DT);
        assert_eq!(w.body(b).unwrap().sleep_timer, DT);
        assert_eq!(w.body(c).unwrap().sleep_timer, DT);
        assert_eq!(w.body(d).unwrap().sleep_timer, DT);
        assert_eq!(w.body(e).unwrap().sleep_timer, before_e + DT);
        let momentum = |ids: &[BodyId]| {
            ids.iter()
                .map(|id| {
                    let body = w.body(*id).unwrap();
                    f64::from(body.velocity.y) / f64::from(body.inv_mass)
                })
                .sum::<f64>()
        };
        let p = -f64::from(9.81_f32) * f64::from(DT) / f64::from(w.body(a).unwrap().inv_mass);
        assert!((momentum(&[a, b, c]) - p).abs() < 2e-6);
        assert!((momentum(&[e, d]) - p).abs() < 2e-6);
    }
}
