//! R7 evidence-only reproduction of the Coulomb impulse bound.
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

fn impact(angle: f32, turn: Quat, locked: bool, speed: f32, mu: f32) -> (Vec3, Vec3, f32) {
    let rotate = |v| turn.rotate_vec3(v).unwrap();
    let normal = rotate(Vec3::Y);
    let tangent = rotate(Vec3::new(angle.cos(), 0., angle.sin()));
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mut plane = RigidBody::static_plane(normal, 0.);
    plane.material.restitution = 0.;
    plane.material.friction = mu;
    w.add_body(plane);
    let mut body = RigidBody::dynamic_sphere(normal * 0.5, 0.5, 1.);
    body.velocity = tangent * speed - normal;
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    body.material.restitution = 0.;
    body.material.friction = mu;
    if locked {
        body.inv_inertia_local = Vec3::ZERO;
    }
    let before = body.velocity;
    let ball = w.add_body(body);
    w.step(1. / 60.);
    assert_eq!(w.last_contacts().len(), 1);
    let body = w.body(ball).unwrap();
    let impulse = (body.velocity - before) / body.inv_mass;
    let jn = impulse.dot(normal);
    let jt = impulse - normal * jn;
    (jt, tangent, jn)
}
#[test]
fn kinetic_friction_impulse_obeys_circular_coulomb_bound() {
    let turns = [
        Quat::IDENTITY,
        Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.67).unwrap(),
    ];
    let mut samples = Vec::new();
    for turn in turns {
        for locked in [false, true] {
            for i in 0..8 {
                let angle = i as f32 * std::f32::consts::FRAC_PI_4;
                let (jt, tangent, jn) = impact(angle, turn, locked, 10., 0.5);
                samples.push((turn, locked, i, jt.length(), jn, jt.dot(tangent)));
            }
        }
    }
    let range = samples
        .iter()
        .map(|s| s.3)
        .fold((f32::INFINITY, f32::NEG_INFINITY), |(lo, hi), value| {
            (lo.min(value), hi.max(value))
        });
    println!(
        "friction impulse range across {} impacts: {:?}",
        samples.len(),
        range
    );
    for (turn, locked, i, len, jn, dot) in samples {
        assert!((jn - 1.).abs() < 1e-5, "normal impulse {jn}");
        assert!(
            (len - 0.5 * jn).abs() < 2e-5 && (dot + len).abs() < 2e-5,
            "turn={turn:?}, locked={locked}, angle step {i}: tangential impulse {len}, normal {jn}, tangential projection {dot}"
        );
    }
}
#[test]
fn axis_aligned_and_frictionless_baseline_controls() {
    let (jt, tangent, jn) = impact(0., Quat::IDENTITY, false, 10., 0.5);
    assert!((jt.length() - 0.5 * jn).abs() < 1e-5);
    assert!((jt.dot(tangent) + jt.length()).abs() < 1e-5);
    let (jt, _, jn) = impact(0.7, Quat::IDENTITY, false, 10., 0.);
    assert!((jn - 1.).abs() < 1e-5 && jt.length() < 1e-6);
}

#[test]
fn small_slip_sticks_without_using_full_friction_allowance() {
    for angle in [0., 0.3, 0.78, 1.5] {
        let (jt, tangent, jn) = impact(angle, Quat::IDENTITY, true, 0.08, 0.5);
        assert!((jn - 1.).abs() < 1e-5);
        assert!(jt.distance(-tangent * 0.08) < 1e-5, "{jt:?}");
        assert!(jt.length() < 0.5 * jn);
    }
}

#[test]
fn free_rotating_sphere_loses_energy_and_replays_bitwise() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mut ground = RigidBody::static_plane(Vec3::Y, 0.);
    ground.material.friction = 0.6;
    ground.material.restitution = 0.;
    w.add_body(ground);
    let mut ball = RigidBody::dynamic_sphere(Vec3::Y * 0.5, 0.5, 1.);
    ball.material.friction = 0.6;
    ball.material.restitution = 0.;
    ball.linear_damping = 0.;
    ball.angular_damping = 0.;
    ball.velocity = Vec3::new(3., -1., 2.);
    ball.angular_velocity = Vec3::new(-3., 0.5, 7.);
    let id = w.add_body(ball);
    let energy = |b: &RigidBody| {
        0.5 * b.velocity.length_squared() + 0.05 * b.angular_velocity.length_squared()
    };
    let initial = energy(&ball);
    let mut replay = w.clone();
    let mut previous = initial;
    for _ in 0..120 {
        w.step(1. / 120.);
        replay.step(1. / 120.);
        let ball = w.body(id).unwrap();
        assert!(energy(ball) <= previous + 1e-5, "energy grew: {:?}", ball);
        previous = energy(ball);
        assert_eq!(ball, replay.body(id).unwrap());
        assert_eq!(w.last_contacts(), replay.last_contacts());
    }
    assert!(energy(w.body(id).unwrap()) < initial - 0.1);
}

#[test]
fn diagonal_kinematic_conveyor_transfers_no_more_than_coulomb_limit() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let direction = Vec3::new(1., 0., 1.).try_normalize().unwrap();
    let mut platform = RigidBody::kinematic_box(Vec3::new(0., -0.5, 0.), Vec3::new(50., 0.5, 50.));
    platform.velocity = direction * 10.;
    platform.material.friction = 0.5;
    platform.material.restitution = 0.;
    w.add_body(platform);
    let mut ball = RigidBody::dynamic_sphere(Vec3::Y * 0.5, 0.5, 1.);
    ball.velocity = -Vec3::Y;
    ball.linear_damping = 0.;
    ball.angular_damping = 0.;
    ball.material.friction = 0.5;
    ball.material.restitution = 0.;
    let id = w.add_body(ball);
    w.step(1. / 60.);
    assert_eq!(w.last_contacts().len(), 1);
    let b = w.body(id).unwrap();
    let jn = b.velocity.y + 1.;
    let jt = Vec3::new(b.velocity.x, 0., b.velocity.z);
    assert!(jt.distance(direction * (0.5 * jn)) < 1e-5, "{b:?}");
    assert!(b.angular_velocity.length() > 0.1);
}
