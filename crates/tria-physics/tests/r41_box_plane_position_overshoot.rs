//! R41 finite static-plane correction: independent contact geometry and displacement bound.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, PhysicsWorld, RigidBody};

const TOL: f64 = 1e-5;
const SLOP: f32 = 0.005;
const PERCENT: f32 = 0.2;
const DT: f32 = 1.0 / 64.0;

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    center: f32,
    half: f32,
    sensor: bool,
    immovable: bool,
    candidate: bool,
}

const CASES: [Case; 10] = [
    Case {
        name: "shallow",
        center: 0.25,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: false,
    },
    Case {
        name: "ordinary",
        center: -0.125,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: false,
    },
    Case {
        name: "full_nonover",
        center: -0.75,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: false,
    },
    Case {
        name: "deep_1",
        center: -1.0,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: true,
    },
    Case {
        name: "deep_1_5",
        center: -1.5,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: true,
    },
    Case {
        name: "deep_2",
        center: -2.0,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: true,
    },
    Case {
        name: "clear",
        center: 0.75,
        half: 0.5,
        sensor: false,
        immovable: false,
        candidate: false,
    },
    Case {
        name: "sensor",
        center: -1.5,
        half: 0.5,
        sensor: true,
        immovable: false,
        candidate: false,
    },
    Case {
        name: "static",
        center: -1.5,
        half: 0.5,
        sensor: false,
        immovable: true,
        candidate: false,
    },
    Case {
        name: "small",
        center: -0.125,
        half: 0.03125,
        sensor: false,
        immovable: false,
        candidate: false,
    },
];

fn projection(position: Vec3, normal: Vec3) -> f64 {
    f64::from(position.x) * f64::from(normal.x)
        + f64::from(position.y) * f64::from(normal.y)
        + f64::from(position.z) * f64::from(normal.z)
}

fn bottom(position: Vec3, normal: Vec3, offset: f32, half: f32) -> f64 {
    projection(position, normal) - f64::from(offset) - f64::from(half)
}

// All finite axes are cardinal and the box is an identity-rotation cube.
// The bottom/top coordinate gives four actual corners at each plane distance.
fn geometric_depths(case: Case, position: Vec3, normal: Vec3, offset: f32) -> Vec<f32> {
    if case.sensor || case.immovable {
        return Vec::new();
    }
    let center = projection(position, normal) - f64::from(offset);
    let half = f64::from(case.half);
    let mut depths = Vec::new();
    for signed_corner in [center - half, center + half] {
        if signed_corner < 0.0 {
            depths.extend([-signed_corner as f32; 4]);
        }
    }
    depths
}

// Independent represented-coordinate arithmetic for the existing normal-size
// relaxation: derive depth from geometry, never from solver-produced rows.
fn legacy_normal_size_position(start: f32, depths: &[f32]) -> f32 {
    let mut result = start;
    for &depth in depths {
        result += (depth - SLOP).max(0.0) * PERCENT;
    }
    result
}

fn check_quiet(
    world: &PhysicsWorld,
    body: BodyId,
    plane: BodyId,
    original_plane: RigidBody,
    normal: Vec3,
    original_tangent: Vec3,
) -> Vec3 {
    let state = world.body(body).unwrap();
    assert!(state.position.is_finite());
    assert_eq!(state.rotation, Quat::IDENTITY);
    assert_eq!(state.velocity, Vec3::ZERO);
    assert_eq!(state.angular_velocity, Vec3::ZERO);
    assert_eq!(state.force, Vec3::ZERO);
    assert_eq!(state.torque, Vec3::ZERO);
    assert!(!state.is_sleeping);
    assert_eq!(
        state.position - normal * state.position.dot(normal),
        original_tangent
    );
    assert_eq!(world.body(plane), Some(&original_plane));
    state.position
}

fn check_triggers(world: &PhysicsWorld, case: Case, body: BodyId, plane: BodyId) {
    if case.sensor {
        assert_eq!(world.trigger_overlaps(), &[(body, plane)]);
    } else {
        assert!(world.trigger_overlaps().is_empty());
    }
}

#[test]
fn box_plane_position_correction_does_not_eject_finite_box() {
    let mut faults = Vec::new();
    let mut rows = 0;
    let mut controls = 0;
    let mut candidates = 0;
    for case in CASES {
        for (axis, normal) in [
            ("positive_y", Vec3::Y),
            ("negative_y", -Vec3::Y),
            ("positive_x", Vec3::X),
            ("positive_z", Vec3::Z),
        ] {
            for offset in [-4.0, 0.0, 4.0] {
                for reverse in [false, true] {
                    // Dyadic coordinates and half extents keep the represented
                    // initial geometry exact even in the translated controls.
                    let tangent = if normal.x == 0.0 {
                        Vec3::X * 0.75
                    } else {
                        Vec3::Y * 0.75
                    };
                    let initial = tangent + normal * (offset + case.center);
                    let cuboid = RigidBody::dynamic_box(
                        initial,
                        Vec3::splat(case.half),
                        if case.immovable { 0.0 } else { 1.0 },
                    );
                    assert_eq!(cuboid.inv_mass, if case.immovable { 0.0 } else { 1.0 });
                    assert!(cuboid.inv_inertia_local.is_finite());
                    let support = RigidBody::static_plane(normal, offset).with_sensor(case.sensor);
                    let mut world = PhysicsWorld::new(Vec3::ZERO);
                    world.sleep_enabled = false;
                    let (body, plane) = if reverse {
                        let plane = world.add_body(support);
                        let body = world.add_body(cuboid);
                        (body, plane)
                    } else {
                        let body = world.add_body(cuboid);
                        let plane = world.add_body(support);
                        (body, plane)
                    };
                    let d = geometric_depths(case, initial, normal, offset);
                    let start = initial.dot(normal);
                    let legacy = if case.name == "small" {
                        // Existing small-body residual-aware branch.
                        -f64::from(case.half) * f64::from(0.05_f32)
                    } else {
                        f64::from(legacy_normal_size_position(start, &d))
                            - f64::from(offset)
                            - f64::from(case.half)
                    };
                    let before = bottom(initial, normal, offset, case.half);
                    assert_eq!(before, f64::from(case.center) - f64::from(case.half));
                    world.step(DT);
                    let contacts = world.last_contacts();
                    assert_eq!(contacts.len(), d.len(), "{} {axis}", case.name);
                    for (contact, depth) in contacts.iter().zip(&d) {
                        assert_eq!((contact.body_a, contact.body_b), (body, plane));
                        assert_eq!(contact.normal, -normal);
                        assert_eq!(contact.penetration, *depth);
                        assert!(contact.point.is_finite());
                        assert_eq!(projection(contact.point, normal), f64::from(offset));
                    }
                    let first_count = contacts.len();
                    let deepest = d.first().copied().unwrap_or(0.0);
                    let shallowest = d.last().copied().unwrap_or(0.0);
                    check_triggers(&world, case, body, plane);
                    let first_triggers = world.trigger_overlaps().len();
                    let first = check_quiet(&world, body, plane, support, normal, tangent);
                    let first_bottom = bottom(first, normal, offset, case.half);

                    let fault = if case.candidate {
                        // A fix may retain some penetration. This invariant is
                        // not an exact one-iteration convergence requirement.
                        candidates += 1;
                        assert_eq!(d.len(), 8);
                        assert!(legacy > 0.08, "independent overshoot prerequisite");
                        let advance = first_bottom - before;
                        let deepest_rows = 4.0 * f64::from((deepest - SLOP) * PERCENT);
                        assert!(
                            advance >= deepest_rows - TOL,
                            "correction must not suppress ordinary deepest-row progress"
                        );
                        if first_bottom > TOL {
                            // A valid baseline must explain the ejection by the
                            // specific legacy sum, not an unrelated instability.
                            assert!(
                                (first_bottom - legacy).abs() <= TOL,
                                "unexplained finite gap"
                            );
                            true
                        } else {
                            false
                        }
                    } else {
                        controls += 1;
                        if case.name == "small" {
                            assert!((first_bottom - legacy).abs() <= TOL);
                        } else {
                            assert_eq!(
                                first.dot(normal).to_bits(),
                                legacy_normal_size_position(start, &d).to_bits()
                            );
                        }
                        false
                    };

                    // No external motion in the second step either. The old
                    // separated/ejected cube has no contact and stays there.
                    world.step(DT);
                    let second_count = world.last_contacts().len();
                    check_triggers(&world, case, body, plane);
                    let second_triggers = world.trigger_overlaps().len();
                    let second = check_quiet(&world, body, plane, support, normal, tangent);
                    let second_bottom = bottom(second, normal, offset, case.half);
                    if fault {
                        assert_eq!(second_count, 0);
                        assert_eq!(second, first);
                        faults.push(format!("{}:{axis}:{offset}:{reverse}", case.name));
                    } else if case.sensor || case.immovable || case.name == "clear" {
                        assert_eq!(second_count, 0);
                        assert_eq!(first, initial);
                        assert_eq!(second, initial);
                    } else {
                        assert!(
                            second_bottom <= TOL && second_bottom >= first_bottom - TOL,
                            "unexpected second step separation"
                        );
                    }

                    println!(
                        "R41_BOX_PLANE_ROW case={} axis={axis} offset={offset} reverse={reverse} contacts={first_count} deepest={deepest:.9} shallowest={shallowest:.9} initial={before:.9} legacy={legacy:.9} first={first_bottom:.9} second={second_bottom:.9} second_contacts={second_count} first_triggers={first_triggers} second_triggers={second_triggers} quiet=true fault={fault}",
                        case.name
                    );
                    rows += 1;
                }
            }
        }
    }
    assert_eq!((rows, controls, candidates), (240, 168, 72));
    println!(
        "R41_BOX_PLANE_SUMMARY rows={rows} controls={controls} candidates={candidates} faults={}",
        faults.len()
    );
    assert!(
        faults.is_empty(),
        "R41_BOX_PLANE_OVERSHOOT {}",
        faults.join(",")
    );
}
