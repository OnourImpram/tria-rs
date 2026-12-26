//! Ordinary public off-center impulse behavior, with exact retained words.
mod r73_impulse_support;
use r73_impulse_support::{arm_body, row, sleeping};
use tria_math::{Quat, Vec3};
use tria_physics::{ColliderShape, RigidBody};

#[test]
fn r73_prior_ordinary_and_rotated_bit_exact_impulses() {
    let mut ordinary = arm_body(Vec3::new(8.0, -4.0, 2.0));
    ordinary.velocity = Vec3::new(1.0, 2.0, -1.0);
    ordinary.angular_velocity = Vec3::new(0.25, 0.5, -0.25);
    ordinary.is_sleeping = false;
    ordinary.sleep_timer = 0.125;
    let ordinary_ok = row(
        "ordinary",
        ordinary,
        Vec3::new(3.0, -6.0, 0.0),
        Vec3::new(9.0, -2.0, -1.0),
        "case=ordinary linear=40000000,00000000,bf800000 angular=c10c0000,c0800000,c0c80000 sleeping=false timer=00000000 other_state_exact=true",
    );

    // Exactly cyclic orientation x->y->z->x: I_world^-1=(1/5,1/20,1/17)
    // for these half-extents and mass. No trigonometric approximation.
    let mut rotated = sleeping(
        RigidBody::try_dynamic(
            Vec3::ZERO,
            ColliderShape::Box {
                half_extents: Vec3::new(1.0, 2.0, 4.0),
            },
            3.0,
        )
        .unwrap(),
    );
    rotated.rotation = Quat::new(0.5, 0.5, 0.5, 0.5);
    rotated.velocity = Vec3::new(-0.25, 0.125, 2.0);
    rotated.angular_velocity = Vec3::new(0.5, 1.0, -0.5);
    rotated.is_sleeping = false;
    rotated.sleep_timer = 0.125;
    let rotated_ok = row(
        "rotated",
        rotated,
        Vec3::new(4.0, -1.0, 2.0),
        Vec3::new(1.0, 2.0, 3.0),
        "case=rotated linear=3f8aaaab,be555556,402aaaab angular=3ff33333,3fc00000,bf83c3c4 sleeping=false timer=00000000 other_state_exact=true",
    );
    assert!(
        ordinary_ok && rotated_ok,
        "R73_IMPULSE_CONTRACT group=ordinary"
    );
}

#[test]
fn r73_prior_center_parallel_and_zero_impulses_wake() {
    let center = Vec3::new(8.0, 2.0, -1.0);
    let results = [
        row(
            "center",
            arm_body(center),
            Vec3::new(3.0, 0.0, -6.0),
            center,
            "case=center linear=3f800000,00000000,c0000000 angular=00000000,00000000,00000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
        row(
            "parallel",
            arm_body(Vec3::ZERO),
            Vec3::new(3.0, 6.0, 9.0),
            Vec3::new(2.0, 4.0, 6.0),
            "case=parallel linear=3f800000,40000000,40400000 angular=00000000,00000000,00000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
        row(
            "zero",
            arm_body(Vec3::ZERO),
            Vec3::ZERO,
            Vec3::new(2.0, -3.0, 4.0),
            "case=zero linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
    ];
    assert!(
        results.into_iter().all(|v| v),
        "R73_IMPULSE_CONTRACT group=wake"
    );
}

#[test]
fn r73_prior_immovable_and_nonfinite_commands_are_noops() {
    let fixed = sleeping(RigidBody::static_box(Vec3::ZERO, Vec3::splat(1.0)));
    let mut kinematic = sleeping(RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(1.0)));
    kinematic.velocity = Vec3::new(1.0, 2.0, 3.0);
    kinematic.angular_velocity = Vec3::new(0.25, 0.0, 0.0);
    kinematic.is_sleeping = false;
    kinematic.sleep_timer = 0.125;
    let results = [
        row(
            "static",
            fixed,
            Vec3::new(3.0, -6.0, 0.0),
            Vec3::new(1.0, 2.0, -3.0),
            "case=static linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=true timer=3f400000 other_state_exact=true",
        ),
        row(
            "kinematic",
            kinematic,
            Vec3::new(3.0, -6.0, 0.0),
            Vec3::new(1.0, 2.0, -3.0),
            "case=kinematic linear=3f800000,40000000,40400000 angular=3e800000,00000000,00000000 sleeping=false timer=3e000000 other_state_exact=true",
        ),
        row(
            "invalid-impulse",
            arm_body(Vec3::ZERO),
            Vec3::new(f32::INFINITY, 1.0, 0.0),
            Vec3::new(1.0, 2.0, 3.0),
            "case=invalid-impulse linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=true timer=3f400000 other_state_exact=true",
        ),
        row(
            "invalid-point",
            arm_body(Vec3::ZERO),
            Vec3::new(1.0, 2.0, 3.0),
            Vec3::new(f32::NAN, 1.0, 0.0),
            "case=invalid-point linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=true timer=3f400000 other_state_exact=true",
        ),
    ];
    assert!(
        results.into_iter().all(|v| v),
        "R73_IMPULSE_CONTRACT group=noop"
    );
}
