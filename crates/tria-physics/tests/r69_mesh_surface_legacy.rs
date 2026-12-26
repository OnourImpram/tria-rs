//! Existing APIs remain healthy; mesh-surface sphere occupancy is additive.
mod r69_mesh_surface_support;
use r69_mesh_surface_support::*;
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn r69_legacy_mesh_ray_and_primitive_scope() {
    for reverse in [false, true] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let source = mesh([49., 4.], reverse, false);
        let collider = world
            .add_static_mesh(&source, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let center = Vec3::new(1., 1., 1.);
        let before = snapshot(&world);
        let mut calls = 0;
        assert!(
            world
                .overlap_sphere_primitives_filtered(center, 1., |_, _| {
                    calls += 1;
                    true
                })
                .is_empty()
        );
        assert!(
            world
                .overlap_swept_sphere_primitives_filtered(center, center, 1., |_, _| {
                    calls += 1;
                    true
                })
                .is_empty()
        );
        assert_eq!(calls, 0);
        assert!(world.raycast(center, Vec3::X, 1.).is_none());
        let hit = world.raycast(center, -Vec3::Z, 1.).unwrap();
        assert_eq!(
            (hit.body, hit.distance, hit.point),
            (collider, 1., Vec3::new(1., 1., 0.))
        );
        assert_eq!(
            world.raycast_all_filtered(center, -Vec3::Z, 1., |_, _| true),
            vec![hit]
        );
        let surface = source.closest_surface_point(center, 1.).unwrap();
        assert_eq!(
            (surface.triangle, surface.distance, surface.position),
            (0, 1., Vec3::new(1., 1., 0.))
        );
        assert_eq!(snapshot(&world), before);
        println!(
            "R69_MESH_LEGACY winding_reversed={reverse} old_primitive_excluded=true old_sweep_excluded=true parallel_ray_miss=true normal_ray_exact=true geometry_closest_exact=true state_exact=true"
        );
    }
    let mut world = stepped();
    let id = world.add_body(RigidBody::static_sphere(Vec3::Z * 32., 1.));
    let center = Vec3::Z * 33.;
    let before = snapshot(&world);
    assert_eq!(
        world.overlap_sphere_primitives_filtered(center, 0., |_, _| true),
        vec![id]
    );
    assert_eq!(
        world.overlap_swept_sphere_primitives_filtered(center, center, 0., |_, _| true),
        vec![id]
    );
    assert_eq!(snapshot(&world), before);
    println!(
        "R69_MESH_LEGACY_STATE primitive_tangent=true zero_sweep_exact=true contacts=true triggers=true accumulator=true state_exact=true no_old_defect=true"
    );
}
