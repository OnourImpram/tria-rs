//! Existing healthy APIs; the mesh-surface sweep is an additive query.
mod r74_mesh_sweep_support;
use r74_mesh_sweep_support::*;
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn r74_legacy_exact_endpoint_and_center_ray_limits() {
    for c in CASES {
        c.emit("REFERENCE");
    }
    for name in [
        "face-tangent",
        "parallel-edge-tangent",
        "skew-edge-tangent",
        "corner-rational-tangent",
    ] {
        let c = named(name);
        let (start, end) = c.path();
        assert!(c.hit);
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let id = world
                .add_static_mesh(&mesh(reverse, false), Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
            let before = snapshot(&world);
            for p in [start, end] {
                assert!(
                    world
                        .overlap_sphere_mesh_surfaces_filtered(p, c.radius, |_, _| panic!(
                            "nonmatching endpoint callback"
                        ))
                        .is_empty()
                );
            }
            assert!(
                world
                    .raycast(start, end - start, (end - start).length())
                    .is_none()
            );
            assert!(
                world
                    .overlap_swept_sphere_primitives_filtered(start, end, c.radius, |_, _| panic!(
                        "mesh primitive callback"
                    ))
                    .is_empty()
            );
            assert_eq!(
                world.overlap_sphere_mesh_surfaces_filtered(Vec3::new(1., 1., 1.), 1., |_, _| true),
                vec![id]
            );
            let hit = world.raycast(Vec3::new(1., 1., 1.), -Vec3::Z, 1.).unwrap();
            assert_eq!(
                (hit.body, hit.distance, hit.point),
                (id, 1., Vec3::new(1., 1., 0.))
            );
            assert_eq!(
                world.raycast_all_filtered(Vec3::new(1., 1., 1.), -Vec3::Z, 1., |_, _| true),
                vec![hit]
            );
            assert_eq!(snapshot(&world), before);
        }
        println!(
            "R74_MESH_SWEEP_LEGACY_GAP case={name} endpoints_miss=true center_ray_miss=true primitive_exclusion=true two_windings=true old_static_and_ray_positive=true state_exact=true"
        );
    }
    println!(
        "R74_MESH_SWEEP_LEGACY_SUMMARY references=22 witnessed_api_limits=4 no_old_defect=true"
    );
}

#[test]
fn r74_legacy_static_mesh_surface_primitive_and_state() {
    let mut world = stepped();
    let tile = add(&mut world, false, Vec3::Z * 64., Quat::IDENTITY);
    let shell = world
        .add_static_mesh(
            &MeshData::cuboid(4., 4., 4.).unwrap(),
            Vec3::Z * 128.,
            Quat::IDENTITY,
        )
        .unwrap();
    let primitive = world.add_body(RigidBody::static_sphere(Vec3::Z * 192., 1.));
    let before = snapshot(&world);
    assert_eq!(
        world.overlap_sphere_mesh_surfaces_filtered(Vec3::new(1., 1., 65.), 1., |_, _| true),
        vec![tile]
    );
    assert_eq!(
        world.overlap_sphere_mesh_surfaces_filtered(Vec3::new(1., 1., 64.), -0., |_, _| true),
        vec![tile]
    );
    assert!(
        world
            .overlap_sphere_mesh_surfaces_filtered(Vec3::Z * 128., 0.25, |_, _| true)
            .is_empty()
    );
    assert_eq!(
        world.overlap_sphere_mesh_surfaces_filtered(Vec3::Z * 128., 2., |_, _| true),
        vec![shell]
    );
    assert_eq!(
        world.overlap_swept_sphere_primitives_filtered(
            Vec3::new(-2., 0., 192.),
            Vec3::new(2., 0., 192.),
            0.,
            |_, _| true
        ),
        vec![primitive]
    );
    assert_eq!(snapshot(&world), before);
    println!(
        "R74_MESH_SWEEP_LEGACY_STATE existing_static_closed=true shell_inside_miss=true primitive_sweep_positive=true contacts=true triggers=true joint=true accumulator=true state_exact=true"
    );
}
