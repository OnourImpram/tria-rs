//! R42 test-first: centered coplanar OBB face clipping and support reduction.
//! Independent polygon intersection uses half-plane line pairs, not the
//! renderer/physics clipping traversal or its depth sorting implementation.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, PhysicsMaterial, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const GEOM_TOL: f64 = 3e-4;
const RESPONSE_TOL: f32 = 2e-3;
type Point = [f64; 2];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    y: f32,
    half_xz: f32,
    tilt: f32,
    sensor: bool,
    fixed: bool,
    candidate: bool,
}

const CASES: [Case; 9] = [
    Case {
        name: "candidate",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: false,
        fixed: false,
        candidate: true,
    },
    Case {
        name: "aligned",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: false,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "half_turn",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: false,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "contained",
        y: 1.75,
        half_xz: 0.5,
        tilt: 0.0,
        sensor: false,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "clear",
        y: 2.25,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: false,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "sensor",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: true,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "fixed",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.0,
        sensor: false,
        fixed: true,
        candidate: false,
    },
    Case {
        name: "tilted_positive",
        y: 1.75,
        half_xz: 1.0,
        tilt: 0.125,
        sensor: false,
        fixed: false,
        candidate: false,
    },
    Case {
        name: "tilted_negative",
        y: 1.75,
        half_xz: 1.0,
        tilt: -0.125,
        sensor: false,
        fixed: false,
        candidate: false,
    },
];

const OFFSETS: [(&str, f32, f32); 3] = [
    ("origin", 0.0, 0.0),
    ("positive", 4.0, -3.0),
    ("negative", -4.0, 3.0),
];

fn yaws(case: Case) -> &'static [i32] {
    match case.name {
        "aligned" => &[0],
        "half_turn" => &[180],
        _ => &[-45, 45],
    }
}

fn rotation(yaw: i32, tilt: f32) -> Quat {
    let yaw = match yaw {
        0 => Quat::IDENTITY,
        180 => Quat::new(0.0, 0.0, 1.0, 0.0),
        _ => Quat::from_axis_angle(
            Vec3::Y,
            if yaw < 0 {
                -core::f32::consts::FRAC_PI_4
            } else {
                core::f32::consts::FRAC_PI_4
            },
        )
        .unwrap(),
    };
    let tilt = Quat::from_axis_angle(Vec3::X, tilt).unwrap();
    (tilt * yaw).try_normalize().unwrap()
}

// The exact represented quaternion is the input to an independent f64
// rotation, deliberately not Mat3::from_quat / the collision implementation.
fn axes(q: Quat) -> [[f64; 3]; 3] {
    let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
    let n = (w * w + x * x + y * y + z * z).sqrt();
    let (w, x, y, z) = (w / n, x / n, y / n, z / n);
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

fn distance(a: Point, b: Point) -> f64 {
    (a[0] - b[0]).hypot(a[1] - b[1])
}

// Intersect eight closed half-planes on the fixed box's top face y=1.
// Any polygon corner is the intersection of two boundary lines satisfying
// all eight inequalities. Flat faces are centered in XZ. For the tilted
// control, dynamic side strips are shifted by their represented Y component.
fn polygon(basis: [[f64; 3]; 3], half: f64, center_y: f64) -> Vec<Point> {
    let mut planes = vec![
        [1.0, 0.0, 1.0],
        [-1.0, 0.0, 1.0],
        [0.0, 1.0, 1.0],
        [0.0, -1.0, 1.0],
    ];
    for i in [0, 2] {
        let [x, y, z] = basis[i];
        for sign in [-1.0, 1.0] {
            planes.push([sign * x, sign * z, half + sign * y * (center_y - 1.0)]);
        }
    }
    let mut vertices = Vec::new();
    for (i, &[a, b, d]) in planes.iter().enumerate() {
        for &[e, f, g] in &planes[i + 1..] {
            let determinant = a * f - b * e;
            if determinant.abs() < 1e-12 {
                continue;
            }
            let p = [(d * f - b * g) / determinant, (a * g - d * e) / determinant];
            if planes
                .iter()
                .all(|&[x, z, c]| x * p[0] + z * p[1] <= c + 1e-9)
                && !vertices.iter().any(|&q| distance(p, q) < 1e-7)
            {
                vertices.push(p);
            }
        }
    }
    vertices
}

fn penetration(p: Point, normal: [f64; 3], center_y: f64) -> f64 {
    1.0 + normal[0] * p[0] + normal[1] * (1.0 - center_y) + normal[2] * p[1]
}

// Positive margin means the center is strictly inside the retained convex
// hull. Sorting by angle around the point centroid is independent of the
// reported manifold order; points are already verified distinct boundary
// vertices of a convex polygon.
fn support_margin(points: &[Point]) -> f64 {
    let centroid = points
        .iter()
        .fold([0.0, 0.0], |s, p| [s[0] + p[0], s[1] + p[1]]);
    let centroid = centroid.map(|x| x / points.len() as f64);
    let mut sorted = points.to_vec();
    let angle = |p: &Point| (p[1] - centroid[1]).atan2(p[0] - centroid[0]);
    sorted.sort_by(|a, b| angle(a).total_cmp(&angle(b)));
    let mut result = f64::INFINITY;
    for (i, &a) in sorted.iter().enumerate() {
        let b = sorted[(i + 1) % sorted.len()];
        let edge = [b[0] - a[0], b[1] - a[1]];
        let signed = (edge[1] * a[0] - edge[0] * a[1]) / edge[0].hypot(edge[1]);
        result = result.min(signed);
    }
    result
}

// Strict positive means every selected witness lies on one side of the
// center. A sum of nonnegative normal impulses cannot cancel linear impact
// without transverse angular momentum in this geometry.
fn half_space_margin(points: &[Point]) -> f64 {
    let s = points
        .iter()
        .fold([0.0, 0.0], |s, p| [s[0] + p[0], s[1] + p[1]]);
    let n = s[0].hypot(s[1]);
    if n < 1e-12 {
        return 0.0;
    }
    points
        .iter()
        .map(|p| (p[0] * s[0] + p[1] * s[1]) / n)
        .fold(f64::INFINITY, f64::min)
}

fn canonical(a: BodyId, b: BodyId) -> (BodyId, BodyId) {
    (a.min(b), a.max(b))
}

#[test]
fn flat_octagon_contact_support_remains_centered() {
    let mut rows = 0;
    let mut candidates = 0;
    let mut controls = 0;
    let mut faults = Vec::new();
    for case in CASES {
        for &yaw in yaws(case) {
            for (offset, x, z) in OFFSETS {
                for reverse in [false, true] {
                    let rot = rotation(yaw, case.tilt);
                    let basis = axes(rot);
                    let initial = Vec3::new(x, case.y, z);
                    let initial_velocity = if case.fixed { Vec3::ZERO } else { -Vec3::Y };
                    let end_pose = initial + initial_velocity * DT;
                    let center_y = f64::from(end_pose.y);
                    let mut actor = RigidBody::dynamic_box(
                        initial,
                        Vec3::new(case.half_xz, 1.0, case.half_xz),
                        if case.fixed { 0.0 } else { 1.0 },
                    );
                    actor.rotation = rot;
                    actor.velocity = initial_velocity;
                    actor.linear_damping = 0.0;
                    actor.angular_damping = 0.0;
                    actor.material = PhysicsMaterial {
                        restitution: 0.0,
                        friction: 0.0,
                    };
                    assert_eq!(actor.inv_mass, if case.fixed { 0.0 } else { 1.0 });
                    assert!(actor.inv_inertia_local.is_finite());
                    let mut support = RigidBody::static_box(Vec3::new(x, 0.0, z), Vec3::splat(1.0))
                        .with_sensor(case.sensor);
                    support.material = actor.material;
                    let mut actor_end = actor;
                    actor_end.position = end_pose;
                    assert_eq!(
                        actor_end
                            .world_aabb()
                            .unwrap()
                            .touches(support.world_aabb().unwrap()),
                        case.name != "clear",
                        "independent fixture broadphase reach"
                    );
                    let mut world = PhysicsWorld::new(Vec3::ZERO);
                    world.sleep_enabled = false;
                    world.solver_iterations = 64;
                    let (body, fixed) = if reverse {
                        let fixed = world.add_body(support);
                        let body = world.add_body(actor);
                        (body, fixed)
                    } else {
                        let body = world.add_body(actor);
                        let fixed = world.add_body(support);
                        (body, fixed)
                    };
                    let oracle = polygon(basis, f64::from(case.half_xz), center_y);
                    let expected_vertices =
                        if matches!(case.name, "aligned" | "half_turn" | "contained") {
                            4
                        } else {
                            8
                        };
                    assert_eq!(oracle.len(), expected_vertices, "oracle polygon");
                    world.step(DT);
                    let contacts = world.last_contacts();
                    let state = *world.body(body).unwrap();
                    let no_solid = case.sensor || case.fixed || case.name == "clear";
                    assert_eq!(world.body(fixed), Some(&support));
                    assert!(state.position.is_finite());
                    assert!(state.velocity.is_finite());
                    assert!(state.angular_velocity.is_finite());
                    assert_eq!(state.rotation, rot);
                    assert_eq!((state.force, state.torque), (Vec3::ZERO, Vec3::ZERO));
                    assert!(!state.is_sleeping);
                    assert_eq!(contacts.len(), if no_solid { 0 } else { 4 });
                    if case.sensor {
                        assert_eq!(world.trigger_overlaps().len(), 1);
                        let (a, b) = world.trigger_overlaps()[0];
                        assert_eq!(canonical(a, b), canonical(body, fixed));
                    } else {
                        assert!(world.trigger_overlaps().is_empty());
                    }
                    let mut points = Vec::new();
                    let mut depths = Vec::new();
                    let mut observed_normal = Vec3::ZERO;
                    let mut actual_vertices = Vec::new();
                    for c in contacts {
                        assert_eq!((c.body_a, c.body_b), canonical(body, fixed));
                        let normal = if c.body_a == body {
                            -c.normal
                        } else {
                            c.normal
                        };
                        if points.is_empty() {
                            observed_normal = normal;
                        } else {
                            assert_eq!(normal, observed_normal);
                        }
                        assert!(c.point.is_finite() && c.penetration.is_finite());
                        assert!(c.penetration > 0.0);
                        let p = c.point.to_array().map(f64::from);
                        let depth = f64::from(c.penetration);
                        let normal_wide = normal.to_array().map(f64::from);
                        let local_vertex = if case.tilt == 0.0 {
                            assert_eq!(normal, Vec3::Y);
                            assert_eq!(c.penetration, 2.0 - end_pose.y);
                            assert!((p[1] - center_y * 0.5).abs() <= GEOM_TOL);
                            [p[0] - f64::from(x), p[2] - f64::from(z)]
                        } else {
                            for i in 0..3 {
                                assert!((normal_wide[i] - basis[1][i]).abs() < GEOM_TOL);
                            }
                            // Dynamic tilted bottom is the reference face;
                            // recover the fixed top incident witness from the
                            // midpoint and the reported penetration.
                            let v = core::array::from_fn::<_, 3, _>(|i| {
                                p[i] + normal_wide[i] * depth * 0.5
                            });
                            assert!((v[1] - 1.0).abs() <= GEOM_TOL);
                            let p = [v[0] - f64::from(x), v[2] - f64::from(z)];
                            assert!((depth - penetration(p, basis[1], center_y)).abs() <= GEOM_TOL);
                            p
                        };
                        assert!(oracle.iter().any(|&p| distance(p, local_vertex) < GEOM_TOL));
                        assert!(
                            !actual_vertices
                                .iter()
                                .any(|&p| distance(p, local_vertex) < GEOM_TOL)
                        );
                        actual_vertices.push(local_vertex);
                        points.push(c.point.to_array());
                        depths.push(c.penetration);
                    }
                    let mut margin = 0.0;
                    let mut one_side = 0.0;
                    let mut fault = false;
                    let omega = state.angular_velocity.length();
                    if no_solid {
                        assert_eq!(state.position, end_pose);
                        assert_eq!(state.velocity, initial_velocity);
                        assert_eq!(state.angular_velocity, Vec3::ZERO);
                    } else if case.tilt != 0.0 {
                        let mut expected: Vec<_> = oracle
                            .iter()
                            .map(|&p| penetration(p, basis[1], center_y))
                            .collect();
                        expected.sort_by(|a, b| b.total_cmp(a));
                        assert!(expected[0] - expected[3] > 0.05);
                        for (&actual, expected) in depths.iter().zip(expected) {
                            assert!((f64::from(actual) - expected).abs() <= GEOM_TOL);
                        }
                        assert!(state.velocity.length() < 2.0 && omega < 2.0);
                    } else {
                        assert_eq!(state.position.x, initial.x);
                        assert_eq!(state.position.z, initial.z);
                        assert_eq!(state.velocity.x, 0.0);
                        assert_eq!(state.velocity.z, 0.0);
                        assert_eq!(state.angular_velocity.y, 0.0);
                        margin = support_margin(&actual_vertices);
                        one_side = half_space_margin(&actual_vertices);
                        if case.candidate && margin < -0.2 {
                            // Independent geometric impossibility, not merely
                            // a different point order or finite-iteration error.
                            assert!(one_side > 0.3);
                            assert!(state.velocity.y < -0.12 && omega > 0.3);
                            fault = true;
                            faults.push(format!("{}:{yaw}:{offset}:{reverse}", case.name));
                        } else {
                            assert!(margin > 0.15);
                            assert!(state.velocity.y.abs() < RESPONSE_TOL && omega < RESPONSE_TOL);
                        }
                    }
                    if case.candidate {
                        candidates += 1;
                    } else {
                        controls += 1;
                    }
                    println!(
                        "R42_BOX_FACE_ROW {{\"case\":\"{}\",\"yaw\":{yaw},\"offset\":\"{offset}\",\"reverse\":{reverse},\"actor_id\":{},\"fixed_id\":{},\"q\":{:?},\"initial\":{:?},\"end_pose\":{:?},\"contacts\":{},\"triggers\":{},\"oracle_vertices\":{},\"normal\":{:?},\"points\":{:?},\"depths\":{:?},\"margin\":{margin:?},\"one_side\":{one_side:?},\"position\":{:?},\"velocity\":{:?},\"angular\":{:?},\"state\":true,\"fault\":{fault}}}",
                        case.name,
                        body.0,
                        fixed.0,
                        [rot.w, rot.x, rot.y, rot.z],
                        initial.to_array(),
                        end_pose.to_array(),
                        contacts.len(),
                        world.trigger_overlaps().len(),
                        oracle.len(),
                        observed_normal.to_array(),
                        points,
                        depths,
                        state.position.to_array(),
                        state.velocity.to_array(),
                        state.angular_velocity.to_array(),
                    );
                    rows += 1;
                }
            }
        }
    }
    assert_eq!((rows, controls, candidates), (96, 84, 12));
    println!(
        "R42_BOX_FACE_SUMMARY rows={rows} controls={controls} candidates={candidates} faults={}",
        faults.len()
    );
    assert!(
        faults.is_empty(),
        "R42_BOX_FACE_UNBALANCED {}",
        faults.join(",")
    );
}
