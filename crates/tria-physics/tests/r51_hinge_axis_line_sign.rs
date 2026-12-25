//! R51: a hinge constrains an undirected parallel axis line, not an oriented ray.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, Joint, JointKind, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const STEPS: usize = 64;
const TOL: f64 = 1.0e-4;

#[derive(Clone, Copy, Debug)]
enum Case {
    Small,
    Moderate,
    Wide,
    Rest,
    HalfTurnRest,
    FreeSpin,
}
impl Case {
    fn initial(self, sign: f32) -> Quat {
        match self {
            Self::Small => Quat::from_axis_angle(Vec3::Z, sign / 64.0).unwrap(),
            Self::Moderate => Quat::from_axis_angle(Vec3::Z, sign * 0.5).unwrap(),
            Self::Wide => Quat::from_axis_angle(Vec3::Z, sign * 2.6).unwrap(),
            Self::HalfTurnRest => Quat::new(0.0, 0.0, 0.0, 1.0),
            Self::Rest | Self::FreeSpin => Quat::IDENTITY,
        }
    }
    fn tilted(self) -> bool {
        matches!(self, Self::Small | Self::Moderate | Self::Wide)
    }
}

type Basis = [[f64; 3]; 3];
fn basis(q: Quat) -> Basis {
    // Independent normalized binary64 quaternion basis, no native rotate_vec3.
    let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
    let norm = (w * w + x * x + y * y + z * z).sqrt();
    let (w, x, y, z) = (w / norm, x / norm, y / norm, z / norm);
    [
        [
            1.0 - 2.0 * (y * y + z * z),
            2.0 * (x * y + w * z),
            2.0 * (x * z - w * y),
        ],
        [
            2.0 * (x * y - w * z),
            1.0 - 2.0 * (x * x + z * z),
            2.0 * (y * z + w * x),
        ],
        [
            2.0 * (x * z + w * y),
            2.0 * (y * z - w * x),
            1.0 - 2.0 * (x * x + y * y),
        ],
    ]
}
fn z_basis(angle: f64) -> Basis {
    let (s, c) = angle.sin_cos();
    [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
}
fn y_basis(angle: f64) -> Basis {
    let (s, c) = angle.sin_cos();
    [[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]]
}
fn distance(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter()
        .zip(b)
        .map(|(x, y)| (x - y).powi(2))
        .sum::<f64>()
        .sqrt()
}
fn basis_error(a: Basis, b: Basis) -> f64 {
    a.into_iter()
        .zip(b)
        .map(|(x, y)| distance(x, y))
        .fold(0.0, f64::max)
}
fn vec_error(a: Vec3, b: Vec3) -> f64 {
    distance(a.to_array().map(f64::from), b.to_array().map(f64::from))
}
fn line_error(a: Basis, b: Basis) -> f64 {
    distance(a[1], b[1]).min(distance(a[1], b[1].map(|v| -v)))
}

fn expected(case: Case, two_dynamic: bool, initial: Quat) -> (Basis, Basis) {
    if matches!(case, Case::FreeSpin) {
        // The documented semi-Euler normalized turn over eight joint substeps.
        // Only the relative free Y spin is initialized.
        let step = 2.0 * (0.25 * f64::from(DT) / 8.0 / 2.0).atan();
        return (basis(Quat::IDENTITY), y_basis(step * (8 * STEPS) as f64));
    }
    let before = basis(initial);
    let angle = before[0][1].atan2(before[0][0]);
    // The nearest parallel axis line allows a relative tilt of 0 or +/-pi.
    // Exact perpendicular ambiguity is deliberately not exercised.
    let relative = if angle.abs() > std::f64::consts::FRAC_PI_2 {
        angle.signum() * std::f64::consts::PI
    } else {
        0.0
    };
    let change = relative - angle;
    if two_dynamic {
        // Equal spherical inertia: the position-only correction turns the
        // two bodies by equal opposite angles about Z.
        (z_basis(-0.5 * change), z_basis(angle + 0.5 * change))
    } else {
        (basis(Quat::IDENTITY), z_basis(relative))
    }
}

fn add_pair(
    world: &mut PhysicsWorld,
    a: RigidBody,
    b: RigidBody,
    reverse: bool,
) -> (BodyId, BodyId) {
    if reverse {
        let b = world.add_body(b);
        let a = world.add_body(a);
        (a, b)
    } else {
        (world.add_body(a), world.add_body(b))
    }
}

#[test]
fn hinge_nearest_parallel_line_does_not_depend_on_authored_axis_signs() {
    let mut rows = 0;
    let mut faults = Vec::new();
    for case in [
        Case::Small,
        Case::Moderate,
        Case::Wide,
        Case::Rest,
        Case::HalfTurnRest,
        Case::FreeSpin,
    ] {
        for sign in [-1.0_f32, 1.0] {
            if !case.tilted() && sign < 0.0 {
                continue;
            }
            for two_dynamic in [false, true] {
                for sign_a in [-1.0_f32, 1.0] {
                    for sign_b in [-1.0_f32, 1.0] {
                        for reverse in [false, true] {
                            for swapped in [false, true] {
                                for origin in [Vec3::ZERO, Vec3::new(32.0, -64.0, 8.0)] {
                                    let mut world = PhysicsWorld::new(Vec3::ZERO);
                                    world.sleep_enabled = false;
                                    let dynamic = || {
                                        let mut body = RigidBody::dynamic_sphere(origin, 0.2, 1.0);
                                        body.linear_damping = 0.0;
                                        body.angular_damping = 0.0;
                                        body
                                    };
                                    let a = if two_dynamic {
                                        dynamic()
                                    } else {
                                        RigidBody::static_sphere(origin, 0.2)
                                    };
                                    let b = dynamic();
                                    let (a_id, b_id) = add_pair(&mut world, a, b, reverse);
                                    let axis_a = Vec3::Y * sign_a;
                                    let axis_b = Vec3::Y * sign_b;
                                    let (first, second, first_axis, second_axis) = if swapped {
                                        (b_id, a_id, axis_b, axis_a)
                                    } else {
                                        (a_id, b_id, axis_a, axis_b)
                                    };
                                    // Admit an exactly valid hinge at coincident anchors, with
                                    // independent choices of the two local axis signs.
                                    let authored = Joint {
                                        body_a: first,
                                        body_b: second,
                                        kind: JointKind::Hinge {
                                            anchor_a: Vec3::ZERO,
                                            anchor_b: Vec3::ZERO,
                                            axis_a: first_axis,
                                            axis_b: second_axis,
                                        },
                                    };
                                    let joint = world.add_joint(authored).unwrap();
                                    assert_eq!(world.joint(joint), Some(&authored));
                                    let initial = case.initial(sign);
                                    let moving = world.body_mut(b_id).unwrap();
                                    moving.rotation = initial;
                                    let spin = if matches!(case, Case::FreeSpin) {
                                        Vec3::Y * 0.25
                                    } else {
                                        Vec3::ZERO
                                    };
                                    moving.angular_velocity = spin;
                                    let (expected_a, expected_b) =
                                        expected(case, two_dynamic, initial);
                                    let mut replay = world.clone();
                                    for _ in 0..STEPS {
                                        world.step(DT);
                                        replay.step(DT);
                                        assert_eq!(world.body(a_id), replay.body(a_id));
                                        assert_eq!(world.body(b_id), replay.body(b_id));
                                        assert!(
                                            world.last_contacts().is_empty()
                                                && world.trigger_overlaps().is_empty()
                                        );
                                        assert_eq!(world.joint(joint), Some(&authored));
                                        for (id, original, angular) in
                                            [(a_id, a, Vec3::ZERO), (b_id, b, spin)]
                                        {
                                            let body = world.body(id).unwrap();
                                            assert_eq!(body.position, origin);
                                            assert_eq!(body.inv_mass, original.inv_mass);
                                            assert_eq!(
                                                body.inv_inertia_local,
                                                original.inv_inertia_local
                                            );
                                            assert_eq!(body.velocity, Vec3::ZERO);
                                            assert!(
                                                vec_error(body.angular_velocity, angular) < TOL
                                            );
                                            assert!(
                                                body.rotation.try_normalize().is_some()
                                                    && (body.rotation.dot(body.rotation) - 1.0)
                                                        .abs()
                                                        < 1e-5
                                            );
                                            assert!(!body.is_kinematic && !body.is_sensor);
                                            if original.inv_mass == 0.0 {
                                                assert_eq!(body.rotation, Quat::IDENTITY);
                                            } else {
                                                assert!(!body.is_sleeping);
                                            }
                                        }
                                    }
                                    let a = world.body(a_id).unwrap();
                                    let b = world.body(b_id).unwrap();
                                    let actual_a = basis(a.rotation);
                                    let actual_b = basis(b.rotation);
                                    let line = line_error(actual_a, actual_b);
                                    let error_a = basis_error(actual_a, expected_a);
                                    let error_b = basis_error(actual_b, expected_b);
                                    // Even the baseline's distant signed solution satisfies the
                                    // undirected final hinge line; the error is the unnecessary
                                    // orientation change, not a rejected or broken joint.
                                    let valid =
                                        line <= TOL && error_a.is_finite() && error_b.is_finite();
                                    let matched = error_a.max(error_b) <= TOL;
                                    let label = format!(
                                        "{case:?}/tilt={sign}/dual={two_dynamic}/sa={sign_a}/sb={sign_b}/reverse={reverse}/swapped={swapped}/offset={}",
                                        origin != Vec3::ZERO
                                    );
                                    println!(
                                        "R51_HINGE_ROW {label} guard={valid} match={matched} line={line:.12e} a={error_a:.12e} b={error_b:.12e}"
                                    );
                                    assert!(valid, "R51_HINGE_GUARD {label}");
                                    if !matched {
                                        faults.push(label);
                                    }
                                    rows += 1;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    println!("R51_HINGE_COMPLETE rows={rows} mismatches={}", faults.len());
    assert!(faults.is_empty(), "R51_HINGE_SIGN_TARGET {faults:?}");
}
