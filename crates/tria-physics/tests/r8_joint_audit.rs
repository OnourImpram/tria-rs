//! Isolated R8 joint solve numerical/frame scale reproductions.
use tria_math::Vec3;
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn single_ball_joint_holds_across_finite_mass_scales() {
    let mut outputs = Vec::new();
    for mass in [1e-18, 1e-12, 1., 1e12, 1e18] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let hook = w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
        let mut bob = RigidBody::dynamic_sphere(Vec3::X, 0.1, mass);
        bob.linear_damping = 0.;
        bob.angular_damping = 0.;
        bob.velocity = Vec3::new(1., 0.5, -0.25);
        let id = w.add_body(bob);
        w.join_ball(hook, id, Vec3::X).unwrap();
        w.step(1. / 60.);
        let b = w.body(id).unwrap();
        outputs.push((mass, b.position, b.velocity));
    }
    println!("{outputs:?}");
    for (mass, pos, vel) in outputs {
        assert!(
            pos.distance(Vec3::X) < 1e-5 && vel.length() < 1e-5,
            "mass={mass}: position={pos:?}, velocity={vel:?}"
        );
    }
}
#[test]
fn hinge_with_rank_deficient_inertia_removes_the_solvable_spin() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let a = w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
    let mut body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.2, 1.);
    body.inv_inertia_local = Vec3::X;
    body.angular_velocity = Vec3::X;
    body.angular_damping = 0.;
    let b = w.add_body(body);
    w.join_hinge(a, b, Vec3::ZERO, Vec3::Y).unwrap();
    for _ in 0..60 {
        w.step(1. / 60.);
    }
    let bob = w.body(b).unwrap();
    let axis = bob.rotation.rotate_vec3(Vec3::Y).unwrap();
    println!("axis={axis:?}, spin={:?}", bob.angular_velocity);
    assert!(
        axis.distance(Vec3::Y) < 1e-4 && bob.angular_velocity.length() < 1e-4,
        "forbidden but solvable spin survived: {bob:?}"
    );
}

#[test]
fn hinge_world_axis_is_not_translated_as_a_point() {
    let at = Vec3::new(100_000_000., 0., 0.);
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let a = w.add_body(RigidBody::static_sphere(at, 0.1));
    let b = w.add_body(RigidBody::dynamic_sphere(at + Vec3::Y, 0.1, 1.));
    let result = w.join_hinge(a, b, at, Vec3::X);
    assert!(
        result.is_ok(),
        "representable anchor and unit axis rejected: {result:?}"
    );
}

#[test]
fn scalar_distance_joint_keeps_length_for_extreme_finite_masses_and_replays() {
    for mass in [1e-18, 1., 1e18] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.sleep_enabled = false;
        let anchor = w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.05));
        let mut body = RigidBody::dynamic_sphere(Vec3::X, 0.1, mass);
        body.linear_damping = 0.;
        body.angular_damping = 0.;
        body.velocity = Vec3::new(1., 0.5, -0.25);
        let id = w.add_body(body);
        w.join_distance(anchor, id, Vec3::ZERO, Vec3::X).unwrap();
        let mut replay = w.clone();
        for _ in 0..60 {
            w.step(1. / 60.);
            replay.step(1. / 60.);
            let b = w.body(id).unwrap();
            assert!(
                (b.position.length() - 1.).abs() < 1e-4,
                "mass={mass}: {b:?}"
            );
            assert!(b.velocity.is_finite() && b.position.is_finite());
            assert_eq!(b, replay.body(id).unwrap());
        }
        assert!(
            w.body(id).unwrap().velocity.length() > 0.4,
            "tangent spin suppressed"
        );
    }
}

#[test]
fn hinge_keeps_its_free_axis_but_corrects_rank_one_rotated_inertia() {
    use tria_math::Quat;
    let turn = Quat::from_axis_angle(Vec3::Y, 0.63).unwrap();
    for free in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.sleep_enabled = false;
        let a = w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
        let mut b = RigidBody::dynamic_sphere(Vec3::ZERO, 0.2, 1.);
        b.rotation = turn;
        let permitted = if free { Vec3::Y } else { Vec3::X };
        b.inv_inertia_local = permitted;
        b.angular_velocity = turn.rotate_vec3(permitted).unwrap();
        b.angular_damping = 0.;
        let id = w.add_body(b);
        w.join_hinge(a, id, Vec3::ZERO, Vec3::Y).unwrap();
        for _ in 0..60 {
            w.step(1. / 60.);
        }
        let result = w.body(id).unwrap();
        assert!(
            result
                .rotation
                .rotate_vec3(Vec3::Y)
                .unwrap()
                .distance(Vec3::Y)
                < 1e-4
        );
        if free {
            assert!(
                result.angular_velocity.distance(Vec3::Y) < 1e-4,
                "{result:?}"
            );
        } else {
            assert!(result.angular_velocity.length() < 1e-4, "{result:?}");
        }
    }
}

#[test]
fn hinge_direction_is_scale_independent_and_invalid_axes_are_rejected() {
    use tria_math::Quat;
    use tria_physics::{JointError, JointKind};
    let at = Vec3::new(100_000_000., 0., 0.);
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    for magnitude in [1e-30, 1., 1e30] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let a = w.add_body(RigidBody::static_sphere(at, 0.1));
        let mut b = RigidBody::dynamic_sphere(at + Vec3::Y, 0.1, 1.);
        b.rotation = turn;
        let b = w.add_body(b);
        let id = w.join_hinge(a, b, at, Vec3::X * magnitude).unwrap();
        let JointKind::Hinge { axis_a, axis_b, .. } = w.joint(id).unwrap().kind else {
            panic!("hinge")
        };
        assert!(axis_a.distance(Vec3::X) < 1e-5);
        assert!(turn.rotate_vec3(axis_b).unwrap().distance(Vec3::X) < 1e-5);
        assert_eq!(
            w.join_hinge(a, b, at, Vec3::ZERO),
            Err(JointError::InvalidFrame)
        );
        assert_eq!(
            w.join_hinge(a, b, at, Vec3::new(f32::NAN, 0., 0.)),
            Err(JointError::InvalidFrame)
        );
    }
}
