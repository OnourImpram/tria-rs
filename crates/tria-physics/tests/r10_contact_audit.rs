//! Isolated R10 sphere/OBB contact geometry regressions.
use tria_math::{Mat3, Quat, Vec3};
use tria_physics::{ContactManifold, PhysicsWorld, RigidBody};

fn hit(
    box_center: Vec3,
    turn: Quat,
    half: Vec3,
    sphere_center: Vec3,
    radius: f32,
) -> Option<ContactManifold> {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut b = RigidBody::static_box(box_center, half);
    b.rotation = turn;
    w.add_body(b);
    w.add_body(RigidBody::dynamic_sphere(sphere_center, radius, 1.));
    w.step(1e-6);
    w.last_contacts().first().copied()
}
#[test]
fn inside_sphere_contact_point_lies_on_actual_nearest_face() {
    let c = hit(
        Vec3::ZERO,
        Quat::IDENTITY,
        Vec3::ONE,
        Vec3::new(0.8, 0.1, 0.),
        0.3,
    )
    .unwrap();
    assert_eq!(c.normal, Vec3::X);
    assert!((c.penetration - 0.5).abs() < 1e-6);
    assert!(c.point.distance(Vec3::new(1., 0.1, 0.)) < 1e-6, "{c:?}");
}
#[test]
fn near_external_corner_uses_diagonal_normal_not_inside_face() {
    let at = Vec3::new(1.000004, 1.000006, 0.3);
    let c = hit(Vec3::ZERO, Quat::IDENTITY, Vec3::ONE, at, 0.05).unwrap();
    let closest = Vec3::new(1., 1., 0.3);
    let delta = at - closest;
    let expected = delta.try_normalize().unwrap();
    assert!(
        (c.penetration - (0.05 - delta.length())).abs() < 1e-6,
        "{c:?}"
    );
    assert!(
        c.normal.distance(expected) < 1e-5 && c.point.distance(closest) < 1e-6,
        "expected normal={expected:?}, point={closest:?}; {c:?}"
    );
}
#[test]
fn translated_rotated_small_sphere_classification_matches_local_oracle() {
    let center = Vec3::new(2048., 3.7, -4096.);
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let axes = Mat3::from_quat(turn).unwrap();
    let axes = [axes.col(0), axes.col(1), axes.col(2)].map(|a| a.to_array().map(f64::from));
    let mut missed = Vec::new();
    let mut false_hits = Vec::new();
    let mut tests = 0;
    let mut normal_errors = Vec::new();
    for i in 0..24 {
        for j in 0..20 {
            let local = Vec3::new(
                1. + 0.0006 + 0.00004 * i as f32,
                -0.7 + 0.07 * j as f32,
                0.23,
            );
            let at = center + turn.rotate_vec3(local).unwrap();
            let relative: [f64; 3] = std::array::from_fn(|k| {
                f64::from(at.to_array()[k]) - f64::from(center.to_array()[k])
            });
            // Analytic closest point in the coordinate frame of the stored
            // box and the actually representable sphere center.
            let coordinates = axes.map(|axis| {
                axis.into_iter()
                    .zip(relative)
                    .map(|(a, b)| a * b)
                    .sum::<f64>()
            });
            let displacement = coordinates.map(|v| v - v.clamp(-1., 1.));
            let distance = displacement.into_iter().map(|v| v * v).sum::<f64>().sqrt();
            if (distance - 0.001).abs() < 1e-7 {
                continue;
            }
            let contact = hit(center, turn, Vec3::ONE, at, 0.001);
            tests += 1;
            if distance < 0.001 {
                if let Some(c) = contact {
                    let local_normal = displacement.map(|x| x / distance);
                    let expected = Vec3::new(
                        axes.iter()
                            .zip(local_normal)
                            .map(|(a, d)| a[0] * d)
                            .sum::<f64>() as f32,
                        axes.iter()
                            .zip(local_normal)
                            .map(|(a, d)| a[1] * d)
                            .sum::<f64>() as f32,
                        axes.iter()
                            .zip(local_normal)
                            .map(|(a, d)| a[2] * d)
                            .sum::<f64>() as f32,
                    )
                    .try_normalize()
                    .unwrap();
                    if c.normal.distance(expected) > 1e-5
                        || (c.penetration - (0.001 - distance) as f32).abs() > 1e-6
                    {
                        normal_errors.push((at, distance, c, expected));
                    }
                } else {
                    missed.push((at, distance));
                }
            } else if contact.is_some() {
                false_hits.push((at, distance));
            }
        }
    }
    println!(
        "tests={tests}, missed={} first={:?}, false_hits={} first={:?}, wrong manifold={} first={:?}",
        missed.len(),
        missed.first(),
        false_hits.len(),
        false_hits.first(),
        normal_errors.len(),
        normal_errors.first()
    );
    assert!(tests > 400 && missed.is_empty() && false_hits.is_empty() && normal_errors.is_empty());
}

#[test]
fn interior_and_exterior_friction_arms_have_correct_opposite_torque() {
    for (center, spin_sign, depth) in [(0.8, -1.0, 0.5), (1.25, 1.0, 0.05)] {
        let mut outcomes = Vec::new();
        for sphere_first in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut block = RigidBody::static_box(Vec3::ZERO, Vec3::ONE);
            block.material.friction = 0.5;
            block.material.restitution = 0.;
            let mut sphere = RigidBody::dynamic_sphere(Vec3::new(center, 0.1, 0.), 0.3, 1.);
            sphere.velocity = Vec3::new(-1., 3., 0.);
            sphere.linear_damping = 0.;
            sphere.angular_damping = 0.;
            sphere.material.friction = 0.5;
            sphere.material.restitution = 0.;
            let id = if sphere_first {
                let id = w.add_body(sphere);
                w.add_body(block);
                id
            } else {
                w.add_body(block);
                w.add_body(sphere)
            };
            w.step(1e-6);
            let body = w.body(id).unwrap();
            let contact = w.last_contacts().first().unwrap();
            let normal = if sphere_first {
                -contact.normal
            } else {
                contact.normal
            };
            assert!(normal.distance(Vec3::X) < 1e-6 && (contact.penetration - depth).abs() < 1e-5);
            assert!((contact.point.x - 1.).abs() < 1e-6, "{contact:?}");
            assert!(
                body.angular_velocity.z * spin_sign > 0.1,
                "center={center} {body:?}"
            );
            assert!(body.angular_velocity.x.abs() < 1e-5 && body.angular_velocity.y.abs() < 1e-5);
            outcomes.push((
                body.velocity,
                body.angular_velocity,
                contact.point,
                contact.penetration,
            ));
        }
        assert!(outcomes[0].0.distance(outcomes[1].0) < 1e-5);
        assert!(outcomes[0].1.distance(outcomes[1].1) < 1e-5);
        assert_eq!(
            (outcomes[0].2, outcomes[0].3),
            (outcomes[1].2, outcomes[1].3)
        );
    }
}

#[test]
fn translated_millimetre_sphere_gets_normal_impulse_without_rounded_arm_spin() {
    let center = Vec3::new(2048., 3.7, -4096.);
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let at = Vec3::new(2049.0679, 3.9120965, -4096.214);
    let normal = turn.rotate_vec3(Vec3::X).unwrap();
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut block = RigidBody::static_box(center, Vec3::ONE);
    block.rotation = turn;
    block.material.restitution = 0.;
    block.material.friction = 0.;
    w.add_body(block);
    let mut sphere = RigidBody::dynamic_sphere(at, 0.001, 1.);
    sphere.velocity = -normal;
    sphere.material.restitution = 0.;
    sphere.material.friction = 0.;
    sphere.linear_damping = 0.;
    sphere.angular_damping = 0.;
    let id = w.add_body(sphere);
    w.step(1e-6);
    let c = w.last_contacts().first().unwrap();
    let body = w.body(id).unwrap();
    assert!(c.normal.distance(normal) < 1e-5);
    assert!(body.velocity.length() < 1e-5, "{body:?}");
    assert!(
        body.angular_velocity.length() < 1e-3,
        "spurious spin {body:?}"
    );
}

#[test]
fn ordinary_and_small_box_contacts_match_zero_length_capsule_geometry() {
    for scale in [0.01, 1., 100.] {
        let half = Vec3::splat(scale);
        let radius = scale * 0.15;
        let turn = Quat::from_axis_angle(Vec3::new(2., -1., 3.), 0.91).unwrap();
        let center = Vec3::new(0.7, -0.4, 1.5) * scale;
        for local in [
            Vec3::new(0.8, 0.3, 0.1),
            Vec3::new(1.000004, 1.000006, 0.3),
            Vec3::new(1.05, 1.08, 0.3),
            Vec3::new(1.2, 1.1, 0.3),
        ] {
            let sphere_center = center + turn.rotate_vec3(local * scale).unwrap();
            let result = hit(center, turn, half, sphere_center, radius);
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut block = RigidBody::static_box(center, half);
            block.rotation = turn;
            w.add_body(block);
            w.add_body(RigidBody::dynamic_capsule(sphere_center, radius, 0., 1.));
            w.step(1e-6);
            let capsule = w.last_contacts().first().copied();
            assert_eq!(
                result.is_some(),
                capsule.is_some(),
                "scale={scale} local={local:?}"
            );
            if let (Some(a), Some(b)) = (result, capsule) {
                assert!(a.normal.distance(b.normal) < 1e-6, "{a:?} {b:?}");
                assert!((a.penetration - b.penetration).abs() < 1e-6 * scale);
                assert!(a.point.distance(b.point) < 1e-6 * scale);
            }
        }
    }
}
