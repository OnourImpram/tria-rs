//! Additive two-sided, current-pose sphere occupancy of admitted mesh surfaces.
mod r69_mesh_surface_support;
use r69_mesh_surface_support::*;
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, MeshId, PhysicsWorld, RigidBody};

fn observe(
    world: &PhysicsWorld,
    center: Vec3,
    radius: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<BodyId> {
    // The sole deliberate absent-method diagnostic on the old source.
    world.overlap_sphere_mesh_surfaces_filtered(center, radius, include)
}

#[test]
fn r69_mesh_surface_closed_face_edge_corner_and_cutoff() {
    for c in CASES {
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let id = if reverse {
                add(
                    &mut world,
                    c.extent,
                    false,
                    true,
                    Vec3::X * 128.,
                    Quat::IDENTITY,
                );
                add(&mut world, c.extent, true, true, Vec3::ZERO, Quat::IDENTITY)
            } else {
                let id = add(
                    &mut world,
                    c.extent,
                    false,
                    true,
                    Vec3::ZERO,
                    Quat::IDENTITY,
                );
                add(
                    &mut world,
                    c.extent,
                    true,
                    true,
                    Vec3::X * 128.,
                    Quat::IDENTITY,
                );
                id
            };
            let before = snapshot(&world);
            let expected = if c.hit { vec![id] } else { vec![] };
            let mut calls = Vec::new();
            assert_eq!(
                observe(&world, point(c.center), c.radius, |candidate, b| {
                    assert_eq!(Some(b), world.body(candidate));
                    calls.push(candidate);
                    true
                }),
                expected,
                "{}",
                c.name
            );
            assert_eq!(
                calls, expected,
                "{} callback only once per overlapping body",
                c.name
            );
            if c.radius == 0. {
                assert_eq!(
                    observe(&world, point(c.center), -0., |_, _| true),
                    expected,
                    "signed zero cutoff"
                );
            }
            assert_eq!(snapshot(&world), before);
        }
        println!(
            "R69_MESH_RESULT case={} hit={} two_windings=true bvh_decoys=true callbacks_exact=true state_exact=true",
            c.name, c.hit
        );
    }
    println!(
        "R69_MESH_CLOSED rows=17 duplicate_triangles_deduped=true two_insertions=true signed_zero=true"
    );
}

#[test]
fn r69_mesh_surface_current_pose_and_shell_not_solid() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let position = Vec3::new(8., -16., 32.);
    let id = add(
        &mut world,
        [4., 3.],
        false,
        true,
        position,
        Quat::new(0.5, 0.5, 0.5, 0.5),
    );
    // Analytic cyclic rotation: local x→y, y→z, z→x. The identical
    // represented signed quaternion maps the same points.
    for negative in [false, true] {
        world.body_mut(id).unwrap().rotation = if negative {
            Quat::new(-0.5, -0.5, -0.5, -0.5)
        } else {
            Quat::new(0.5, 0.5, 0.5, 0.5)
        };
        let before = snapshot(&world);
        for (local, radius, hit) in [
            ([1., 1., 1.], 1., true),
            ([1., 1., -1.], 1., true),
            ([3., 2., 0.], 1., true),
            ([3., 2., 0.], 0.5, false),
            ([-0.75, -1., 0.], 1.25, true),
            ([1., 1., 0.], 0., true),
        ] {
            let [x, y, z] = local;
            let center = position + Vec3::new(z, x, y);
            assert_eq!(
                observe(&world, center, radius, |_, _| true),
                if hit { vec![id] } else { vec![] }
            );
        }
        assert_eq!(snapshot(&world), before);
        println!(
            "R69_MESH_POSE quaternion_negative={negative} six_analytic_centers=true translated=true cyclic=true state_exact=true"
        );
    }
    // The degenerate and unused source vertices do not become collidable.
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    add(
        &mut world,
        [4., 3.],
        false,
        true,
        Vec3::ZERO,
        Quat::IDENTITY,
    );
    for center in [Vec3::new(1., 0., 12.), Vec3::new(1., 1., 10.)] {
        assert!(
            observe(&world, center, 0., |_, _| panic!(
                "non-admitted surface callback"
            ))
            .is_empty()
        );
    }
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let shell = world
        .add_static_mesh(
            &MeshData::cuboid(2., 2., 2.).unwrap(),
            Vec3::ZERO,
            Quat::IDENTITY,
        )
        .unwrap();
    let before = snapshot(&world);
    assert!(observe(&world, Vec3::ZERO, 0.5, |_, _| true).is_empty());
    assert_eq!(observe(&world, Vec3::ZERO, 1., |_, _| true), vec![shell]);
    assert_eq!(observe(&world, Vec3::X * 2., 1., |_, _| true), vec![shell]);
    assert_eq!(observe(&world, Vec3::X, 0., |_, _| true), vec![shell]);
    assert_eq!(snapshot(&world), before);
    println!(
        "R69_MESH_SHELL hollow_interior=true closed_inner_outer_tangent=true surface_point=true unused_and_degenerate_excluded=true state_exact=true"
    );
}

#[test]
fn r69_mesh_surface_filter_roles_and_invalid_current_state() {
    for reverse in [false, true] {
        let mut world = stepped();
        let position = Vec3::Z * 32.;
        let mut entries = Vec::new();
        let roles = if reverse {
            ["miss", "kinematic", "sensor", "fixed"]
        } else {
            ["fixed", "sensor", "kinematic", "miss"]
        };
        for role in roles {
            let pose = if role == "miss" {
                position + Vec3::Z * 8.
            } else {
                position
            };
            let id = add(&mut world, [4., 3.], false, true, pose, Quat::IDENTITY);
            let b = world.body_mut(id).unwrap();
            b.is_sensor = role == "sensor";
            b.is_kinematic = role == "kinematic";
            b.is_sleeping = role == "fixed";
            entries.push((role, id));
        }
        let id = |role| entries.iter().find(|(name, _)| *name == role).unwrap().1;
        let center = position + Vec3::new(1., 1., 1.);
        world.add_body(RigidBody::static_sphere(center, 1.));
        world.add_body(RigidBody::static_plane(Vec3::Z, 33.));
        let mut invalid = world.body(id("fixed")).copied().unwrap();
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
        let mut calls = Vec::new();
        assert_eq!(
            observe(&world, center, 1., |candidate, b| {
                calls.push(candidate);
                assert_eq!(Some(b), world.body(candidate));
                true
            }),
            expected
        );
        assert_eq!(calls, expected);
        let mut filtered = vec![id("fixed"), id("kinematic")];
        filtered.sort_unstable();
        calls.clear();
        assert_eq!(
            observe(&world, center, 1., |candidate, b| {
                calls.push(candidate);
                !b.is_sensor
            }),
            filtered
        );
        assert_eq!(calls, expected);
        calls.clear();
        assert!(
            observe(&world, center, 1., |candidate, _| {
                calls.push(candidate);
                false
            })
            .is_empty()
        );
        assert_eq!(calls, expected);
        calls.clear();
        for (p, r) in [
            (center, -1.),
            (center, f32::NAN),
            (center, f32::INFINITY),
            (Vec3::new(f32::NAN, 0., 0.), 1.),
            (Vec3::new(0., f32::INFINITY, 0.), 1.),
        ] {
            assert!(
                observe(&world, p, r, |candidate, _| {
                    calls.push(candidate);
                    true
                })
                .is_empty()
            );
        }
        assert!(calls.is_empty());
        assert!(
            observe(&PhysicsWorld::new(Vec3::ZERO), center, 1., |_, _| panic!(
                "empty callback"
            ))
            .is_empty()
        );
        assert_eq!(snapshot(&world), before);
        world.body_mut(id("fixed")).unwrap().position += Vec3::Z * 8.;
        world.body_mut(id("miss")).unwrap().position = position;
        expected.retain(|&candidate| candidate != id("fixed"));
        expected.push(id("miss"));
        expected.sort_unstable();
        let edited = snapshot(&world);
        assert_eq!(observe(&world, center, 1., |_, _| true), expected);
        assert_eq!(snapshot(&world), edited);
        println!(
            "R69_MESH_ROLES reverse={reverse} matches=3 filtered=2 callback_order=true invalid_queries=5 invalid_meshes=3 primitives_planes_excluded=true sensor_sleeping_kinematic=true immediate_pose=true contacts_triggers_time_exact=true"
        );
    }
}
