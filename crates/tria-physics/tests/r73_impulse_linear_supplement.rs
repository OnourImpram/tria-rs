//! Independent supplemental controls for the other staged-velocity branch.
//! The original R73 off-center legacy/desired fixture remains unchanged.
use tria_math::Vec3;
use tria_physics::{ColliderShape, RigidBody};

fn body() -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        Vec3::ZERO,
        ColliderShape::Box {
            half_extents: Vec3::splat(1.0),
        },
        0.5,
    )
    .unwrap();
    assert_eq!(b.inv_mass, 2.0);
    assert_eq!(b.inv_inertia_local, Vec3::splat(3.0));
    b.force = Vec3::new(0.25, -0.5, 0.75);
    b.torque = Vec3::new(1.0, -2.0, 3.0);
    b
}

fn word(v: f32) -> String {
    if v.is_nan() {
        "nan".to_owned()
    } else if v == f32::INFINITY {
        "inf".to_owned()
    } else if v == f32::NEG_INFINITY {
        "-inf".to_owned()
    } else {
        format!("{:08x}", v.to_bits())
    }
}

fn words(v: Vec3) -> String {
    v.to_array().map(word).join(",")
}

fn row(label: &str, before: RigidBody, impulse: Vec3, point: Vec3, expected: &str) -> bool {
    let mut actual = before;
    actual.apply_impulse_at_point(impulse, point);
    let mut restored = actual;
    restored.velocity = before.velocity;
    restored.angular_velocity = before.angular_velocity;
    restored.is_sleeping = before.is_sleeping;
    restored.sleep_timer = before.sleep_timer;
    assert_eq!(restored, before, "changed unrelated state: {label}");
    let marker = format!(
        "R73_IMPULSE_LINEAR_ROW case={label} linear={} angular={} sleeping={} timer={} other_state_exact=true",
        words(actual.velocity),
        words(actual.angular_velocity),
        actual.is_sleeping,
        word(actual.sleep_timer)
    );
    println!("{marker}");
    marker.strip_prefix("R73_IMPULSE_LINEAR_ROW ").unwrap() == expected
}

#[test]
fn r73_supplement_linear_product_overflow_recovers_finite_final_sum() {
    // Positive inverse mass 2: (-2^127) + 2*(2^127) = 2^127. The previous
    // f32 product overflowed despite a finite final represented result.
    let s = f32::from_bits(0x7f00_0000);
    let mut b = body();
    b.velocity = Vec3::new(-s, 0.0, 0.0);
    b.angular_velocity = Vec3::new(0.25, -0.5, 0.75);
    b.sleep_timer = 0.125;
    let ok = row(
        "recoverable-linear",
        b,
        Vec3::new(s, 0.0, 0.0),
        Vec3::ZERO,
        "case=recoverable-linear linear=7f000000,00000000,00000000 angular=3e800000,bf000000,3f400000 sleeping=false timer=00000000 other_state_exact=true",
    );
    assert!(ok, "R73_IMPULSE_LINEAR_CONTRACT group=recoverable");
}

#[test]
fn r73_supplement_unrepresentable_linear_rejects_finite_angular_response() {
    // The final linear 2^128 is not finite f32-representable. The separate
    // moment -2^27 and inverse inertia 3 would produce finite angular z,
    // but the complete impulse must be rejected without waking the body.
    let s = f32::from_bits(0x7f00_0000);
    let tiny_arm = f32::from_bits(0x0d80_0000); // 2^-100
    let mut b = body();
    b.is_sleeping = true;
    b.sleep_timer = 0.75;
    let ok = row(
        "unrepresentable-linear",
        b,
        Vec3::new(s, 0.0, 0.0),
        Vec3::new(0.0, tiny_arm, 0.0),
        "case=unrepresentable-linear linear=00000000,00000000,00000000 angular=00000000,00000000,00000000 sleeping=true timer=3f400000 other_state_exact=true",
    );
    assert!(ok, "R73_IMPULSE_LINEAR_CONTRACT group=atomic");
}
