//! Guarded discrete contact of a long positive-height capsule at an exposed mesh edge.
//!
//! The independent oracle minimizes the distance to the finite exposed edge on
//! represented endpoint coordinates. The legacy f32 line-line calculation is
//! reproduced only as a diagnosis guard, not as the geometric oracle.

use tria_geometry::{Aabb, MeshData};
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, ContactManifold, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const HALF: f32 = 5.0;
const RADIUS: f32 = 0.02839;
const MISS_RADIUS: f32 = 0.02820;
const VELOCITY: Vec3 = Vec3::new(0.0, -0.125, 0.125);
const POINT_TOL: f32 = 0.0005;
const NORMAL_TOL: f32 = 0.0002;
const DEPTH_TOL: f32 = 5e-6;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Case {
    NearSkipped,
    NearCancelled,
    OldInterior,
    ParallelCaps,
    MissSkipped,
    MissCancelled,
    BackfaceSkipped,
    BackfaceCancelled,
    Seam,
}

const CASES: [Case; 9] = [
    Case::NearSkipped,
    Case::NearCancelled,
    Case::OldInterior,
    Case::ParallelCaps,
    Case::MissSkipped,
    Case::MissCancelled,
    Case::BackfaceSkipped,
    Case::BackfaceCancelled,
    Case::Seam,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::NearSkipped => "near_skipped",
            Self::NearCancelled => "near_cancelled",
            Self::OldInterior => "old_interior",
            Self::ParallelCaps => "parallel_caps",
            Self::MissSkipped => "miss_skipped",
            Self::MissCancelled => "miss_cancelled",
            Self::BackfaceSkipped => "backface_skipped",
            Self::BackfaceCancelled => "backface_cancelled",
            Self::Seam => "seam",
        }
    }

    fn candidate(self) -> bool {
        matches!(self, Self::NearSkipped | Self::NearCancelled)
    }

    fn miss(self) -> bool {
        matches!(self, Self::MissSkipped | Self::MissCancelled)
    }

    fn backface(self) -> bool {
        matches!(self, Self::BackfaceSkipped | Self::BackfaceCancelled)
    }

    fn slope(self) -> f32 {
        match self {
            Self::NearSkipped | Self::MissSkipped | Self::BackfaceSkipped | Self::Seam => 0.0005,
            Self::NearCancelled | Self::MissCancelled | Self::BackfaceCancelled => 0.002,
            Self::OldInterior => 0.0025,
            Self::ParallelCaps => 0.0,
        }
    }

    fn expected_contact_count(self) -> usize {
        match self {
            Self::NearSkipped | Self::NearCancelled | Self::OldInterior => 1,
            Self::ParallelCaps | Self::Seam => 2,
            _ => 0,
        }
    }
}

fn mesh(case: Case) -> MeshData {
    // The exposed base spans (-10,0,0)..(10,0,0), with +Y face normal
    // and the entire first triangle on z>=0. Two triangles in Seam share
    // that base, have +Y normals, and extend to opposite sides.
    let mut vertices = vec![
        Vec3::new(10.0, 0.0, 0.0),
        Vec3::new(-10.0, 0.0, 0.0),
        Vec3::new(0.0, 0.0, 10.0),
    ];
    let mut indices = vec![0, 1, 2];
    if case == Case::Seam {
        vertices.push(Vec3::new(0.0, 0.0, -10.0));
        indices.extend([1, 0, 3]);
    }
    MeshData::from_positions(vertices, indices).expect("valid triangle mesh")
}

fn actor(case: Case, translation: Vec3) -> RigidBody {
    let radius = if case.miss() { MISS_RADIUS } else { RADIUS };
    let y = if case.backface() { -0.02 } else { 0.02 };
    let center = translation + Vec3::new(0.0, y, -0.02);
    let shape = ColliderShape::Capsule {
        radius,
        half_height: HALF,
    };
    let mut body = RigidBody::try_dynamic(center - VELOCITY * DT, shape, 1.0)
        .expect("checked ordinary finite capsule");
    let slope = case.slope();
    let w = if case.backface() {
        1.0 - slope
    } else {
        1.0 + slope
    };
    // Mirroring the small Y tilt gives a genuinely interior backside
    // closest pair, rather than a trivial backside endpoint witness.
    body.rotation = Quat::new(w, slope, 0.0, -1.0).try_normalize().unwrap();
    body.velocity = VELOCITY;
    body.linear_damping = 0.0;
    body.angular_damping = 0.0;
    body.material.restitution = 0.0;
    body.material.friction = 0.0;
    body
}

struct Oracle {
    ends: [Vec3; 2],
    share: f64,
    point: Vec3,
    normal: Vec3,
    distance: f64,
    endpoint_distances: [f64; 2],
    sin2: f64,
}

fn oracle(body_at_end_pose: RigidBody, translation: Vec3) -> Oracle {
    let axis = body_at_end_pose.rotation.rotate_vec3(Vec3::Y).unwrap();
    assert!(axis.is_finite() && axis.x > 0.999);
    let offset = axis * HALF;
    // Represent exactly the public pose's world-space endpoints, then
    // subtract the actual mesh translation. The identity mesh rotation
    // is exact. Only these represented coordinates feed the f64 oracle.
    let ends = [
        (body_at_end_pose.position - offset) - translation,
        (body_at_end_pose.position + offset) - translation,
    ];
    let [a, b] = ends.map(|p| p.to_array().map(f64::from));
    let d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    assert!(a[0] > -5.001 && a[0] < -4.999);
    assert!(b[0] < 5.001 && b[0] > 4.999);
    assert!(a[2] < 0.0 && b[2] < 0.0);
    // Every point of the segment has x strictly within the base edge
    // and z<0, so (x,0,0) is the closest point of the entire z>=0
    // triangle, not just of its supporting infinite plane. Minimize
    // squared YZ distance along the segment independently of line-line
    // determinants, cross products and nearest-feature classification.
    let perpendicular2 = d[1] * d[1] + d[2] * d[2];
    let share = if perpendicular2 > 0.0 {
        (-(a[1] * d[1] + a[2] * d[2]) / perpendicular2).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let closest = [
        a[0] + d[0] * share,
        a[1] + d[1] * share,
        a[2] + d[2] * share,
    ];
    let distance = closest[1].hypot(closest[2]);
    assert!(distance.is_finite() && distance > 0.0);
    assert!(closest[0].abs() < 5.001);
    Oracle {
        ends,
        share,
        point: Vec3::new(closest[0] as f32, 0.0, 0.0),
        normal: Vec3::new(
            0.0,
            (closest[1] / distance) as f32,
            (closest[2] / distance) as f32,
        ),
        distance,
        endpoint_distances: [a[1].hypot(a[2]), b[1].hypot(b[2])],
        sin2: perpendicular2 / (d[0] * d[0] + perpendicular2),
    }
}

struct Legacy {
    square: f32,
    cutoff: f32,
    shares: [f32; 2],
    distance: f32,
    point: Vec3,
    normal: Vec3,
    kind: &'static str,
}

fn legacy_edge(ends: [Vec3; 2], radius: f32) -> Legacy {
    // Reproduce the old source arithmetic on the represented base edge.
    // This is a diagnosis guard only; it cannot determine true overlap.
    let [p, b] = ends;
    let d = b - p;
    let q = Vec3::X * 10.0;
    let edge = -Vec3::X * 20.0;
    let r = p - q;
    let (dd, ee, de) = (d.dot(d), edge.dot(edge), d.dot(edge));
    let square = dd * ee - de * de;
    let cutoff = 1e-6 * dd * ee;
    assert!(square.is_finite() && cutoff.is_finite());
    if square <= cutoff {
        return Legacy {
            square,
            cutoff,
            shares: [-1.0; 2],
            distance: -1.0,
            point: Vec3::ZERO,
            normal: Vec3::ZERO,
            kind: "skip",
        };
    }
    let (dr, er) = (d.dot(r), edge.dot(r));
    let s = (de * er - dr * ee) / square;
    let t = (dd * er - de * dr) / square;
    assert!(s.is_finite() && t.is_finite());
    assert!(s > 0.0 && s < 1.0 && t > 0.0 && t < 1.0);
    let point = q + edge * t;
    let away = p + d * s - point;
    let distance = away.length();
    assert!(distance.is_finite());
    Legacy {
        square,
        cutoff,
        shares: [s, t],
        distance,
        point,
        normal: away.try_normalize().unwrap(),
        kind: if distance < radius { "hit" } else { "far" },
    }
}

fn geometry_guards(case: Case, radius: f32, o: &Oracle, old: &Legacy, label: &str) {
    assert!(
        o.ends.iter().all(|p| if case.backface() {
            p.y < 0.0
        } else {
            p.y > 0.0
        }),
        "{label}: both centerline endpoints on the same side"
    );
    assert!(
        o.distance > 0.02827 && o.distance < 0.02830,
        "{label}: oracle distance {}",
        o.distance
    );
    let expected_old = match case {
        Case::NearSkipped
        | Case::MissSkipped
        | Case::BackfaceSkipped
        | Case::ParallelCaps
        | Case::Seam => "skip",
        Case::NearCancelled | Case::MissCancelled | Case::BackfaceCancelled => "far",
        Case::OldInterior => "hit",
    };
    assert_eq!(old.kind, expected_old, "{label}: diagnostic legacy branch");
    if expected_old == "far" {
        assert!(old.distance > 0.10, "{label}: cancellation witness");
        assert!(o.sin2 > 1e-6, "{label}: true nonparallel angle");
    }
    if matches!(
        case,
        Case::NearSkipped | Case::MissSkipped | Case::BackfaceSkipped | Case::Seam
    ) {
        assert!(o.sin2 > 4e-7 && o.sin2 < 6e-7);
    }
    if case == Case::OldInterior {
        assert!(o.sin2 > 1e-6);
    }
    if case != Case::ParallelCaps {
        assert!(o.share > 0.45 && o.share < 0.55);
        assert!(o.point.x.abs() < 0.03);
        assert!(
            o.endpoint_distances
                .iter()
                .all(|&d| d - f64::from(radius) > 0.00009),
            "{label}: neither rounded cap can reach the exposed edge"
        );
    } else {
        assert!(o.sin2 < 1e-12);
        assert!(
            o.endpoint_distances
                .iter()
                .all(|&d| f64::from(radius) - d > 0.00009),
            "{label}: ordinary parallel cap control"
        );
    }
    if case.miss() {
        assert!(
            o.distance - f64::from(radius) > 0.00008,
            "{label}: a real near miss"
        );
    } else {
        assert!(
            f64::from(radius) - o.distance > 0.00009,
            "{label}: a real geometric edge overlap"
        );
    }
    if case.backface() {
        assert!(o.normal.y < -0.7);
    } else {
        assert!(o.normal.y > 0.7 && o.normal.z < -0.7);
    }
    if case == Case::Seam {
        // Every projected point lies on the adjacent z<=0 triangle.
        // Endpoint balls genuinely touch its face, independently of the
        // internal edge. Their normals must remain +Y.
        assert!(o.ends.iter().all(|p| p.x.abs() - p.z < 10.0));
        assert!(o.ends.iter().all(|p| p.y > 0.0 && p.y < radius));
    }
}

fn same_vec(a: Vec3, b: Vec3, tolerance: f32) -> bool {
    a.is_finite() && b.is_finite() && (a - b).length() <= tolerance
}

fn normal_from_mesh(c: ContactManifold, mesh: BodyId, capsule: BodyId) -> Vec3 {
    if (c.body_a, c.body_b) == (mesh, capsule) {
        c.normal
    } else {
        assert_eq!((c.body_b, c.body_a), (mesh, capsule));
        -c.normal
    }
}

fn no_response(actual: &RigidBody, at_end: RigidBody, label: &str) {
    assert_eq!(actual.position, at_end.position, "{label}: no separation");
    assert_eq!(actual.rotation, at_end.rotation);
    assert_eq!(actual.velocity, VELOCITY, "{label}: no linear impulse");
    assert_eq!(actual.angular_velocity, Vec3::ZERO, "{label}: no torque");
}

#[allow(clippy::too_many_arguments)]
fn solid_witnesses(
    case: Case,
    contacts: &[ContactManifold],
    ids: [BodyId; 2],
    actual: &RigidBody,
    at_end: RigidBody,
    translation: Vec3,
    radius: f32,
    o: &Oracle,
    old: &Legacy,
    label: &str,
) -> Vec<[f32; 8]> {
    assert_eq!(contacts.len(), case.expected_contact_count(), "{label}");
    let mut rows = Vec::new();
    let mut cap_seen = [false; 2];
    for &c in contacts {
        let n = normal_from_mesh(c, ids[0], ids[1]);
        let point = c.point - translation;
        assert!(n.is_finite() && point.is_finite() && c.penetration.is_finite());
        assert!((n.length() - 1.0).abs() < NORMAL_TOL);
        assert!(c.penetration > 0.0);
        if case == Case::Seam || case == Case::ParallelCaps {
            let index = usize::from((point.x - o.ends[1].x).abs() < (point.x - o.ends[0].x).abs());
            assert!(!cap_seen[index], "{label}: distinct cap witnesses");
            cap_seen[index] = true;
            let center = o.ends[index];
            let target = if case == Case::Seam {
                Vec3::new(center.x, 0.0, center.z)
            } else {
                Vec3::new(center.x, 0.0, 0.0)
            };
            let away = center - target;
            let expected_normal = away.try_normalize().unwrap();
            assert!(
                same_vec(point, target, POINT_TOL),
                "{label}: point {point:?}"
            );
            assert!(
                same_vec(n, expected_normal, NORMAL_TOL),
                "{label}: normal {n:?}"
            );
            assert!((c.penetration - (radius - away.length())).abs() < DEPTH_TOL);
        } else {
            // Corrected candidates need the actual interior witness. The
            // original accepted control keeps its existing f32 witness.
            let (target, normal, depth) = if case.candidate() {
                (o.point, o.normal, (f64::from(radius) - o.distance) as f32)
            } else {
                (old.point, old.normal, radius - old.distance)
            };
            assert!(
                same_vec(point, target, POINT_TOL),
                "{label}: point {point:?} vs {target:?}"
            );
            assert!(same_vec(n, normal, NORMAL_TOL), "{label}: normal {n:?}");
            assert!(
                (c.penetration - depth).abs() < DEPTH_TOL,
                "{label}: depth {}",
                c.penetration
            );
        }
        let before = VELOCITY.dot(n);
        assert!(before < -0.10, "{label}: actual approach");
        // Contacts are the pre-position-correction manifold. Use those
        // arms, not the post-correction position, for the solver residual.
        let arm = c.point - at_end.position;
        let after = (actual.velocity + actual.angular_velocity.cross(arm)).dot(n);
        assert!(after.is_finite(), "{label}: finite witness velocity");
        if contacts.len() == 1 {
            assert!(
                after.abs() < 0.003,
                "{label}: inward normal residual before={before} after={after}"
            );
        }
        rows.push([
            n.x,
            n.y,
            n.z,
            point.x,
            point.y,
            point.z,
            c.penetration,
            after,
        ]);
    }
    if case == Case::ParallelCaps || case == Case::Seam {
        assert_eq!(cap_seen, [true; 2]);
    }
    assert!(
        actual.velocity != VELOCITY || actual.angular_velocity != Vec3::ZERO,
        "{label}: solid witness produces a response"
    );
    if case == Case::Seam {
        assert_eq!(actual.position.x, at_end.position.x);
        assert_eq!(actual.position.z, at_end.position.z);
        assert!(actual.position.y >= at_end.position.y);
        assert_eq!(actual.velocity.x, VELOCITY.x);
        assert_eq!(actual.velocity.z, VELOCITY.z);
        assert!(actual.velocity.y > VELOCITY.y);
    } else {
        // Penetration is much smaller than the existing tiny-body slop,
        // so the velocity response must not invent positional correction.
        assert!(contacts.iter().all(|c| c.penetration < radius * 0.05));
        assert_eq!(actual.position, at_end.position);
    }
    rows
}

fn run_case(case: Case, translated: bool, reverse: bool, sensor: bool) -> Option<String> {
    let label = format!("{}/{translated}/{reverse}/{sensor}", case.label());
    let translation = if translated {
        Vec3::new(1.0, 2.0, 3.0)
    } else {
        Vec3::ZERO
    };
    let initial = actor(case, translation);
    let radius = if case.miss() { MISS_RADIUS } else { RADIUS };
    assert_eq!(initial.inv_mass, 1.0);
    assert!(initial.inv_inertia_local.is_finite());
    assert!(
        initial
            .inv_inertia_local
            .to_array()
            .iter()
            .all(|&x| x > 0.0)
    );
    assert_eq!(
        initial.shape,
        ColliderShape::Capsule {
            radius,
            half_height: HALF,
        }
    );
    assert!((initial.rotation.dot(initial.rotation) - 1.0).abs() < 1e-5);
    let mut at_end = initial;
    at_end.position += VELOCITY * DT;
    let travel2 = (at_end.position - initial.position).length_squared();
    assert!(
        travel2 > 0.0 && travel2 < radius * radius,
        "{label}: discrete only"
    );
    let o = oracle(at_end, translation);
    let old = legacy_edge(o.ends, radius);
    geometry_guards(case, radius, &o, &old, &label);

    let bottom_z = if case == Case::Seam { -10.0 } else { 0.0 };
    let bounds = Aabb::new(
        translation + Vec3::new(-10.0, 0.0, bottom_z),
        translation + Vec3::new(10.0, 0.0, 10.0),
    )
    .unwrap();
    let actor_bounds = at_end.world_aabb().unwrap();
    assert!(
        actor_bounds.touches(bounds),
        "{label}: intersecting broadphase bounds"
    );

    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let data = mesh(case);
    let ids = if reverse {
        let capsule = world.add_body(initial);
        let mesh = world
            .add_static_mesh(&data, translation, Quat::IDENTITY)
            .unwrap();
        [mesh, capsule]
    } else {
        let mesh = world
            .add_static_mesh(&data, translation, Quat::IDENTITY)
            .unwrap();
        [mesh, world.add_body(initial)]
    };
    let fixed = world.body_mut(ids[0]).unwrap();
    fixed.is_sensor = sensor;
    fixed.material.friction = 0.0;
    fixed.material.restitution = 0.0;
    let prior_fixed = *fixed;
    assert!(matches!(prior_fixed.shape, ColliderShape::Mesh(_)));
    assert_eq!(prior_fixed.inv_mass, 0.0);
    assert_eq!(prior_fixed.position, translation);
    world.step(DT);

    assert_eq!(world.bodies().len(), 2);
    let actual = world.body(ids[1]).unwrap();
    assert_eq!(*world.body(ids[0]).unwrap(), prior_fixed);
    assert_eq!(actual.rotation, initial.rotation);
    assert_eq!(actual.shape, initial.shape);
    assert_eq!(actual.inv_mass, initial.inv_mass);
    assert_eq!(actual.inv_inertia_local, initial.inv_inertia_local);
    assert!(!actual.is_kinematic && !actual.is_sensor && !actual.is_sleeping);
    assert!(
        actual.position.is_finite()
            && actual.velocity.is_finite()
            && actual.angular_velocity.is_finite()
    );
    assert_eq!(actual.force, Vec3::ZERO);
    assert_eq!(actual.torque, Vec3::ZERO);

    let contacts = world.last_contacts();
    let triggers = world.trigger_overlaps();
    if sensor {
        assert!(
            contacts.is_empty(),
            "{label}: sensor cannot have solid contacts"
        );
        assert!(triggers.len() <= 1);
        if !triggers.is_empty() {
            assert_eq!(triggers, &[(ids[0].min(ids[1]), ids[0].max(ids[1]))]);
        }
        no_response(actual, at_end, &label);
    } else {
        assert!(triggers.is_empty(), "{label}: solid cannot trigger");
    }
    let hit = if sensor {
        !triggers.is_empty()
    } else {
        !contacts.is_empty()
    };
    let expected = case.expected_contact_count() > 0;
    // Only the hypothesized missing exposed interior contact may be red.
    // Other unexpected geometry, solver response, or controls are guards.
    let missing = case.candidate() && !hit;
    assert!(
        missing || hit == expected,
        "{label}: unexpected control result"
    );
    let witnesses = if hit && !sensor {
        solid_witnesses(
            case,
            contacts,
            ids,
            actual,
            at_end,
            translation,
            radius,
            &o,
            &old,
            &label,
        )
    } else {
        no_response(actual, at_end, &label);
        Vec::new()
    };
    let observed = if missing { "missing" } else { "matched" };
    println!(
        "R36_EDGE case={} translated={translated} reverse={reverse} sensor={sensor} expected={expected} hit={hit} observed={observed} broadphase=true contacts={} triggers={} radius={radius:?} travel2={travel2:?} ends={:?} oracle_t={:?} oracle_point={:?} oracle_normal={:?} oracle_distance={:?} endpoint_distances={:?} sin2={:?} old={} old_square={:?} old_cutoff={:?} old_shares={:?} old_distance={:?} old_point={:?} old_normal={:?} end_pose={:?} position={:?} velocity={:?} omega={:?} witnesses={witnesses:?}",
        case.label(),
        contacts.len(),
        triggers.len(),
        o.ends.map(Vec3::to_array),
        o.share,
        o.point.to_array(),
        o.normal.to_array(),
        o.distance,
        o.endpoint_distances,
        o.sin2,
        old.kind,
        old.square,
        old.cutoff,
        old.shares,
        old.distance,
        old.point.to_array(),
        old.normal.to_array(),
        at_end.position.to_array(),
        actual.position.to_array(),
        actual.velocity.to_array(),
        actual.angular_velocity.to_array(),
    );
    missing.then_some(label)
}

#[test]
fn capsule_exposed_mesh_interior_edge_matches_represented_oracle() {
    let mut faults = Vec::new();
    for case in CASES {
        for translated in [false, true] {
            for reverse in [false, true] {
                for sensor in [false, true] {
                    faults.extend(run_case(case, translated, reverse, sensor));
                }
            }
        }
    }
    println!("R36_EDGE_COMPLETE rows=72 controls=56 candidates=16 faults={faults:?}");
    assert!(
        faults.is_empty(),
        "R36 guarded capsule exposed interior-edge false negatives: {faults:?}"
    );
}
