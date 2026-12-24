//! Guarded exact external capsule/box closest-interval tie.
//!
//! A representative contact on a flat nonzero-distance minimizing interval
//! must not acquire an arbitrary endpoint lever merely from axial orientation.
//! This fixture does not prescribe a whole-capsule or distributed manifold,
//! and locks the existing zero-clearance representative and unique minima.

use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, ContactManifold, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const RADIUS: f32 = 0.25;
const HALF: f32 = 1.0;
const TOL: f32 = 2e-5;
const GEOMETRY_TOL: f32 = 2e-6;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Case {
    FullPlateau,
    ClippedPlateau,
    UniqueTilt,
    DeepRepresentative,
    SensorPlateau,
    CornerMiss,
}

const CASES: [Case; 6] = [
    Case::FullPlateau,
    Case::ClippedPlateau,
    Case::UniqueTilt,
    Case::DeepRepresentative,
    Case::SensorPlateau,
    Case::CornerMiss,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::FullPlateau => "full_plateau",
            Self::ClippedPlateau => "clipped_plateau",
            Self::UniqueTilt => "unique_tilt",
            Self::DeepRepresentative => "deep_representative",
            Self::SensorPlateau => "sensor_plateau",
            Self::CornerMiss => "corner_miss",
        }
    }

    fn candidate(self) -> bool {
        matches!(self, Self::FullPlateau | Self::ClippedPlateau)
    }

    fn half_box(self) -> Vec3 {
        Vec3::new(
            0.5,
            if self == Self::ClippedPlateau {
                0.5
            } else {
                2.0
            },
            0.5,
        )
    }

    fn center(self, side: f32) -> Vec3 {
        let x = match self {
            Self::UniqueTilt => 0.75,
            Self::DeepRepresentative => 0.125,
            Self::CornerMiss => 0.6875,
            _ => 0.625,
        };
        let y = if self == Self::ClippedPlateau {
            0.25
        } else {
            0.0
        };
        let z = if self == Self::CornerMiss {
            0.6875
        } else {
            0.0
        };
        Vec3::new(side * x, y, z)
    }

    fn velocity(self, side: f32) -> Vec3 {
        if self == Self::DeepRepresentative {
            Vec3::ZERO
        } else {
            -Vec3::X * side
        }
    }

    fn rotation(self, side: f32, reversed_axis: bool) -> Quat {
        if self == Self::UniqueTilt {
            assert!(!reversed_axis);
            Quat::new(1.0, 0.0, 0.0, side * 0.0625)
                .try_normalize()
                .unwrap()
        } else if reversed_axis {
            // Exact half turn about Z reverses the represented long axis.
            // The capsule shape and transverse mass distribution do not
            // change. This is not an approximately parallel pose.
            Quat::new(0.0, 0.0, 0.0, 1.0)
        } else {
            Quat::IDENTITY
        }
    }
}

fn near(a: Vec3, b: Vec3, tolerance: f32) -> bool {
    a.is_finite() && b.is_finite() && (a - b).length() <= tolerance
}

fn independent_inertia_z() -> f64 {
    // Solid capsule mass split, without the constructor's PI or f32
    // operation order. Both fixture rotations are about Z, so I_z is
    // the transverse moment in world space. This is not the solver's
    // reported inverse-inertia matrix.
    let r = f64::from(RADIUS);
    let h = f64::from(HALF);
    let cylinder = 2.0 * h * r * r;
    let sphere = (4.0 / 3.0) * r * r * r;
    let mc = cylinder / (cylinder + sphere);
    let ms = sphere / (cylinder + sphere);
    mc * (h * h / 3.0 + 0.25 * r * r) + ms * (0.4 * r * r + h * h + 0.75 * h * r)
}

struct Oracle {
    interval_y: [f64; 2],
    clearance: f64,
    penetration: f32,
    outward: Vec3,
    legacy_point: Vec3,
    representative: Vec3,
    expected_hit: bool,
}

fn oracle(
    case: Case,
    side: f32,
    reversed_axis: bool,
    at_end: RigidBody,
    translation: Vec3,
) -> Oracle {
    // The box is axis aligned. Take the represented relative center in
    // f64 and obtain the public represented rotation direction before
    // the independent finite-feature calculation.
    let center = at_end.position.to_array().map(f64::from);
    let origin = translation.to_array().map(f64::from);
    let center = [
        center[0] - origin[0],
        center[1] - origin[1],
        center[2] - origin[2],
    ];
    let up = at_end.rotation.rotate_vec3(Vec3::Y).unwrap();
    assert!(up.is_finite());
    let half_box = case.half_box();
    let side64 = f64::from(side);
    let face_x = f64::from(half_box.x) * side64;
    let point = |x: f64, y: f64, z: f64| {
        Vec3::new(
            (origin[0] + x) as f32,
            (origin[1] + y) as f32,
            (origin[2] + z) as f32,
        )
    };
    if case == Case::UniqueTilt {
        let [ux, uy, uz] = up.to_array().map(f64::from);
        let length = ux.hypot(uy).hypot(uz);
        assert!(length.is_finite() && length > 0.0);
        let u = [ux / length, uy / length, uz / length];
        assert!(u[0] * side64 < -0.09 && u[0] * side64 > -0.15);
        let near = [
            center[0] + u[0] * f64::from(HALF),
            center[1] + u[1] * f64::from(HALF),
            center[2] + u[2] * f64::from(HALF),
        ];
        let far_x = center[0] - u[0] * f64::from(HALF);
        let clearance = (near[0] - face_x) * side64;
        let far_clearance = (far_x - face_x) * side64;
        // Both endpoints are strictly exterior to the same X face,
        // with their YZ projection inside it. The nearer endpoint is
        // the unique minimizer; no flat tie is allowed here.
        assert!(clearance > 0.10 && clearance < 0.15);
        assert!(far_clearance > f64::from(RADIUS));
        assert!(near[1].abs() < f64::from(half_box.y));
        assert!((center[1] - u[1] * f64::from(HALF)).abs() < f64::from(half_box.y));
        assert!(near[2].abs() < f64::from(half_box.z));
        let witness = point(face_x, near[1], near[2]);
        return Oracle {
            interval_y: [near[1]; 2],
            clearance,
            penetration: (f64::from(RADIUS) - clearance) as f32,
            outward: Vec3::X * side,
            legacy_point: witness,
            representative: witness,
            expected_hit: true,
        };
    }
    let axis_sign = if reversed_axis { -1.0 } else { 1.0 };
    assert_eq!(up, Vec3::Y * axis_sign, "exact axial reversal");
    // The XZ distance is constant along the centerline wherever its
    // Y coordinate lies in the finite box slab. Intersect the two
    // represented intervals independently, rather than imitating
    // the solver's breakpoint/closest-distance selection.
    let lo = (center[1] - f64::from(HALF)).max(-f64::from(half_box.y));
    let hi = (center[1] + f64::from(HALF)).min(f64::from(half_box.y));
    assert!(lo < hi, "positive-width minimizing interval");
    let first_y = if reversed_axis { hi } else { lo };
    let mid_y = (lo + hi) * 0.5;
    if case == Case::ClippedPlateau {
        assert_eq!([lo, hi], [-0.5, 0.5]);
        assert_eq!(center[1], 0.25);
    } else {
        assert_eq!([lo, hi], [-1.0, 1.0]);
        assert_eq!(center[1], 0.0);
    }
    if case == Case::DeepRepresentative {
        // Entire centerline is interior. X is the unique nearest exit
        // face, and its distance is constant; this is the documented
        // representative legacy zero-clearance path, NOT the external tie.
        let face_dist = f64::from(half_box.x) - center[0].abs();
        assert_eq!(face_dist, 0.375);
        assert!(face_dist < f64::from(half_box.z) - center[2].abs());
        assert!(face_dist < f64::from(half_box.y) - lo.abs().max(hi.abs()));
        let witness = point(face_x, first_y, center[2]);
        return Oracle {
            interval_y: [lo, hi],
            clearance: 0.0,
            penetration: (f64::from(RADIUS) + face_dist) as f32,
            outward: Vec3::X * side,
            legacy_point: witness,
            representative: witness,
            expected_hit: true,
        };
    }
    let dx = (center[0] - face_x) * side64;
    assert!(dx > 0.0);
    if case == Case::CornerMiss {
        let dz = center[2] - f64::from(half_box.z);
        assert_eq!(dx, 0.1875);
        assert_eq!(dz, 0.1875);
        let clearance = dx.hypot(dz);
        assert!(clearance - f64::from(RADIUS) > 0.015);
        let outward = Vec3::new(
            (dx * side64 / clearance) as f32,
            0.0,
            (dz / clearance) as f32,
        );
        return Oracle {
            interval_y: [lo, hi],
            clearance,
            penetration: 0.0,
            outward,
            legacy_point: point(face_x, first_y, f64::from(half_box.z)),
            representative: point(face_x, mid_y, f64::from(half_box.z)),
            expected_hit: false,
        };
    }
    assert_eq!(dx, 0.125);
    assert_eq!(center[2], 0.0);
    assert!(center[2].abs() < f64::from(half_box.z));
    Oracle {
        interval_y: [lo, hi],
        clearance: dx,
        penetration: (f64::from(RADIUS) - dx) as f32,
        outward: Vec3::X * side,
        legacy_point: point(face_x, first_y, center[2]),
        representative: point(face_x, mid_y, center[2]),
        expected_hit: true,
    }
}

fn normal_from_box(c: ContactManifold, ids: [BodyId; 2]) -> Vec3 {
    if (c.body_a, c.body_b) == (ids[0], ids[1]) {
        c.normal
    } else {
        assert_eq!((c.body_b, c.body_a), (ids[0], ids[1]));
        -c.normal
    }
}

fn analytical_response(at_end: RigidBody, point: Vec3, side: f32) -> [Vec3; 2] {
    let speed = f64::from(-at_end.velocity.x * side);
    assert!(speed == 0.0 || speed == 1.0);
    let ly = f64::from(point.y) - f64::from(at_end.position.y);
    let inverse = 1.0 / independent_inertia_z();
    // A single outward normal impulse changes velocity at the witness.
    // Its Y lever is the only term contributing Z torque in this fixture.
    let impulse = speed / (1.0 + inverse * ly * ly);
    [
        Vec3::X * ((impulse - speed) as f32 * side),
        Vec3::Z * ((-ly * impulse * inverse) as f32 * side),
    ]
}

fn run_case(
    case: Case,
    direction: i32,
    reversed_axis: bool,
    translated: bool,
    reverse_ids: bool,
) -> Option<String> {
    let label = format!(
        "{}/{direction}/{reversed_axis}/{translated}/{reverse_ids}",
        case.label()
    );
    let side = direction as f32;
    assert!(direction == -1 || direction == 1);
    let translation = if translated {
        Vec3::new(1.0, 2.0, 3.0)
    } else {
        Vec3::ZERO
    };
    let velocity = case.velocity(side);
    let end_pose = translation + case.center(side);
    let shape = ColliderShape::Capsule {
        radius: RADIUS,
        half_height: HALF,
    };
    let mut capsule =
        RigidBody::try_dynamic(end_pose - velocity * DT, shape, 1.0).expect("checked capsule");
    capsule.rotation = case.rotation(side, reversed_axis);
    capsule.velocity = velocity;
    capsule.angular_damping = 0.0;
    capsule.linear_damping = 0.0;
    capsule.material.friction = 0.0;
    capsule.material.restitution = 0.0;
    assert_eq!(capsule.inv_mass, 1.0);
    assert!(capsule.inv_inertia_local.is_finite());
    assert!((f64::from(capsule.inv_inertia_local.z) - 1.0 / independent_inertia_z()).abs() < 1e-5);
    assert!((capsule.rotation.dot(capsule.rotation) - 1.0).abs() < 1e-5);
    let mut at_end = capsule;
    at_end.position += velocity * DT;
    assert_eq!(
        at_end.position, end_pose,
        "{label}: exact represented end pose"
    );
    assert!(
        (at_end.position - capsule.position).length_squared() < RADIUS * RADIUS,
        "{label}: ordinary discrete motion"
    );
    let expected = oracle(case, side, reversed_axis, at_end, translation);
    let mut block = RigidBody::static_box(translation, case.half_box());
    block.material.friction = 0.0;
    block.material.restitution = 0.0;
    block.is_sensor = case == Case::SensorPlateau;
    assert!(
        at_end
            .world_aabb()
            .unwrap()
            .touches(block.world_aabb().unwrap())
    );

    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let ids = if reverse_ids {
        let cap = world.add_body(capsule);
        [world.add_body(block), cap]
    } else {
        [world.add_body(block), world.add_body(capsule)]
    };
    world.step(DT);
    assert_eq!(world.bodies().len(), 2);
    assert_eq!(*world.body(ids[0]).unwrap(), block);
    let body = world.body(ids[1]).unwrap();
    assert_eq!(body.shape, shape);
    assert_eq!(body.inv_mass, capsule.inv_mass);
    assert_eq!(body.inv_inertia_local, capsule.inv_inertia_local);
    assert_eq!(body.rotation, capsule.rotation);
    assert!(
        body.position.is_finite() && body.velocity.is_finite() && body.angular_velocity.is_finite()
    );
    assert!(!body.is_sleeping && !body.is_kinematic && !body.is_sensor);
    assert_eq!(body.force, Vec3::ZERO);
    assert_eq!(body.torque, Vec3::ZERO);
    let contacts = world.last_contacts();
    let triggers = world.trigger_overlaps();
    let mut actual_point = Vec3::ZERO;
    let mut actual_normal = Vec3::ZERO;
    let mut actual_depth = 0.0;
    let mut residual = 0.0;
    let mut opposite_residual = 0.0;
    let observed = if block.is_sensor || !expected.expected_hit {
        assert!(contacts.is_empty(), "{label}: no solid response");
        if block.is_sensor {
            assert!(expected.expected_hit);
            assert_eq!(triggers, &[(ids[0].min(ids[1]), ids[0].max(ids[1]))]);
        } else {
            assert!(triggers.is_empty(), "{label}: genuine corner miss");
        }
        assert_eq!(body.position, at_end.position);
        assert_eq!(body.velocity, at_end.velocity);
        assert_eq!(body.angular_velocity, Vec3::ZERO);
        "control"
    } else {
        assert!(triggers.is_empty());
        assert_eq!(contacts.len(), 1, "{label}: one representative contact");
        let c = contacts[0];
        actual_normal = normal_from_box(c, ids);
        actual_point = c.point;
        actual_depth = c.penetration;
        let (midpoint, legacy) = if case == Case::UniqueTilt {
            assert!(near(actual_normal, expected.outward, GEOMETRY_TOL));
            assert!((actual_depth - expected.penetration).abs() < GEOMETRY_TOL);
            (
                near(actual_point, expected.representative, GEOMETRY_TOL),
                near(actual_point, expected.legacy_point, GEOMETRY_TOL),
            )
        } else {
            assert_eq!(actual_normal, expected.outward);
            assert_eq!(actual_depth, expected.penetration);
            (
                actual_point == expected.representative,
                actual_point == expected.legacy_point,
            )
        };
        if case.candidate() {
            assert_ne!(midpoint, legacy, "{label}: exact tie witness class");
        } else {
            assert!(legacy && midpoint, "{label}: preserve unique/deep contact");
        }
        let desired_point = if legacy {
            expected.legacy_point
        } else {
            expected.representative
        };
        let [want_v, want_w] = analytical_response(at_end, desired_point, side);
        assert!(
            near(body.velocity, want_v, TOL),
            "{label}: normal velocity {:?}",
            body.velocity
        );
        assert!(
            near(body.angular_velocity, want_w, TOL),
            "{label}: angular velocity {:?}",
            body.angular_velocity
        );
        // Existing position correction is independent of the choice of
        // equal-distance witness. Do not alter the depth or separation.
        let separation = (expected.penetration - 0.005).max(0.0) * 0.2;
        let expected_position = end_pose + expected.outward * separation;
        if case == Case::UniqueTilt {
            assert!(near(body.position, expected_position, GEOMETRY_TOL));
        } else {
            assert_eq!(
                body.position, expected_position,
                "{label}: exact separation"
            );
        }
        let arm = c.point - at_end.position;
        let contact_velocity = body.velocity + body.angular_velocity.cross(arm);
        residual = contact_velocity.dot(actual_normal);
        assert!(
            residual.abs() < TOL,
            "{label}: solved representative normal"
        );
        if case == Case::FullPlateau {
            if midpoint {
                assert_eq!(body.velocity, Vec3::ZERO, "{label}: centered impulse");
                assert_eq!(
                    body.angular_velocity,
                    Vec3::ZERO,
                    "{label}: no spurious torque"
                );
            } else {
                // The opposite cap is still closing almost twice as fast
                // despite this arbitrary endpoint being at rest.
                let opposite = Vec3::new(arm.x, -arm.y, arm.z);
                opposite_residual =
                    (body.velocity + body.angular_velocity.cross(opposite)).dot(actual_normal);
                assert!(
                    opposite_residual < -1.3,
                    "{label}: opposite endpoint remains closing"
                );
                assert!(body.angular_velocity.z.abs() > 0.6);
            }
        }
        if case.candidate() {
            if midpoint { "midpoint" } else { "legacy" }
        } else {
            "control"
        }
    };
    println!(
        "R37_PLATEAU case={} side={direction} axial_reverse={reversed_axis} translated={translated} reverse={reverse_ids} observed={observed} broadphase=true contacts={} triggers={} clearance={:?} interval_y={:?} oracle_normal={:?} oracle_depth={:?} legacy_point={:?} midpoint_point={:?} end_pose={:?} inertia_z={:?} actual_point={:?} actual_normal={:?} actual_depth={actual_depth:?} position={:?} velocity={:?} omega={:?} residual={residual:?} opposite_residual={opposite_residual:?}",
        case.label(),
        contacts.len(),
        triggers.len(),
        expected.clearance,
        expected.interval_y,
        expected.outward.to_array(),
        expected.penetration,
        expected.legacy_point.to_array(),
        expected.representative.to_array(),
        at_end.position.to_array(),
        capsule.inv_inertia_local.z,
        actual_point.to_array(),
        actual_normal.to_array(),
        body.position.to_array(),
        body.velocity.to_array(),
        body.angular_velocity.to_array(),
    );
    (observed == "legacy").then_some(label)
}

#[test]
fn capsule_box_external_flat_tie_uses_symmetric_representative() {
    let mut faults = Vec::new();
    for case in CASES {
        for side in [-1, 1] {
            for reversed_axis in [false, true] {
                if case == Case::UniqueTilt && reversed_axis {
                    continue;
                }
                for translated in [false, true] {
                    for reverse_ids in [false, true] {
                        faults.extend(run_case(case, side, reversed_axis, translated, reverse_ids));
                    }
                }
            }
        }
    }
    println!("R37_PLATEAU_COMPLETE rows=88 controls=56 candidates=32 faults={faults:?}");
    assert!(
        faults.is_empty(),
        "R37 guarded external capsule box minimizing-interval endpoint bias: {faults:?}"
    );
}
