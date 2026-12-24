//! R33 guarded near-parallel OBB separating-axis diagnostic.
//! An independent full f64 SAT on represented quaternion/center inputs is
//! the oracle. Broadphase overlap is not a solid manifold or sensor overlap.
//! A fixture or control failure is inconclusive, not the expected false hit.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, Broadphase, ColliderShape, PhysicsWorld, RigidBody};

type Wide = [f64; 3];

fn wide(v: Vec3) -> Wide {
    [f64::from(v.x), f64::from(v.y), f64::from(v.z)]
}

fn dot(a: Wide, b: Wide) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: Wide, b: Wide) -> Wide {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn axes(q: Quat) -> [Wide; 3] {
    let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
    let len = (w * w + x * x + y * y + z * z).sqrt();
    assert!(len.is_finite() && len > 0., "R33 GUARD: invalid rotation");
    let [w, x, y, z] = [w, x, y, z].map(|v| v / len);
    // Independent normalized f64 quaternion expansion, not Mat3::from_quat
    // or the native SAT cutoff.
    [
        [
            1. - 2. * (y * y + z * z),
            2. * (x * y + w * z),
            2. * (x * z - w * y),
        ],
        [
            2. * (x * y - w * z),
            1. - 2. * (x * x + z * z),
            2. * (y * z + w * x),
        ],
        [
            2. * (x * z + w * y),
            2. * (y * z - w * x),
            1. - 2. * (x * x + y * y),
        ],
    ]
}

fn projection_radius(axes: [Wide; 3], half: Wide, unit: Wide) -> f64 {
    (0..3).map(|i| half[i] * dot(axes[i], unit).abs()).sum()
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Axis {
    FaceA(usize),
    FaceB(usize),
    Cross(usize, usize),
}

#[derive(Clone, Copy, Debug)]
struct Projection {
    axis: Axis,
    length_squared: f64,
    overlap: f64,
}

fn full_sat(a: RigidBody, b: RigidBody, half: Vec3) -> Vec<Projection> {
    let aa = axes(a.rotation);
    let bb = axes(b.rotation);
    let pa = wide(a.position);
    let pb = wide(b.position);
    let delta = core::array::from_fn(|i| pb[i] - pa[i]);
    let half = wide(half);
    let mut out = Vec::new();
    let mut record = |axis: Axis, raw: Wide| {
        let length_squared = dot(raw, raw);
        assert!(length_squared.is_finite(), "R33 GUARD: nonfinite axis");
        if length_squared == 0. {
            return; // Exactly degenerate, never an arbitrary angular cutoff.
        }
        let unit = raw.map(|x| x / length_squared.sqrt());
        let overlap =
            projection_radius(aa, half, unit) + projection_radius(bb, half, unit)
                - dot(delta, unit).abs();
        assert!(overlap.is_finite(), "R33 GUARD: nonfinite oracle projection");
        out.push(Projection {
            axis,
            length_squared,
            overlap,
        });
    };
    for (i, (&a, &b)) in aa.iter().zip(&bb).enumerate() {
        record(Axis::FaceA(i), a);
        record(Axis::FaceB(i), b);
    }
    for (i, &a) in aa.iter().enumerate() {
        for (j, &b) in bb.iter().enumerate() {
            record(Axis::Cross(i, j), cross(a, b));
        }
    }
    out
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    q_component: f32,
    separation: f32,
    overlap: bool,
    broadphase: bool,
}

const CASES: [Case; 7] = [
    Case {
        name: "near_miss",
        q_component: 0.00028,
        separation: 0.02025,
        overlap: false,
        broadphase: true,
    },
    Case {
        name: "near_overlap",
        q_component: 0.00028,
        separation: 0.01975,
        overlap: true,
        broadphase: true,
    },
    Case {
        name: "above_cutoff_miss",
        q_component: 0.00045,
        separation: 0.02025,
        overlap: false,
        broadphase: true,
    },
    Case {
        name: "clear_miss",
        q_component: 0.00028,
        separation: 0.021,
        overlap: false,
        broadphase: false,
    },
    Case {
        name: "parallel_overlap",
        q_component: 0.,
        separation: 0.01975,
        overlap: true,
        broadphase: true,
    },
    Case {
        name: "parallel_miss",
        q_component: 0.,
        separation: 0.02025,
        overlap: false,
        broadphase: false,
    },
    Case {
        name: "ordinary_overlap",
        q_component: 0.03,
        separation: 0.01975,
        overlap: true,
        broadphase: true,
    },
];

fn assert_pose_unchanged(a: RigidBody, b: &RigidBody) {
    assert_eq!(a.position, b.position, "R33 GUARD: unexpected translation");
    assert_eq!(a.rotation, b.rotation, "R33 GUARD: unexpected rotation");
    assert_eq!(a.velocity, b.velocity, "R33 GUARD: unexpected velocity");
    assert_eq!(
        a.angular_velocity, b.angular_velocity,
        "R33 GUARD: unexpected angular velocity"
    );
}

#[test]
fn near_parallel_obb_separation_matches_full_sat_for_solids_and_sensors() {
    let half = Vec3::new(1., 0.01, 0.01);
    let mut misses = Vec::new();
    for case in CASES {
        for translated in [false, true] {
            let origin = if translated {
                Vec3::new(-2., 3., 4.)
            } else {
                Vec3::ZERO
            };
            for reverse in [false, true] {
                for sensor in [false, true] {
                    let fixed = if sensor {
                        RigidBody::sensor_box(origin, half)
                    } else {
                        RigidBody::static_box(origin, half)
                    };
                    let mut moving = RigidBody::try_dynamic(
                        origin + Vec3::new(0., -case.separation, case.separation),
                        ColliderShape::Box { half_extents: half },
                        1.,
                    )
                    .unwrap();
                    moving.rotation = Quat::new(1., 0., -case.q_component, case.q_component);
                    let (a, b) = if reverse {
                        (moving, fixed)
                    } else {
                        (fixed, moving)
                    };
                    // Use exact represented positions in actual ID order.
                    let oracle = full_sat(a, b, half);
                    let min = oracle
                        .iter()
                        .map(|p| p.overlap)
                        .fold(f64::INFINITY, f64::min);
                    let cross00 = oracle.iter().find(|p| p.axis == Axis::Cross(0, 0));
                    let cross00_len2 = cross00.map_or(0., |p| p.length_squared);
                    assert_eq!(
                        min > 0.,
                        case.overlap,
                        "R33 GUARD: oracle class changed for {}",
                        case.name
                    );
                    assert!(
                        min.abs() > 0.0001,
                        "R33 GUARD: ambiguous near-touching oracle"
                    );
                    if matches!(case.name, "near_miss" | "above_cutoff_miss") {
                        let separators: Vec<_> = oracle
                            .iter()
                            .filter(|p| p.overlap < 0.)
                            .map(|p| p.axis)
                            .collect();
                        assert_eq!(
                            separators,
                            vec![Axis::Cross(0, 0)],
                            "R33 GUARD: cross axis no longer sole separator"
                        );
                        assert!(
                            (-0.00036..-0.00035).contains(&min),
                            "R33 GUARD: unexpected analytic gap {min}"
                        );
                        if case.name == "near_miss" {
                            let retained_min = oracle
                                .iter()
                                .filter(|p| p.length_squared >= 1e-6)
                                .map(|p| p.overlap)
                                .fold(f64::INFINITY, f64::min);
                            assert!(
                                (6e-7..1e-6).contains(&cross00_len2)
                                    && retained_min > 0.00030,
                                "R33 GUARD: candidate no longer isolates skipped cross axis"
                            );
                        } else {
                            assert!(
                                cross00_len2 > 1e-6,
                                "R33 GUARD: above-cutoff control axis is below cutoff"
                            );
                        }
                    }
                    if case.q_component == 0. {
                        assert_eq!(cross00_len2, 0., "R33 GUARD: not exactly parallel");
                    }

                    let aabb_a = a.world_aabb().unwrap();
                    let aabb_b = b.world_aabb().unwrap();
                    assert_eq!(
                        aabb_a.touches(aabb_b),
                        case.broadphase,
                        "R33 GUARD: AABB premise changed"
                    );
                    let mut w = PhysicsWorld::new(Vec3::ZERO);
                    let id_a = w.add_body(a);
                    let id_b = w.add_body(b);
                    let pair = (id_a.min(id_b), id_a.max(id_b));
                    let mut broadphase = Broadphase::default();
                    broadphase.insert(id_a, aabb_a);
                    broadphase.insert(id_b, aabb_b);
                    let expected_candidates = if case.broadphase {
                        vec![pair]
                    } else {
                        Vec::new()
                    };
                    assert_eq!(
                        broadphase.candidate_pairs(),
                        expected_candidates,
                        "R33 GUARD: broadphase premise changed"
                    );
                    assert_eq!(id_a, BodyId(0));
                    assert_eq!(id_b, BodyId(1));
                    let moving_id = if reverse { id_a } else { id_b };
                    let fixed_id = if reverse { id_b } else { id_a };
                    w.step(1. / 60.);
                    assert_pose_unchanged(fixed, w.body(fixed_id).unwrap());
                    let after = w.body(moving_id).unwrap();
                    assert!(
                        after.position.is_finite()
                            && after.velocity.is_finite()
                            && after.angular_velocity.is_finite(),
                        "R33 GUARD: invalid dynamic output"
                    );
                    let actual = if sensor {
                        assert!(
                            w.last_contacts().is_empty(),
                            "R33 GUARD: sensor emitted solid manifold"
                        );
                        assert_pose_unchanged(moving, after);
                        assert!(
                            w.trigger_overlaps().is_empty()
                                || w.trigger_overlaps() == [pair].as_slice(),
                            "R33 GUARD: unexpected trigger identity/multiplicity"
                        );
                        !w.trigger_overlaps().is_empty()
                    } else {
                        assert!(
                            w.trigger_overlaps().is_empty(),
                            "R33 GUARD: solid emitted trigger"
                        );
                        assert!(
                            w.last_contacts().iter().all(|c| {
                                (c.body_a.min(c.body_b), c.body_a.max(c.body_b)) == pair
                                    && c.point.is_finite()
                                    && c.normal.is_finite()
                                    && c.penetration.is_finite()
                                    && c.penetration >= 0.
                            }),
                            "R33 GUARD: invalid solid manifold"
                        );
                        !w.last_contacts().is_empty()
                    };
                    if !actual {
                        assert_pose_unchanged(moving, after);
                    }
                    println!(
                        "R33 obb case={} translated={translated} reverse={reverse} sensor={sensor} oracle_overlap={} min_overlap={min:.12e} cross00_len2={cross00_len2:.12e} broadphase={} actual={actual} contacts={} triggers={}",
                        case.name,
                        case.overlap,
                        case.broadphase,
                        w.last_contacts().len(),
                        w.trigger_overlaps().len(),
                    );
                    if case.name == "near_miss" {
                        if actual {
                            misses.push((translated, reverse, sensor));
                        }
                    } else {
                        assert_eq!(
                            actual, case.overlap,
                            "R33 GUARD: control class {} changed",
                            case.name
                        );
                    }
                }
            }
        }
    }
    assert!(
        misses.is_empty(),
        "R33 guard-valid separated near-parallel OBB produced false manifolds/triggers: {misses:?}"
    );
}
