//! Frozen analytic and legacy-bit controls for ordered physics collider rays.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RaycastHit, RigidBody};

pub type Query = fn(
    &PhysicsWorld,
    Vec3,
    Vec3,
    f32,
    &mut dyn FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<RaycastHit>;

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

// The old documented scalar API can enumerate colliders only by excluding
// each preceding body and repeating the query. This is intentionally not the
// algorithm prescribed for the new API; it independently establishes old
// per-collider semantics and the old nearest order.
pub fn legacy_enumerate(
    world: &PhysicsWorld,
    origin: Vec3,
    direction: Vec3,
    cutoff: f32,
    include: &mut dyn FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<RaycastHit> {
    let mut seen = Vec::new();
    let mut hits = Vec::new();
    while let Some(hit) = world.raycast_filtered(origin, direction, cutoff, |id, body| {
        !seen.contains(&id) && include(id, body)
    }) {
        assert!(!seen.contains(&hit.body));
        seen.push(hit.body);
        hits.push(hit);
        assert!(hits.len() <= world.bodies().len());
    }
    hits
}

fn bits(hit: RaycastHit) -> (BodyId, [u32; 7]) {
    (
        hit.body,
        [
            hit.distance.to_bits(),
            hit.point.x.to_bits(),
            hit.point.y.to_bits(),
            hit.point.z.to_bits(),
            hit.normal.x.to_bits(),
            hit.normal.y.to_bits(),
            hit.normal.z.to_bits(),
        ],
    )
}

fn ids(hits: &[RaycastHit]) -> Vec<BodyId> {
    hits.iter().map(|hit| hit.body).collect()
}

fn check_legacy_bits(
    world: &PhysicsWorld,
    origin: Vec3,
    direction: Vec3,
    cutoff: f32,
    hits: &[RaycastHit],
) {
    let expected = legacy_enumerate(world, origin, direction, cutoff, &mut |_, _| true);
    assert_eq!(
        hits.iter().copied().map(bits).collect::<Vec<_>>(),
        expected.into_iter().map(bits).collect::<Vec<_>>(),
    );
    assert_eq!(
        hits.first().copied().map(bits),
        world.raycast(origin, direction, cutoff).map(bits),
    );
    for hit in hits {
        let single = world
            .raycast_filtered(origin, direction, cutoff, |id, _| id == hit.body)
            .unwrap();
        assert_eq!(bits(*hit), bits(single));
    }
}

fn previous(value: f32) -> f32 {
    assert!(value > 0.0 && value.is_finite());
    f32::from_bits(value.to_bits() - 1)
}

fn axis(mirrored: bool) -> Vec3 {
    if mirrored { -Vec3::X } else { Vec3::X }
}

// Two disconnected surfaces with independently known x coordinates. One
// collider contributes only its nearest triangle, not two surface entries.
fn plane_mesh(xs: &[f32], reverse_winding: bool) -> MeshData {
    let mut positions = Vec::new();
    let mut indices = Vec::new();
    for &x in xs {
        let start = positions.len() as u32;
        positions.extend([
            Vec3::new(x, -1.0, -1.0),
            Vec3::new(x, 1.0, 0.0),
            Vec3::new(x, -1.0, 1.0),
        ]);
        if reverse_winding {
            indices.extend([start, start + 2, start + 1]);
        } else {
            indices.extend([start, start + 1, start + 2]);
        }
    }
    MeshData::from_positions(positions, indices).unwrap()
}

fn ordinary_world(mirrored: bool, reverse: bool) -> (PhysicsWorld, [BodyId; 8]) {
    let a = axis(mirrored);
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut ids = [BodyId(usize::MAX); 8];
    for i in 0..8 {
        let k = if reverse { 7 - i } else { i };
        ids[k] = match k {
            0 => world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.5)),
            1 => world.add_body(RigidBody::sensor_sphere(a * 0.25, 0.125)),
            2 => world.add_body(RigidBody::kinematic_capsule(a * 2.0, 0.25, 0.5)),
            3 => {
                let mut body = RigidBody::static_box(a * 3.0, Vec3::new(2.0, 0.5, 0.25));
                // Exact cyclic rotation: local Z maps to world X.
                body.rotation = Quat::new(0.5, 0.5, 0.5, 0.5);
                world.add_body(body)
            }
            4 => {
                let mut body = RigidBody::dynamic_sphere(a * 4.0, 0.5, 1.0);
                body.is_sleeping = true;
                world.add_body(body)
            }
            5 => world
                .add_static_mesh(
                    &plane_mesh(&[a.x * 5.0, a.x * 6.0], reverse),
                    Vec3::ZERO,
                    Quat::IDENTITY,
                )
                .unwrap(),
            6 => world.add_body(RigidBody::static_plane(Vec3::X, a.x * 7.0)),
            7 => world.add_body(RigidBody::static_sphere(a + Vec3::Y * 4.0, 0.5)),
            _ => unreachable!(),
        };
    }
    (world, ids)
}

pub fn ordinary(query: Query, phase: &str) {
    for mirrored in [false, true] {
        let a = axis(mirrored);
        for reverse in [false, true] {
            let (world, body) = ordinary_world(mirrored, reverse);
            let before = snapshot(&world);
            let wanted = [body[0], body[2], body[3], body[4], body[5], body[6]];
            // Hand-derived distances from axis-aligned local intervals,
            // sphere/capsule radii, and the two distinct mesh planes.
            let distances = [0.0, 7.0 / 4.0, 11.0 / 4.0, 7.0 / 2.0, 5.0, 7.0];
            let scales = [1.0, 7.0, 2.0_f32.powi(-30), 2.0_f32.powi(30)];
            for (scale_index, scale) in scales.into_iter().enumerate() {
                let direction = a * scale;
                let all = query(&world, Vec3::ZERO, direction, 7.0, &mut |id, b| {
                    assert_ne!(id, body[1]);
                    assert!(!b.is_sensor);
                    true
                });
                assert_eq!(ids(&all), wanted);
                for (i, hit) in all.iter().enumerate() {
                    assert_eq!(hit.distance, distances[i]);
                    assert_eq!(hit.point, a * distances[i]);
                    if i != 0 {
                        assert_eq!(hit.normal, -a);
                    } else {
                        assert!((hit.normal.length() - 1.0).abs() < 1e-6);
                    }
                }
                check_legacy_bits(&world, Vec3::ZERO, direction, 7.0, &all);

                let shorter = query(&world, Vec3::ZERO, direction, previous(7.0), &mut |_, _| {
                    true
                });
                assert_eq!(ids(&shorter), wanted[..5]);
                let exact = query(&world, Vec3::ZERO, direction, 7.0 / 4.0, &mut |_, _| true);
                assert_eq!(ids(&exact), wanted[..2]);
                let just_short = query(
                    &world,
                    Vec3::ZERO,
                    direction,
                    previous(7.0 / 4.0),
                    &mut |_, _| true,
                );
                assert_eq!(ids(&just_short), wanted[..1]);
                let inside = query(&world, Vec3::ZERO, direction, 0.0, &mut |_, _| true);
                assert_eq!(ids(&inside), wanted[..1]);

                let filtered = query(&world, Vec3::ZERO, direction, 7.0, &mut |_, b| {
                    b.is_kinematic || b.is_sleeping
                });
                assert_eq!(ids(&filtered), [body[2], body[4]]);
                assert_eq!(bits(filtered[0]), bits(all[1]));
                assert_eq!(bits(filtered[1]), bits(all[3]));
                assert!(query(&world, Vec3::ZERO, direction, 7.0, &mut |_, _| false).is_empty());
                assert_eq!(snapshot(&world), before);
                println!(
                    "R65_RAY_ALL_ORDINARY phase={phase} mirrored={mirrored} reverse={reverse} scale={scale_index} all=6 mesh_once=true shorter=5 inclusive=2 just_short=1 zero=1 role_filter=2 sensor_excluded=true legacy_bits=true state_exact=true"
                );
            }
        }
    }
}

pub fn numeric_ties(query: Query, phase: &str) {
    for mirrored in [false, true] {
        let a = axis(mirrored);
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let mut body = [BodyId(usize::MAX); 4];
            for i in 0..4 {
                let k = if reverse { 3 - i } else { i };
                body[k] = match k {
                    0 => world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.5)),
                    1 => world.add_body(RigidBody::static_plane(-a, 0.0)),
                    2 | 3 => world.add_body(RigidBody::static_sphere(a * 2.0, 0.25)),
                    _ => unreachable!(),
                };
            }
            let before = snapshot(&world);
            let mut zero_ids = [body[0], body[1]];
            zero_ids.sort_unstable();
            let mut nonzero_ids = [body[2], body[3]];
            nonzero_ids.sort_unstable();
            let wanted = [zero_ids[0], zero_ids[1], nonzero_ids[0], nonzero_ids[1]];
            let hits = query(&world, Vec3::ZERO, a, 7.0 / 4.0, &mut |_, _| true);
            assert_eq!(ids(&hits), wanted);
            // Both query distances are numerically zero; the plane's
            // denominator -1 yields -0, unlike a containing sphere's +0.
            // A direct total_cmp on signed zeros would violate the numeric tie.
            let sphere = hits.iter().find(|h| h.body == body[0]).unwrap();
            let plane = hits.iter().find(|h| h.body == body[1]).unwrap();
            assert_eq!(sphere.distance.to_bits(), 0);
            assert_eq!(plane.distance.to_bits(), 0x8000_0000);
            assert_eq!(sphere.point, Vec3::ZERO);
            assert_eq!(plane.point, Vec3::ZERO);
            for hit in &hits[2..] {
                assert_eq!(hit.distance, 7.0 / 4.0);
                assert_eq!(hit.point, a * (7.0 / 4.0));
                assert_eq!(hit.normal, -a);
            }
            let zero = query(&world, Vec3::ZERO, a, 0.0, &mut |_, _| true);
            assert_eq!(ids(&zero), zero_ids);
            check_legacy_bits(&world, Vec3::ZERO, a, 7.0 / 4.0, &hits);
            check_legacy_bits(&world, Vec3::ZERO, a, 0.0, &zero);
            assert_eq!(snapshot(&world), before);
            println!(
                "R65_RAY_ALL_TIES phase={phase} mirrored={mirrored} reverse={reverse} signed_zero_bits=00000000,80000000 numeric_zero_tie=id positive_tie=id zero_count=2 all=4 legacy_bits=true state_exact=true"
            );
        }
    }
}

pub fn long_cutoff(query: Query, phase: &str) {
    const LIMIT: f32 = 1_000_000.0;
    const R: f32 = 1.0 / 512.0;
    for mirrored in [false, true] {
        let a = axis(mirrored);
        let origin = -a * LIMIT;
        for reverse in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let mut body = [BodyId(usize::MAX); 6];
            for i in 0..6 {
                let k = if reverse { 5 - i } else { i };
                body[k] = match k {
                    0 => world.add_body(RigidBody::static_sphere(Vec3::ZERO, R)),
                    1 => world
                        .add_static_mesh(
                            &plane_mesh(&[-a.x / 128.0], reverse),
                            Vec3::ZERO,
                            Quat::IDENTITY,
                        )
                        .unwrap(),
                    2 => world.add_body(RigidBody::static_plane(Vec3::X, -a.x / 64.0)),
                    3 => world.add_body(RigidBody::static_plane(-Vec3::X, a.x / 64.0)),
                    4 => world.add_body(RigidBody::static_box(a / 64.0, Vec3::splat(R))),
                    5 => world.add_body(RigidBody::sensor_sphere(-a * 0.125, R)),
                    _ => unreachable!(),
                };
            }
            let mut near_ids = [body[2], body[3]];
            near_ids.sort_unstable();
            let wanted = [near_ids[0], near_ids[1], body[1], body[0]];
            // All four analytically ordered true distances round to the
            // same public f32. The box crosses only beyond max_dist.
            let precise = [
                999_999.984_375_f64,
                999_999.984_375,
                999_999.992_187_5,
                999_999.998_046_875,
            ];
            assert!(precise.windows(2).all(|w| w[0] <= w[1]));
            assert!(precise.into_iter().all(|t| (t as f32) == LIMIT));
            let beyond = 1_000_000.0_f64 + 7.0 / 512.0;
            assert!(beyond > f64::from(LIMIT) && beyond as f32 == LIMIT);

            let before = snapshot(&world);
            let hits = query(&world, origin, a * 7.0, LIMIT, &mut |id, b| {
                assert_ne!(id, body[5]);
                assert!(!b.is_sensor);
                true
            });
            assert_eq!(ids(&hits), wanted);
            let x = [-1.0 / 64.0, -1.0 / 64.0, -1.0 / 128.0, -R];
            for (hit, x) in hits.iter().zip(x) {
                assert_eq!(hit.distance.to_bits(), LIMIT.to_bits());
                assert!(hit.point.distance(a * x) < 1e-6, "{hit:?}");
                assert!(hit.normal.distance(-a) < 1e-6, "{hit:?}");
            }
            // Prove this otherwise valid box is genuinely past the cutoff,
            // even though the public f32 hit obtained with a longer ray
            // rounds back to LIMIT.
            assert!(
                world
                    .raycast_filtered(origin, a, LIMIT, |id, _| id == body[4])
                    .is_none()
            );
            let beyond_hit = world
                .raycast_filtered(origin, a, LIMIT + 1.0, |id, _| id == body[4])
                .unwrap();
            assert_eq!(beyond_hit.distance.to_bits(), LIMIT.to_bits());
            assert!(beyond_hit.point.distance(a * (7.0 / 512.0)) < 1e-6);
            let extended = query(&world, origin, a, LIMIT + 1.0, &mut |_, _| true);
            assert_eq!(
                ids(&extended),
                [wanted[0], wanted[1], wanted[2], wanted[3], body[4]]
            );
            assert_eq!(bits(extended[4]), bits(beyond_hit));
            check_legacy_bits(&world, origin, a * 7.0, LIMIT, &hits);
            check_legacy_bits(&world, origin, a, LIMIT + 1.0, &extended);
            assert_eq!(snapshot(&world), before);
            println!(
                "R65_RAY_ALL_LONG phase={phase} mirrored={mirrored} reverse={reverse} public_ties=4 precise_order=plane,plane,mesh,sphere equal_true_tie=id past_cutoff_excluded=true past_public_rounded=true extended=5 legacy_bits=true state_exact=true"
            );
        }
    }
}

pub fn domain_state(query: Query, phase: &str) {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.0));
    let actor = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 0.5, 0.25, 1.0));
    world.step(1.0 / 60.0);
    assert_eq!(world.trigger_overlaps(), &[(sensor, actor)]);
    assert!(world.last_contacts().is_empty());
    assert_eq!(world.step_fixed(1.0 / 128.0, 1.0 / 64.0, 4), 0);
    assert_eq!(world.accumulator(), 1.0 / 128.0);
    let before = snapshot(&world);
    let origin = -Vec3::X * 2.0;
    let hits = query(&world, origin, Vec3::X, 4.0, &mut |id, b| {
        assert_ne!(id, sensor);
        assert!(!b.is_sensor);
        true
    });
    assert_eq!(ids(&hits), [actor]);
    assert_eq!(hits[0].distance, 9.0 / 4.0);
    assert_eq!(hits[0].point, Vec3::X * 0.25);
    assert_eq!(hits[0].normal, -Vec3::X);
    check_legacy_bits(&world, origin, Vec3::X, 4.0, &hits);
    let invalids = [
        (Vec3::new(f32::NAN, 0.0, 0.0), Vec3::X, 4.0),
        (Vec3::new(f32::INFINITY, 0.0, 0.0), Vec3::X, 4.0),
        (origin, Vec3::ZERO, 4.0),
        (origin, Vec3::new(f32::NAN, 0.0, 0.0), 4.0),
        (origin, Vec3::new(f32::INFINITY, 0.0, 0.0), 4.0),
        (origin, Vec3::X, -1.0),
        (origin, Vec3::X, f32::NAN),
        (origin, Vec3::X, f32::INFINITY),
    ];
    let mut callbacks = 0;
    for (o, d, cutoff) in invalids {
        assert!(
            query(&world, o, d, cutoff, &mut |_, _| {
                callbacks += 1;
                true
            })
            .is_empty()
        );
    }
    assert_eq!(callbacks, 0);
    let empty = PhysicsWorld::new(Vec3::ZERO);
    assert!(query(&empty, origin, Vec3::X, 4.0, &mut |_, _| true).is_empty());
    assert_eq!(snapshot(&world), before);
    // Move a live body directly: current geometry changes immediately, but
    // last actual trigger snapshot remains untouched until a step.
    world.body_mut(actor).unwrap().position = Vec3::X * 8.0;
    let edited = snapshot(&world);
    assert_eq!(edited.triggers, before.triggers);
    assert!(query(&world, origin, Vec3::X, 4.0, &mut |_, _| true).is_empty());
    assert_eq!(snapshot(&world), edited);
    println!(
        "R65_RAY_ALL_DOMAIN phase={phase} invalid_queries=8 callbacks=0 empty_world=true actual_trigger_snapshot=exact accumulator=exact sensor_excluded=true immediate_edit=true state_exact=true"
    );
}
