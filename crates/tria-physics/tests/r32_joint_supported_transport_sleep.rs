//! R32 guarded joint-only low-speed transport diagnostic.
//! No direct kinematic solid contact: a remote moving kinematic anchor holds
//! a dynamic platform via a ball joint. Compare its unjoined contacting load
//! with exactly the same insertion order and an explicitly awake load.
//! A fixture/control failure is inconclusive, not the expected drift red.
//! The corrected source also requires exact same-order awake response.
use tria_math::Vec3;
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;
const SPEED: f32 = 0.04;
const STEPS: usize = 1200;
const HALF_WIDTH: f32 = 1.5;
const RADIUS: f32 = 0.1;
const MAX_DRIFT: f32 = RADIUS * 0.2;

struct Fixture {
    world: PhysicsWorld,
    ids: [BodyId; 3],
    unrelated: BodyId,
    unrelated_before: RigidBody,
    initial_joint_offset: Vec3,
}

fn fixture(reverse: bool, speed: f32) -> Fixture {
    let mut w = PhysicsWorld::new(-Vec3::Y * 9.81);
    w.solver_iterations = 32;
    let mut anchor = RigidBody::kinematic_box(Vec3::new(0., -2., 0.), Vec3::splat(0.1));
    let mut platform = RigidBody::try_dynamic(
        Vec3::Y * 0.24,
        ColliderShape::Box {
            half_extents: Vec3::new(HALF_WIDTH, 0.25, 0.5),
        },
        1.,
    )
    .unwrap();
    let mut load =
        RigidBody::try_dynamic(Vec3::Y * 0.58, ColliderShape::Sphere { radius: RADIUS }, 1.)
            .unwrap();
    for body in [&mut anchor, &mut platform, &mut load] {
        body.velocity = Vec3::X * speed;
        body.linear_damping = 0.;
        body.angular_damping = 0.;
        body.inv_inertia_local = Vec3::ZERO;
        body.material.friction = 1.;
        body.material.restitution = 0.;
    }
    let bodies = [anchor, platform, load];
    let mut ids = [BodyId(0); 3];
    for n in 0..3 {
        let role = if reverse { 2 - n } else { n };
        ids[role] = w.add_body(bodies[role]);
    }
    // The remote anchor collider never touches either load. The ball joint
    // attaches at the platform center; zero inverse inertia locks rotation
    // and the represented initial joint offset is the same control in both worlds.
    w.join_ball(ids[0], ids[1], platform.position).unwrap();
    let initial_joint_offset = platform.position - anchor.position;

    w.add_body(RigidBody::static_box(
        Vec3::new(0., -0.25, 10.),
        Vec3::new(0.5, 0.25, 0.5),
    ));
    let mut resting = RigidBody::try_dynamic(
        Vec3::new(0., 0.09, 10.),
        ColliderShape::Sphere { radius: RADIUS },
        1.,
    )
    .unwrap();
    resting.is_sleeping = true;
    resting.sleep_timer = 1.;
    let unrelated = w.add_body(resting);
    let unrelated_before = *w.body(unrelated).unwrap();

    assert_eq!(w.sleep_linear_threshold, 0.08);
    assert_eq!(w.sleep_time_threshold, 0.5);
    Fixture {
        world: w,
        ids,
        unrelated,
        unrelated_before,
        initial_joint_offset,
    }
}

fn has_contact(w: &PhysicsWorld, a: BodyId, b: BodyId) -> bool {
    w.last_contacts()
        .iter()
        .any(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
}

fn relative_x(w: &PhysicsWorld, middle: BodyId, load: BodyId) -> f32 {
    w.body(load).unwrap().position.x - w.body(middle).unwrap().position.x
}

fn joint_error(w: &PhysicsWorld, f: &Fixture) -> f32 {
    let [anchor, middle, _] = f.ids;
    (w.body(middle).unwrap().position - w.body(anchor).unwrap().position - f.initial_joint_offset)
        .length()
}

// Guard the exact supported contact topology, bounded joint tracking and
// unrelated dormant control before any behavioral assertion is interpreted.
fn guard_world(w: &PhysicsWorld, f: &Fixture, step: usize) -> f32 {
    let [anchor, middle, load] = f.ids;
    assert_eq!(
        *w.body(f.unrelated).unwrap(),
        f.unrelated_before,
        "R32 GUARD: unrelated resting body changed at {step}"
    );
    for id in f.ids {
        let body = w.body(id).unwrap();
        assert!(
            body.position.is_finite()
                && body.velocity.is_finite()
                && body.angular_velocity.is_finite()
                && [
                    body.rotation.w,
                    body.rotation.x,
                    body.rotation.y,
                    body.rotation.z,
                ]
                .into_iter()
                .all(f32::is_finite),
            "R32 GUARD: nonfinite body at {step}"
        );
    }
    assert!(
        !has_contact(w, anchor, middle) && !has_contact(w, anchor, load),
        "R32 GUARD: acquired an anchor manifold at {step}"
    );
    assert!(
        has_contact(w, middle, load),
        "R32 GUARD: lost the only actual solid support at {step}"
    );
    assert_eq!(
        w.last_contacts().len(),
        1,
        "R32 GUARD: unexpected manifold topology at {step}"
    );
    assert!(
        w.last_contacts().iter().all(|c| c.normal.y.abs() > 0.99999
            && c.normal.x.abs() < 1e-6
            && c.normal.z.abs() < 1e-6),
        "R32 GUARD: lost flat support normals at {step}"
    );
    assert!(
        relative_x(w, middle, load).abs() < HALF_WIDTH - RADIUS,
        "R32 GUARD: left platform face before comparison at {step}"
    );
    let error = joint_error(w, f);
    assert!(
        error.is_finite() && error < 0.01,
        "R32 GUARD: joint tracking error {error} at {step}"
    );
    assert!(
        !w.body(middle).unwrap().is_sleeping,
        "R32 GUARD: moving explicit joint load slept at {step}"
    );
    error
}

fn stop_guard(mut w: PhysicsWorld, f: &Fixture) {
    let [anchor, middle, load] = f.ids;
    let b = w.body_mut(anchor).unwrap();
    b.velocity = Vec3::ZERO;
    b.wake();
    for _ in 0..300 {
        w.step(DT);
        assert_eq!(
            *w.body(f.unrelated).unwrap(),
            f.unrelated_before,
            "R32 GUARD: unrelated sleeper woke after driver stopped"
        );
    }
    assert!(
        w.body(middle).unwrap().is_sleeping && w.body(load).unwrap().is_sleeping,
        "R32 GUARD: stopped support did not return both loads to ordinary sleep"
    );
}

#[test]
fn remote_joint_supported_transport_matches_same_order_awake_control() {
    let mut failures = Vec::new();
    let mut non_exact = Vec::new();
    for reverse in [false, true] {
        for direction in [-1., 1.] {
            let f = fixture(reverse, SPEED * direction);
            let [anchor, middle, load] = f.ids;
            let mut actual = f.world.clone();
            let mut manual = f.world.clone();
            let initial_anchor_x = actual.body(anchor).unwrap().position.x;
            let initial_relative_x = relative_x(&actual, middle, load);
            let mut dormant_steps = 0;
            let mut first_dormant = None;
            let mut exact_response = true;
            let mut actual_max_joint_error = 0.0_f32;
            let mut manual_max_joint_error = 0.0_f32;
            for step in 0..STEPS {
                let before = *actual.body(load).unwrap();
                let manual_before = manual.body(load).unwrap().position.x;
                if before.is_sleeping {
                    dormant_steps += 1;
                    if first_dormant.is_none() {
                        first_dormant = Some(step);
                    }
                }
                manual.body_mut(load).unwrap().wake();
                actual.step(DT);
                manual.step(DT);
                actual_max_joint_error = actual_max_joint_error.max(guard_world(&actual, &f, step));
                manual_max_joint_error = manual_max_joint_error.max(guard_world(&manual, &f, step));
                assert!(
                    !manual.body(load).unwrap().is_sleeping,
                    "R32 GUARD: explicitly awake load slept at {step}"
                );
                exact_response &= actual.last_contacts() == manual.last_contacts()
                    && f.ids.iter().all(|&id| {
                        let a = actual.body(id).unwrap();
                        let b = manual.body(id).unwrap();
                        a.position == b.position
                            && a.velocity == b.velocity
                            && a.rotation == b.rotation
                            && a.angular_velocity == b.angular_velocity
                            && a.is_sleeping == b.is_sleeping
                    });
                if step < 20 {
                    assert_eq!(
                        actual.last_contacts(),
                        manual.last_contacts(),
                        "R32 GUARD: early contact inequality"
                    );
                    for id in f.ids {
                        let a = actual.body(id).unwrap();
                        let b = manual.body(id).unwrap();
                        assert_eq!(a.position, b.position, "R32 GUARD: early pose inequality");
                        assert_eq!(
                            a.velocity, b.velocity,
                            "R32 GUARD: early velocity inequality"
                        );
                        assert_eq!(
                            a.rotation, b.rotation,
                            "R32 GUARD: early rotation inequality"
                        );
                        assert_eq!(
                            a.angular_velocity, b.angular_velocity,
                            "R32 GUARD: early angular velocity inequality"
                        );
                    }
                }
                if first_dormant.is_some_and(|first| step - first <= 1) {
                    let after = actual.body(load).unwrap();
                    println!(
                        "R32 joint transition reverse={reverse} direction={direction} step={step} before_sleep={} after_sleep={} actual_dx={} manual_dx={} before_vx={} after_vx={}",
                        before.is_sleeping,
                        after.is_sleeping,
                        after.position.x - before.position.x,
                        manual.body(load).unwrap().position.x - manual_before,
                        before.velocity.x,
                        after.velocity.x,
                    );
                }
                if (step + 1) % 120 == 0 {
                    println!(
                        "R32 joint transport reverse={reverse} direction={direction} step={} dormant_steps={dormant_steps} actual_rel_x={} manual_rel_x={} actual_vx={} manual_vx={}",
                        step + 1,
                        relative_x(&actual, middle, load) - initial_relative_x,
                        relative_x(&manual, middle, load) - initial_relative_x,
                        actual.body(load).unwrap().velocity.x,
                        manual.body(load).unwrap().velocity.x,
                    );
                }
            }
            for w in [&actual, &manual] {
                let traveled = (w.body(anchor).unwrap().position.x - initial_anchor_x) * direction;
                assert!(
                    (traveled - SPEED * DT * STEPS as f32).abs() < 0.01,
                    "R32 GUARD: commanded anchor travel incorrect: {traveled}"
                );
            }
            let actual_slip = relative_x(&actual, middle, load) - initial_relative_x;
            let manual_slip = relative_x(&manual, middle, load) - initial_relative_x;
            assert!(
                manual_slip.abs() < 0.002,
                "R32 GUARD: awake reference did not maintain no-slip motion"
            );
            let difference = (actual_slip - manual_slip).abs();
            println!(
                "R32 joint transport summary reverse={reverse} direction={direction} dormant_steps={dormant_steps} actual_slip={actual_slip} manual_slip={manual_slip} difference={difference} actual_max_joint_error={actual_max_joint_error} manual_max_joint_error={manual_max_joint_error}"
            );
            println!(
                "R32 joint exact response reverse={reverse} direction={direction}: equal={exact_response} dormant_steps={dormant_steps}"
            );
            stop_guard(actual, &f);
            println!(
                "R32 joint stopped reverse={reverse} direction={direction}: slept=true unrelated_unchanged=true"
            );
            // All comparisons and stopped controls finish before the only
            // drift assertion. Never classify a fixture failure as drift.
            if difference > MAX_DRIFT {
                failures.push((reverse, direction, dormant_steps, actual_slip, manual_slip));
            }
            if !exact_response || dormant_steps != 0 || difference != 0. {
                non_exact.push((
                    reverse,
                    direction,
                    exact_response,
                    dormant_steps,
                    difference,
                ));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R32 guard-valid joint-only transport drift above 20% of load radius: {failures:?}"
    );
    assert!(
        non_exact.is_empty(),
        "R32 corrected joint-only transport differs from the awake oracle: {non_exact:?}"
    );
}

#[test]
fn stationary_and_nonsticking_joint_supported_loads_keep_ordinary_sleep() {
    for reverse in [false, true] {
        let stationary = fixture(reverse, 0.);
        stop_guard(stationary.world.clone(), &stationary);
        println!("R32 stationary joint support reverse={reverse}: slept=true");

        for sliding in [false, true] {
            let f = fixture(reverse, SPEED);
            let mut w = f.world.clone();
            let [_, middle, load] = f.ids;
            let body = w.body_mut(load).unwrap();
            body.material.friction = if sliding { 1e-8 } else { 0. };
            body.velocity = if sliding {
                Vec3::X * (SPEED * 0.5)
            } else {
                Vec3::ZERO
            };
            let mut slept = false;
            for step in 0..120 {
                w.step(DT);
                guard_world(&w, &f, step);
                let b = w.body(load).unwrap();
                if step < 20 {
                    assert!(
                        (w.body(middle).unwrap().velocity.x - b.velocity.x).abs() > 0.005,
                        "R32 GUARD: expected nonsticking tangential velocity difference"
                    );
                }
                if !sliding {
                    assert_eq!(b.position.x, 0., "R32 GUARD: frictionless load advanced");
                    assert_eq!(b.velocity.x, 0., "R32 GUARD: frictionless load accelerated");
                }
                slept |= b.is_sleeping;
            }
            assert!(
                slept,
                "R32 GUARD: nonsticking load never reached ordinary sleep"
            );
            println!(
                "R32 nonsticking joint support reverse={reverse} sliding={sliding}: slept={slept}"
            );
        }
    }
}
