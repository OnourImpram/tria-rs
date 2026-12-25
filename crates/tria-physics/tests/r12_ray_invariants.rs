//! R12 independent nearest-hit and cutoff invariants at long ray distances.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

const ORIGIN: Vec3 = Vec3::new(-1_000_000., 0., 0.);
const LIMIT: f32 = 1_000_000.;

fn plane_triangle(x: f32) -> MeshData {
    MeshData::from_positions(
        vec![
            Vec3::new(x, -1., -1.),
            Vec3::new(x, 1., 0.),
            Vec3::new(x, -1., 1.),
        ],
        vec![0, 1, 2],
    )
    .unwrap()
}
#[test]
fn long_ray_retains_representable_surface_point() {
    let primitives = [
        RigidBody::static_sphere(Vec3::ZERO, 0.001),
        RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.001)),
        RigidBody::dynamic_capsule(Vec3::ZERO, 0.001, 0.01, 0.),
        RigidBody::static_plane(Vec3::X, -0.001),
    ];
    let mut evidence = Vec::new();
    for b in primitives {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_body(b);
        let hit = w.raycast(ORIGIN, Vec3::X, LIMIT).unwrap();
        evidence.push((b.shape, hit));
    }
    println!("{evidence:?}");
    for (shape, hit) in evidence {
        // Distance itself must round to f32; the actual hit point near the
        // origin is nevertheless easily representable in world coordinates.
        assert!(
            (hit.point.x + 0.001).abs() < 1e-6 && hit.normal.distance(-Vec3::X) < 1e-6,
            "{shape:?}, {hit:?}"
        );
    }
}
#[test]
fn rounded_distance_tie_does_not_hide_truly_nearer_body() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.001));
    w.add_body(RigidBody::sensor_sphere(Vec3::new(-0.04, 0., 0.), 0.001));
    let near = w.add_body(RigidBody::static_sphere(Vec3::new(-0.01, 0., 0.), 0.001));
    let hit = w.raycast(ORIGIN, Vec3::X, LIMIT).unwrap();
    assert_eq!(hit.body, near, "{hit:?}");
    assert!((hit.point.x + 0.011).abs() < 1e-6, "{hit:?}");
}
#[test]
fn true_hit_past_maximum_distance_is_not_rounded_inside_limit() {
    for b in [
        RigidBody::static_sphere(Vec3::new(0.02, 0., 0.), 0.001),
        RigidBody::static_box(Vec3::new(0.02, 0., 0.), Vec3::splat(0.001)),
        RigidBody::dynamic_capsule(Vec3::new(0.02, 0., 0.), 0.001, 0.01, 0.),
        RigidBody::static_plane(Vec3::X, 0.02),
    ] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_body(b);
        assert!(
            w.raycast(ORIGIN, Vec3::X, LIMIT).is_none(),
            "{:?}: {:?}",
            b.shape,
            w.raycast(ORIGIN, Vec3::X, LIMIT)
        );
    }
}
#[test]
fn mesh_and_primitive_nearest_order_use_true_distance() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.001));
    let mesh = w
        .add_static_mesh(&plane_triangle(-0.02), Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let hit = w.raycast(ORIGIN, Vec3::X, LIMIT).unwrap();
    assert_eq!(hit.body, mesh, "{hit:?}");
    assert!((hit.point.x + 0.02).abs() < 1e-6, "{hit:?}");
}
#[test]
fn nearest_triangle_of_one_mesh_uses_unrounded_ray_parameter() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mesh = MeshData::from_positions(
        vec![
            Vec3::new(0., -1., -1.),
            Vec3::new(0., 1., 0.),
            Vec3::new(0., -1., 1.),
            Vec3::new(-0.02, -1., -1.),
            Vec3::new(-0.02, 1., 0.),
            Vec3::new(-0.02, -1., 1.),
        ],
        vec![0, 1, 2, 3, 4, 5],
    )
    .unwrap();
    let id = w
        .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let hit = w.raycast(ORIGIN, Vec3::X, LIMIT).unwrap();
    assert_eq!(hit.body, id);
    assert!((hit.point.x + 0.02).abs() < 1e-6, "{hit:?}");
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_static_mesh(&plane_triangle(0.02), Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    assert!(w.raycast(ORIGIN, Vec3::X, LIMIT).is_none());
}

#[test]
fn long_ray_to_small_rotated_translated_mesh_preserves_local_origin() {
    let center = Vec3::new(2048., 3.7, -4096.);
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let mesh = MeshData::from_positions(
        vec![
            Vec3::new(0., -0.002, -0.002),
            Vec3::new(0., 0.002, 0.),
            Vec3::new(0., -0.002, 0.002),
        ],
        vec![0, 1, 2],
    )
    .unwrap();
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = world.add_static_mesh(&mesh, center, turn).unwrap();
    let outward = turn.rotate_vec3(Vec3::X).unwrap();
    for side in [-1., 1.] {
        let origin = Vec3::new(center.x + side * LIMIT, center.y, center.z);
        let hit = world.raycast(origin, -Vec3::X * side, LIMIT + 1.).unwrap();
        assert_eq!(hit.body, id);
        assert!((hit.distance - LIMIT).abs() < 0.1);
        assert!(hit.point.distance(center) < 1e-6, "{hit:?}");
        assert!(hit.normal.distance(outward * side) < 1e-5, "{hit:?}");
    }
}

#[test]
fn normal_scale_nonunit_inside_and_cutoff_contract() {
    for body in [
        RigidBody::static_sphere(Vec3::ZERO, 0.5),
        RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.5)),
        RigidBody::dynamic_capsule(Vec3::ZERO, 0.5, 1., 0.),
    ] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let id = w.add_body(body);
        for factor in [1e-30, 1., 19., 1e30] {
            let dir = Vec3::X * factor;
            let start = Vec3::new(-3., 0., 0.);
            assert!(w.raycast(start, dir, 2.49).is_none());
            let hit = w.raycast(start, dir, 2.5).unwrap();
            assert_eq!(hit.body, id);
            assert_eq!(hit.distance, 2.5);
            assert!(hit.point.distance(Vec3::X * (-0.5)) < 1e-6);
            assert!(hit.normal.distance(-Vec3::X) < 1e-6);
            let inside = w.raycast(Vec3::ZERO, dir, 0.).unwrap();
            assert_eq!(inside.distance, 0.);
            assert_eq!(inside.point, Vec3::ZERO);
            assert!((inside.normal.length() - 1.).abs() < 1e-6);
        }
        assert!(w.raycast(Vec3::ZERO, Vec3::ZERO, 1.).is_none());
        assert!(
            w.raycast(Vec3::ZERO, Vec3::new(f32::NAN, 0., 0.), 1.)
                .is_none()
        );
    }
}

#[test]
fn equal_precise_body_and_triangle_hits_keep_first_id() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.001));
    world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.001));
    assert_eq!(world.raycast(ORIGIN, Vec3::X, LIMIT).unwrap().body, id);
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    // Both first triangles cross the ray at x=0, but their face normals
    // are distinct. The lower original triangle ordinal is the tie winner.
    let mut vertices = vec![
        Vec3::new(0., -1., -1.),
        Vec3::new(0., 1., 0.),
        Vec3::new(0., -1., 1.),
        Vec3::new(-0.125, -1., -1.),
        Vec3::new(0.125, 1., 0.),
        Vec3::new(-0.125, -1., 1.),
    ];
    for i in 1..15 {
        let x = i as f32;
        vertices.extend([
            Vec3::new(x, -1., -1.),
            Vec3::new(x, 1., 0.),
            Vec3::new(x, -1., 1.),
        ]);
    }
    let indices = (0..vertices.len() as u32).collect();
    let mesh = MeshData::from_positions(vertices, indices).unwrap();
    world
        .add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let h = world.raycast(ORIGIN, Vec3::X, LIMIT + 1.).unwrap();
    assert!(
        h.normal.distance(-Vec3::X) < 1e-6 && h.point == Vec3::ZERO,
        "{h:?}"
    );
}

#[test]
fn seeded_mixed_shape_precise_nearest_and_cutoff_oracle() {
    let mut seed = 3297_u32;
    let mut random = || {
        seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (seed >> 8) as f32 / (1_u32 << 24) as f32
    };
    let mut hits = 0;
    let mut misses = 0;
    for round in 0..100 {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_body(RigidBody::sensor_sphere(Vec3::X * (-0.1), 0.001));
        let mut best = None;
        for i in 0..8 {
            let x = if round % 3 == 0 {
                0.01 + random() * 0.02
            } else {
                random() * 0.08 - 0.04
            };
            let radius = 0.001 + random() * 0.002;
            let (id, surface) = match i % 5 {
                0 => (
                    w.add_body(RigidBody::static_sphere(Vec3::X * x, radius)),
                    f64::from(x) - f64::from(radius),
                ),
                1 => (
                    w.add_body(RigidBody::static_box(Vec3::X * x, Vec3::splat(radius))),
                    f64::from(x) - f64::from(radius),
                ),
                2 => (
                    w.add_body(RigidBody::dynamic_capsule(Vec3::X * x, radius, 0.01, 0.)),
                    f64::from(x) - f64::from(radius),
                ),
                3 => (
                    w.add_body(RigidBody::static_plane(Vec3::X, x)),
                    f64::from(x),
                ),
                _ => (
                    w.add_static_mesh(&plane_triangle(x), Vec3::ZERO, Quat::IDENTITY)
                        .unwrap(),
                    f64::from(x),
                ),
            };
            if surface <= 0. && best.is_none_or(|(_, old)| surface < old) {
                best = Some((id, surface));
            }
        }
        let result = w.raycast(ORIGIN, Vec3::X * 7., LIMIT);
        match best {
            None => {
                misses += 1;
                assert!(result.is_none(), "round={round}: {result:?}");
            }
            Some((id, surface)) => {
                hits += 1;
                let hit = result.unwrap();
                assert_eq!(hit.body, id, "round {round}: {hit:?}");
                assert!(
                    (f64::from(hit.point.x) - surface).abs() < 1e-6,
                    "round {round}: {surface}, {hit:?}"
                );
                assert_eq!(hit.distance, (1_000_000. + surface) as f32);
                assert!(hit.normal.distance(-Vec3::X) < 1e-6);
            }
        }
    }
    assert!(hits > 40 && misses > 20, "hits={hits} misses={misses}");
}
