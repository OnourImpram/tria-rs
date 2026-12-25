//! Positive legacy controls: self hits are documented, not a physics defect.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RaycastHit, RigidBody};

fn check_hit(hit: RaycastHit, distance: f32, point: Vec3, normal: Vec3) {
    assert_eq!(hit.distance, distance);
    assert_eq!(hit.point, point);
    assert_eq!(hit.normal, normal);
}

#[test]
fn legacy_controller_self_hit_and_support_geometry() {
    let origin = Vec3::Y;
    let direction = -Vec3::Y * 7.0;
    let mut rows = 0;
    for shape in ["sphere", "box", "capsule"] {
        for kinematic in [false, true] {
            for reverse in [false, true] {
                for overlap in [false, true] {
                    let top = if overlap { 5.0 / 16.0 } else { 0.25 };
                    let mover = match shape {
                        "sphere" => RigidBody::dynamic_sphere(origin, 0.75, 1.0),
                        "box" => RigidBody::dynamic_box(
                            origin,
                            Vec3::new(0.25, 0.75, 0.25),
                            1.0,
                        ),
                        "capsule" => RigidBody::dynamic_capsule(origin, 0.25, 0.5, 1.0),
                        _ => unreachable!(),
                    }
                    .with_kinematic(kinematic);
                    let platform = RigidBody::static_box(
                        Vec3::Y * (top - 0.125),
                        Vec3::new(1.0, 0.125, 1.0),
                    );
                    let sensor = RigidBody::sensor_sphere(Vec3::Y * 0.875, 0.0625);
                    let plane = RigidBody::static_plane(Vec3::Y, 0.0);
                    let mut world = PhysicsWorld::new(Vec3::ZERO);
                    let own = if reverse {
                        world.add_body(plane);
                        world.add_body(platform);
                        world.add_body(sensor);
                        world.add_body(mover)
                    } else {
                        let own = world.add_body(mover);
                        world.add_body(sensor);
                        world.add_body(platform);
                        world.add_body(plane);
                        own
                    };
                    let before = world.bodies().to_vec();
                    let self_hit = world.raycast(origin, direction, 2.0).unwrap();
                    assert_eq!(self_hit.body, own);
                    assert_eq!(self_hit.distance, 0.0);
                    assert_eq!(self_hit.point, origin);
                    assert!((self_hit.normal.length() - 1.0).abs() < 1e-6);
                    assert_eq!(world.bodies(), before.as_slice());
                    let mut support = PhysicsWorld::new(Vec3::ZERO);
                    let platform_id = if reverse {
                        support.add_body(plane);
                        support.add_body(sensor);
                        support.add_body(platform)
                    } else {
                        let id = support.add_body(platform);
                        support.add_body(sensor);
                        support.add_body(plane);
                        id
                    };
                    let distance = 1.0 - top;
                    let hit = support.raycast(origin, direction, distance).unwrap();
                    assert_eq!(hit.body, platform_id);
                    check_hit(hit, distance, Vec3::Y * top, Vec3::Y);
                    let shorter = f32::from_bits(distance.to_bits() - 1);
                    assert!(support.raycast(origin, direction, shorter).is_none());
                    let mut ground = PhysicsWorld::new(Vec3::ZERO);
                    let ground_id = ground.add_body(plane);
                    ground.add_body(sensor);
                    let hit = ground.raycast(origin, direction, 1.0).unwrap();
                    assert_eq!(hit.body, ground_id);
                    check_hit(hit, 1.0, Vec3::ZERO, Vec3::Y);
                    println!(
                        "R40_LEGACY_CONTROLLER shape={shape} kinematic={kinematic} reverse={reverse} overlap={overlap} self=0 support={distance} ground=1"
                    );
                    rows += 1;
                }
            }
        }
    }
    assert_eq!(rows, 24);
    println!("R40_LEGACY_CONTROLLER_SUMMARY rows={rows}");
}

#[test]
fn legacy_precise_ray_selection_and_cutoff() {
    const ORIGIN: Vec3 = Vec3::new(-1_000_000.0, 0.0, 0.0);
    const LIMIT: f32 = 1_000_000.0;
    let radius = 1.0 / 512.0;
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let far = world.add_body(RigidBody::static_sphere(Vec3::ZERO, radius));
    world.add_body(RigidBody::sensor_sphere(-Vec3::X * 0.125, radius));
    let near = world.add_body(RigidBody::static_sphere(-Vec3::X / 64.0, radius));
    let hit = world.raycast(ORIGIN, Vec3::X * 7.0, LIMIT).unwrap();
    assert!(near > far);
    assert_eq!(hit.body, near);
    assert_eq!(hit.distance, LIMIT);
    assert!((hit.point.x + 9.0 / 512.0).abs() < 1e-6);
    assert!(hit.normal.distance(-Vec3::X) < 1e-6);
    println!("R40_LEGACY_PRECISE rounded_tie=true true_nearer=true");
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.add_body(RigidBody::static_sphere(Vec3::X / 64.0, radius));
    assert!(world.raycast(ORIGIN, Vec3::X, LIMIT).is_none());
    println!("R40_LEGACY_PRECISE true_past_cutoff=true");
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let first = world.add_body(RigidBody::static_sphere(Vec3::ZERO, radius));
    world.add_body(RigidBody::static_sphere(Vec3::ZERO, radius));
    assert_eq!(world.raycast(ORIGIN, Vec3::X, LIMIT).unwrap().body, first);
    println!("R40_LEGACY_PRECISE exact_tie_first_id=true");
}

#[test]
fn legacy_two_sided_surface_and_invalid_queries() {
    let triangle = MeshData::from_positions(
        vec![
            Vec3::new(0.0, -1.0, -1.0),
            Vec3::new(0.0, 1.0, 0.0),
            Vec3::new(0.0, -1.0, 1.0),
        ],
        vec![0, 1, 2],
    )
    .unwrap();
    let surface = Vec3::X * 0.5;
    for mesh in [false, true] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let id = if mesh {
            world
                .add_static_mesh(&triangle, surface, Quat::IDENTITY)
                .unwrap()
        } else {
            world.add_body(RigidBody::static_plane(Vec3::X, 0.5))
        };
        for side in [-1.0, 1.0] {
            let origin = surface + Vec3::X * (side * 2.0);
            let hit = world.raycast(origin, -Vec3::X * side, 2.0).unwrap();
            assert_eq!(hit.body, id);
            check_hit(hit, 2.0, surface, Vec3::X * side);
            println!("R40_LEGACY_SURFACE mesh={mesh} side={side} distance=2");
        }
        assert!(world.raycast(Vec3::ZERO, Vec3::ZERO, 1.0).is_none());
        assert!(
            world
                .raycast(Vec3::ZERO, Vec3::X, f32::INFINITY)
                .is_none()
        );
        assert!(
            world
                .raycast(Vec3::new(f32::NAN, 0.0, 0.0), Vec3::X, 1.0)
                .is_none()
        );
        println!("R40_LEGACY_SURFACE_INVALID mesh={mesh} rejected=3");
    }
}
