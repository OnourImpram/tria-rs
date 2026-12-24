//! R30 red witness: an already-awake contact intermediary must not make
//! a genuinely contacting dormant load act like a fixed wall.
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

fn contact(w: &PhysicsWorld, a: BodyId, b: BodyId) -> usize {
    w.last_contacts()
        .iter()
        .filter(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
        .count()
}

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

fn snapshot(w: &PhysicsWorld, ids: &[BodyId]) -> Vec<(f32, bool)> {
    ids.iter()
        .map(|&id| {
            let b = w.body(id).unwrap();
            (b.velocity.x, b.is_sleeping)
        })
        .collect()
}

#[test]
fn awake_intermediary_does_not_turn_a_dormant_contact_load_into_a_fixed_wall() {
    let mut failures = Vec::new();
    for length in [3, 5] {
        for reverse in [false, true] {
            for kinematic in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                let mut chain = vec![BodyId(0); length];
                // Naturally settle the even-positioned loads, initially
                // separated by .79; spawn the odd intermediaries afterward.
                // No private mutation of sleep flags.
                let dormant: Vec<_> = (0..length).filter(|i| i % 2 == 0).collect();
                let driver_body = || ball(-Vec3::X * 0.5).with_kinematic(kinematic);
                let before_driver = reverse.then(|| w.add_body(driver_body()));
                for i in 0..dormant.len() {
                    let role = dormant[if reverse { dormant.len() - 1 - i } else { i }];
                    chain[role] = w.add_body(ball(Vec3::X * (role as f32 * 0.395)));
                }
                let far = w.add_body(ball(Vec3::Y * 10.));
                let corner = w.add_body(ball(Vec3::new(0., -0.29, 0.29)));
                for _ in 0..180 {
                    w.step(DT);
                }
                for &role in &dormant {
                    assert!(w.body(chain[role]).unwrap().is_sleeping);
                }
                assert!(w.body(far).unwrap().is_sleeping);
                assert!(w.body(corner).unwrap().is_sleeping);
                let far_before = *w.body(far).unwrap();
                let corner_before = *w.body(corner).unwrap();
                let active: Vec<_> = (0..length).filter(|i| i % 2 == 1).collect();
                for i in 0..active.len() {
                    let role = active[if reverse { active.len() - 1 - i } else { i }];
                    chain[role] = w.add_body(ball(Vec3::X * (role as f32 * 0.395)));
                    assert!(!w.body(chain[role]).unwrap().is_sleeping);
                }
                // A separate ordinary awake/dormant overlap must not be
                // reached by the actual driven component.
                let far_active = w.add_body(ball(Vec3::new(0.395, 10., 0.)));
                let driver = before_driver.unwrap_or_else(|| w.add_body(driver_body()));
                let mut sensor_body = ball(Vec3::Y * 0.5).with_kinematic(true).with_sensor(true);
                sensor_body.velocity = -Vec3::Y * 12.;
                let sensor = w.add_body(sensor_body);
                for edge in chain.windows(2) {
                    let a = w.body(edge[0]).unwrap().position;
                    let b = w.body(edge[1]).unwrap().position;
                    assert!((0.39..0.4).contains(&a.distance(b)));
                }
                assert!(
                    w.body(chain[0])
                        .unwrap()
                        .world_aabb()
                        .unwrap()
                        .touches(corner_before.world_aabb().unwrap())
                );
                assert!(
                    w.body(chain[0])
                        .unwrap()
                        .position
                        .distance(corner_before.position)
                        > 0.4
                );
                assert!(
                    !w.body(driver)
                        .unwrap()
                        .world_aabb()
                        .unwrap()
                        .touches(w.body(chain[0]).unwrap().world_aabb().unwrap())
                );

                // All neighboring manifolds are already eligible because
                // an awake intermediary touches each dormant load. With
                // no drive their mere presence must not wake the sleepers.
                let mut quiet = w.clone();
                quiet.step(DT);
                for edge in chain.windows(2) {
                    assert_eq!(contact(&quiet, edge[0], edge[1]), 1);
                }
                for &role in &dormant {
                    assert_eq!(quiet.body(chain[role]), w.body(chain[role]));
                }
                assert_eq!(*quiet.body(far).unwrap(), far_before);
                assert_eq!(*quiet.body(corner).unwrap(), corner_before);
                assert_eq!(contact(&quiet, far, far_active), 1);
                assert!(
                    quiet
                        .trigger_overlaps()
                        .contains(&(sensor.min(chain[0]), sensor.max(chain[0])))
                );
                println!(
                    "quiet length={length} reverse={reverse} kinematic={kinematic}: dormant loads unchanged, moving sensor trigger recorded"
                );

                let actuator = w.body_mut(driver).unwrap();
                actuator.wake();
                actuator.velocity = Vec3::X * 12.;
                let mut control = w.clone();
                for &id in &chain {
                    control.body_mut(id).unwrap().wake();
                }
                w.step(DT);
                control.step(DT);

                assert_eq!(control.last_contacts().len(), length + 1);
                assert_eq!(contact(&control, driver, chain[0]), 1);
                for edge in chain.windows(2) {
                    assert_eq!(contact(&control, edge[0], edge[1]), 1);
                }
                assert!(
                    chain
                        .iter()
                        .all(|id| !control.body(*id).unwrap().is_sleeping)
                );
                assert_eq!(*w.body(far).unwrap(), far_before);
                assert_eq!(*w.body(corner).unwrap(), corner_before);
                assert_eq!(contact(&w, far, far_active), 1);
                let mut roles = chain.clone();
                roles.push(driver);
                let momentum = |world: &PhysicsWorld| {
                    roles
                        .iter()
                        .map(|id| world.body(*id).unwrap().velocity.x)
                        .sum::<f32>()
                };
                if !kinematic {
                    assert!((momentum(&control) - 12.).abs() < 2e-5);
                }
                println!(
                    "bridge length={length} reverse={reverse} kinematic={kinematic} contacts={}/{} actual={:?} manual={:?} sum_vx={}/{}",
                    w.last_contacts().len(),
                    control.last_contacts().len(),
                    snapshot(&w, &roles),
                    snapshot(&control, &roles),
                    momentum(&w),
                    momentum(&control),
                );
                if !same_response(&w, &control, &roles) {
                    failures.push((length, reverse, kinematic));
                }
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R30 awake-intermediary contact wake mismatch {failures:?}"
    );
}

#[test]
fn restored_support_through_awake_bridge_resets_only_the_causal_impact_timer() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_body(RigidBody::static_plane(Vec3::Y, -0.99609375));
        // Both the load and its eventual rear support sleep before the
        // intermediary is spawned. The separate load has no support.
        let mut ids = [BodyId(0); 3];
        let positions = [Vec3::ZERO, -Vec3::Y * 0.796875, Vec3::X * 10.];
        for i in 0..3 {
            let role = if reverse { 2 - i } else { i };
            ids[role] = w.add_body(ball(positions[role]));
        }
        let [front, rear, unrelated] = ids;
        for _ in 0..180 {
            w.step(DT);
        }
        assert!(ids.iter().all(|id| w.body(*id).unwrap().is_sleeping));
        let light = |position| {
            let mut b =
                RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: 0.2 }, 0.01)
                    .unwrap();
            b.linear_damping = 0.;
            b.angular_damping = 0.;
            b.material.friction = 0.;
            b.material.restitution = 0.;
            b
        };
        let a = w.add_body(light(Vec3::Y * 0.401));
        let e = w.add_body(light(Vec3::new(10., 0.401, 0.)));
        for _ in 0..12 {
            w.step(DT);
        }
        let before_a = w.body(a).unwrap().sleep_timer;
        let before_e = w.body(e).unwrap().sleep_timer;
        assert!((before_a - 0.2).abs() < 1e-6);
        assert_eq!(before_a, before_e);
        assert!(w.last_contacts().is_empty());
        assert!(ids.iter().all(|id| w.body(*id).unwrap().is_sleeping));
        let mut bridge = ball(-Vec3::Y * 0.3984375);
        // Cancel this freshly awake intermediary's one gravity increment.
        // It reaches zero end-pose velocity, so it cannot itself be an
        // energetic wake source for the rear. The two light actors fall.
        bridge.velocity = Vec3::Y * (9.81_f32 * DT);
        let middle = w.add_body(bridge);
        w.gravity = -Vec3::Y * 9.81;
        w.step(DT);
        assert_eq!(w.last_contacts().len(), 5);
        assert_eq!(contact(&w, a, front), 1);
        assert_eq!(contact(&w, front, middle), 1);
        assert_eq!(contact(&w, middle, rear), 1);
        assert_eq!(contact(&w, rear, BodyId(0)), 1);
        assert_eq!(contact(&w, e, unrelated), 1);
        for id in [a, front, middle, rear, e, unrelated] {
            let body = w.body(id).unwrap();
            assert!(!body.is_sleeping);
            assert!(body.velocity.length() < 0.08);
        }
        println!(
            "selective timer reverse={reverse}: before={before_a}, causal={}, unrelated={}",
            w.body(a).unwrap().sleep_timer,
            w.body(e).unwrap().sleep_timer
        );
        assert_eq!(w.body(a).unwrap().sleep_timer, DT);
        assert_eq!(w.body(e).unwrap().sleep_timer, before_e + DT);
        for id in [front, middle, rear, unrelated] {
            assert_eq!(w.body(id).unwrap().sleep_timer, DT);
        }
    }
}
