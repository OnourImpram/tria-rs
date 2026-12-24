//! Scale the proven R30 actual-drive witness with disconnected contact groups.
//! Exact same-order awake/quiet/replay oracles, not a timing benchmark.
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

fn contacts(w: &PhysicsWorld, a: BodyId, b: BodyId) -> usize {
    w.last_contacts()
        .iter()
        .filter(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
        .count()
}

#[test]
fn one_actual_driver_has_identical_response_with_disconnected_contact_background() {
    for background in [0, 16, 64] {
        for reverse in [false, true] {
            for kinematic in [false, true] {
                let count = background + 1;
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                let mut groups = vec![[BodyId(0); 5]; count];
                let origin = |g: usize| {
                    Vec3::new(0., (g % 16) as f32 * 4., (g / 16) as f32 * 4.)
                };
                let driver_body = || ball(-Vec3::X * 0.5).with_kinematic(kinematic);
                let early_driver = reverse.then(|| w.add_body(driver_body()));
                // Sleep separated even roles naturally, as in the R30 red.
                for n in 0..count {
                    let group = if reverse { count - 1 - n } else { n };
                    for role in if reverse { [4, 2, 0] } else { [0, 2, 4] } {
                        groups[group][role] = w.add_body(ball(
                            origin(group) + Vec3::X * (role as f32 * 0.395),
                        ));
                    }
                }
                for _ in 0..40 {
                    w.step(DT);
                }
                for group in &groups {
                    for role in [0, 2, 4] {
                        assert!(w.body(group[role]).unwrap().is_sleeping);
                    }
                }
                // Insert the quiet awake intermediaries afterward. Every group
                // has four exact existing manifolds, including the target.
                for n in 0..count {
                    let group = if reverse { count - 1 - n } else { n };
                    for role in if reverse { [3, 1] } else { [1, 3] } {
                        groups[group][role] = w.add_body(ball(
                            origin(group) + Vec3::X * (role as f32 * 0.395),
                        ));
                    }
                }
                let driver = early_driver.unwrap_or_else(|| w.add_body(driver_body()));
                assert!(
                    !w.body(driver)
                        .unwrap()
                        .world_aabb()
                        .unwrap()
                        .touches(w.body(groups[0][0]).unwrap().world_aabb().unwrap())
                );
                let mut sensor_body = ball(Vec3::Y * 0.5).with_kinematic(true).with_sensor(true);
                sensor_body.velocity = -Vec3::Y * 12.;
                let sensor = w.add_body(sensor_body);

                let mut quiet = w.clone();
                quiet.step(DT);
                assert_eq!(quiet.last_contacts().len(), count * 4);
                for group in &groups {
                    for pair in group.windows(2) {
                        assert_eq!(contacts(&quiet, pair[0], pair[1]), 1);
                    }
                    for role in [0, 2, 4] {
                        assert_eq!(quiet.body(group[role]), w.body(group[role]));
                    }
                }
                assert!(quiet.trigger_overlaps().contains(&(
                    sensor.min(groups[0][0]),
                    sensor.max(groups[0][0]),
                )));

                let actuator = w.body_mut(driver).unwrap();
                actuator.wake();
                actuator.velocity = Vec3::X * 12.;
                let mut manual = w.clone();
                for id in groups[0] {
                    manual.body_mut(id).unwrap().wake();
                }
                let mut replay = w.clone();
                w.step(DT);
                manual.step(DT);
                replay.step(DT);
                assert_eq!(w.last_contacts(), manual.last_contacts());
                assert_eq!(w.trigger_overlaps(), manual.trigger_overlaps());
                assert_eq!(w.bodies(), replay.bodies());
                assert_eq!(w.last_contacts(), replay.last_contacts());
                assert_eq!(w.trigger_overlaps(), replay.trigger_overlaps());
                assert_eq!(w.last_contacts().len(), count * 4 + 1);
                assert_eq!(contacts(&w, driver, groups[0][0]), 1);
                for id in groups[0].into_iter().chain([driver]) {
                    let a = w.body(id).unwrap();
                    let b = manual.body(id).unwrap();
                    assert_eq!(a.position, b.position);
                    assert_eq!(a.rotation, b.rotation);
                    assert_eq!(a.velocity, b.velocity);
                    assert_eq!(a.angular_velocity, b.angular_velocity);
                    assert_eq!(a.is_sleeping, b.is_sleeping);
                    assert!(!a.is_sleeping);
                }
                for group in &groups[1..] {
                    for &id in group {
                        assert_eq!(w.body(id), quiet.body(id));
                    }
                    for role in [0, 2, 4] {
                        assert!(w.body(group[role]).unwrap().is_sleeping);
                    }
                    for pair in group.windows(2) {
                        assert_eq!(contacts(&w, pair[0], pair[1]), 1);
                    }
                }
                assert_eq!(w.body(sensor), quiet.body(sensor));
                assert_eq!(w.trigger_overlaps(), quiet.trigger_overlaps());
                let momentum = groups[0].into_iter().chain([driver])
                    .map(|id| w.body(id).unwrap().velocity.x)
                    .sum::<f32>();
                if !kinematic {
                    assert!((momentum - 12.).abs() < 2e-5);
                }
                println!(
                    "R31 actual-drive background={background} reverse={reverse} kinematic={kinematic}: contacts={} untouched={} momentum={momentum}",
                    w.last_contacts().len(),
                    background * 5,
                );
            }
        }
    }
}
