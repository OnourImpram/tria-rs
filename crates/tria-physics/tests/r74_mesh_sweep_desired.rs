//! Test-first additive continuous static swept sphere against admitted mesh triangles.
mod r74_mesh_sweep_support;
use r74_mesh_sweep_support::*;
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, MeshId, PhysicsWorld, RigidBody};

fn observe(
    world: &PhysicsWorld,
    start: Vec3,
    end: Vec3,
    radius: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<BodyId> {
    // Deliberate single absent-method diagnostic in the admitted old baseline.
    world.overlap_swept_sphere_mesh_surfaces_filtered(start, end, radius, include)
}

#[test]
fn r74_mesh_sweep_closed_exact_features_and_adjacent_cutoffs() {
    for c in CASES {
        let (start, end) = c.path();
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let id = if reverse {
                add(&mut world, false, Vec3::Y * 256., Quat::IDENTITY);
                add(&mut world, true, Vec3::ZERO, Quat::IDENTITY)
            } else {
                let id = add(&mut world, false, Vec3::ZERO, Quat::IDENTITY);
                add(&mut world, true, Vec3::Y * 256., Quat::IDENTITY);
                id
            };
            let before = snapshot(&world);
            let expected = if c.hit { vec![id] } else { vec![] };
            for (s, e) in [(start, end), (end, start)] {
                let mut calls = Vec::new();
                let result = observe(&world, s, e, c.radius, |candidate, b| {
                    assert_eq!(Some(b), world.body(candidate));
                    calls.push(candidate);
                    true
                });
                assert_eq!(
                    result, expected,
                    "{} winding={reverse} path={s:?}->{e:?}",
                    c.name
                );
                assert_eq!(
                    calls, expected,
                    "{} callback only once per matching body",
                    c.name
                );
                if c.radius == 0. {
                    assert_eq!(observe(&world, s, e, -0., |_, _| true), expected);
                }
                assert_eq!(snapshot(&world), before);
            }
        }
        c.emit("RESULT");
    }
    println!(
        "R74_MESH_SWEEP_CLOSED rows=22 two_windings=true both_directions=true duplicate_triangles_deduped=true bvh_decoys=true callback_order_exact=true signed_zero=true state_exact=true"
    );
}

#[test]
fn r74_mesh_sweep_current_pose_and_surface_not_solid() {
    let position = Vec3::new(8., -16., 32.);
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = add(&mut world, true, position, Quat::new(0.5, 0.5, 0.5, 0.5));
    // Exact cyclic orientation maps local x->y, y->z, z->x.
    for negative in [false, true] {
        let q = if negative { -0.5 } else { 0.5 };
        world.body_mut(id).unwrap().rotation = Quat::new(q, q, q, q);
        let before = snapshot(&world);
        for name in [
            "face-tangent",
            "face-radius-ulp-below",
            "skew-edge-tangent",
            "skew-edge-radius-ulp-below",
            "corner-rational-tangent",
            "zero-interior",
            "zero-closed-edge",
            "zero-closed-vertex",
        ] {
            let c = named(name);
            let (start, end) = c.path();
            let transform = |p: Vec3| position + Vec3::new(p.z, p.x, p.y);
            let expected = if c.hit { vec![id] } else { vec![] };
            assert_eq!(
                observe(
                    &world,
                    transform(start),
                    transform(end),
                    c.radius,
                    |_, _| true
                ),
                expected,
                "{name}"
            );
            assert_eq!(
                observe(
                    &world,
                    transform(end),
                    transform(start),
                    c.radius,
                    |_, _| true
                ),
                expected,
                "{name} reversed"
            );
        }
        assert_eq!(snapshot(&world), before);
        println!(
            "R74_MESH_SWEEP_POSE quaternion_negative={negative} eight_exact_paths=true both_directions=true cyclic=true translated=true state_exact=true"
        );
    }

    let mut world = PhysicsWorld::new(Vec3::ZERO);
    add(&mut world, false, Vec3::ZERO, Quat::IDENTITY);
    for (start, end) in [
        (Vec3::new(1., 0., 12.), Vec3::new(1., 0., 13.)),
        (Vec3::new(1., 1., 10.), Vec3::new(1., 1., 11.)),
    ] {
        assert!(
            observe(&world, start, end, 0., |_, _| panic!(
                "non-admitted triangle callback"
            ))
            .is_empty()
        );
    }
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let shell = world
        .add_static_mesh(
            &MeshData::cuboid(4., 4., 4.).unwrap(),
            Vec3::ZERO,
            Quat::IDENTITY,
        )
        .unwrap();
    let (start, end) = (-Vec3::X * 0.5, Vec3::X * 0.5);
    let before = snapshot(&world);
    assert!(observe(&world, start, end, 0.25, |_, _| true).is_empty());
    assert!(observe(&world, start, end, f32::from_bits(0x3fbfffff), |_, _| true).is_empty());
    assert_eq!(observe(&world, start, end, 1.5, |_, _| true), vec![shell]);
    assert_eq!(
        observe(&world, Vec3::ZERO, Vec3::X * 3., 0., |_, _| true),
        vec![shell]
    );
    assert_eq!(snapshot(&world), before);
    println!(
        "R74_MESH_SWEEP_SHELL hollow_inside_miss=true interior_radius_ulp_miss=true inner_tangent=true zero_surface_crossing=true nonadmitted_degenerate_unused_excluded=true state_exact=true"
    );
}

#[test]
fn r74_mesh_sweep_roles_filter_order_and_invalid_state() {
    for reverse in [false, true] {
        let mut world = stepped();
        let position = Vec3::Z * 64.;
        let mut entries = Vec::new();
        for role in if reverse {
            ["miss", "kinematic", "sensor", "fixed"]
        } else {
            ["fixed", "sensor", "kinematic", "miss"]
        } {
            let pose = if role == "miss" {
                position + Vec3::Z * 8.
            } else {
                position
            };
            let id = add(&mut world, false, pose, Quat::IDENTITY);
            let body = world.body_mut(id).unwrap();
            body.is_sensor = role == "sensor";
            body.is_kinematic = role == "kinematic";
            body.is_sleeping = role == "fixed";
            entries.push((role, id));
        }
        let id = |role| entries.iter().find(|(name, _)| *name == role).unwrap().1;
        let (start, end) = named("face-tangent").path();
        let (start, end) = (position + start, position + end);
        world.add_body(RigidBody::static_sphere(
            position + Vec3::new(1., 1., 1.),
            1.,
        ));
        world.add_body(RigidBody::static_plane(Vec3::Z, 64.));
        let mut invalid = *world.body(id("fixed")).unwrap();
        invalid.shape = ColliderShape::Mesh(MeshId(usize::MAX));
        world.add_body(invalid);
        invalid.shape = world.body(id("fixed")).unwrap().shape;
        invalid.rotation = Quat::new(0., 0., 0., 0.);
        world.add_body(invalid);
        invalid.rotation = Quat::IDENTITY;
        invalid.position.x = f32::INFINITY;
        world.add_body(invalid);
        let before = snapshot(&world);
        let mut expected = vec![id("fixed"), id("sensor"), id("kinematic")];
        expected.sort_unstable();
        let mut filtered = vec![id("fixed"), id("kinematic")];
        filtered.sort_unstable();
        for (s, e) in [(start, end), (end, start)] {
            let mut calls = Vec::new();
            assert_eq!(
                observe(&world, s, e, 1., |candidate, b| {
                    assert_eq!(Some(b), world.body(candidate));
                    calls.push(candidate);
                    true
                }),
                expected
            );
            assert_eq!(calls, expected);
            calls.clear();
            assert_eq!(
                observe(&world, s, e, 1., |candidate, b| {
                    calls.push(candidate);
                    !b.is_sensor
                }),
                filtered
            );
            assert_eq!(calls, expected);
            calls.clear();
            assert!(
                observe(&world, s, e, 1., |candidate, _| {
                    calls.push(candidate);
                    false
                })
                .is_empty()
            );
            assert_eq!(calls, expected);
        }
        for (s, e, r) in [
            (start, end, -1.),
            (start, end, f32::NAN),
            (start, end, f32::INFINITY),
            (Vec3::new(f32::NAN, 0., 0.), end, 1.),
            (start, Vec3::new(0., f32::INFINITY, 0.), 1.),
            (Vec3::splat(f32::INFINITY), Vec3::splat(f32::INFINITY), 0.),
        ] {
            assert!(observe(&world, s, e, r, |_, _| panic!("invalid query callback")).is_empty());
        }
        assert!(
            observe(
                &PhysicsWorld::new(Vec3::ZERO),
                start,
                end,
                1.,
                |_, _| panic!("empty callback")
            )
            .is_empty()
        );
        assert_eq!(snapshot(&world), before);
        world.body_mut(id("fixed")).unwrap().position += Vec3::Z * 8.;
        world.body_mut(id("miss")).unwrap().position = position;
        expected.retain(|&candidate| candidate != id("fixed"));
        expected.push(id("miss"));
        expected.sort_unstable();
        let edited = snapshot(&world);
        assert_eq!(observe(&world, start, end, 1., |_, _| true), expected);
        assert_eq!(snapshot(&world), edited);
        println!(
            "R74_MESH_SWEEP_ROLES reverse={reverse} matches=3 accepted=2 exclude_all_callback_exact=true both_directions=true invalid_queries=6 invalid_meshes=3 primitives_planes_excluded=true sensor_sleeping_kinematic=true immediate_pose=true contacts_triggers_joint_time_exact=true"
        );
    }
}

#[test]
fn r74_mesh_sweep_zero_length_matches_static_exactly() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = add(&mut world, false, Vec3::ZERO, Quat::IDENTITY);
    add(&mut world, true, Vec3::Y * 256., Quat::IDENTITY);
    let before = snapshot(&world);
    for (p, r, hit) in [
        (Vec3::new(1., 1., 1.), 1., true),
        (Vec3::new(1., -0.75, 1.), 1.25, true),
        (Vec3::new(1., -0.75, 1.), f32::from_bits(0x3f9fffff), false),
        (Vec3::ZERO, 0., true),
        (Vec3::new(2., 2., 0.), -0., true),
        (Vec3::new(-1., -1., 0.), 0., false),
    ] {
        let expected = if hit { vec![id] } else { vec![] };
        let mut old_calls = Vec::new();
        let mut new_calls = Vec::new();
        let a = world.overlap_sphere_mesh_surfaces_filtered(p, r, |candidate, _| {
            old_calls.push(candidate);
            true
        });
        let b = observe(&world, p, p, r, |candidate, _| {
            new_calls.push(candidate);
            true
        });
        assert_eq!(a, expected);
        assert_eq!(b, a);
        assert_eq!(new_calls, old_calls);
        assert_eq!(old_calls, expected);
    }
    let signed = Vec3::new(-0., 0., -0.);
    assert_eq!(
        observe(&world, signed, Vec3::ZERO, -0., |_, _| true),
        vec![id]
    );
    assert_eq!(snapshot(&world), before);
    println!(
        "R74_MESH_SWEEP_ZERO_LENGTH six_centers=true signed_zero_endpoint=true static_ids_callbacks_exact=true state_exact=true"
    );
}
