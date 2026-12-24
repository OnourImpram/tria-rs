//! Guarded finite-range position correction for checked primitive bodies.
//!
//! Contact geometry, zero-velocity response, and ordinary f32 arithmetic
//! are checked before classifying a missing or nonfinite positional update.
//! The extreme masses test finite represented arithmetic, not a claim that
//! arbitrary external f32 simulation inputs are safe.

use tria_math::Vec3;
use tria_physics::{ColliderShape, PhysicsWorld, RigidBody};

const RADIUS: f32 = 0.25;
const TOLERANCE: f32 = 2e-6;

#[derive(Clone, Copy, Debug)]
enum CaseKind {
    LegacyFinite,
    SumOverflow,
    QuotientOverflow,
}

fn checked_sphere(position: Vec3, mass: f32) -> RigidBody {
    let shape = ColliderShape::Sphere { radius: RADIUS };
    let body = RigidBody::try_dynamic(position, shape, mass).expect("r34 checked construction");
    let moment = 0.4 * mass * RADIUS * RADIUS;
    assert!(mass.is_finite() && mass > 0.0);
    assert!(moment.is_finite() && moment > 0.0);
    assert_eq!(body.shape, shape);
    assert_eq!(body.position, position);
    assert_eq!(body.inv_mass, 1.0 / mass);
    assert!(body.inv_mass.is_finite() && body.inv_mass > 0.0);
    assert!(body.inv_inertia_local.is_finite());
    assert!(
        body.inv_inertia_local
            .to_array()
            .into_iter()
            .all(|x| x >= 0.0)
    );
    body
}

fn exact_positions(a: [Vec3; 2], b: [Vec3; 2]) -> bool {
    a.into_iter()
        .zip(b)
        .all(|(x, y)| x.to_array().map(f32::to_bits) == y.to_array().map(f32::to_bits))
}

fn near_positions(a: [Vec3; 2], b: [Vec3; 2]) -> bool {
    a.into_iter().zip(b).all(|(x, y)| {
        x.is_finite()
            && y.is_finite()
            && (x - y)
                .to_array()
                .into_iter()
                .all(|d| d.abs() <= TOLERANCE)
    })
}

fn observe(
    name: &str,
    initial: [RigidBody; 2],
    normal: Vec3,
    penetration: f32,
    point: Vec3,
    kind: CaseKind,
    reverse: bool,
) -> Option<String> {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let ids = if reverse {
        let b = world.add_body(initial[1]);
        let a = world.add_body(initial[0]);
        [a, b]
    } else {
        [world.add_body(initial[0]), world.add_body(initial[1])]
    };
    let label = format!("{name}/{reverse}");
    let before = initial.map(|b| b.position);
    let inv = initial.map(|b| b.inv_mass);
    for id in ids {
        let b = world.body(id).unwrap();
        assert!(b.position.is_finite(), "{label}: initial pose");
        assert!(b.inv_mass.is_finite() && b.inv_mass >= 0.0, "{label}: mass");
        assert!(b.inv_inertia_local.is_finite(), "{label}: inertia");
        assert!(
            !b.is_sleeping && !b.is_sensor && !b.is_kinematic,
            "{label}: role"
        );
        assert_eq!(b.velocity, Vec3::ZERO, "{label}: initial velocity");
        assert_eq!(b.angular_velocity, Vec3::ZERO, "{label}: initial angular");
        assert_eq!(b.force, Vec3::ZERO, "{label}: initial force");
        assert_eq!(b.torque, Vec3::ZERO, "{label}: initial torque");
    }

    // Old f32 arithmetic is a separate compatibility oracle. Compute the
    // represented mass-ratio target in f64 without the potentially
    // unrepresentable intermediate reciprocal of the summed inverse mass.
    let depth = (penetration - 0.005).max(0.0) * 0.2;
    let sum = inv[0] + inv[1];
    let quotient = depth / sum;
    let correction = normal * quotient;
    let mut legacy = before;
    if inv[0] > 0.0 {
        legacy[0] -= correction * inv[0];
    }
    if inv[1] > 0.0 {
        legacy[1] += correction * inv[1];
    }
    let wide_sum = f64::from(inv[0]) + f64::from(inv[1]);
    assert!(wide_sum.is_finite() && wide_sum > 0.0, "{label}: wide sum");
    let target = std::array::from_fn(|i| {
        let sign = if i == 0 { -1.0 } else { 1.0 };
        let weight = sign * f64::from(depth) * (f64::from(inv[i]) / wide_sum);
        let p = before[i].to_array().map(f64::from);
        let n = normal.to_array().map(f64::from);
        Vec3::new(
            (p[0] + n[0] * weight) as f32,
            (p[1] + n[1] * weight) as f32,
            (p[2] + n[2] * weight) as f32,
        )
    });
    assert!(
        target.iter().all(|p| p.is_finite()),
        "{label}: analytic target"
    );
    match kind {
        CaseKind::LegacyFinite => {
            assert!(
                sum.is_finite() && quotient.is_finite(),
                "{label}: legacy intermediates"
            );
            assert!(near_positions(legacy, target), "{label}: finite oracle");
        }
        CaseKind::SumOverflow => {
            assert_eq!(sum, f32::INFINITY, "{label}: overflow guard");
            assert_eq!(quotient, 0.0, "{label}: suppressed quotient");
            assert!(
                exact_positions(legacy, before),
                "{label}: suppressed oracle"
            );
        }
        CaseKind::QuotientOverflow => {
            assert!(sum.is_finite() && sum > 0.0, "{label}: finite sum");
            assert_eq!(quotient, f32::INFINITY, "{label}: overflow guard");
            assert!(legacy[0].x.is_nan() && legacy[0].z.is_nan());
            assert_eq!(legacy[0].y, f32::INFINITY);
            assert_eq!(legacy[1], before[1]);
        }
    }
    assert!(
        !near_positions(before, target),
        "{label}: nontrivial correction"
    );

    world.step(1.0 / 60.0);

    assert_eq!(world.last_contacts().len(), 1, "{label}: one manifold");
    assert!(world.trigger_overlaps().is_empty(), "{label}: no trigger");
    let c = world.last_contacts()[0];
    if [c.body_a, c.body_b] == ids {
        assert_eq!(c.normal, normal, "{label}: normal");
    } else {
        assert_eq!([c.body_b, c.body_a], ids, "{label}: contact IDs");
        assert_eq!(c.normal, -normal, "{label}: flipped normal");
    }
    assert_eq!(c.penetration, penetration, "{label}: penetration");
    assert_eq!(c.point, point, "{label}: finite feature point");
    for (i, id) in ids.into_iter().enumerate() {
        let b = world.body(id).unwrap();
        assert_eq!(b.rotation, initial[i].rotation, "{label}: rotation");
        assert_eq!(b.inv_mass, inv[i], "{label}: unchanged mass");
        assert_eq!(b.inv_inertia_local, initial[i].inv_inertia_local);
        assert_eq!(b.velocity, Vec3::ZERO, "{label}: linear velocity");
        assert_eq!(b.angular_velocity, Vec3::ZERO, "{label}: angular velocity");
        assert_eq!(b.force, Vec3::ZERO, "{label}: force");
        assert_eq!(b.torque, Vec3::ZERO, "{label}: torque");
    }
    let actual = ids.map(|id| world.body(id).unwrap().position);
    if inv[1] == 0.0 {
        assert_eq!(actual[1], before[1], "{label}: immovable plane");
    }

    let observed = match kind {
        CaseKind::LegacyFinite => {
            assert!(
                exact_positions(actual, legacy),
                "{label}: ordinary rounding {actual:?} vs {legacy:?}"
            );
            assert!(near_positions(actual, target), "{label}: finite control");
            "control"
        }
        CaseKind::SumOverflow | CaseKind::QuotientOverflow if near_positions(actual, target) => {
            "corrected"
        }
        CaseKind::SumOverflow => {
            assert!(
                exact_positions(actual, before),
                "{label}: unexpected position {actual:?}"
            );
            "suppressed"
        }
        CaseKind::QuotientOverflow => {
            assert!(
                actual[0].x.is_nan() && actual[0].z.is_nan(),
                "{label}: unexpected position {actual:?}"
            );
            assert_eq!(
                actual[0].y,
                f32::INFINITY,
                "{label}: unexpected position {actual:?}"
            );
            "nonfinite"
        }
    };
    println!(
        "R34_POSITION case={name} reverse={reverse} kind={kind:?} observed={observed} contacts=1 penetration={penetration:?} inv={inv:?} sum={sum:?} quotient={quotient:?} actual0={:?} actual1={:?} target0={:?} target1={:?}",
        actual[0].to_array(),
        actual[1].to_array(),
        target[0].to_array(),
        target[1].to_array(),
    );
    matches!(observed, "suppressed" | "nonfinite").then_some(label)
}

#[test]
fn checked_finite_mass_position_correction_matches_ratio_oracle() {
    let mut faults = Vec::new();
    for (name, a_mass, b_mass, kind) in [
        ("ordinary_equal", 1.0, 1.0, CaseKind::LegacyFinite),
        ("ordinary_unequal", 1.0, 2.0, CaseKind::LegacyFinite),
        ("finite_sum_tiny", 8e-39, 8e-39, CaseKind::LegacyFinite),
        ("overflow_equal", 4e-39, 4e-39, CaseKind::SumOverflow),
        ("overflow_unequal", 4e-39, 8e-39, CaseKind::SumOverflow),
    ] {
        let initial = [
            checked_sphere(Vec3::ZERO, a_mass),
            checked_sphere(Vec3::X * 0.25, b_mass),
        ];
        for reverse in [false, true] {
            faults.extend(observe(
                name,
                initial,
                Vec3::X,
                0.25,
                Vec3::X * 0.125,
                kind,
                reverse,
            ));
        }
    }
    for (name, mass, y, kind) in [
        ("ordinary_deep", 1.0, -10.0, CaseKind::LegacyFinite),
        ("massive_shallow", 3e38, -0.1, CaseKind::LegacyFinite),
        ("massive_deep", 3e38, -10.0, CaseKind::QuotientOverflow),
    ] {
        let initial = [
            checked_sphere(Vec3::new(0.0, y, 0.0), mass),
            RigidBody::static_plane(Vec3::Y, 0.0),
        ];
        for reverse in [false, true] {
            faults.extend(observe(
                name,
                initial,
                -Vec3::Y,
                RADIUS - y,
                Vec3::ZERO,
                kind,
                reverse,
            ));
        }
    }
    println!("R34_POSITION_COMPLETE rows=16 controls=10 candidates=6 faults={faults:?}");
    assert!(
        faults.is_empty(),
        "R34 guarded position correction mismatch: {faults:?}"
    );
}
