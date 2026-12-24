//! R9 regression: slowly moving solid kinematics must not pass through sleeping loads.
use tria_math::Vec3;
use tria_physics::{BodyId, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 60.0;
fn sleeping_box_on_platform(reverse: bool, sleep_time: f32) -> (PhysicsWorld, BodyId, BodyId) {
    let mut w = PhysicsWorld::default();
    w.sleep_time_threshold = sleep_time;
    let mut platform = RigidBody::kinematic_box(Vec3::new(0., -0.5, 0.), Vec3::new(2., 0.5, 2.));
    platform.material.friction = 0.8;
    platform.material.restitution = 0.;
    let mut load = RigidBody::dynamic_box(Vec3::Y * 0.2, Vec3::splat(0.2), 1.);
    load.material.friction = 0.8;
    load.material.restitution = 0.;
    let (deck, load) = if reverse {
        let b = w.add_body(load);
        let a = w.add_body(platform);
        (a, b)
    } else {
        (w.add_body(platform), w.add_body(load))
    };
    for _ in 0..180 {
        w.step(DT);
    }
    assert!(
        w.body(load).unwrap().is_sleeping,
        "stationary load didn't sleep"
    );
    (w, deck, load)
}
#[test]
fn slow_lift_wakes_and_carries_sleeping_load() {
    let mut observations = Vec::new();
    for reverse in [false, true] {
        let (mut w, deck, load) = sleeping_box_on_platform(reverse, 0.5);
        let before = w.body(load).unwrap().position;
        w.body_mut(deck).unwrap().velocity = Vec3::Y * 0.03;
        let mut asleep = 0;
        for _ in 0..300 {
            w.step(DT);
            asleep += u32::from(w.body(load).unwrap().is_sleeping);
        }
        let after = w.body(load).unwrap();
        let deck_travel = w.body(deck).unwrap().position.y + 0.5;
        observations.push((reverse, before, after.position, deck_travel, asleep));
    }
    println!("{observations:?}");
    for (reverse, before, after, deck_travel, asleep) in observations {
        assert!(
            deck_travel > 0.14 && (after.y - before.y - deck_travel).abs() < 0.02 && asleep == 0,
            "reverse={reverse}, lift moved {deck_travel}, load moved {}, asleep frames={asleep}",
            after.y - before.y
        );
    }
}
#[test]
fn slow_conveyor_keeps_load_awake_even_with_short_sleep_timer() {
    let (mut w, deck, load) = sleeping_box_on_platform(false, 0.01);
    let before = w.body(load).unwrap().position;
    w.body_mut(deck).unwrap().velocity = Vec3::X * 0.03;
    let mut asleep = 0;
    for _ in 0..300 {
        w.step(DT);
        asleep += u32::from(w.body(load).unwrap().is_sleeping);
    }
    let after = w.body(load).unwrap();
    println!(
        "conveyor dx={}, asleep frames={asleep}",
        after.position.x - before.x
    );
    assert!(
        after.position.x - before.x > 0.1 && asleep == 0,
        "load dx={}, asleep frames={asleep}",
        after.position.x - before.x
    );
}
#[test]
fn moving_sensor_does_not_wake_a_sleeping_solid_load() {
    let (mut w, _, load) = sleeping_box_on_platform(false, 0.5);
    let mut sensor = RigidBody::sensor_box(Vec3::Y * 0.2, Vec3::ONE);
    sensor.is_kinematic = true;
    sensor.velocity = Vec3::X * 0.03;
    let sensor = w.add_body(sensor);
    for _ in 0..60 {
        w.step(DT);
        assert!(
            w.trigger_overlaps()
                .iter()
                .any(|&(a, b)| (a, b) == (load.min(sensor), load.max(sensor)))
        );
        assert!(w.body(load).unwrap().is_sleeping);
    }
}

#[test]
fn load_replays_and_can_sleep_again_after_lift_stops() {
    let (mut w, deck, load) = sleeping_box_on_platform(false, 0.5);
    w.body_mut(deck).unwrap().velocity = Vec3::Y * 0.0001;
    let mut replay = w.clone();
    for _ in 0..90 {
        w.step(DT);
        replay.step(DT);
        assert_eq!(w.body(load), replay.body(load));
        assert_eq!(w.last_contacts(), replay.last_contacts());
        assert!(!w.body(load).unwrap().is_sleeping);
    }
    assert!(w.body(deck).unwrap().position.y > -0.5);
    w.body_mut(deck).unwrap().velocity = Vec3::ZERO;
    for _ in 0..180 {
        w.step(DT);
    }
    assert!(
        w.body(load).unwrap().is_sleeping,
        "load never slept after lift stopped"
    );
}

#[test]
fn slow_angular_kinematic_motion_also_wakes_and_moves_the_load() {
    let (mut w, deck, load) = sleeping_box_on_platform(false, 0.5);
    // Use an off-axis resting pose still on the same deck, where even
    // a small angular velocity creates a nonzero tangent surface velocity.
    w.body_mut(load).unwrap().position.x = 1.0;
    for _ in 0..30 {
        w.step(DT);
    }
    assert!(w.body(load).unwrap().is_sleeping);
    let before = w.body(load).unwrap().position;
    w.body_mut(deck).unwrap().angular_velocity = Vec3::Y * 0.03;
    for _ in 0..300 {
        w.step(DT);
        assert!(!w.body(load).unwrap().is_sleeping);
    }
    let after = w.body(load).unwrap();
    assert!(
        after.position.distance(before) > 0.08,
        "before={before:?}, after={after:?}"
    );
}

#[test]
fn driven_contact_wakes_joint_connected_dynamic_island() {
    let mut w = PhysicsWorld::default();
    let deck = w.add_body(RigidBody::kinematic_box(
        Vec3::new(-1., -0.5, 0.),
        Vec3::splat(0.5),
    ));
    w.add_body(RigidBody::static_box(
        Vec3::new(1., -0.5, 0.),
        Vec3::splat(0.5),
    ));
    let first = w.add_body(RigidBody::dynamic_box(
        Vec3::new(-1., 0.2, 0.),
        Vec3::splat(0.2),
        1.,
    ));
    let second = w.add_body(RigidBody::dynamic_box(
        Vec3::new(1., 0.2, 0.),
        Vec3::splat(0.2),
        1.,
    ));
    w.join_distance(
        first,
        second,
        Vec3::new(-1., 0.2, 0.),
        Vec3::new(1., 0.2, 0.),
    )
    .unwrap();
    for _ in 0..360 {
        w.step(DT);
    }
    assert!(w.body(first).unwrap().is_sleeping && w.body(second).unwrap().is_sleeping);
    w.body_mut(deck).unwrap().velocity = Vec3::Y * 0.03;
    for _ in 0..180 {
        w.step(DT);
        let a = w.body(first).unwrap();
        let b = w.body(second).unwrap();
        assert!(!a.is_sleeping && !b.is_sleeping);
        assert!((a.position.distance(b.position) - 2.).abs() < 0.02);
    }
}
