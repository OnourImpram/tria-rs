//! R31 low-speed indirect support regression; actual red recorded in both profiles.
//! One moving kinematic flat support, one directly driven dynamic box, one
//! upper dynamic sphere moving with it. No expected permanent-awake rule;
//! compare actual accumulated relative translation with an explicitly awake
//! same-order control while exact flat solid contacts persist.
use tria_math::Vec3;
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;
const SPEED: f32 = 0.04;
const STEPS: usize = 3600;

fn fixture(reverse: bool) -> (PhysicsWorld, [BodyId; 3]) {
    let mut w = PhysicsWorld::new(-Vec3::Y * 9.81);
    // Lock rotation so all flat-face normal impulses are exactly vertical;
    // use extra iterations to remove ordinary friction-convergence noise.
    w.solver_iterations = 32;
    let mut platform =
        RigidBody::kinematic_box(Vec3::new(0., -0.25, 0.), Vec3::new(1.5, 0.25, 1.5));
    let mut middle = RigidBody::try_dynamic(
        Vec3::Y * 0.24,
        ColliderShape::Box {
            half_extents: Vec3::new(0.5, 0.25, 0.5),
        },
        1.,
    )
    .unwrap();
    let mut load =
        RigidBody::try_dynamic(Vec3::Y * 0.58, ColliderShape::Sphere { radius: 0.1 }, 1.).unwrap();
    for b in [&mut platform, &mut middle, &mut load] {
        b.velocity = Vec3::X * SPEED;
        b.linear_damping = 0.;
        b.angular_damping = 0.;
        b.inv_inertia_local = Vec3::ZERO;
        b.material.friction = 1.;
        b.material.restitution = 0.;
    }
    let bodies = [platform, middle, load];
    let mut ids = [BodyId(0); 3];
    for n in 0..3 {
        let role = if reverse { 2 - n } else { n };
        ids[role] = w.add_body(bodies[role]);
    }
    assert_eq!(w.sleep_linear_threshold, 0.08);
    assert_eq!(w.sleep_time_threshold, 0.5);
    (w, ids)
}

fn has_contact(w: &PhysicsWorld, a: BodyId, b: BodyId) -> bool {
    w.last_contacts()
        .iter()
        .any(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
}

fn relative_x(w: &PhysicsWorld, middle: BodyId, load: BodyId) -> f32 {
    w.body(load).unwrap().position.x - w.body(middle).unwrap().position.x
}

fn flat_chain(w: &PhysicsWorld, ids: [BodyId; 3], step: usize) {
    let [platform, middle, load] = ids;
    assert!(
        has_contact(w, platform, middle),
        "fixture lost driven contact at {step}"
    );
    assert!(
        has_contact(w, middle, load),
        "fixture lost indirect contact at {step}"
    );
    assert!(
        !has_contact(w, platform, load),
        "fixture acquired direct load contact at {step}"
    );
    assert!(
        w.last_contacts().iter().all(|c| c.normal.y.abs() > 0.99999
            && c.normal.x.abs() < 1e-6
            && c.normal.z.abs() < 1e-6),
        "fixture lost flat normals at {step}"
    );
    for id in ids {
        let b = w.body(id).unwrap();
        assert!(b.position.is_finite() && b.velocity.is_finite() && b.angular_velocity.is_finite());
    }
}

#[test]
fn low_speed_indirect_transport_does_not_accumulate_sleep_induced_tangential_slip() {
    let mut failures = Vec::new();
    for reverse in [false, true] {
        let (mut w, ids) = fixture(reverse);
        let [platform, middle, load] = ids;
        let initial = w.clone();
        let mut manual = w.clone();
        let mut skipped_advances = 0;
        let mut first_skip = None;
        for step in 0..STEPS {
            let before = *w.body(load).unwrap();
            let manual_before = manual.body(load).unwrap().position.x;
            if before.is_sleeping {
                skipped_advances += 1;
                if first_skip.is_none() {
                    first_skip = Some(step);
                }
            }
            manual.body_mut(load).unwrap().wake();
            w.step(DT);
            manual.step(DT);
            flat_chain(&w, ids, step);
            flat_chain(&manual, ids, step);
            if first_skip.is_some_and(|first| step - first <= 1) {
                let after = w.body(load).unwrap();
                let manual_after = manual.body(load).unwrap();
                println!(
                    "R31 transition reverse={reverse} step={step} before_sleep={} after_sleep={} actual_dx={} manual_dx={} before_vx={} after_vx={}",
                    before.is_sleeping,
                    after.is_sleeping,
                    after.position.x - before.position.x,
                    manual_after.position.x - manual_before,
                    before.velocity.x,
                    after.velocity.x,
                );
            }
            assert!(!w.body(middle).unwrap().is_sleeping);
            assert!(!manual.body(load).unwrap().is_sleeping);
            if step < 20 {
                assert_eq!(w.last_contacts(), manual.last_contacts());
                for id in ids {
                    let a = w.body(id).unwrap();
                    let b = manual.body(id).unwrap();
                    assert_eq!(a.position, b.position);
                    assert_eq!(a.velocity, b.velocity);
                }
            }
            if (step + 1) % 600 == 0 {
                println!(
                    "R31 transport reverse={reverse} step={} skipped_advances={skipped_advances} actual_rel_x={} manual_rel_x={} actual_vx={} manual_vx={}",
                    step + 1,
                    relative_x(&w, middle, load),
                    relative_x(&manual, middle, load),
                    w.body(load).unwrap().velocity.x,
                    manual.body(load).unwrap().velocity.x,
                );
            }
        }
        let actual_slip = relative_x(&w, middle, load);
        let manual_slip = relative_x(&manual, middle, load);
        assert!(
            manual_slip.abs() < 0.002,
            "awake control did not maintain the flat no-slip case"
        );
        let difference = (actual_slip - manual_slip).abs();
        println!(
            "R31 transport summary reverse={reverse}: skipped_advances={skipped_advances} actual_slip={actual_slip} manual_slip={manual_slip} difference={difference}"
        );
        if difference > 0.02 {
            failures.push((reverse, skipped_advances, actual_slip, manual_slip));
        }

        // Driving ceases: both dynamic loads may eventually sleep. The
        // regression is a long-horizon translation mismatch, not an
        // expectation that low-speed contact peers are awake forever.
        let mut stopped = w.clone();
        stopped.body_mut(platform).unwrap().velocity = Vec3::ZERO;
        for _ in 0..300 {
            stopped.step(DT);
        }
        assert!(stopped.body(middle).unwrap().is_sleeping);
        assert!(stopped.body(load).unwrap().is_sleeping);

        // Actual separation from driven contact: explicitly place the upper
        // load on a distant immovable support, waking the edited body as
        // required by body_mut's contract. The kinematic base is still moving.
        let support = w.add_body(RigidBody::static_box(
            Vec3::new(0., -0.25, 10.),
            Vec3::new(0.5, 0.25, 0.5),
        ));
        {
            let b = w.body_mut(load).unwrap();
            b.position = Vec3::new(0., 0.09, 10.);
            b.velocity = Vec3::ZERO;
            b.angular_velocity = Vec3::ZERO;
            b.wake();
        }
        for _ in 0..300 {
            w.step(DT);
            assert!(!has_contact(&w, middle, load));
            assert!(!has_contact(&w, platform, load));
        }
        assert!(w.body(load).unwrap().is_sleeping);
        let separated = *w.body(load).unwrap();
        for _ in 0..120 {
            w.step(DT);
            assert_eq!(*w.body(load).unwrap(), separated);
            assert!(!has_contact(&w, middle, load));
            assert!(!has_contact(&w, platform, load));
            assert!(!has_contact(&w, support, load)); // expected dormant-fixed omission
        }

        // Held pair is intentionally not a contact edge. An explicit dynamic
        // joint to the directly driven middle uses the existing joint wake
        // path instead; no new spatial manifold and no indirect sleep drift.
        let mut held = initial;
        held.join_ball(middle, load, Vec3::Y * 0.49).unwrap();
        let mut held_manual = held.clone();
        for step in 0..120 {
            held_manual.body_mut(load).unwrap().wake();
            held.step(DT);
            held_manual.step(DT);
            assert!(
                has_contact(&held, platform, middle),
                "held fixture lost driver contact at {step}"
            );
            assert!(!has_contact(&held, middle, load));
            assert!(!held.body(load).unwrap().is_sleeping);
            assert_eq!(held.body(load).unwrap().sleep_timer, 0.);
            assert_eq!(held.last_contacts(), held_manual.last_contacts());
            for id in ids {
                assert_eq!(held.body(id), held_manual.body(id));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R31 persistent tangential drift above 20% of load radius: {failures:?}"
    );
}

/// Only genuine co-moving friction contacts are protected by the transport
/// sleep rule. A frictionless or persistently sliding connected load may
/// still sleep under the ordinary threshold, then wake under R30's existing
/// actual drive closure. This is not a permanent-awake contact-island rule.
#[test]
fn frictionless_and_sliding_indirect_loads_keep_ordinary_sleep() {
    for reverse in [false, true] {
        for sliding in [false, true] {
            let (mut w, ids) = fixture(reverse);
            let [_, middle, load] = ids;
            let initial_speed = if sliding { SPEED * 0.5 } else { 0. };
            let b = w.body_mut(load).unwrap();
            b.material.friction = if sliding { 1e-8 } else { 0. };
            b.velocity = Vec3::X * initial_speed;
            let mut slept = false;
            for step in 0..120 {
                w.step(DT);
                flat_chain(&w, ids, step);
                assert!(!w.body(middle).unwrap().is_sleeping);
                let b = w.body(load).unwrap();
                if step < 20 {
                    assert!((w.body(middle).unwrap().velocity.x - b.velocity.x).abs() > 0.005);
                }
                if !sliding {
                    assert_eq!(b.position.x, 0.);
                    assert_eq!(b.velocity.x, 0.);
                }
                slept |= b.is_sleeping;
            }
            println!("R31 ordinary sleep reverse={reverse} sliding={sliding}: slept={slept}");
            assert!(slept, "non-co-moving load never reached ordinary sleep");
        }
    }
}

/// The transport protection also admits a load that starts with relative
/// slip but actually settles into co-motion before reaching the rest limit.
#[test]
fn frictional_transport_recovers_initial_slip_without_periodic_sleep() {
    for reverse in [false, true] {
        for direction in [-1., 1.] {
            for iterations in [10, 32] {
                let (mut w, ids) = fixture(reverse);
                w.solver_iterations = iterations;
                let [platform, middle, load] = ids;
                for id in [platform, middle] {
                    w.body_mut(id).unwrap().velocity = Vec3::X * (SPEED * direction);
                }
                w.body_mut(load).unwrap().velocity = Vec3::ZERO;
                let mut manual = w.clone();
                for step in 0..600 {
                    manual.body_mut(load).unwrap().wake();
                    w.step(DT);
                    manual.step(DT);
                    flat_chain(&w, ids, step);
                    flat_chain(&manual, ids, step);
                    assert_eq!(w.last_contacts(), manual.last_contacts());
                    for id in ids {
                        let a = w.body(id).unwrap();
                        let b = manual.body(id).unwrap();
                        assert_eq!(a.position, b.position);
                        assert_eq!(a.velocity, b.velocity);
                        assert_eq!(a.rotation, b.rotation);
                        assert_eq!(a.angular_velocity, b.angular_velocity);
                        assert_eq!(a.is_sleeping, b.is_sleeping);
                    }
                }
                println!(
                    "R31 initial slip reverse={reverse} direction={direction} iterations={iterations}: exact awake response"
                );
            }
        }
    }
}
