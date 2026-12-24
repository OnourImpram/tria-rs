//! Opt-in performance evidence. No wall-time pass/fail thresholds.
//! Compare fixed scenes and verify candidate/contact counts and exact replay.
use std::{hint::black_box, time::Instant};
use tria_math::Vec3;
use tria_physics::{BodyId, Broadphase, PhysicsWorld, RigidBody};

fn bounds(bodies: &[RigidBody]) -> Broadphase {
    let mut broadphase = Broadphase::default();
    for (i, body) in bodies.iter().enumerate() {
        broadphase.insert(BodyId(i), body.world_aabb().unwrap());
    }
    broadphase
}

#[test]
#[ignore = "opt-in work-count evidence; dense public all-pair query uses memory"]
fn static_fixture_raw_and_eligible_candidate_counts() {
    for n in [500, 1000, 2000, 4000] {
        for cluster in [false, true] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            for i in 0..n {
                let center = if cluster {
                    Vec3::ZERO
                } else {
                    Vec3::X * 3. * i as f32
                };
                world.add_body(RigidBody::static_box(center, Vec3::ONE));
            }
            world.add_body(RigidBody::dynamic_sphere(Vec3::Y * 100., 0.2, 1.));
            let raw = bounds(world.bodies()).candidate_pairs();
            let expected = if cluster { n * (n - 1) / 2 } else { 0 };
            assert_eq!(raw.len(), expected);
            // These fixtures have no sensors or kinematics. The public raw
            // broadphase returns all overlapping AABBs; pairs eligible for
            // simulation require at least one dynamic body. The distant
            // dynamic body is not an overlapping candidate.
            let eligible = raw
                .iter()
                .filter(|&&(a, b)| {
                    world.body(a).unwrap().inv_mass > 0. || world.body(b).unwrap().inv_mass > 0.
                })
                .count();
            assert_eq!(eligible, 0);
            drop(raw);
            world.step(1. / 60.);
            assert!(world.last_contacts().is_empty() && world.trigger_overlaps().is_empty());
            println!(
                "static n={n}, cluster={cluster}, raw={expected}, eligible={eligible}, contacts=0"
            );
        }
    }
}

fn active_fixture(pairs: usize, contacting: bool) -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    for i in 0..pairs * 2 {
        let x = if contacting {
            (i / 2) as f32 * 4. + if i % 2 == 0 { 0. } else { 0.9 }
        } else {
            i as f32 * 3.
        };
        let mut body = RigidBody::dynamic_sphere(Vec3::X * x, 0.5, 1.);
        body.velocity = if i % 2 == 0 {
            Vec3::new(0.25, 0.1, 0.)
        } else {
            Vec3::new(-0.25, -0.1, 0.)
        };
        body.linear_damping = 0.;
        body.angular_damping = 0.;
        world.add_body(body);
    }
    world
}

#[test]
#[ignore = "opt-in release timing protocol; run serially on a pinned or quiet host"]
fn active_contact_step_and_candidate_medians_replay_exactly() {
    const DT: f32 = 1. / 60.;
    const BATCH: usize = 16;
    const SAMPLES: usize = 9;
    for n in [128, 512, 1024] {
        for contacting in [false, true] {
            let initial = active_fixture(n, contacting);
            let expected = if contacting { n } else { 0 };
            // Same first integrated positions as the step, since gravity,
            // forces, damping and angular velocities are all zero.
            let mut advanced = initial.bodies().to_vec();
            for body in &mut advanced {
                body.position += body.velocity * DT;
            }
            let broadphase = bounds(&advanced);
            let candidates = broadphase.candidate_pairs();
            assert_eq!(candidates.len(), expected);
            // Every collider is an awake dynamic solid; the production world
            // uses this unfiltered all-active broadphase path.
            let mut reference = initial.clone();
            reference.step(DT);
            assert_eq!(reference.last_contacts().len(), expected);
            assert!(reference.trigger_overlaps().is_empty());
            let contacts: Vec<_> = reference
                .last_contacts()
                .iter()
                .map(|contact| (contact.body_a, contact.body_b))
                .collect();
            assert_eq!(contacts, candidates);
            let mut query_times = Vec::new();
            let mut step_times = Vec::new();
            for _ in 0..SAMPLES {
                let mut query_seconds = 0.;
                let mut step_seconds = 0.;
                for _ in 0..BATCH {
                    let start = Instant::now();
                    let measured = black_box(broadphase.candidate_pairs());
                    query_seconds += start.elapsed().as_secs_f64();
                    assert_eq!(measured, candidates);

                    // Reset outside the measured region so that every step
                    // has the same contacts; no drifting or settling scene
                    // can change the workload or the replay contract.
                    let mut measured = initial.clone();
                    let start = Instant::now();
                    measured.step(DT);
                    black_box(measured.bodies());
                    step_seconds += start.elapsed().as_secs_f64();
                    assert_eq!(measured.bodies(), reference.bodies());
                    assert_eq!(measured.last_contacts(), reference.last_contacts());
                    assert_eq!(measured.trigger_overlaps(), reference.trigger_overlaps());
                }
                query_times.push(query_seconds * 1000. / BATCH as f64);
                step_times.push(step_seconds * 1000. / BATCH as f64);
            }
            query_times.sort_by(f64::total_cmp);
            step_times.sort_by(f64::total_cmp);
            println!(
                "active bodies={}, contacting={contacting}, candidates={}, contacts={}, exact_replays={}, query_median_ms={:.6}, query_all={query_times:?}, step_median_ms={:.6}, step_all={step_times:?}",
                n * 2,
                candidates.len(),
                contacts.len(),
                BATCH * SAMPLES,
                query_times[SAMPLES / 2],
                step_times[SAMPLES / 2]
            );
        }
    }
}
