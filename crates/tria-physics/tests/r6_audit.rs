//! Evidence-only isolated R6 discrete-collision and simulation performance audit.
use std::{hint::black_box, time::Instant};
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn capsule_outer_edge_overlap_is_not_missed() {
    let p0 = Vec3::new(-1.84, -0.32, 2.03);
    let p1 = Vec3::new(0.49, -2.32, -2.87);
    let delta = p1 - p0;
    let dir = delta.try_normalize().unwrap();
    let rotation = Quat::from_axis_angle(Vec3::Y.cross(dir), Vec3::Y.dot(dir).acos()).unwrap();
    // The centerline stays outside [-1,1]^3. Its analytic closest point
    // is at t=.3518119823097074, on the outer edge (x=y=-1).
    // Distance=.0311334592; capsule radius .1 => penetration=.0688665408.
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let box_id = world.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
    let mut capsule = RigidBody::dynamic_capsule((p0 + p1) * 0.5, 0.1, delta.length() * 0.5, 1.0);
    capsule.rotation = rotation;
    let capsule_id = world.add_body(capsule);
    world.step(1e-6);
    let result = world
        .last_contacts()
        .iter()
        .find(|c| c.body_a == box_id && c.body_b == capsule_id);
    assert!(
        result.is_some(),
        "overlap missed: {:?}",
        world.last_contacts()
    );
    let c = result.unwrap();
    assert!((c.penetration - 0.06886654).abs() < 1e-4, "{c:?}");
    assert!(
        c.normal.distance(Vec3::new(-0.6513276, -0.75879663, 0.0)) < 1e-4,
        "{c:?}"
    );
}

#[test]
#[ignore = "release performance baseline, run explicitly"]
fn static_overlap_step_medians() {
    for n in [500, 1000, 2000, 4000] {
        for cluster in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            for i in 0..n {
                let center = if cluster {
                    Vec3::ZERO
                } else {
                    Vec3::X * 3.0 * i as f32
                };
                w.add_body(RigidBody::static_box(center, Vec3::ONE));
            }
            w.add_body(RigidBody::dynamic_sphere(Vec3::Y * 100.0, 0.2, 1.0));
            w.step(1. / 60.);
            let mut times = Vec::new();
            for _ in 0..5 {
                let start = Instant::now();
                w.step(1. / 60.);
                black_box(w.bodies());
                times.push(start.elapsed().as_secs_f64() * 1000.0);
                assert!(w.last_contacts().is_empty());
            }
            times.sort_by(f64::total_cmp);
            println!(
                "static n={n}, cluster={cluster}, median_ms={:.3}, all={times:?}",
                times[2]
            );
        }
    }
}

#[test]
fn world_pair_roles_match_brute_force_and_replay() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    for i in 0..180 {
        let cell = i % 13;
        let position = Vec3::new(
            (cell % 4) as f32 * 0.3,
            ((cell / 4) % 4) as f32 * 0.45,
            (i / 30) as f32 * 2.0,
        );
        let mut body = if i % 6 < 3 {
            RigidBody::dynamic_sphere(position, 0.2, 1.0)
        } else {
            RigidBody::static_sphere(position, 0.2)
        };
        body.is_sleeping = i % 6 == 1;
        body.is_kinematic = i % 6 == 4;
        body.is_sensor = i % 6 == 2 || i % 6 == 5 || i % 17 == 0;
        w.add_body(body);
    }
    let mut contacts = Vec::new();
    let mut triggers = Vec::new();
    let bodies = w.bodies();
    for (i, a) in bodies.iter().enumerate() {
        for (j, b) in bodies.iter().enumerate().skip(i + 1) {
            if a.position.distance(b.position) >= 0.4 {
                continue;
            }
            if a.is_sensor || b.is_sensor {
                if a.is_sensor == b.is_sensor {
                    continue;
                }
                let other = if a.is_sensor { b } else { a };
                if other.inv_mass > 0.0 || other.is_kinematic {
                    triggers.push((i, j));
                }
            } else {
                let inactive = |body: &RigidBody| {
                    (body.inv_mass == 0.0 && !body.is_kinematic) || body.is_sleeping
                };
                if !(inactive(a) && inactive(b)) {
                    contacts.push((i, j));
                }
            }
        }
    }
    let mut replay = w.clone();
    w.step(1e-6);
    replay.step(1e-6);
    let pairs: Vec<_> = w
        .last_contacts()
        .iter()
        .map(|c| (c.body_a.0, c.body_b.0))
        .collect();
    assert!(!contacts.is_empty() && !triggers.is_empty());
    assert_eq!(pairs, contacts);
    assert_eq!(
        w.trigger_overlaps()
            .iter()
            .map(|(a, b)| (a.0, b.0))
            .collect::<Vec<_>>(),
        triggers
    );
    assert_eq!(w.last_contacts(), replay.last_contacts());
    assert_eq!(w.trigger_overlaps(), replay.trigger_overlaps());
}

#[test]
#[ignore = "release performance baseline, run explicitly"]
fn active_spread_step_medians() {
    for n in [1000, 2000, 4000] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.sleep_enabled = false;
        for i in 0..n {
            let center = Vec3::X * 3.0 * i as f32;
            w.add_body(RigidBody::dynamic_box(center, Vec3::ONE, 1.0));
        }
        w.step(1. / 60.);
        let mut times = Vec::new();
        for _ in 0..9 {
            let start = Instant::now();
            // Batch 64 steps: a sub-millisecond single-step measurement is
            // too easily dominated by host scheduling jitter.
            for _ in 0..64 {
                w.step(1. / 60.);
                black_box(w.bodies());
            }
            times.push(start.elapsed().as_secs_f64() * 1000. / 64.);
            assert!(w.last_contacts().is_empty());
        }
        times.sort_by(f64::total_cmp);
        println!(
            "active spread n={n}, median_ms={:.3}, all={times:?}",
            times[4]
        );
    }
}

#[test]
fn rotated_capsule_contact_and_near_miss_agree_with_analytic_fixture() {
    let p0 = Vec3::new(-1.84, -0.32, 2.03);
    let p1 = Vec3::new(0.49, -2.32, -2.87);
    let delta = p1 - p0;
    let dir = delta.try_normalize().unwrap();
    let capsule_turn = Quat::from_axis_angle(Vec3::Y.cross(dir), Vec3::Y.dot(dir).acos()).unwrap();
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    for radius in [0.02, 0.1] {
        let offset = Vec3::new(5., -3., 17.);
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mut capsule = RigidBody::dynamic_capsule(
            offset + turn.rotate_vec3((p0 + p1) * 0.5).unwrap(),
            radius,
            delta.length() * 0.5,
            1.,
        );
        capsule.rotation = turn * capsule_turn;
        let capsule_id = world.add_body(capsule);
        let mut block = RigidBody::static_box(offset, Vec3::ONE);
        block.rotation = turn;
        let box_id = world.add_body(block);
        world.step(1e-6);
        if radius < 0.03 {
            assert!(world.last_contacts().is_empty());
        } else {
            let c = world.last_contacts().first().unwrap();
            assert_eq!((c.body_a, c.body_b), (capsule_id, box_id));
            assert!((c.penetration - 0.06886654).abs() < 1e-4, "{c:?}");
            assert!(
                c.normal.distance(
                    turn.rotate_vec3(Vec3::new(0.6513276, 0.75879663, 0.))
                        .unwrap()
                ) < 1e-4,
                "{c:?}"
            );
            assert!(
                c.point
                    .distance(offset + turn.rotate_vec3(Vec3::new(-1., -1., 0.3061213)).unwrap())
                    < 1e-4,
                "{c:?}"
            );
        }
    }
}

#[test]
fn external_capsule_box_contacts_match_independent_convex_search() {
    let mut seed = 71_u32;
    let mut random = || {
        seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        6.0 * ((seed >> 8) as f32 / (1 << 24) as f32) - 3.0
    };
    let mut count = 0;
    for _ in 0..500 {
        let p0 = Vec3::new(random(), random(), random());
        let p1 = Vec3::new(random(), random(), random());
        let delta = p1 - p0;
        let Some(dir) = delta.try_normalize() else {
            continue;
        };
        let Some(turn) =
            Quat::from_axis_angle(Vec3::Y.cross(dir), Vec3::Y.dot(dir).clamp(-1., 1.).acos())
        else {
            continue;
        };
        let a = p0.to_array().map(f64::from);
        let b = p1.to_array().map(f64::from);
        // Independent convex minimization, not the production slab formula.
        let sq_distance = |t: f64| -> f64 {
            (0..3)
                .map(|i| {
                    let x = a[i] + (b[i] - a[i]) * t;
                    (x - x.clamp(-1., 1.)).powi(2)
                })
                .sum()
        };
        let (mut lo, mut hi) = (0., 1.);
        for _ in 0..90 {
            let l = lo + (hi - lo) / 3.;
            let r = hi - (hi - lo) / 3.;
            if sq_distance(l) <= sq_distance(r) {
                hi = r;
            } else {
                lo = l;
            }
        }
        let clearance = sq_distance((lo + hi) * 0.5).sqrt() as f32;
        if !(0.02..0.8).contains(&clearance) {
            continue;
        }
        count += 1;
        for margin in [-0.01, 0.01] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
            let mut cap = RigidBody::dynamic_capsule(
                (p0 + p1) * 0.5,
                clearance + margin,
                delta.length() * 0.5,
                1.,
            );
            cap.rotation = turn;
            w.add_body(cap);
            w.step(1e-6);
            let c = w.last_contacts().first();
            if margin < 0. {
                assert!(c.is_none(), "{p0:?} {p1:?} clearance={clearance}: {c:?}");
            } else {
                let c = c.expect("exact convex-clearance overlap");
                assert!(
                    (c.penetration - margin).abs() < 0.0001,
                    "{p0:?} {p1:?} clearance={clearance}: {c:?}"
                );
                assert!((c.normal.length() - 1.).abs() < 1e-5 && c.point.is_finite());
            }
        }
    }
    assert!(count > 100, "tested only {count} external segments");
}

#[test]
fn dormant_overlap_world_still_reports_sensor_for_sleeping_dynamic_body() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    for _ in 0..512 {
        w.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
    }
    let sensor = w.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.));
    let mut body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.1, 1.);
    body.is_sleeping = true;
    let sleeping = w.add_body(body);
    w.step(1. / 60.);
    assert!(w.last_contacts().is_empty());
    assert_eq!(w.trigger_overlaps(), &[(sensor, sleeping)]);
}

#[test]
fn capsule_axis_intersection_keeps_finite_representative_contact() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
    let mut body = RigidBody::dynamic_capsule(Vec3::new(0.1, 0.2, 0.), 0.1, 3., 1.);
    body.rotation = Quat::from_axis_angle(Vec3::Z, 0.4).unwrap();
    w.add_body(body);
    w.step(1e-6);
    let c = w.last_contacts().first().unwrap();
    assert!(c.penetration >= 0.1 && c.point.is_finite());
    assert!((1. - c.normal.length()).abs() < 1e-5);
}
