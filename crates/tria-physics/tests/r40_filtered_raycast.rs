//! Acceptance for an additive controller ray query; the legacy API stays valid.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, PhysicsWorld, RaycastHit, RigidBody};

// The only new API call is here, so the test-only baseline has one precise
// missing-method diagnostic rather than a collection of unrelated errors.
fn query(
    world: &PhysicsWorld,
    origin: Vec3,
    direction: Vec3,
    limit: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Option<RaycastHit> {
    world.raycast_filtered(origin, direction, limit, include)
}

fn hit_bits(hit: RaycastHit) -> [u32; 7] {
    [
        hit.distance.to_bits(),
        hit.point.x.to_bits(),
        hit.point.y.to_bits(),
        hit.point.z.to_bits(),
        hit.normal.x.to_bits(),
        hit.normal.y.to_bits(),
        hit.normal.z.to_bits(),
    ]
}

fn assert_same_hit(a: Option<RaycastHit>, b: Option<RaycastHit>) {
    match (a, b) {
        (Some(a), Some(b)) => {
            assert_eq!(a.body, b.body);
            assert_eq!(hit_bits(a), hit_bits(b));
        }
        (None, None) => {}
        _ => panic!("legacy/allow-all query differs: {a:?}, {b:?}"),
    }
}

fn assert_surface(hit: RaycastHit, id: BodyId, distance: f32, point: Vec3, normal: Vec3) {
    assert_eq!(hit.body, id);
    assert_eq!(hit.distance, distance);
    assert_eq!(hit.point, point);
    assert_eq!(hit.normal, normal);
}

#[test]
fn filtered_controller_self_exclusion_returns_support() {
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
                    let (own, deck, ground) = if reverse {
                        let ground = world.add_body(plane);
                        let deck = world.add_body(platform);
                        world.add_body(sensor);
                        let own = world.add_body(mover);
                        (own, deck, ground)
                    } else {
                        let own = world.add_body(mover);
                        world.add_body(sensor);
                        let deck = world.add_body(platform);
                        let ground = world.add_body(plane);
                        (own, deck, ground)
                    };
                    let before = world.bodies().to_vec();
                    let legacy = world.raycast(origin, direction, 2.0).unwrap();
                    assert_eq!(legacy.body, own);
                    assert_eq!(legacy.distance, 0.0);
                    assert_eq!(legacy.point, origin);
                    assert_same_hit(
                        Some(legacy),
                        query(&world, origin, direction, 2.0, |_, _| true),
                    );
                    let distance = 1.0 - top;
                    let hit = query(&world, origin, direction, distance, |id, _| id != own)
                        .unwrap();
                    assert_surface(hit, deck, distance, Vec3::Y * top, Vec3::Y);
                    let shorter = f32::from_bits(distance.to_bits() - 1);
                    assert!(
                        query(&world, origin, direction, shorter, |id, _| id != own)
                            .is_none()
                    );
                    let hit = query(&world, origin, direction, 1.0, |id, _| {
                        id != own && id != deck
                    })
                    .unwrap();
                    assert_surface(hit, ground, 1.0, Vec3::ZERO, Vec3::Y);
                    assert!(query(&world, origin, direction, 2.0, |_, _| false).is_none());
                    assert_eq!(world.bodies(), before.as_slice());
                    assert!(world.last_contacts().is_empty());
                    assert!(world.trigger_overlaps().is_empty());
                    assert_eq!(world.accumulator(), 0.0);
                    println!(
                        "R40_FILTER_CONTROLLER shape={shape} kinematic={kinematic} reverse={reverse} overlap={overlap} self=0 support={distance} ground=1 unchanged=true"
                    );
                    rows += 1;
                }
            }
        }
    }
    assert_eq!(rows, 24);
    println!("R40_FILTER_CONTROLLER_SUMMARY rows={rows}");
}

#[test]
fn filtered_body_ties_sensor_and_predicate_roles() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let own = world.add_body(RigidBody::dynamic_sphere(Vec3::ZERO, 0.25, 1.0));
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::X * 0.5, 0.125));
    let low = world.add_body(RigidBody::static_box(Vec3::X * 2.0, Vec3::splat(0.25)));
    let high = world.add_body(RigidBody::static_box(Vec3::X * 2.0, Vec3::splat(0.25)));
    let before = world.bodies().to_vec();
    let legacy = world.raycast(Vec3::ZERO, Vec3::X, 3.0).unwrap();
    assert_eq!((legacy.body, legacy.distance), (own, 0.0));
    assert_same_hit(
        Some(legacy),
        query(&world, Vec3::ZERO, Vec3::X, 3.0, |_, _| true),
    );
    let mut visited = Vec::new();
    let hit = query(&world, Vec3::ZERO, Vec3::X, 3.0, |id, body| {
        assert_ne!(id, sensor);
        assert_eq!(body, &before[id.0]);
        visited.push(id);
        body.inv_mass == 0.0
    })
    .unwrap();
    assert_eq!(visited, vec![own, low, high]);
    assert_surface(hit, low, 1.75, Vec3::X * 1.75, -Vec3::X);
    let hit = query(&world, Vec3::ZERO, Vec3::X, 3.0, |id, _| {
        id != own && id != low
    })
    .unwrap();
    assert_surface(hit, high, 1.75, Vec3::X * 1.75, -Vec3::X);
    assert!(
        query(&world, Vec3::ZERO, Vec3::X, 3.0, |id, _| id == sensor).is_none()
    );
    assert_eq!(world.bodies(), before.as_slice());
    println!(
        "R40_FILTER_TIE own={} sensor={} low={} high={} visited=0,2,3 selected_low={} selected_high={} sensor_ignored=true",
        own.0, sensor.0, low.0, high.0, low.0, high.0
    );
}

fn next(seed: &mut u32) -> u32 {
    *seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
    *seed
}

fn triangle_at(x: f32) -> MeshData {
    MeshData::from_positions(
        vec![
            Vec3::new(x, -1.0, -1.0),
            Vec3::new(x, 1.0, 0.0),
            Vec3::new(x, -1.0, 1.0),
        ],
        vec![0, 1, 2],
    )
    .unwrap()
}

#[test]
fn filtered_seeded_mixed_precise_nearest_oracle() {
    const ORIGIN: Vec3 = Vec3::new(-1_000_000.0, 0.0, 0.0);
    const LIMIT: f32 = 1_000_000.0;
    let mut seed = 3297_u32;
    let (mut hits, mut misses, mut excluded_nearest) = (0, 0, 0);
    for round in 0..48 {
        let base = if round % 3 == 0 {
            1 + (next(&mut seed) % 4) as i32
        } else {
            -65 + (next(&mut seed) % 49) as i32
        };
        let mut lanes = [0, 1, 2, 3, 4, 5, 6, 7];
        for i in (1..lanes.len()).rev() {
            let j = (next(&mut seed) % (i as u32 + 1)) as usize;
            lanes.swap(i, j);
        }
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world.add_body(RigidBody::sensor_sphere(-Vec3::X * 0.125, 0.001));
        let mut units = [0; 8];
        for (i, lane) in lanes.into_iter().enumerate() {
            let surface_units = base + lane * 8 + (next(&mut seed) % 4) as i32;
            let surface = surface_units as f32 / 1024.0;
            let radius = (2 + next(&mut seed) % 3) as f32 / 1024.0;
            let center = Vec3::X * (surface + radius);
            let id = match i % 5 {
                0 => world.add_body(RigidBody::static_sphere(center, radius)),
                1 => world.add_body(RigidBody::static_box(center, Vec3::splat(radius))),
                2 => world.add_body(RigidBody::dynamic_capsule(center, radius, 0.01, 0.0)),
                3 => world.add_body(RigidBody::static_plane(Vec3::X, surface)),
                _ => world
                    .add_static_mesh(&triangle_at(surface), Vec3::ZERO, Quat::IDENTITY)
                    .unwrap(),
            };
            assert_eq!(id.0, i + 1);
            units[i] = surface_units;
        }
        let mut sorted = units;
        sorted.sort_unstable();
        assert!(sorted.windows(2).all(|p| p[0] < p[1]));
        let nearest = units.iter().enumerate().min_by_key(|(_, u)| **u).unwrap().0;
        let random_mask = next(&mut seed) & 0xff;
        for (kind, mask) in [
            ("all", 0xff),
            ("alternate", if round % 2 == 0 { 0x55 } else { 0xaa }),
            ("without_nearest", 0xff ^ (1 << nearest)),
            ("none", 0),
            ("random", random_mask),
        ] {
            let accepted = |i: usize| mask & (1 << i) != 0;
            let expected = units
                .iter()
                .enumerate()
                .filter(|(i, u)| accepted(*i) && **u <= 0)
                .min_by_key(|(_, u)| **u);
            let result = query(&world, ORIGIN, Vec3::X * 7.0, LIMIT, |id, _| {
                id.0.checked_sub(1).is_some_and(accepted)
            });
            if kind == "all" {
                assert_same_hit(world.raycast(ORIGIN, Vec3::X * 7.0, LIMIT), result);
            }
            let (expected_id, actual_id, point_bits, distance_bits) = match expected {
                Some((i, u)) => {
                    hits += 1;
                    if kind == "without_nearest" && units[nearest] <= 0 {
                        excluded_nearest += 1;
                    }
                    let hit = result.unwrap();
                    let surface = f64::from(*u) / 1024.0;
                    assert_eq!(hit.body, BodyId(i + 1));
                    assert_eq!(hit.distance, (f64::from(LIMIT) + surface) as f32);
                    assert!((f64::from(hit.point.x) - surface).abs() < 1e-6);
                    assert_eq!(hit.point.y, 0.0);
                    assert_eq!(hit.point.z, 0.0);
                    assert!(hit.normal.distance(-Vec3::X) < 1e-6);
                    (
                        i + 1,
                        hit.body.0,
                        hit.point.x.to_bits(),
                        hit.distance.to_bits(),
                    )
                }
                None => {
                    misses += 1;
                    assert!(result.is_none());
                    (0, 0, 0, 0)
                }
            };
            println!(
                "R40_FILTER_SEEDED round={round} kind={kind} mask={mask} expected={expected_id} actual={actual_id} x_bits={point_bits} distance_bits={distance_bits}"
            );
        }
    }
    assert_eq!(hits + misses, 240);
    assert_eq!((hits, misses, excluded_nearest), (125, 115, 32));
    println!(
        "R40_FILTER_SEEDED_SUMMARY rows=240 hits={hits} misses={misses} excluded_nearest={excluded_nearest}"
    );
}

#[test]
fn filtered_rotated_mesh_and_two_sided_plane_keep_exact_hit() {
    let center = Vec3::new(2048.0, 3.7, -4096.0);
    let turn = Quat::from_axis_angle(Vec3::new(1.0, 2.0, 3.0), 0.73).unwrap();
    let outward = turn.rotate_vec3(Vec3::X).unwrap();
    let mesh = triangle_at(0.0);
    for side in [-1.0, 1.0] {
        let origin = center + Vec3::X * (side * 1_000_000.0);
        let direction = -Vec3::X * side;
        let limit = 1_000_001.0;
        let mut reference = PhysicsWorld::new(Vec3::ZERO);
        reference.add_static_mesh(&mesh, center, turn).unwrap();
        let expected = reference.raycast(origin, direction, limit).unwrap();
        assert!(expected.point.distance(center) < 1e-6);
        assert!(expected.normal.distance(outward * side) < 1e-5);
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let own = world.add_body(RigidBody::static_sphere(origin, 0.5));
        let id = world.add_static_mesh(&mesh, center, turn).unwrap();
        world.add_body(RigidBody::sensor_sphere(origin, 0.25));
        assert_eq!(world.raycast(origin, direction, limit).unwrap().body, own);
        let hit = query(&world, origin, direction, limit, |body, _| body != own)
            .unwrap();
        assert_eq!(hit.body, id);
        assert_eq!(hit_bits(hit), hit_bits(expected));
        println!("R40_FILTER_SURFACE mesh=true side={side} reference_bits_exact=true");

        let surface = Vec3::X * 0.5;
        let origin = surface + Vec3::X * (side * 2.0);
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let own = world.add_body(RigidBody::static_sphere(origin, 0.5));
        let plane = world.add_body(RigidBody::static_plane(Vec3::X, 0.5));
        let hit = query(&world, origin, direction, 2.0, |body, _| body != own).unwrap();
        assert_surface(hit, plane, 2.0, surface, Vec3::X * side);
        println!("R40_FILTER_SURFACE mesh=false side={side} reference_bits_exact=true");
    }
}

#[test]
fn filtered_invalid_queries_do_not_invoke_predicate() {
    let empty = PhysicsWorld::new(Vec3::ZERO);
    assert!(query(&empty, Vec3::ZERO, Vec3::X, 1.0, |_, _| true).is_none());
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let own = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.5));
    let invalid = [
        (Vec3::new(f32::NAN, 0.0, 0.0), Vec3::X, 1.0),
        (Vec3::new(f32::INFINITY, 0.0, 0.0), Vec3::X, 1.0),
        (Vec3::ZERO, Vec3::ZERO, 1.0),
        (Vec3::ZERO, Vec3::new(f32::NAN, 0.0, 0.0), 1.0),
        (Vec3::ZERO, Vec3::new(f32::INFINITY, 0.0, 0.0), 1.0),
        (Vec3::ZERO, Vec3::X, -1.0),
        (Vec3::ZERO, Vec3::X, f32::NAN),
        (Vec3::ZERO, Vec3::X, f32::INFINITY),
    ];
    let mut invoked = 0;
    for (origin, direction, limit) in invalid {
        assert!(
            query(&world, origin, direction, limit, |_, _| {
                invoked += 1;
                true
            })
            .is_none()
        );
    }
    assert_eq!(invoked, 0);
    for direction in [Vec3::X * 1e-30, Vec3::X, Vec3::X * 19.0, Vec3::X * 1e30] {
        for limit in [0.0, -0.0] {
            let hit = query(&world, Vec3::ZERO, direction, limit, |_, _| true).unwrap();
            assert_eq!((hit.body, hit.distance, hit.point), (own, 0.0, Vec3::ZERO));
            assert_same_hit(Some(hit), world.raycast(Vec3::ZERO, direction, limit));
            assert!(query(&world, Vec3::ZERO, direction, limit, |id, _| id != own).is_none());
        }
    }
    println!("R40_FILTER_INVALID rejected=8 invoked=0 empty=true inside_zero_controls=8");
}
