//! R29 red witnesses: ordinary discrete moving-kinematic contact wake.
//! Compare each insertion order to its own explicit awake control.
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

fn settle(w: &mut PhysicsWorld, loads: &[BodyId]) {
    for _ in 0..180 {
        w.step(DT);
    }
    for &id in loads {
        let b = w.body(id).unwrap();
        assert!(b.is_sleeping, "fixture did not settle: {id:?}");
        assert_eq!(b.velocity, Vec3::ZERO);
        assert_eq!(b.angular_velocity, Vec3::ZERO);
    }
}

fn contact(w: &PhysicsWorld, a: BodyId, b: BodyId) -> usize {
    w.last_contacts()
        .iter()
        .filter(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
        .count()
}

fn awake_control(w: &PhysicsWorld, loads: &[BodyId]) -> PhysicsWorld {
    let mut control = w.clone();
    for &id in loads {
        control.body_mut(id).unwrap().wake();
    }
    control
}

// Compare physical state and eligibility, not a rest-timer policy for
// indirect kinematic contact loads. No cross-insertion-order equality claim.
fn same_response(w: &PhysicsWorld, control: &PhysicsWorld, ids: &[BodyId]) -> bool {
    w.last_contacts() == control.last_contacts()
        && w.trigger_overlaps() == control.trigger_overlaps()
        && ids.iter().all(|&id| {
            let a = w.body(id).unwrap();
            let b = control.body(id).unwrap();
            a.position == b.position
                && a.rotation == b.rotation
                && a.velocity == b.velocity
                && a.angular_velocity == b.angular_velocity
                && a.is_sleeping == b.is_sleeping
        })
}

fn diagnostic(w: &PhysicsWorld, ids: &[BodyId]) -> Vec<(Vec3, bool)> {
    ids.iter()
        .map(|&id| {
            let b = w.body(id).unwrap();
            (b.velocity, b.is_sleeping)
        })
        .collect()
}

fn add_arrival_world(length: usize, reverse: bool) -> (PhysicsWorld, Vec<BodyId>, BodyId) {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut ids = vec![BodyId(0); length + 1];
    for i in 0..=length {
        let role = if reverse { length - i } else { i };
        let body = if role == length {
            ball(-Vec3::X * 0.5).with_kinematic(true)
        } else {
            ball(Vec3::X * (role as f32 * 0.395))
        };
        ids[role] = w.add_body(body);
    }
    let driver = ids.pop().unwrap();
    settle(&mut w, &ids);
    (w, ids, driver)
}

#[test]
fn arriving_kinematic_wakes_dormant_chain_before_solver() {
    let mut failures = Vec::new();
    for length in [2, 3] {
        for reverse in [false, true] {
            let (mut w, loads, driver) = add_arrival_world(length, reverse);
            let far = w.add_body(ball(Vec3::Y * 10.));
            let corner = w.add_body(ball(Vec3::new(0., -0.29, 0.29)));
            settle(&mut w, &[far, corner]);
            let old_far = *w.body(far).unwrap();
            let old_corner = *w.body(corner).unwrap();
            let front = w.body(loads[0]).unwrap();
            assert!(
                !w.body(driver)
                    .unwrap()
                    .world_aabb()
                    .unwrap()
                    .touches(front.world_aabb().unwrap())
            );
            for edge in loads.windows(2) {
                let a = w.body(edge[0]).unwrap().position;
                let b = w.body(edge[1]).unwrap().position;
                assert!((0.39..0.4).contains(&a.distance(b)));
            }
            assert!(
                front
                    .world_aabb()
                    .unwrap()
                    .touches(old_corner.world_aabb().unwrap())
            );
            assert!(front.position.distance(old_corner.position) > 0.4);
            w.body_mut(driver).unwrap().velocity = Vec3::X * 12.;
            let mut control = awake_control(&w, &loads);
            w.step(DT);
            control.step(DT);
            assert_eq!(contact(&control, driver, loads[0]), 1);
            assert_eq!(control.last_contacts().len(), length);
            assert!(
                loads
                    .iter()
                    .all(|id| !control.body(*id).unwrap().is_sleeping)
            );
            assert_eq!(*w.body(far).unwrap(), old_far);
            assert_eq!(*w.body(corner).unwrap(), old_corner);
            println!(
                "arrival length={length} reverse={reverse} contacts={}/{} actual={:?} manual={:?}",
                w.last_contacts().len(),
                control.last_contacts().len(),
                diagnostic(&w, &loads),
                diagnostic(&control, &loads)
            );
            let mut ids = loads.clone();
            ids.push(driver);
            if !same_response(&w, &control, &ids) {
                failures.push((length, reverse));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R29 newly arriving kinematic contact closure mismatch {failures:?}"
    );
}

#[test]
fn existing_kinematic_contact_does_not_make_dormant_neighbor_a_fixed_wall() {
    let mut failures = Vec::new();
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut ids = [BodyId(0); 3];
        for i in 0..3 {
            let role = if reverse { 2 - i } else { i };
            ids[role] = w.add_body(match role {
                0 => ball(Vec3::ZERO),
                1 => ball(Vec3::X * 0.3984375),
                _ => ball(-Vec3::X * 2.).with_kinematic(true),
            });
        }
        let [front, rear, driver] = ids;
        let loads = [front, rear];
        settle(&mut w, &loads);
        let initial_front = w.body(front).unwrap().position;
        let initial_rear = w.body(rear).unwrap().position;
        assert!((0.39..0.4).contains(&initial_front.distance(initial_rear)));
        // Move the scripted body into shallow old-pose contact, then drive
        // it slowly. The R25 prior-contact pass wakes the front load.
        w.body_mut(driver).unwrap().position = initial_front - Vec3::X * 0.3984375;
        w.body_mut(driver).unwrap().velocity = Vec3::X * 0.06;
        assert!(w.body(driver).unwrap().position.distance(initial_front) < 0.4);
        let mut control = awake_control(&w, &loads);
        w.step(DT);
        control.step(DT);
        assert_eq!(control.last_contacts().len(), 2);
        assert_eq!(contact(&control, front, rear), 1);
        assert_eq!(contact(&control, driver, front), 1);
        assert!(
            loads
                .iter()
                .all(|id| !control.body(*id).unwrap().is_sleeping)
        );
        println!(
            "old-pose reverse={reverse} contacts={}/{} actual={:?} manual={:?}",
            w.last_contacts().len(),
            control.last_contacts().len(),
            diagnostic(&w, &loads),
            diagnostic(&control, &loads)
        );
        if !same_response(&w, &control, &ids) {
            failures.push(reverse);
        }
    }
    assert!(
        failures.is_empty(),
        "R29 old-pose kinematic contact closure mismatch {failures:?}"
    );
}

#[test]
fn simultaneous_dynamic_and_kinematic_wake_is_not_contact_id_order_dependent() {
    let mut failures = Vec::new();
    for reverse_loads in [false, true] {
        for kinematic_first in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut loads = [BodyId(0); 2];
            for i in 0..2 {
                let role = if reverse_loads { 1 - i } else { i };
                loads[role] = w.add_body(ball(Vec3::X * (role as f32 * 0.395)));
            }
            let mut actor = [BodyId(0); 2];
            for i in 0..2 {
                let role = if kinematic_first { 1 - i } else { i };
                actor[role] = w.add_body(if role == 0 {
                    ball(-Vec3::X * 0.5)
                } else {
                    ball(Vec3::Y * 0.5).with_kinematic(true)
                });
            }
            let [dynamic, kinematic] = actor;
            settle(&mut w, &loads);
            assert!(
                w.body(loads[0])
                    .unwrap()
                    .position
                    .distance(w.body(loads[1]).unwrap().position)
                    < 0.4
            );
            let dynamic_body = w.body_mut(dynamic).unwrap();
            dynamic_body.wake();
            dynamic_body.velocity = Vec3::X * 12.;
            w.body_mut(kinematic).unwrap().velocity = -Vec3::Y * 12.;
            let mut control = awake_control(&w, &loads);
            w.step(DT);
            control.step(DT);
            assert_eq!(control.last_contacts().len(), 3);
            assert_eq!(contact(&control, dynamic, loads[0]), 1);
            assert_eq!(contact(&control, kinematic, loads[0]), 1);
            assert_eq!(contact(&control, loads[0], loads[1]), 1);
            assert_eq!(contact(&control, dynamic, kinematic), 0);
            assert_eq!(contact(&control, dynamic, loads[1]), 0);
            assert_eq!(contact(&control, kinematic, loads[1]), 0);
            assert!(
                loads
                    .iter()
                    .all(|id| !control.body(*id).unwrap().is_sleeping)
            );
            let ids = [loads[0], loads[1], dynamic, kinematic];
            println!(
                "mixed reverse_loads={reverse_loads} kinematic_first={kinematic_first} contacts={}/{} actual={:?} manual={:?}",
                w.last_contacts().len(),
                control.last_contacts().len(),
                diagnostic(&w, &ids),
                diagnostic(&control, &ids)
            );
            if !same_response(&w, &control, &ids) {
                failures.push((reverse_loads, kinematic_first));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R29 mixed driver contact-order mismatch {failures:?}"
    );
}

#[test]
fn stationary_sensor_and_geometric_miss_do_not_wake_dormant_chain() {
    for reverse in [false, true] {
        let (w, loads, driver) = add_arrival_world(2, reverse);
        let old = [*w.body(loads[0]).unwrap(), *w.body(loads[1]).unwrap()];
        let mut stationary = w.clone();
        stationary.body_mut(driver).unwrap().position = old[0].position - Vec3::X * 0.3984375;
        stationary.step(DT);
        assert_eq!(contact(&stationary, driver, loads[0]), 1);
        let mut sensor = w.clone();
        sensor.body_mut(driver).unwrap().is_sensor = true;
        sensor.body_mut(driver).unwrap().velocity = Vec3::X * 12.;
        sensor.step(DT);
        assert!(sensor.last_contacts().is_empty());
        assert!(
            sensor
                .trigger_overlaps()
                .contains(&(driver.min(loads[0]), driver.max(loads[0])))
        );
        let mut miss = w.clone();
        miss.body_mut(driver).unwrap().position = Vec3::new(-0.5, -0.29, 0.29);
        miss.body_mut(driver).unwrap().velocity = Vec3::X * 12.;
        miss.step(DT);
        assert!(
            miss.body(driver)
                .unwrap()
                .world_aabb()
                .unwrap()
                .touches(miss.body(loads[0]).unwrap().world_aabb().unwrap())
        );
        assert!(miss.last_contacts().is_empty());
        for fixture in [&stationary, &sensor, &miss] {
            for i in 0..2 {
                assert_eq!(*fixture.body(loads[i]).unwrap(), old[i]);
            }
        }
        println!(
            "quiet controls reverse={reverse}: stationary / moving sensor / AABB-only miss unchanged"
        );
    }
}
