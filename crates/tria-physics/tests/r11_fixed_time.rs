//! R11 represented fixed-step time conservation.
use tria_math::Vec3;
use tria_physics::{PhysicsWorld, RigidBody};
#[test]
fn fixed_timestep_does_not_invent_steps_below_absolute_epsilon() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.1, 1.);
    body.velocity = Vec3::X;
    body.linear_damping = 0.;
    let id = w.add_body(body);
    let count = w.step_fixed(1e-10, 1e-8, 8);
    println!(
        "steps={count}, accumulator={}, position={:?}",
        w.accumulator(),
        w.body(id).unwrap().position
    );
    assert_eq!(count, 0);
    assert_eq!(w.accumulator(), 1e-10);
    assert_eq!(w.body(id).unwrap().position, Vec3::ZERO);
}

#[test]
fn fixed_accumulator_matches_exact_represented_frame_time_oracle() {
    for fixed in [1e-10_f32, 1e-8, 1e-4, 1. / 120., 0.1, 1e10] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut reference = 0.0_f64;
        let timestep = f64::from(fixed);
        let cap = 7;
        let mut steps = 0;
        for i in 0..300 {
            let fraction = [0.125, 0.25, 0.5, 1.5, 2.25, 15.0, 0.03125][i % 7];
            let frame = fixed * fraction;
            reference = (reference + f64::from(frame)).min(timestep * cap as f64);
            let count = (0..cap)
                .take_while(|_| {
                    if reference >= timestep {
                        reference -= timestep;
                        true
                    } else {
                        false
                    }
                })
                .count();
            let actual = w.step_fixed(frame, fixed, cap);
            assert_eq!(actual, count, "fixed={fixed}, frame={frame}, step {i}");
            assert_eq!(
                w.accumulator(),
                reference as f32,
                "fixed {fixed}, frame {frame}"
            );
            steps += actual;
        }
        assert!(steps > 0);
        let held = w.accumulator();
        for (frame, dt, n) in [
            (f32::NAN, fixed, 7),
            (fixed, 0., 7),
            (fixed, fixed, 0),
            (-1., fixed, 7),
        ] {
            assert_eq!(w.step_fixed(frame, dt, n), 0);
            assert_eq!(w.accumulator(), held);
        }
    }
}

#[test]
fn ordinary_fixed_steps_match_direct_steps_bitwise() {
    let mut a = PhysicsWorld::default();
    let mut body = RigidBody::dynamic_sphere(Vec3::Y, 0.1, 1.);
    body.velocity = Vec3::new(1., 0.2, 0.3);
    body.linear_damping = 0.;
    let id = a.add_body(body);
    let mut direct = a.clone();
    for _ in 0..240 {
        assert_eq!(a.step_fixed(1. / 60., 1. / 120., 4), 2);
        for _ in 0..2 {
            direct.step(1. / 120.);
        }
        assert_eq!(a.body(id), direct.body(id));
        assert_eq!(a.last_contacts(), direct.last_contacts());
        assert_eq!(a.accumulator(), 0.);
    }
}
