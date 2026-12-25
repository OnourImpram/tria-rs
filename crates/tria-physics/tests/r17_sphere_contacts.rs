//! Sphere-pair contact precision and radial lever regression.
use tria_math::Vec3;
use tria_physics::{ColliderShape, PhysicsWorld, RigidBody};

fn fixture(base: Vec3, reverse: bool, friction: f32, tangential: bool) -> (PhysicsWorld, Vec3) {
    // A 3-4-5 center separation with an odd number of coordinate ULPs
    // along X: the shared midpoint cannot be exactly represented at base 2048.
    let u = 2048_f32.next_up() - 2048.;
    let delta = Vec3::new(3. * u, 4. * u, 0.);
    let normal = Vec3::new(0.6, 0.8, 0.);
    let tangent = Vec3::new(-0.8, 0.6, 0.);
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mut fixed = RigidBody::static_sphere(base, 0.001);
    let mut body =
        RigidBody::try_dynamic(base + delta, ColliderShape::Sphere { radius: 0.001 }, 1.).unwrap();
    body.velocity = -normal + if tangential { tangent } else { Vec3::ZERO };
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    body.material.friction = friction;
    body.material.restitution = 0.;
    fixed.material.friction = friction;
    fixed.material.restitution = 0.;
    if reverse {
        w.add_body(body);
        w.add_body(fixed);
    } else {
        w.add_body(fixed);
        w.add_body(body);
    }
    (w, tangent)
}

#[test]
fn radial_impulse_does_not_spin_translated_small_spheres_in_either_order() {
    let mut max_speed = 0.0_f32;
    let mut max_spin = 0.0_f32;
    for base in [Vec3::ZERO, Vec3::splat(2048.), Vec3::splat(-2048.)] {
        for reverse in [false, true] {
            for dt in [1e-12, 1e-6] {
                let (mut w, _) = fixture(base, reverse, 0., false);
                let index = usize::from(!reverse);
                // The smaller step leaves represented starting positions
                // unchanged, the larger repeats the original public repro.
                w.step(dt);
                let body = &w.bodies()[index];
                max_speed = max_speed.max(body.velocity.length());
                max_spin = max_spin.max(body.angular_velocity.length());
                assert_eq!(w.last_contacts().len(), 1);
                assert!(
                    body.velocity.length() < 1e-6 && body.angular_velocity.length() < 1e-3,
                    "base={base:?}, reverse={reverse}, dt={dt}, body={body:?}"
                );
            }
        }
    }
    println!("radial residual max speed {max_speed}, max spin {max_spin}");
}

#[test]
fn radial_arms_still_transfer_the_expected_tangential_friction_torque() {
    let u = f64::from(2048_f32.next_up() - 2048.);
    let arm = (5. * u / 2.) as f32;
    let mut observations = Vec::new();
    for base in [Vec3::ZERO, Vec3::splat(2048.), Vec3::splat(-2048.)] {
        for reverse in [false, true] {
            let (mut w, tangent) = fixture(base, reverse, 0.25, true);
            let i = usize::from(!reverse);
            let inverse_inertia = w.bodies()[i].inv_inertia_local.z;
            // Initial normal/tangential speeds are both unit. Normal J=1,
            // unconstrained tangential J=1/(1+I^-1 L^2)>.25, so the
            // Coulomb disk limits tangential impulse to exactly .25.
            assert!(1. / (1. + inverse_inertia * arm * arm) > 0.25);
            let expected_spin = inverse_inertia * arm * 0.25;
            w.step(1e-12);
            let b = &w.bodies()[i];
            observations.push((base, reverse, b.velocity, b.angular_velocity));
            assert!(b.velocity.distance(tangent * 0.75) < 2e-5, "{b:?}");
            assert!(
                b.angular_velocity.distance(Vec3::Z * expected_spin) < 0.002,
                "expected spin={expected_spin}, {b:?}"
            );
        }
    }
    println!("friction observations {observations:?}");
}

#[test]
fn unequal_dynamic_spheres_exchange_elastic_momentum_without_spurious_spin() {
    let unit = 2048_f32.next_up() - 2048.;
    let relative = Vec3::new(6. * unit, 8. * unit, 0.);
    let normal = Vec3::new(0.6, 0.8, 0.);
    for base in [Vec3::ZERO, Vec3::splat(2048.), Vec3::splat(-2048.)] {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.sleep_enabled = false;
            let mut a = RigidBody::dynamic_sphere(base, 0.002, 2.);
            let mut b = RigidBody::dynamic_sphere(base + relative, 0.001, 3.);
            a.velocity = normal;
            b.velocity = -normal;
            for body in [&mut a, &mut b] {
                body.linear_damping = 0.;
                body.angular_damping = 0.;
                body.material.friction = 0.;
                body.material.restitution = 1.;
            }
            let (ia, ib) = if reverse {
                let ib = w.add_body(b);
                (w.add_body(a), ib)
            } else {
                (w.add_body(a), w.add_body(b))
            };
            w.step(1e-12);
            let (a, b) = (w.body(ia).unwrap(), w.body(ib).unwrap());
            assert_eq!(w.last_contacts().len(), 1);
            assert!(a.velocity.distance(normal * -1.4) < 2e-6, "{a:?}");
            assert!(b.velocity.distance(normal * 0.6) < 2e-6, "{b:?}");
            assert!(a.angular_velocity.length() < 1e-3 && b.angular_velocity.length() < 1e-3);
            let momentum = a.velocity * 2. + b.velocity * 3.;
            assert!(momentum.distance(-normal) < 2e-6);
            let energy = a.velocity.length_squared() + 1.5 * b.velocity.length_squared();
            assert!((energy - 2.5).abs() < 1e-5);
        }
    }
}

#[test]
fn large_finite_spherical_overlap_is_detected_and_beyond_tangency_is_not() {
    for radius in [1., 1e18, 1e19] {
        for q in [1.9, 2., 2.1] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.sleep_enabled = false;
            w.add_body(RigidBody::static_sphere(Vec3::ZERO, radius));
            let center = radius * q;
            w.add_body(
                RigidBody::try_dynamic(Vec3::X * center, ColliderShape::Sphere { radius }, 1.)
                    .unwrap(),
            );
            w.step(1. / 60.);
            let expected = 2. * f64::from(radius) - f64::from(center);
            if expected > 0. {
                assert_eq!(w.last_contacts().len(), 1, "radius={radius:e}, q={q}");
                let c = w.last_contacts()[0];
                assert_eq!(c.penetration, expected as f32);
                assert_eq!(c.normal, Vec3::X);
                assert!(c.point.is_finite());
            } else {
                assert!(w.last_contacts().is_empty());
            }
            assert!(w.bodies().iter().all(|b| b.position.is_finite()));
        }
    }
}

#[test]
fn seeded_sphere_pair_manifold_oracle_at_six_radius_scales() {
    let mut seed = 0x17a2f5u32;
    let mut counts = (0, 0, 0, 0);
    for scale in [0.001_f32, 0.25, 1., 1e9, 1e18, 1e19] {
        for i in 0..160 {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let ra = f32::from_bits(scale.to_bits() + (seed % 31));
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let rb = f32::from_bits(scale.to_bits() + (seed % 31));
            let at = if i % 2 == 0 && scale < 2. {
                Vec3::splat(2048.)
            } else {
                Vec3::ZERO
            };
            let sum = f64::from(ra) + f64::from(rb);
            let direction = if i % 4 == 0 {
                Vec3::X
            } else {
                Vec3::new(0.6, 0.8, 0.)
            };
            let factor = [0.95, 0.99999998, 1., 1.00000002, 1.05][i % 5];
            let b = at + direction * (sum * factor) as f32;
            let delta = [
                f64::from(b.x) - f64::from(at.x),
                f64::from(b.y) - f64::from(at.y),
                f64::from(b.z) - f64::from(at.z),
            ];
            let distance = delta.iter().map(|d| d * d).sum::<f64>().sqrt();
            let expected = sum - distance;
            let normal = if distance > 0. {
                Vec3::new(
                    (delta[0] / distance) as f32,
                    (delta[1] / distance) as f32,
                    (delta[2] / distance) as f32,
                )
            } else {
                Vec3::Y
            };
            for reverse in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                w.sleep_enabled = false;
                let static_body = RigidBody::static_sphere(at, ra);
                let moving_body =
                    RigidBody::try_dynamic(b, ColliderShape::Sphere { radius: rb }, 1.).unwrap();
                if reverse {
                    w.add_body(moving_body);
                    w.add_body(static_body);
                } else {
                    w.add_body(static_body);
                    w.add_body(moving_body);
                }
                w.step(1. / 64.);
                counts.0 += 1;
                match (expected > 0., w.last_contacts().first()) {
                    (true, None) => counts.1 += 1,
                    (false, Some(_)) => counts.2 += 1,
                    (true, Some(m)) => {
                        let correct_normal = if reverse && distance > 0. {
                            -normal
                        } else {
                            normal
                        };
                        let (start, radius, sign) =
                            if reverse { (b, rb, -1.) } else { (at, ra, 1.) };
                        let unit = if distance > 0. {
                            delta.map(|d| sign * d / distance)
                        } else {
                            [0., 1., 0.]
                        };
                        let arm = f64::from(radius) - 0.5 * expected;
                        let point_ok = m
                            .point
                            .to_array()
                            .into_iter()
                            .zip(start.to_array().into_iter().zip(unit))
                            .all(|(actual, (origin, direction))| {
                                let rounded = (f64::from(origin) + direction * arm) as f32;
                                let ulp = (rounded.next_up() - rounded)
                                    .max(rounded - rounded.next_down());
                                actual.is_finite() && (actual - rounded).abs() <= ulp
                            });
                        if (f64::from(m.penetration) - expected).abs()
                            > expected * 1e-5 + sum * 1e-10
                            || m.normal.distance(correct_normal) > 1e-6
                            || !point_ok
                        {
                            counts.3 += 1;
                        }
                    }
                    _ => {}
                }
            }
        }
    }
    println!("cases, missed, false, inaccurate: {counts:?}");
    assert_eq!(counts, (1920, 0, 0, 0));
}

#[test]
fn nonrepresentable_contact_depth_is_not_exposed_as_infinity() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let radius = f32::MAX;
    let mass = (f32::MIN_POSITIVE / 4.).next_up();
    w.add_body(RigidBody::static_sphere(Vec3::ZERO, radius));
    w.add_body(RigidBody::try_dynamic(Vec3::ZERO, ColliderShape::Sphere { radius }, mass).unwrap());
    // The true overlap (2*f32::MAX) cannot fit the public f32 manifold.
    w.step(1. / 64.);
    assert!(w.last_contacts().is_empty());
    assert!(
        w.bodies()
            .iter()
            .all(|b| b.position.is_finite() && b.velocity.is_finite())
    );
}
