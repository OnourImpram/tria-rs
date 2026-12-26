// Test-only shared fixture runner. Exact expectation words come from the
// independent Fraction/IEEE model, not RigidBody's impulse or inertia methods.
use tria_math::Vec3;
use tria_physics::{ColliderShape, RigidBody};

pub fn arm_body(position: Vec3) -> RigidBody {
    let body = RigidBody::try_dynamic(
        position,
        ColliderShape::Box {
            half_extents: Vec3::splat(1.0),
        },
        3.0,
    )
    .unwrap();
    assert_eq!(body.inv_mass.to_bits(), 0x3eaa_aaab);
    assert_eq!(body.inv_inertia_local, Vec3::splat(0.5));
    sleeping(body)
}

pub fn sleeping(mut body: RigidBody) -> RigidBody {
    body.is_sleeping = true;
    body.sleep_timer = 0.75;
    body.force = Vec3::new(0.25, -0.5, 0.75);
    body.torque = Vec3::new(1.0, -2.0, 3.0);
    body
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

pub fn row(
    label: &str,
    before: RigidBody,
    impulse: Vec3,
    point: Vec3,
    expected: &str,
) -> bool {
    let mut actual = before;
    actual.apply_impulse_at_point(impulse, point);
    let mut rest = actual;
    rest.velocity = before.velocity;
    rest.angular_velocity = before.angular_velocity;
    rest.is_sleeping = before.is_sleeping;
    rest.sleep_timer = before.sleep_timer;
    // Also checks position/pose, force/torque, shape/material and mass/roles.
    assert_eq!(rest, before, "changed unrelated state: {label}");
    let marker = format!(
        "R73_IMPULSE_ROW case={label} linear={} angular={} sleeping={} timer={} other_state_exact=true",
        words(actual.velocity),
        words(actual.angular_velocity),
        actual.is_sleeping,
        word(actual.sleep_timer)
    );
    println!("{marker}");
    marker.strip_prefix("R73_IMPULSE_ROW ").unwrap() == expected
}
