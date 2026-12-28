//! Exact represented spherical ray-origin controls. This is not a CCD test.
//! Only a genuinely inside/on-boundary start may become a zero-distance hit.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RaycastHit, RigidBody};

const ORTHOGONAL: f32 = 1.0 / 1_073_741_824.0; // 2^-30
const AXIAL: f32 = ORTHOGONAL * ORTHOGONAL; // 2^-60
const PLANE_DISTANCE: f32 = 1.0;

#[derive(Debug, PartialEq)]
struct Snapshot {
    bodies: Vec<RigidBody>,
    contacts: Vec<ContactManifold>,
    triggers: Vec<(BodyId, BodyId)>,
    accumulator: u32,
}

fn snapshot(world: &PhysicsWorld) -> Snapshot {
    Snapshot {
        bodies: world.bodies().to_vec(),
        contacts: world.last_contacts().to_vec(),
        triggers: world.trigger_overlaps().to_vec(),
        accumulator: world.accumulator().to_bits(),
    }
}

fn shape_name(capsule: bool) -> &'static str {
    if capsule { "capsule" } else { "sphere" }
}

fn spherical_body(center: Vec3, capsule: bool) -> RigidBody {
    let mut body = if capsule {
        let mut body = RigidBody::kinematic_capsule(center, 1.0, 0.0);
        // Exact cyclic rotation: even this rotated zero-height capsule is a
        // spherical solid. Keep the existing rotation admission requirement.
        body.rotation = Quat::new(0.5, 0.5, 0.5, 0.5);
        body
    } else {
        RigidBody::static_sphere(center, 1.0)
    };
    body.velocity = Vec3::new(0.25, -0.5, 0.75);
    body.angular_velocity = Vec3::new(0.5, 0.25, -0.125);
    body.force = Vec3::new(1.0, -2.0, 3.0);
    body.torque = Vec3::new(-3.0, 2.0, 1.0);
    body
}

fn hit(body: BodyId, distance: f32, point: Vec3, normal: Vec3) -> RaycastHit {
    RaycastHit {
        body,
        distance,
        point,
        normal,
    }
}

fn words(hits: &[RaycastHit]) -> String {
    if hits.is_empty() {
        return "-".to_owned();
    }
    hits.iter()
        .map(|h| {
            format!(
                "{}:{:08x}/{:08x}/{:08x}/{:08x}/{:08x}/{:08x}/{:08x}",
                h.body.0,
                h.distance.to_bits(),
                h.point.x.to_bits(),
                h.point.y.to_bits(),
                h.point.z.to_bits(),
                h.normal.x.to_bits(),
                h.normal.y.to_bits(),
                h.normal.z.to_bits()
            )
        })
        .collect::<Vec<_>>()
        .join(",")
}

#[derive(Clone, Copy)]
struct Ray {
    dir: Vec3,
    max: f32,
}

// All APIs agree in full raw payload, predicates receive original IDs in
// source order (excluding sensors), excludes are independently checked, and
// even a false hit must not mutate the world. Numerical equality here allows
// signed zeros in the analytic oracle only; every actual word is recorded.
fn observe(
    world: &PhysicsWorld,
    key: &str,
    start: Vec3,
    ray: Ray,
    expected: &[RaycastHit],
) -> bool {
    let before = snapshot(world);
    let ids: Vec<_> = before
        .bodies
        .iter()
        .enumerate()
        .filter_map(|(i, b)| (!b.is_sensor).then_some(BodyId(i)))
        .collect();
    let first = world.raycast(start, ray.dir, ray.max);
    let mut visited = Vec::new();
    let filtered = world.raycast_filtered(start, ray.dir, ray.max, |id, b| {
        assert_eq!(b, &before.bodies[id.0]);
        visited.push(id);
        true
    });
    assert_eq!(visited, ids);
    visited.clear();
    let all = world.raycast_all_filtered(start, ray.dir, ray.max, |id, b| {
        assert_eq!(b, &before.bodies[id.0]);
        visited.push(id);
        true
    });
    assert_eq!(visited, ids);
    let exclude_first = world.raycast_filtered(start, ray.dir, ray.max, |id, _| id != BodyId(0));
    let only_first = world.raycast_filtered(start, ray.dir, ray.max, |id, _| id == BodyId(0));
    let rejected = world.raycast_all_filtered(start, ray.dir, ray.max, |_, _| false);
    assert!(rejected.is_empty());
    assert_eq!(snapshot(world), before);

    let first_words = words(first.as_slice());
    let filtered_words = words(filtered.as_slice());
    let all_words = words(&all);
    let excluded_words = words(exclude_first.as_slice());
    let only_words = words(only_first.as_slice());
    let ok = all == expected
        && first == expected.first().copied()
        && filtered == expected.first().copied()
        && exclude_first == expected.iter().find(|h| h.body != BodyId(0)).copied()
        && only_first == expected.iter().find(|h| h.body == BodyId(0)).copied();
    println!(
        "R84_SPHERICAL_RAY key={key} first={first_words} filtered={filtered_words} all={all_words} excluded={excluded_words} only={only_words} expected={} visited={} state=true ok={ok}",
        words(expected),
        ids.iter()
            .map(|id| id.0.to_string())
            .collect::<Vec<_>>()
            .join(",")
    );
    assert_eq!(first_words, filtered_words);
    assert_eq!(first_words, words(&all[..all.len().min(1)]));
    let only_actual = all.iter().find(|h| h.body == BodyId(0)).copied();
    let excluded_actual = all.iter().find(|h| h.body != BodyId(0)).copied();
    assert_eq!(only_words, words(only_actual.as_slice()));
    assert_eq!(excluded_words, words(excluded_actual.as_slice()));
    ok
}

fn outside_geometry(case: &str, axis: Vec3) -> (Vec3, Vec3, Vec3, f32, f32) {
    // The exact relative origin of the first two charts is (±1,2^-30,0):
    // positive squared excess 2^-60. The third loses 2^-60 already
    // during the f64 subtraction, not just in the sum of squared terms.
    match case {
        "orthogonal" => (
            Vec3::ZERO,
            axis + Vec3::Y * ORTHOGONAL,
            axis + Vec3::Y * ORTHOGONAL,
            AXIAL * 0.5,
            AXIAL,
        ),
        "translated" => (
            axis * 1_048_576.0,
            axis * 1_048_577.0 + Vec3::Y * ORTHOGONAL,
            axis + Vec3::Y * ORTHOGONAL,
            AXIAL * 0.5,
            AXIAL,
        ),
        "axial" => (-axis * AXIAL, axis, axis, AXIAL, AXIAL),
        _ => unreachable!(),
    }
}

fn outside(case: &str, capsule: bool) {
    let mut wrong = 0;
    for sign in [1.0, -1.0] {
        let axis = Vec3::X * sign;
        let (center, start, normal, distance, bound) = outside_geometry(case, axis);
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let body = world.add_body(spherical_body(center, capsule));
        for (sample, dir, max, entered) in [
            ("away", axis, 1.0, false),
            ("away-zero", axis, 0.0, false),
            ("sideways", Vec3::Z, 1.0, false),
            ("sideways-zero", Vec3::Z, 0.0, false),
            ("toward-zero", -axis, 0.0, false),
            ("toward-short", -axis, distance * 0.5, false),
            ("toward-bound", -axis * 7.0, bound, true),
            ("toward-long", -axis, 1.0, true),
        ] {
            // Both positive entries move too little to change the represented
            // public point; a positive represented distance is still required.
            let expected = entered.then(|| hit(body, distance, start, normal));
            let key = format!("{case}/{}:{}/{sample}", shape_name(capsule), sign as i32);
            if !observe(&world, &key, start, Ray { dir, max }, expected.as_slice()) {
                wrong += 1;
            }
        }
    }
    assert_eq!(
        wrong,
        0,
        "R84_SPHERICAL_RAY_EXPECTED_FAILURE case={case} shape={}",
        shape_name(capsule)
    );
}

#[test]
fn r84_sphere_orthogonal_origin_is_outside() {
    outside("orthogonal", false);
}
#[test]
fn r84_capsule_orthogonal_origin_is_outside() {
    outside("orthogonal", true);
}
#[test]
fn r84_sphere_translated_origin_is_outside() {
    outside("translated", false);
}
#[test]
fn r84_capsule_translated_origin_is_outside() {
    outside("translated", true);
}
#[test]
fn r84_sphere_axial_origin_is_outside() {
    outside("axial", false);
}
#[test]
fn r84_capsule_axial_origin_is_outside() {
    outside("axial", true);
}

#[test]
fn r84_false_zero_does_not_precede_true_plane_contact() {
    let mut wrong = 0;
    for capsule in [false, true] {
        for sign in [1.0, -1.0] {
            let axis = Vec3::X * sign;
            let start = axis + Vec3::Y * ORTHOGONAL;
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let spherical = world.add_body(spherical_body(Vec3::ZERO, capsule));
            let plane = world.add_body(RigidBody::static_plane(axis, PLANE_DISTANCE));
            let sensor = world.add_body(RigidBody::sensor_sphere(start, 1.0));
            assert_eq!((spherical.0, plane.0, sensor.0), (0, 1, 2));
            for (sample, dir, max, entered) in [
                ("away", axis, 1.0, false),
                ("away-zero", axis, 0.0, false),
                ("toward-zero", -axis, 0.0, false),
                ("toward-bound", -axis, AXIAL, true),
            ] {
                let normal = if dir.dot(axis) > 0.0 { -axis } else { axis };
                let mut expected = vec![hit(plane, 0.0, start, normal)];
                if entered {
                    expected.push(hit(spherical, AXIAL * 0.5, start, start));
                }
                let key = format!("mixed/{}:{}/{sample}", shape_name(capsule), sign as i32);
                if !observe(&world, &key, start, Ray { dir, max }, &expected) {
                    wrong += 1;
                }
            }
        }
    }
    assert_eq!(wrong, 0, "R84_SPHERICAL_RAY_EXPECTED_FAILURE case=mixed");
}

#[test]
fn r84_true_inside_and_boundary_keep_zero_entry() {
    for capsule in [false, true] {
        for sign in [1.0, -1.0] {
            let axis = Vec3::X * sign;
            for (case, center, start) in [
                ("boundary", Vec3::ZERO, axis),
                ("axial-inside", axis * AXIAL, axis),
                ("ordinary-inside", Vec3::ZERO, axis * 0.5),
            ] {
                let mut world = PhysicsWorld::new(Vec3::ZERO);
                let body = world.add_body(spherical_body(center, capsule));
                for (sample, dir) in [("away", axis), ("toward", -axis), ("sideways", Vec3::Z)] {
                    let key = format!("{case}/{}:{}/{sample}", shape_name(capsule), sign as i32);
                    assert!(observe(
                        &world,
                        &key,
                        start,
                        Ray { dir, max: 0.0 },
                        &[hit(body, 0.0, start, axis)]
                    ));
                }
            }
        }
    }
}

#[test]
fn r84_ordinary_entry_tangency_cutoff_and_nonunit_direction() {
    for capsule in [false, true] {
        for sign in [1.0, -1.0] {
            let axis = Vec3::X * sign;
            let start = axis * 2.0;
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let body = world.add_body(spherical_body(Vec3::ZERO, capsule));
            for (sample, origin, dir, max, expected) in [
                (
                    "entry",
                    start,
                    -axis * 7.0,
                    1.0,
                    Some(hit(body, 1.0, axis, axis)),
                ),
                (
                    "entry-short",
                    start,
                    -axis,
                    f32::from_bits(1.0_f32.to_bits() - 1),
                    None,
                ),
                ("away", start, axis, 3.0, None),
                ("sideways", start, Vec3::Z, 3.0, None),
                (
                    "tangent",
                    start + Vec3::Y,
                    -axis,
                    2.0,
                    Some(hit(body, 2.0, Vec3::Y, Vec3::Y)),
                ),
                ("tangent-short", start + Vec3::Y, -axis, 1.0, None),
                (
                    "outside-tangent",
                    start + Vec3::Y * f32::from_bits(1.0_f32.to_bits() + 1),
                    -axis,
                    3.0,
                    None,
                ),
            ] {
                let key = format!("ordinary/{}:{}/{sample}", shape_name(capsule), sign as i32);
                assert!(observe(
                    &world,
                    &key,
                    origin,
                    Ray { dir, max },
                    expected.as_slice()
                ));
            }
        }
    }
}

#[test]
fn r84_exact_point_overlap_independent_of_ray_origin() {
    for capsule in [false, true] {
        for sign in [1.0, -1.0] {
            let axis = Vec3::X * sign;
            for case in [
                "orthogonal",
                "translated",
                "axial",
                "axial-inside",
                "boundary",
            ] {
                let (center, start) = match case {
                    "axial-inside" => (axis * AXIAL, axis),
                    "boundary" => (Vec3::ZERO, axis),
                    _ => {
                        let (center, start, _, _, _) = outside_geometry(case, axis);
                        (center, start)
                    }
                };
                let contained = matches!(case, "axial-inside" | "boundary");
                let mut world = PhysicsWorld::new(Vec3::ZERO);
                let body = world.add_body(spherical_body(center, capsule));
                let before = snapshot(&world);
                let mut visited = Vec::new();
                let actual = world.overlap_sphere_primitives_filtered(start, 0.0, |id, b| {
                    assert_eq!(b, &before.bodies[id.0]);
                    visited.push(id);
                    true
                });
                let expected: Vec<_> = contained.then_some(body).into_iter().collect();
                assert_eq!(actual, expected);
                assert_eq!(visited, expected);
                assert_eq!(snapshot(&world), before);
                println!(
                    "R84_SPHERICAL_OVERLAP key={case}/{}:{} contained={contained} count={} state=true",
                    shape_name(capsule),
                    sign as i32,
                    actual.len()
                );
            }
        }
    }
}

#[test]
fn r84_shape_center_fallback_invalid_inputs_and_positive_height() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sphere = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 1.0));
    assert!(observe(
        &world,
        "center/sphere:1/center",
        Vec3::ZERO,
        Ray {
            dir: Vec3::X,
            max: 0.0
        },
        &[hit(sphere, 0.0, Vec3::ZERO, Vec3::Y)]
    ));
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let cap = world.add_body(RigidBody::kinematic_capsule(Vec3::ZERO, 1.0, 0.0));
    assert!(observe(
        &world,
        "center/capsule:1/center",
        Vec3::ZERO,
        Ray {
            dir: Vec3::X,
            max: 0.0
        },
        &[hit(cap, 0.0, Vec3::ZERO, Vec3::X)]
    ));
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let cap = world.add_body(RigidBody::kinematic_capsule(Vec3::ZERO, 1.0, 1.0));
    assert!(observe(
        &world,
        "positive-height/capsule:1/entry",
        Vec3::new(2.0, 0.25, 0.0),
        Ray {
            dir: -Vec3::X,
            max: 1.0
        },
        &[hit(cap, 1.0, Vec3::new(1.0, 0.25, 0.0), Vec3::X)]
    ));
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut invalid = spherical_body(Vec3::ZERO, true);
    invalid.rotation = Quat::new(0.0, 0.0, 0.0, 0.0);
    world.add_body(invalid);
    assert!(observe(
        &world,
        "invalid/capsule:1/rotation",
        Vec3::X,
        Ray {
            dir: -Vec3::X,
            max: 2.0
        },
        &[]
    ));

    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.add_body(RigidBody::static_sphere(Vec3::ZERO, 1.0));
    let before = snapshot(&world);
    for (case, start, dir, max) in [
        ("zero-direction", Vec3::X, Vec3::ZERO, 1.0),
        (
            "nonfinite-direction",
            Vec3::X,
            Vec3::new(f32::INFINITY, 0.0, 0.0),
            1.0,
        ),
        (
            "nonfinite-origin",
            Vec3::new(f32::INFINITY, 0.0, 0.0),
            -Vec3::X,
            1.0,
        ),
        ("negative-cutoff", Vec3::X, -Vec3::X, -1.0),
        ("nonfinite-cutoff", Vec3::X, -Vec3::X, f32::INFINITY),
    ] {
        assert!(world.raycast(start, dir, max).is_none());
        assert!(
            world
                .raycast_filtered(start, dir, max, |_, _| panic!("invalid ray predicate"))
                .is_none()
        );
        assert!(
            world
                .raycast_all_filtered(start, dir, max, |_, _| panic!("invalid ray predicate"))
                .is_empty()
        );
        assert_eq!(snapshot(&world), before);
        println!("R84_SPHERICAL_INVALID key={case} hits=0 predicates=0 state=true");
    }
}
