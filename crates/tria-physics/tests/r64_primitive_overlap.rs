//! Desired additive immediate sphere/primitive overlap query, missing on old API.
mod r64_primitive_overlap_support;
use r64_primitive_overlap_support::*;
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

fn observe(
    world: &PhysicsWorld,
    center: Vec3,
    radius: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<BodyId> {
    // Single deliberate old-contract missing-method diagnostic site.
    world.overlap_sphere_primitives_filtered(center, radius, include)
}

#[test]
fn r64_primitive_overlap_exact_closed_volume_and_translated_controls() {
    for case in CASES {
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let far = RigidBody::static_sphere(Vec3::Z * case.radius.max(16.) * 4., 0.25);
            let body = case.body_at(Vec3::ZERO);
            case.assert_reference(Vec3::ZERO, &body);
            let id = if reverse {
                world.add_body(far);
                world.add_body(body)
            } else {
                let id = world.add_body(body);
                world.add_body(far);
                id
            };
            let before = snapshot(&world);
            let actual = observe(&world, Vec3::ZERO, case.radius, |_, _| true);
            assert_eq!(
                actual,
                if case.expected { vec![id] } else { vec![] },
                "{}",
                case.name
            );
            assert_eq!(snapshot(&world), before);
        }
        case.emit("RESULT");
    }

    let names = [
        "sphere-tangent",
        "sphere-aabb-corner",
        "box-rotated-tangent",
        "box-rotated-corner",
        "capsule-end-tangent",
        "capsule-aabb-corner",
    ];
    for sign in [-1., 1.] {
        let center = Vec3::new(128., -256., 512.) * sign;
        for name in names {
            let case = CASES.into_iter().find(|case| case.name == name).unwrap();
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let body = case.body_at(center);
            case.assert_reference(center, &body);
            let id = world.add_body(body);
            assert_eq!(
                observe(&world, center, case.radius, |_, _| true),
                if case.expected { vec![id] } else { vec![] },
                "{name}"
            );
        }
    }
    println!(
        "R64_PRIMITIVE_OVERLAP_CLOSED_SUMMARY rows=28 insertion_orders=2 translations=12 exact=true"
    );
}

#[test]
fn r64_primitive_overlap_roles_filters_and_immediate_pose_edits() {
    for reverse in [false, true] {
        let mut sleeper = RigidBody::dynamic_box(Vec3::X * 0.25, Vec3::splat(0.25), 1.);
        sleeper.is_sleeping = true;
        let entries = [
            ("fixed", RigidBody::static_sphere(Vec3::ZERO, 0.25)),
            ("plane", RigidBody::static_plane(Vec3::Y, 0.)),
            ("sleeper", sleeper),
            ("sensor", RigidBody::sensor_sphere(Vec3::Z * 0.5, 0.25)),
            ("miss", RigidBody::static_sphere(Vec3::X * 8., 0.25)),
            (
                "kinematic",
                RigidBody::kinematic_capsule(Vec3::Y * 0.5, 0.25, 0.5),
            ),
            (
                "sensor-box",
                RigidBody::sensor_box(-Vec3::Y * 0.5, Vec3::splat(0.25)),
            ),
        ];
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mesh = MeshData::cuboid(2., 2., 2.).unwrap();
        if reverse {
            world
                .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
        }
        let mut ids = Vec::new();
        for i in 0..entries.len() {
            let (name, body) = entries[if reverse { entries.len() - 1 - i } else { i }];
            ids.push((name, world.add_body(body)));
        }
        if !reverse {
            world
                .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
        }
        let id = |name| ids.iter().find(|(n, _)| *n == name).unwrap().1;
        let mut wanted = vec![
            id("fixed"),
            id("sleeper"),
            id("sensor"),
            id("kinematic"),
            id("sensor-box"),
        ];
        wanted.sort_unstable();
        let before = snapshot(&world);
        let got = observe(&world, Vec3::ZERO, 1., |_, body| {
            assert!(!matches!(
                body.shape,
                ColliderShape::Plane { .. } | ColliderShape::Mesh(_)
            ));
            true
        });
        assert_eq!(got, wanted);
        let mut filtered = vec![id("fixed"), id("kinematic")];
        filtered.sort_unstable();
        assert_eq!(
            observe(&world, Vec3::ZERO, 1., |candidate, body| candidate
                != id("sleeper")
                && !body.is_sensor),
            filtered
        );
        assert!(observe(&world, Vec3::ZERO, 1., |_, _| false).is_empty());
        assert_eq!(snapshot(&world), before);

        // Query current public body poses, not a broadphase/contact cache from
        // an earlier query or step.
        world.body_mut(id("fixed")).unwrap().position = Vec3::X * 8.;
        world.body_mut(id("miss")).unwrap().position = Vec3::ZERO;
        wanted.retain(|&body| body != id("fixed"));
        wanted.push(id("miss"));
        wanted.sort_unstable();
        let edited = snapshot(&world);
        assert_eq!(observe(&world, Vec3::ZERO, 1., |_, _| true), wanted);
        assert_eq!(snapshot(&world), edited);
        println!(
            "R64_PRIMITIVE_OVERLAP_ROLES reverse={reverse} all=5 filtered=2 sensors=true sleeping=true kinematic=true planes_meshes_excluded=true immediate_edit=true state_exact=true"
        );
    }
}

#[test]
fn r64_primitive_overlap_invalid_domain_and_trigger_state() {
    let (world, sensor, actor) = trigger_world();
    let before = snapshot(&world);
    assert_eq!(
        observe(&world, Vec3::ZERO, 1., |_, _| true),
        vec![sensor, actor]
    );
    let mut predicate_calls = 0;
    for (center, radius) in [
        (Vec3::new(f32::NAN, 0., 0.), 1.),
        (Vec3::new(0., f32::INFINITY, 0.), 1.),
        (Vec3::ZERO, -1.),
        (Vec3::ZERO, f32::NAN),
        (Vec3::ZERO, f32::INFINITY),
    ] {
        assert!(
            observe(&world, center, radius, |_, _| {
                predicate_calls += 1;
                true
            })
            .is_empty()
        );
    }
    assert_eq!(predicate_calls, 0);
    assert_eq!(snapshot(&world), before);
    assert!(observe(&PhysicsWorld::new(Vec3::ZERO), Vec3::ZERO, 1., |_, _| true).is_empty());

    // Public body fields are unchecked. Skip unusable geometry rather than
    // introducing NaNs or false hits into a read-only query.
    let mut invalid = PhysicsWorld::new(Vec3::ZERO);
    let good = invalid.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.25));
    let mut bad = RigidBody::static_sphere(Vec3::ZERO, 0.25);
    bad.shape = ColliderShape::Sphere { radius: -0.25 };
    let neg_radius = invalid.add_body(bad);
    bad.shape = ColliderShape::Sphere { radius: f32::NAN };
    let nan_radius = invalid.add_body(bad);
    bad.shape = ColliderShape::Sphere { radius: 0.25 };
    bad.position.x = f32::INFINITY;
    let nonfinite = invalid.add_body(bad);
    let mut bad_box = RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.25));
    bad_box.rotation = Quat::new(0., 0., 0., 0.);
    let zero_rotation = invalid.add_body(bad_box);
    bad_box.rotation = Quat::IDENTITY;
    bad_box.shape = ColliderShape::Box {
        half_extents: Vec3::new(0.25, -0.25, 0.25),
    };
    let negative_extent = invalid.add_body(bad_box);
    let mut bad_cap = RigidBody::dynamic_capsule(Vec3::ZERO, 0.25, 0.5, 0.);
    bad_cap.shape = ColliderShape::Capsule {
        radius: 0.25,
        half_height: -0.5,
    };
    let negative_height = invalid.add_body(bad_cap);
    let invalid_ids = [
        neg_radius,
        nan_radius,
        nonfinite,
        zero_rotation,
        negative_extent,
        negative_height,
    ];
    assert_eq!(
        observe(&invalid, Vec3::ZERO, 1., |id, _| {
            assert!(!invalid_ids.contains(&id));
            true
        }),
        vec![good]
    );
    assert_eq!(invalid.bodies().len(), 7);
    assert_eq!(
        invalid.body(nonfinite).unwrap().position.x.to_bits(),
        f32::INFINITY.to_bits()
    );
    assert!(
        matches!(invalid.body(nan_radius).unwrap().shape,ColliderShape::Sphere{radius} if radius.is_nan())
    );
    assert!(invalid.last_contacts().is_empty() && invalid.trigger_overlaps().is_empty());
    println!(
        "R64_PRIMITIVE_OVERLAP_INVALID invalid_queries=5 callback_calls=0 invalid_primitive_geometries=6 empty_world=true actual_trigger_snapshot=exact"
    );
}
