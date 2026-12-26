//! Healthy existing static/ray queries, and independent swept-volume need.
mod r68_swept_sphere_support;
use r68_swept_sphere_support::*;
use tria_math::Vec3;
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn r68_legacy_sweep_reference_and_endpoint_limits() {
    for c in CASES {
        c.assert_reference();
        c.emit("REFERENCE");
    }
    for name in [
        "box-edge-crossing",
        "box-interior-minimizer",
        "sphere-rational-tangent",
    ] {
        let c = CASES.into_iter().find(|c| c.name == name).unwrap();
        let (start, end) = c.path();
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let id = world.add_body(c.body());
        let before = snapshot(&world);
        assert!(c.expected);
        for p in [start, end] {
            assert!(
                world
                    .overlap_sphere_primitives_filtered(p, c.radius, |_, _| true)
                    .is_empty()
            );
        }
        assert!(
            world
                .raycast(start, end - start, (end - start).length())
                .is_none()
        );
        // Positive old static and center-ray controls on the same body.
        let center = world.body(id).unwrap().position;
        assert_eq!(
            world.overlap_sphere_primitives_filtered(center, c.radius, |_, _| true),
            vec![id]
        );
        let hit = world.raycast(center, Vec3::X, 0.).unwrap();
        assert_eq!((hit.body, hit.distance), (id, 0.));
        assert_eq!(snapshot(&world), before);
        println!(
            "R68_SWEEP_LEGACY_GAP case={name} endpoint_misses=2 center_ray_miss=true static_positive=true ray_positive=true state_exact=true"
        );
    }
    println!(
        "R68_SWEEP_LEGACY_SUMMARY references=24 old_endpoint_and_ray_limits=3 no_old_defect=true"
    );
}

#[test]
fn r68_legacy_snapshot_and_static_ray_controls() {
    let (world, sensor, actor) = stepped_world();
    let before = snapshot(&world);
    let center = world.body(actor).unwrap().position;
    let hits = world.raycast_all_filtered(center, Vec3::X, 0., |_, _| true);
    assert_eq!(hits.len(), 1);
    assert_eq!(hits[0].body, actor);
    assert_eq!(world.raycast(center, Vec3::X, 0.), Some(hits[0]));
    let mut callbacks = Vec::new();
    assert_eq!(
        world.overlap_sphere_primitives_filtered(center, 0., |id, _| {
            callbacks.push(id);
            true
        }),
        vec![sensor, actor]
    );
    assert_eq!(callbacks, vec![sensor, actor]);
    assert!(world.body(sensor).unwrap().is_sensor);
    assert_eq!(snapshot(&world), before);
    let empty = PhysicsWorld::new(Vec3::ZERO);
    assert!(
        empty
            .overlap_sphere_primitives_filtered(Vec3::ZERO, 1., |_, _| true)
            .is_empty()
    );
    let mut singleton = PhysicsWorld::new(Vec3::ZERO);
    let id = singleton.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.5));
    assert_eq!(
        singleton.overlap_sphere_primitives_filtered(Vec3::X * 0.75, 0.25, |_, _| true),
        vec![id]
    );
    println!(
        "R68_SWEEP_LEGACY_STATE contacts=true triggers=true accumulator=true unchanged=true ordered_ray_exact=true static_sensor=true static_tangent=true empty=true"
    );
}
