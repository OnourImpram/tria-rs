//! Uniform solid capsule inertia and spherical-limit plane consistency.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

// Independent f64 derivation using each hemisphere's centroid moment and
// the parallel-axis theorem, rather than the expanded implementation term.
fn analytic_inverse(radius: f32, half: f32, mass: f32) -> Vec3 {
    let (r, h, m) = (f64::from(radius), f64::from(half), f64::from(mass));
    let vc = 2. * std::f64::consts::PI * r * r * h;
    let vs = (4. / 3.) * std::f64::consts::PI * r * r * r;
    let mc = m * vc / (vc + vs);
    let ms = m - mc;
    let centroid = 3. * r / 8.;
    let hemisphere_centroid_moment = (2. / 5.) * r * r - centroid * centroid;
    let axial = 0.5 * mc * r * r + 0.4 * ms * r * r;
    let transverse =
        mc * (h * h / 3. + r * r / 4.) + ms * (hemisphere_centroid_moment + (h + centroid).powi(2));
    Vec3::new(
        (1. / transverse) as f32,
        (1. / axial) as f32,
        (1. / transverse) as f32,
    )
}

#[test]
fn ordinary_capsules_match_uniform_solid_principal_moment_oracle() {
    let mut max_rel_error = 0.0_f32;
    for radius in [0.05, 0.25, 0.5, 2.] {
        for half_height in [0., 0.125, 0.5, 2., 5.] {
            for mass in [0.1, 1., 2., 20.] {
                let body = RigidBody::try_dynamic(
                    Vec3::ZERO,
                    ColliderShape::Capsule {
                        radius,
                        half_height,
                    },
                    mass,
                )
                .unwrap();
                let expected = analytic_inverse(radius, half_height, mass);
                let error = body
                    .inv_inertia_local
                    .to_array()
                    .into_iter()
                    .zip(expected.to_array())
                    .map(|(actual, expected)| (actual - expected).abs() / expected)
                    .fold(0.0_f32, f32::max);
                max_rel_error = max_rel_error.max(error);
                assert!(
                    error < 2e-6,
                    "r={radius}, h={half_height}, mass={mass}, got={:?}, expected={expected:?}",
                    body.inv_inertia_local
                );
            }
        }
    }
    println!("80 uniform capsule cases, max relative inverse-inertia error {max_rel_error}");
}

#[test]
fn zero_height_capsule_is_exactly_isotropic_at_representable_scales() {
    for radius in [0.001, 0.01, 0.5, 1., 2.] {
        for mass in [0., 1e-18, 1., 2., 1e18] {
            let capsule = RigidBody::try_dynamic(
                Vec3::ZERO,
                ColliderShape::Capsule {
                    radius,
                    half_height: 0.,
                },
                mass,
            )
            .unwrap();
            let sphere =
                RigidBody::try_dynamic(Vec3::ZERO, ColliderShape::Sphere { radius }, mass).unwrap();
            // Includes the existing static and tiny-moment lock policy.
            assert_eq!(capsule.inv_mass, sphere.inv_mass);
            assert_eq!(capsule.inv_inertia_local, sphere.inv_inertia_local);
            assert_eq!(
                capsule.inv_inertia_local,
                Vec3::splat(sphere.inv_inertia_local.x)
            );
        }
    }
}

#[test]
fn arbitrary_rotated_capsule_impulse_matches_analytic_tensor_under_translation() {
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let inverse = Quat::new(turn.w, -turn.x, -turn.y, -turn.z);
    let arm = Vec3::new(0.5, -0.25, 0.125);
    let impulse = Vec3::new(0.5, 1., -0.75);
    let torque = arm.cross(impulse);
    for (radius, half, mass) in [
        (0.5, 0., 2.),
        (0.5, 0.5, 2.),
        (0.25, 0.75, 1.),
        (0.5, 2., 2.),
    ] {
        let inv = analytic_inverse(radius, half, mass);
        let local = inverse.rotate_vec3(torque).unwrap();
        let expected = turn
            .rotate_vec3(Vec3::new(local.x * inv.x, local.y * inv.y, local.z * inv.z))
            .unwrap();
        let mut reference = None;
        for base in [Vec3::ZERO, Vec3::new(2048., -2048., 2048.)] {
            let mut body = RigidBody::try_dynamic(
                base,
                ColliderShape::Capsule {
                    radius,
                    half_height: half,
                },
                mass,
            )
            .unwrap();
            body.rotation = turn;
            body.apply_impulse_at_point(impulse, base + arm);
            assert!(
                body.angular_velocity.distance(expected) < expected.length() * 2e-6,
                "h={half}, base={base:?}, actual={:?}, expected={expected:?}",
                body.angular_velocity
            );
            assert_eq!(body.velocity, impulse * (1. / mass));
            if let Some(before) = reference {
                assert_eq!(body.angular_velocity, before);
            }
            reference = Some(body.angular_velocity);
        }
    }
}

fn plane_world(
    base: Vec3,
    reverse: bool,
    body: RigidBody,
    gravity: Vec3,
) -> (PhysicsWorld, BodyId) {
    let mut w = PhysicsWorld::new(gravity);
    let floor = RigidBody::static_plane(Vec3::Y, base.y);
    let id = if reverse {
        let id = w.add_body(body);
        w.add_body(floor);
        id
    } else {
        w.add_body(floor);
        w.add_body(body)
    };
    (w, id)
}

#[test]
fn spherical_capsule_plane_has_one_contact_and_same_position_correction() {
    for reverse in [false, true] {
        for base in [Vec3::ZERO, Vec3::splat(2048.)] {
            let sphere = RigidBody::dynamic_sphere(base + Vec3::Y * 0.25, 0.5, 1.);
            let capsule = RigidBody::dynamic_capsule(sphere.position, 0.5, 0., 1.);
            let (mut a, ia) = plane_world(base, reverse, sphere, Vec3::ZERO);
            let (mut b, ib) = plane_world(base, reverse, capsule, Vec3::ZERO);
            a.step(1. / 60.);
            b.step(1. / 60.);
            assert_eq!(a.last_contacts().len(), 1);
            assert_eq!(a.last_contacts(), b.last_contacts());
            let pa = a.body(ia).unwrap().position;
            let pb = b.body(ib).unwrap().position;
            assert_eq!(pa, pb);
            assert!((pa.y - base.y - 0.299).abs() < 0.00025);
            println!(
                "base={base:?}, reverse={reverse}, relative y={}, contacts=1",
                pa.y - base.y
            );
        }
    }
}

#[test]
fn spherical_capsule_and_sphere_replay_same_plane_contact_dynamics() {
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    for reverse in [false, true] {
        for base in [Vec3::ZERO, Vec3::splat(2048.)] {
            let sphere = RigidBody::dynamic_sphere(base + Vec3::Y, 0.5, 2.);
            let capsule = RigidBody::dynamic_capsule(sphere.position, 0.5, 0., 2.);
            let initial = |mut body: RigidBody| {
                body.rotation = turn;
                body.velocity = Vec3::new(0.2, -0.4, 0.3);
                body.angular_velocity = Vec3::new(0.1, 0.4, -0.2);
                body
            };
            let gravity = Vec3::Y * -9.81;
            let (mut a, ia) = plane_world(base, reverse, initial(sphere), gravity);
            let (mut b, ib) = plane_world(base, reverse, initial(capsule), gravity);
            let mut contact_frames = 0;
            for _ in 0..120 {
                a.step(1. / 60.);
                b.step(1. / 60.);
                assert_eq!(a.last_contacts(), b.last_contacts());
                contact_frames += usize::from(!a.last_contacts().is_empty());
                let (a, b) = (a.body(ia).unwrap(), b.body(ib).unwrap());
                assert_eq!(a.position, b.position);
                assert_eq!(a.velocity, b.velocity);
                assert_eq!(a.rotation, b.rotation);
                assert_eq!(a.angular_velocity, b.angular_velocity);
                assert_eq!(a.is_sleeping, b.is_sleeping);
            }
            assert!(contact_frames > 0);
        }
    }
}

#[test]
fn positive_half_height_keeps_both_distinct_horizontal_plane_contacts() {
    let turn = Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_2).unwrap();
    for reverse in [false, true] {
        for base in [Vec3::ZERO, Vec3::splat(2048.)] {
            let mut body = RigidBody::dynamic_capsule(base + Vec3::Y * 0.2, 0.25, 0.5, 1.);
            body.rotation = turn;
            let (mut w, _) = plane_world(base, reverse, body, Vec3::ZERO);
            w.step(1. / 60.);
            let contacts = w.last_contacts();
            assert_eq!(contacts.len(), 2);
            assert!((contacts[0].point.distance(contacts[1].point) - 1.).abs() < 1e-3);
            assert!(contacts.iter().all(|c| c.penetration > 0.));
        }
    }
}
