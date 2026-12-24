//! R11 independent adversarial invariants for finite rounded segment contacts.
use tria_math::{Quat, Vec3};
use tria_physics::{PhysicsWorld, RigidBody};

#[test]
fn nearly_parallel_capsule_axes_do_not_miss_middle_overlap() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let a = w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.001, 10., 0.));
    let mut b = RigidBody::dynamic_capsule(Vec3::Z * 0.001, 0.001, 10., 1.);
    b.rotation = Quat::from_axis_angle(Vec3::Z, 0.0002).unwrap();
    let b = w.add_body(b);
    w.step(1e-6);
    let c = w
        .last_contacts()
        .iter()
        .find(|c| c.body_a == a && c.body_b == b);
    println!("near-parallel crossing contact={c:?}");
    let c = c.expect(
        "axis segments have closest points separated by exactly .001, but capsules overlap by .001",
    );
    assert!(
        (c.penetration - 0.001).abs() < 1e-6 && c.normal.distance(Vec3::Z) < 1e-5,
        "{c:?}"
    );
}

#[test]
fn coincident_parallel_capsules_choose_radial_escape_not_axis_slide() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.1, 2., 0.));
    w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.1, 2., 1.));
    w.step(1e-6);
    let c = w.last_contacts().first().unwrap();
    assert!((c.penetration - 0.2).abs() < 1e-6);
    assert!(
        c.normal.dot(Vec3::Y).abs() < 1e-5,
        "axial push cannot separate coincident long capsules: {c:?}"
    );
}

#[derive(Clone, Copy, Debug)]
struct Capsule {
    center: Vec3,
    rotation: Quat,
    half: f32,
    radius: f32,
}
type V = [f64; 3];
fn add(a: V, b: V) -> V {
    std::array::from_fn(|i| a[i] + b[i])
}
fn sub(a: V, b: V) -> V {
    std::array::from_fn(|i| a[i] - b[i])
}
fn mul(a: V, s: f64) -> V {
    a.map(|x| x * s)
}
fn dot(a: V, b: V) -> f64 {
    a.into_iter().zip(b).map(|(a, b)| a * b).sum()
}
fn oracle(a: Capsule, b: Capsule) -> (f64, Vec3) {
    let unit = |q: Quat| {
        let axis = q.rotate_vec3(Vec3::Y).unwrap().to_array().map(f64::from);
        mul(axis, 1. / dot(axis, axis).sqrt())
    };
    let u = unit(a.rotation);
    let v = unit(b.rotation);
    let relative = sub(
        b.center.to_array().map(f64::from),
        a.center.to_array().map(f64::from),
    );
    let at = |s: f64| {
        let p = mul(u, s);
        let t = dot(sub(p, relative), v).clamp(-f64::from(b.half), f64::from(b.half));
        let delta = sub(add(relative, mul(v, t)), p);
        (dot(delta, delta), delta)
    };
    // Independent convex one-dimensional minimization: for each point on A,
    // the closest point on B is a clamped projection. Ternary search of the
    // convex squared clearance is deliberately different from the production
    // finite-line candidate calculation.
    let (mut lo, mut hi) = (-f64::from(a.half), f64::from(a.half));
    for _ in 0..110 {
        let s = lo + (hi - lo) / 3.;
        let t = hi - (hi - lo) / 3.;
        if at(s).0 <= at(t).0 {
            hi = t;
        } else {
            lo = s;
        }
    }
    let (sq, delta) = [
        at(lo),
        at(hi),
        at((lo + hi) * 0.5),
        at(-f64::from(a.half)),
        at(f64::from(a.half)),
    ]
    .into_iter()
    .min_by(|a, b| a.0.total_cmp(&b.0))
    .unwrap();
    let distance = sq.sqrt();
    let d = if distance > 0. {
        mul(delta, 1. / distance)
    } else {
        [0.; 3]
    };
    (distance, Vec3::new(d[0] as f32, d[1] as f32, d[2] as f32))
}
#[test]
fn capsule_pair_oracle_covers_near_parallel_translations_and_shape_order() {
    let mut seed = 12345_u32;
    let mut rand = || {
        seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (seed >> 8) as f32 / (1_u32 << 24) as f32
    };
    let mut errors = Vec::new();
    let mut hits = 0;
    let mut misses = 0;
    for i in 0..320 {
        let center = if i % 2 == 0 {
            Vec3::ZERO
        } else {
            Vec3::new(2048., 3.7, -4096.)
        };
        let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), rand() * 6. - 3.).unwrap();
        let theta = [
            0.,
            0.00001,
            0.0001,
            0.0002,
            0.01,
            0.6,
            std::f32::consts::PI - 0.001_592_65,
        ][i % 7];
        let other_turn = turn * Quat::from_axis_angle(Vec3::Z, theta).unwrap();
        let half = [0.002, 0.2, 10.][(i / 7) % 3];
        let radius = 0.001 + rand() * 0.002;
        let radius_b = 0.001 + rand() * 0.002;
        let half_b = if i % 5 == 0 {
            0.
        } else {
            half * (0.5 + rand())
        };
        let gap = (radius + radius_b) * [0.6, 0.95, 1.05, 1.4][i % 4];
        let offset = turn
            .rotate_vec3(Vec3::new(0., (rand() - 0.5) * half, gap))
            .unwrap();
        let a = Capsule {
            center,
            rotation: turn,
            half,
            radius,
        };
        let b = Capsule {
            center: center + offset,
            rotation: other_turn,
            half: half_b,
            radius: radius_b,
        };
        let (dist, normal) = oracle(a, b);
        let sum = f64::from(radius) + f64::from(radius_b);
        if (dist - sum).abs() < 1e-8 || dist < 1e-8 {
            continue;
        }
        let expected = dist < sum;
        if expected {
            hits += 1;
        } else {
            misses += 1;
        }
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let make = |c: Capsule, mass| {
                let mut b = RigidBody::dynamic_capsule(c.center, c.radius, c.half, mass);
                b.rotation = c.rotation;
                b
            };
            // Half-height zero with odd ID cases explicitly uses a sphere,
            // providing a second narrowphase dispatch route.
            let make_b = || {
                if b.half == 0. {
                    RigidBody::dynamic_sphere(b.center, b.radius, 1.)
                } else {
                    make(b, 1.)
                }
            };
            if reverse {
                w.add_body(make_b());
                w.add_body(make(a, 0.));
            } else {
                w.add_body(make(a, 0.));
                w.add_body(make_b());
            }
            w.step(1e-6);
            let c = w.last_contacts().first();
            let correct = c.is_some_and(|c| {
                let n = if reverse { -c.normal } else { c.normal };
                (c.penetration - (sum - dist) as f32).abs() < 2e-6 && n.distance(normal) < 2e-4
            });
            if (expected && !correct) || (!expected && c.is_some()) {
                errors.push((i, reverse, dist, sum, c.copied(), normal));
            }
        }
    }
    println!(
        "oracle hits={hits}, misses={misses}, errors={}, first={:?}",
        errors.len(),
        errors.first()
    );
    assert!(hits > 70 && misses > 70 && errors.is_empty());
}

#[test]
fn parallel_capsules_use_middle_witness_and_no_artificial_end_torque() {
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let u = turn.rotate_vec3(Vec3::Y).unwrap();
    let n = turn.rotate_vec3(Vec3::X).unwrap();
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut a = RigidBody::dynamic_capsule(Vec3::ZERO, 0.1, 2., 0.);
        a.rotation = turn;
        a.material.restitution = 0.;
        a.material.friction = 0.;
        let mut b = RigidBody::dynamic_capsule(n * 0.19 + u * 0.6, 0.1, 1., 1.);
        b.rotation = turn;
        b.velocity = -n;
        b.linear_damping = 0.;
        b.angular_damping = 0.;
        b.material.restitution = 0.;
        b.material.friction = 0.;
        let id = if reverse {
            let id = w.add_body(b);
            w.add_body(a);
            id
        } else {
            w.add_body(a);
            w.add_body(b)
        };
        w.step(1e-6);
        let c = w.last_contacts().first().unwrap();
        let actual = if reverse { -c.normal } else { c.normal };
        assert!(actual.distance(n) < 1e-5, "{c:?}");
        // B's entire segment lies inside A's axis projection, so the
        // parallel interval midpoint is B's centerline center.
        assert!((c.point.dot(u) - 0.6).abs() < 1e-5, "end witness {c:?}");
        assert!(
            w.body(id).unwrap().angular_velocity.length() < 1e-4,
            "artificial end torque"
        );
        assert!(w.body(id).unwrap().velocity.length() < 1e-5);
    }
}

#[test]
fn translated_capsule_sphere_normal_impulse_does_not_spin_the_sphere() {
    let center = Vec3::new(2048., 3.7, -4096.);
    let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap();
    let a = Capsule {
        center,
        rotation: turn,
        half: 0.002,
        radius: 0.001,
    };
    let b = Capsule {
        center: center + turn.rotate_vec3(Vec3::Z * 0.0015).unwrap(),
        rotation: Quat::IDENTITY,
        half: 0.,
        radius: 0.001,
    };
    let (distance, normal) = oracle(a, b);
    assert!(distance < 0.002 && distance > 0.0005, "{distance}");
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let mut cap = RigidBody::dynamic_capsule(a.center, a.radius, a.half, 0.);
    cap.rotation = turn;
    cap.material.friction = 0.;
    cap.material.restitution = 0.;
    w.add_body(cap);
    let mut sphere = RigidBody::dynamic_sphere(b.center, b.radius, 1.);
    sphere.velocity = -normal;
    sphere.linear_damping = 0.;
    sphere.angular_damping = 0.;
    sphere.material.friction = 0.;
    sphere.material.restitution = 0.;
    let id = w.add_body(sphere);
    w.step(1e-7);
    let contact = w.last_contacts().first().unwrap();
    let body = w.body(id).unwrap();
    assert!(body.velocity.dot(contact.normal) > -1e-5, "{body:?}");
    assert!(
        body.angular_velocity.length() < 0.001,
        "spurious rounded sphere torque {body:?}"
    );
}

#[test]
fn zero_length_capsules_keep_spherical_contact_behavior() {
    let mut outcomes = Vec::new();
    for as_capsule in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        for (center, mass) in [(Vec3::ZERO, 0.), (Vec3::X * 0.19, 1.)] {
            let body = if as_capsule {
                RigidBody::dynamic_capsule(center, 0.1, 0., mass)
            } else {
                RigidBody::dynamic_sphere(center, 0.1, mass)
            };
            w.add_body(body);
        }
        w.step(1e-6);
        outcomes.push(*w.last_contacts().first().unwrap());
    }
    let (a, b) = (outcomes[0], outcomes[1]);
    assert!((a.penetration - b.penetration).abs() < 1e-6);
    assert!(a.point.distance(b.point) < 1e-6 && a.normal.distance(b.normal) < 1e-6);
}
