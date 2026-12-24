//! Mass-scale invariance of representable normal contact impulses.
use tria_math::Vec3;
use tria_physics::{ColliderShape, PhysicsWorld, RigidBody};

const STATIC_MASSES: [f32; 8] = [1e-18, 1., 1e6, 1e7, 1e8, 1e9, 1e12, 1e18];

fn sphere(position: Vec3, radius: f32, mass: f32) -> RigidBody {
    RigidBody::try_dynamic(position, ColliderShape::Sphere { radius }, mass).unwrap()
}

fn material(body: &mut RigidBody, restitution: f32, friction: f32) {
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    body.material.restitution = restitution;
    body.material.friction = friction;
}

#[test]
fn normal_static_contact_response_is_invariant_under_finite_mass_rescaling() {
    for shape in ["plane", "box", "sphere"] {
        for mass in STATIC_MASSES {
            for reverse in [false, true] {
                for restitution in [0., 0.5] {
                    let mut w = PhysicsWorld::new(Vec3::ZERO);
                    w.sleep_enabled = false;
                    let (mut fixed, position, normal, corrected_coordinate) = match shape {
                        "plane" => (
                            RigidBody::static_plane(Vec3::Y, 0.),
                            Vec3::Y * 0.49,
                            Vec3::Y,
                            0.46433336,
                        ),
                        "box" => (
                            RigidBody::static_box(Vec3::ZERO, Vec3::ONE),
                            Vec3::X * 1.49,
                            Vec3::X,
                            1.4643334,
                        ),
                        "sphere" => (
                            RigidBody::static_sphere(Vec3::ZERO, 0.5),
                            Vec3::X * 0.99,
                            Vec3::X,
                            0.9643333,
                        ),
                        _ => unreachable!(),
                    };
                    let mut actor = sphere(position, 0.5, mass);
                    actor.velocity = -normal * 2.;
                    material(&mut fixed, restitution, 0.);
                    material(&mut actor, restitution, 0.);
                    let id = if reverse {
                        let id = w.add_body(actor);
                        w.add_body(fixed);
                        id
                    } else {
                        w.add_body(fixed);
                        w.add_body(actor)
                    };
                    w.step(1. / 60.);
                    let b = w.body(id).unwrap();
                    assert_eq!(w.last_contacts().len(), 1);
                    assert!(b.position.is_finite() && b.velocity.is_finite());
                    assert!(
                        b.velocity.distance(normal * (2. * restitution)) < 2e-5,
                        "{shape}, mass={mass:e}, reverse={reverse}, e={restitution}, {b:?}"
                    );
                    assert!(b.angular_velocity.length() < 1e-5);
                    if mass == 1e18 && !reverse {
                        println!(
                            "{shape} mass={mass:e}, e={restitution}, final normal speed={}",
                            b.velocity.dot(normal)
                        );
                    }
                    // The existing contact and position correction are not
                    // changed by admitting the normal impulse.
                    assert!((b.position.dot(normal) - corrected_coordinate).abs() < 1e-6);
                }
            }
        }
    }
}

#[test]
fn elastic_sphere_pair_preserves_analytic_momentum_and_energy_across_mass_scales() {
    for (ratio_a, ratio_b) in [(1.0_f32, 1.0_f32), (2., 3.)] {
        let ratio_sum = ratio_a + ratio_b;
        let expected_a = (ratio_a - 3. * ratio_b) / ratio_sum;
        let expected_b = (3. * ratio_a - ratio_b) / ratio_sum;
        for scale in [1e-18, 1., 1e8, 1e9, 1e12, 1e18] {
            for reverse in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                w.sleep_enabled = false;
                let mut a = sphere(-Vec3::X * 0.45, 0.5, ratio_a * scale);
                let mut b = sphere(Vec3::X * 0.45, 0.5, ratio_b * scale);
                a.velocity = Vec3::X;
                b.velocity = -Vec3::X;
                material(&mut a, 1., 0.);
                material(&mut b, 1., 0.);
                let (ia, ib) = if reverse {
                    let ib = w.add_body(b);
                    (w.add_body(a), ib)
                } else {
                    (w.add_body(a), w.add_body(b))
                };
                w.step(1. / 60.);
                let (a, b) = (w.body(ia).unwrap(), w.body(ib).unwrap());
                assert_eq!(w.last_contacts().len(), 1);
                assert!(
                    a.velocity.distance(Vec3::X * expected_a) < 2e-5
                        && b.velocity.distance(Vec3::X * expected_b) < 2e-5,
                    "mass scale={scale:e}, reverse={reverse}, actual=({:?},{:?}), expected=({expected_a},{expected_b})",
                    a.velocity,
                    b.velocity
                );
                assert!(a.angular_velocity.length() < 1e-5 && b.angular_velocity.length() < 1e-5);
                if scale == 1e18 && !reverse {
                    println!(
                        "elastic ratio={ratio_a}:{ratio_b}, scale={scale:e}, vx=({}, {})",
                        a.velocity.x, b.velocity.x
                    );
                }
                // Divide out the common mass scale to keep this independent
                // momentum/energy oracle well conditioned.
                let momentum = a.velocity * ratio_a + b.velocity * ratio_b;
                assert!(momentum.distance(Vec3::X * (ratio_a - ratio_b)) < 1e-4);
                let energy = 0.5 * ratio_a * a.velocity.length_squared()
                    + 0.5 * ratio_b * b.velocity.length_squared();
                assert!((energy - 0.5 * ratio_sum).abs() < 1e-4);
            }
        }
    }
}

#[test]
fn off_center_box_contact_preserves_rotational_effective_mass_at_heavy_scales() {
    let y = 0.35_f32;
    for mass in [1., 1e7, 1e9, 1e12, 1e18] {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.sleep_enabled = false;
            let mut actor = RigidBody::try_dynamic(
                Vec3::ZERO,
                ColliderShape::Box {
                    half_extents: Vec3::splat(0.5),
                },
                mass,
            )
            .unwrap();
            actor.velocity = Vec3::X;
            let mut fixed = RigidBody::static_sphere(Vec3::new(0.75, y, 0.), 0.3);
            material(&mut actor, 0., 0.);
            material(&mut fixed, 0., 0.);
            // One sphere/box face witness at y=.35, with unit normal +X
            // from the box toward the sphere. The normal lever has
            // r x n = (0,0,-y) and rotational effective mass y² I^-1_z.
            let inv_mass = f64::from(actor.inv_mass);
            let inv_inertia = f64::from(actor.inv_inertia_local.z);
            let arm = f64::from(y);
            let j = 1. / (inv_mass + arm * arm * inv_inertia);
            let expected_linear = (1. - j * inv_mass) as f32;
            let expected_angular = (j * arm * inv_inertia) as f32;
            let id = if reverse {
                let id = w.add_body(actor);
                w.add_body(fixed);
                id
            } else {
                w.add_body(fixed);
                w.add_body(actor)
            };
            w.step(1e-6);
            assert_eq!(w.last_contacts().len(), 1);
            let actual = w.body(id).unwrap();
            assert!(
                actual.velocity.distance(Vec3::X * expected_linear) < 2e-5,
                "mass={mass:e}, expected linear={expected_linear}, {actual:?}"
            );
            assert!(
                actual.angular_velocity.distance(Vec3::Z * expected_angular) < 2e-5,
                "mass={mass:e}, expected spin={expected_angular}, {actual:?}"
            );
            assert!((actual.velocity.x - y * actual.angular_velocity.z).abs() < 2e-5);
            if mass == 1e18 && !reverse {
                println!(
                    "off-center mass={mass:e}, vx={} (expected {expected_linear}), wz={} (expected {expected_angular})",
                    actual.velocity.x, actual.angular_velocity.z
                );
            }
        }
    }
}

#[test]
fn normal_accumulator_still_bounds_tangential_friction_across_mass_scales() {
    for mass in [1., 1e8, 1e12, 1e18] {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.sleep_enabled = false;
            let mut actor = sphere(Vec3::Y * 0.49, 0.5, mass);
            actor.velocity = Vec3::new(1., -1., 0.);
            let mut plane = RigidBody::static_plane(Vec3::Y, 0.);
            material(&mut actor, 0., 0.25);
            material(&mut plane, 0., 0.25);
            let dt = 1e-6;
            let lever = actor.position.y - dt;
            let normal_impulse = 1. / f64::from(actor.inv_mass);
            let expected_spin =
                -(0.25 * normal_impulse * f64::from(lever) * f64::from(actor.inv_inertia_local.z))
                    as f32;
            let id = if reverse {
                let id = w.add_body(actor);
                w.add_body(plane);
                id
            } else {
                w.add_body(plane);
                w.add_body(actor)
            };
            w.step(dt);
            assert_eq!(w.last_contacts().len(), 1);
            let actual = w.body(id).unwrap();
            // Tangential slip is one unit; unconstrained Jt would exceed
            // .25 Jn, so the friction disk saturates at .25 Jn.
            assert!(
                actual.velocity.distance(Vec3::X * 0.75) < 2e-5,
                "mass={mass:e}, {actual:?}"
            );
            assert!(
                actual.angular_velocity.distance(Vec3::Z * expected_spin) < 2e-5,
                "mass={mass:e}, expected spin={expected_spin}, {actual:?}"
            );
            if mass == 1e18 && !reverse {
                println!(
                    "friction mass={mass:e}, vx={}, vy={}, wz={} (expected spin {expected_spin})",
                    actual.velocity.x, actual.velocity.y, actual.angular_velocity.z
                );
            }
        }
    }
}

#[test]
fn unrepresentable_impulse_does_not_poison_state_and_large_finite_row_can_solve() {
    // The normal impulse needed to stop this body would exceed f32::MAX.
    // The solver must not write an infinite accumulated impulse or partially
    // update either body. This is a guard, not a full-range response promise.
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mut plane = RigidBody::static_plane(Vec3::Y, 0.);
    material(&mut plane, 0., 0.);
    w.add_body(plane);
    let mut actor = sphere(Vec3::Y * 0.49, 0.5, f32::MAX);
    actor.velocity = -Vec3::Y * 2.;
    material(&mut actor, 0., 0.);
    let id = w.add_body(actor);
    w.step(1. / 60.);
    let actual = w.body(id).unwrap();
    assert_eq!(w.last_contacts().len(), 1);
    assert_eq!(actual.velocity, actor.velocity);
    assert_eq!(actual.angular_velocity, Vec3::ZERO);
    assert!(actual.position.is_finite());
    assert!(
        w.bodies()
            .iter()
            .all(|b| b.velocity.is_finite() && b.angular_velocity.is_finite())
    );

    // Two individually finite inverse masses near the f32 maximum have an
    // unrepresentable f32 sum, but their f64 scalar row and corrective
    // accumulated impulse remain representable. Check velocity response only;
    // the separate existing position correction is unchanged.
    let tiny = (f32::MIN_POSITIVE / 4.).next_up();
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mut a = sphere(-Vec3::X * 0.45, 0.5, tiny);
    let mut b = sphere(Vec3::X * 0.45, 0.5, tiny);
    a.velocity = Vec3::X;
    b.velocity = -Vec3::X;
    material(&mut a, 1., 0.);
    material(&mut b, 1., 0.);
    assert!((a.inv_mass + b.inv_mass).is_infinite());
    let ia = w.add_body(a);
    let ib = w.add_body(b);
    w.step(1. / 60.);
    assert_eq!(w.last_contacts().len(), 1);
    assert!(w.body(ia).unwrap().velocity.distance(-Vec3::X) < 2e-5);
    assert!(w.body(ib).unwrap().velocity.distance(Vec3::X) < 2e-5);
    assert!(w.bodies().iter().all(|body| body.position.is_finite()));
    println!(
        "finite reciprocal near max, f32 effective sum infinity: vx=({}, {})",
        w.body(ia).unwrap().velocity.x,
        w.body(ib).unwrap().velocity.x
    );
}

#[test]
fn zero_effective_mass_kinematic_overlap_does_not_change_scripted_velocities() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut a = RigidBody::static_sphere(-Vec3::X * 0.45, 0.5).with_kinematic(true);
    let mut b = RigidBody::static_sphere(Vec3::X * 0.45, 0.5).with_kinematic(true);
    a.velocity = Vec3::X * 0.25;
    b.velocity = -Vec3::X * 0.25;
    let ia = w.add_body(a);
    let ib = w.add_body(b);
    w.step(1. / 60.);
    assert_eq!(w.last_contacts().len(), 1);
    assert_eq!(w.body(ia).unwrap().velocity, a.velocity);
    assert_eq!(w.body(ib).unwrap().velocity, b.velocity);
    assert_eq!(
        w.body(ia).unwrap().position,
        a.position + a.velocity * (1. / 60.)
    );
    assert_eq!(
        w.body(ib).unwrap().position,
        b.position + b.velocity * (1. / 60.)
    );
}

#[test]
fn finite_off_center_impulse_survives_overlarge_intermediate_torque() {
    // All masses have finite checked inertia. At 1e36, |r x J| exceeds
    // f32::MAX, but I^-1(r x J) is only a few radians/s.
    for mass in [1., 1e18, 1e36] {
        for reverse in [false, true] {
            for iterations in [1, 10] {
                for restitution in [0., 0.5] {
                    let mut w = PhysicsWorld::new(Vec3::ZERO);
                    w.sleep_enabled = false;
                    w.solver_iterations = iterations;
                    let mut actor = RigidBody::try_dynamic(
                        Vec3::ZERO,
                        ColliderShape::Box {
                            half_extents: Vec3::splat(10.),
                        },
                        mass,
                    )
                    .unwrap();
                    actor.velocity = Vec3::X * 100.;
                    let mut fixed = RigidBody::static_sphere(Vec3::new(11., 8., 0.), 2.);
                    material(&mut actor, restitution, 0.);
                    material(&mut fixed, restitution, 0.);
                    let im = f64::from(actor.inv_mass);
                    let ii = f64::from(actor.inv_inertia_local.z);
                    let j = (1. + f64::from(restitution)) * 100. / (im + 64. * ii);
                    let expected_x = (100. - j * im) as f32;
                    let expected_z = (8. * j * ii) as f32;
                    assert!(j <= f64::from(f32::MAX));
                    if mass == 1e36 {
                        assert!(8. * j > f64::from(f32::MAX));
                    }
                    let id = if reverse {
                        let id = w.add_body(actor);
                        w.add_body(fixed);
                        id
                    } else {
                        w.add_body(fixed);
                        w.add_body(actor)
                    };
                    w.step(1e-6);
                    assert_eq!(w.last_contacts().len(), 1);
                    let actual = w.body(id).unwrap();
                    if mass == 1e36 && !reverse && iterations == 1 {
                        println!(
                            "wide normal m={mass:e}, e={restitution}, vx={}, wz={}, expected=({expected_x},{expected_z})",
                            actual.velocity.x, actual.angular_velocity.z
                        );
                    }
                    assert!(
                        actual.velocity.distance(Vec3::X * expected_x) < 2e-4
                            && actual.angular_velocity.distance(Vec3::Z * expected_z) < 2e-4,
                        "mass={mass:e}, reverse={reverse}, iterations={iterations}, e={restitution}, {actual:?}"
                    );
                    assert!(w.bodies().iter().all(|b| b.position.is_finite()
                        && b.velocity.is_finite()
                        && b.angular_velocity.is_finite()));
                }
            }
        }
    }
}

#[test]
fn newly_admitted_heavy_normal_load_does_not_overflow_friction_torque() {
    // The R24 normal row admits the heavy body's finite Jn. The friction
    // response must also stage its finite final velocity, not commit an
    // infinite intermediate torque or a phantom tangential accumulator.
    for mass in [1., 1e18, 1e36] {
        for reverse in [false, true] {
            for iterations in [1, 10] {
                for mu in [0.25, 1.] {
                    let mut w = PhysicsWorld::new(Vec3::ZERO);
                    w.sleep_enabled = false;
                    w.solver_iterations = iterations;
                    let mut actor = sphere(Vec3::Y * 9.9, 10., mass);
                    actor.velocity = Vec3::new(200., -100., 0.);
                    let mut fixed = RigidBody::static_plane(Vec3::Y, 0.);
                    material(&mut actor, 0., mu);
                    material(&mut fixed, 0., mu);
                    let dt = 1e-6;
                    let arm = f64::from(actor.position.y + actor.velocity.y * dt);
                    let im = f64::from(actor.inv_mass);
                    let ii = f64::from(actor.inv_inertia_local.z);
                    let jn = 100. / im;
                    let free = 200. / (im + arm * arm * ii);
                    let jt = free.min(f64::from(mu) * jn);
                    let expected_x = (200. - jt * im) as f32;
                    let expected_z = (-arm * jt * ii) as f32;
                    if mass == 1e36 && mu == 1. {
                        assert!(jt < jn && jt <= f64::from(f32::MAX));
                        assert!(arm * jt > f64::from(f32::MAX));
                    }
                    let id = if reverse {
                        let id = w.add_body(actor);
                        w.add_body(fixed);
                        id
                    } else {
                        w.add_body(fixed);
                        w.add_body(actor)
                    };
                    w.step(dt);
                    assert_eq!(w.last_contacts().len(), 1);
                    let actual = w.body(id).unwrap();
                    if mass == 1e36 && !reverse && iterations == 1 {
                        println!(
                            "wide friction m={mass:e}, mu={mu}, vx={}, vy={}, wz={}, expected=({expected_x},0,{expected_z})",
                            actual.velocity.x, actual.velocity.y, actual.angular_velocity.z
                        );
                    }
                    assert!(
                        actual.velocity.distance(Vec3::X * expected_x) < 2e-4
                            && actual.angular_velocity.distance(Vec3::Z * expected_z) < 2e-4,
                        "mass={mass:e}, reverse={reverse}, iterations={iterations}, mu={mu}, {actual:?}"
                    );
                    assert!(w.bodies().iter().all(|b| b.position.is_finite()
                        && b.velocity.is_finite()
                        && b.angular_velocity.is_finite()));
                }
            }
        }
    }
}

#[test]
fn fixed_plane_null_inertia_does_not_discard_finite_translated_contact() {
    // A plane's stored origin is not its geometric contact center. Its
    // infinite-mass response is zero even when the irrelevant r x J would
    // overflow a temporary f32 vector.
    for x in [0., 1e10] {
        for mass in [1., 1e30] {
            for reverse in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                w.sleep_enabled = false;
                let mut actor = sphere(Vec3::new(x, 0.49, 0.), 0.5, mass);
                actor.velocity = -Vec3::Y * 2.;
                let mut fixed = RigidBody::static_plane(Vec3::Y, 0.);
                material(&mut actor, 0., 0.);
                material(&mut fixed, 0., 0.);
                let (id, plane) = if reverse {
                    let id = w.add_body(actor);
                    (id, w.add_body(fixed))
                } else {
                    let plane = w.add_body(fixed);
                    (w.add_body(actor), plane)
                };
                w.step(1. / 60.);
                assert_eq!(w.last_contacts().len(), 1);
                let actual = w.body(id).unwrap();
                if mass == 1e30 && x != 0. && !reverse {
                    println!(
                        "translated plane m={mass:e}, x={x:e}, vy={}",
                        actual.velocity.y
                    );
                }
                assert!(
                    actual.velocity.length() < 2e-5 && actual.angular_velocity == Vec3::ZERO,
                    "x={x:e}, mass={mass:e}, reverse={reverse}, {actual:?}"
                );
                assert_eq!(*w.body(plane).unwrap(), fixed);
            }
        }
    }
}

#[test]
fn finite_elastic_final_velocity_survives_overlarge_intermediate_delta() {
    // The stored velocity and accumulated impulse are finite, but reversing
    // this velocity requires a delta larger than f32::MAX. The deliberately
    // tiny step leaves the geometry and position correction ordinary.
    let speed = 2e38_f32;
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.sleep_enabled = false;
        let mut actor = sphere(Vec3::Y * 0.49, 0.5, 0.5);
        actor.velocity = -Vec3::Y * speed;
        let mut fixed = RigidBody::static_plane(Vec3::Y, 0.);
        material(&mut actor, 1., 0.);
        material(&mut fixed, 1., 0.);
        let id = if reverse {
            let id = w.add_body(actor);
            w.add_body(fixed);
            id
        } else {
            w.add_body(fixed);
            w.add_body(actor)
        };
        w.step(1e-41);
        assert_eq!(w.last_contacts().len(), 1);
        let actual = w.body(id).unwrap();
        println!("wide elastic vy={}, expected={speed}", actual.velocity.y);
        assert!((actual.velocity.y / speed - 1.).abs() < 2e-6);
        assert!(actual.position.is_finite() && actual.velocity.is_finite());
        assert_eq!(actual.angular_velocity, Vec3::ZERO);
    }
}
