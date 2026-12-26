//! Existing public impulse must retain representable angular response and
//! reject an unrepresentable final velocity atomically. Each group emits all
//! actual rows before asserting independent expected finite result words.
mod r73_impulse_support;
use r73_impulse_support::{arm_body, row, sleeping};
use tria_math::Vec3;
use tria_physics::{ColliderShape, RigidBody};

#[test]
fn r73_desired_nonzero_torque_survives_rounded_product_cancellation() {
    // 8192² - 8191*8193 = 1. Each f32 product rounds to 2^26
    // in the old public impulse; inverse inertia of the unit-half box is 1/2.
    let results = [
        row(
            "sliver",
            arm_body(Vec3::ZERO),
            Vec3::new(8193.0, 8192.0, 0.0),
            Vec3::new(8192.0, 8191.0, 0.0),
            "case=sliver linear=452ab000,452aaaab,00000000 angular=00000000,00000000,3f000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
        // Two healthy nonzero torque components must survive the recovered z.
        row(
            "partial",
            arm_body(Vec3::ZERO),
            Vec3::new(8193.0, 8192.0, 0.0),
            Vec3::new(8192.0, 8191.0, 1.0),
            "case=partial linear=452ab000,452aaaab,00000000 angular=c5800000,45800400,3f000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
        // Same represented arm, reflected in X and translated exactly.
        row(
            "mirror-translated",
            arm_body(Vec3::new(128.0, -256.0, 4.0)),
            Vec3::new(-8193.0, 8192.0, 0.0),
            Vec3::new(-8064.0, 7935.0, 4.0),
            "case=mirror-translated linear=c52ab000,452aaaab,00000000 angular=00000000,00000000,bf000000 sleeping=false timer=00000000 other_state_exact=true",
        ),
    ];
    assert!(
        results.into_iter().all(|v| v),
        "R73_IMPULSE_CONTRACT group=cancellation"
    );
}

#[test]
fn r73_desired_finite_results_survive_wide_arm_and_cross() {
    // Subtract original world positions before narrowing: arm 2^128,
    // impulse 2^-120 gives torque 256, angular velocity exactly 128.
    let huge_position = f32::from_bits(0x7f00_0000);
    let small_impulse = f32::from_bits(0x0380_0000);
    let arm_ok = row(
        "wide-arm",
        arm_body(Vec3::new(-huge_position, 0.0, 0.0)),
        Vec3::new(0.0, small_impulse, 0.0),
        Vec3::new(huge_position, 0.0, 0.0),
        "case=wide-arm linear=00000000,02aaaaab,00000000 angular=00000000,00000000,43000000 sleeping=false timer=00000000 other_state_exact=true",
    );
    // 2^80 * 2^80 torque is not f32-representable by itself. Positive mass
    // 3*2^100 gives inverse inertia 2^-101, so final angular 2^59 is finite.
    let mass = f32::from_bits(0x7240_0000);
    let heavy = sleeping(
        RigidBody::try_dynamic(
            Vec3::ZERO,
            ColliderShape::Box {
                half_extents: Vec3::splat(1.0),
            },
            mass,
        )
        .unwrap(),
    );
    assert_eq!(heavy.inv_mass.to_bits(), 0x0caa_aaab);
    assert_eq!(
        heavy.inv_inertia_local,
        Vec3::splat(f32::from_bits(0x0d00_0000))
    );
    let s = f32::from_bits(0x6780_0000);
    let cross_ok = row(
        "wide-cross",
        heavy,
        Vec3::new(0.0, s, 0.0),
        Vec3::new(s, 0.0, 0.0),
        "case=wide-cross linear=00000000,34aaaaab,00000000 angular=00000000,00000000,5d000000 sleeping=false timer=00000000 other_state_exact=true",
    );
    assert!(arm_ok && cross_ok, "R73_IMPULSE_CONTRACT group=wide");
}

#[test]
fn r73_desired_locked_inertia_does_not_poison_linear_impulse() {
    let mut locked = arm_body(Vec3::ZERO);
    // Public RigidBody::inv_inertia_local explicitly documents ZERO locks
    // rotation. Finite linear response is valid even if r×J itself overflows.
    locked.inv_inertia_local = Vec3::ZERO;
    let s = f32::from_bits(0x7180_0000);
    let ok = row(
        "locked",
        locked,
        Vec3::new(0.0, s, 0.0),
        Vec3::new(s, 0.0, 0.0),
        "case=locked linear=00000000,70aaaaab,00000000 angular=00000000,00000000,00000000 sleeping=false timer=00000000 other_state_exact=true",
    );
    assert!(ok, "R73_IMPULSE_CONTRACT group=lock");
}

#[test]
fn r73_desired_unrepresentable_result_leaves_complete_body_untouched() {
    // Same arm and impulse, but unlocked inverse inertia 1/2 would require
    // angular 2^199, not a finite f32. No partial linear kick or wake.
    let s = f32::from_bits(0x7180_0000);
    let ok = row(
        "unrepresentable",
        arm_body(Vec3::ZERO),
        Vec3::new(0.0, s, 0.0),
        Vec3::new(s, 0.0, 0.0),
        "case=unrepresentable linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=true timer=3f400000 other_state_exact=true",
    );
    assert!(ok, "R73_IMPULSE_CONTRACT group=atomic");
}
