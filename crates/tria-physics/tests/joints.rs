//! Joints hold for thousands of steps without a gain of energy.
use tria_math::{Mat3, Vec3};
use tria_physics::{BodyId, Joint, JointError, JointId, JointKind, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 60.0;

/// Kinetic energy plus the height of all moving bodies against gravity.
fn energy(world: &PhysicsWorld) -> f64 {
    let dot = |a: Vec3, b: Vec3| f64::from(a.dot(b));
    let moving = world.bodies().iter().filter(|b| b.inv_mass > 0.0);
    moving
        .map(|b| {
            let mass = 1.0 / f64::from(b.inv_mass);
            let axes = Mat3::from_quat(b.rotation).unwrap();
            let inverse = b.inv_inertia_local.to_array();
            let spin = (0..3).map(|k| {
                let w = dot(b.angular_velocity, axes.col(k));
                w * w / f64::from(inverse[k])
            });
            let motion = mass * dot(b.velocity, b.velocity) + spin.sum::<f64>();
            motion * 0.5 - mass * dot(b.position, world.gravity)
        })
        .sum()
}

fn free(mut body: RigidBody) -> RigidBody {
    body.linear_damping = 0.0;
    body.angular_damping = 0.0;
    body
}

/// Largest distance between the anchors of a joint, or difference to the wanted length.
fn error(world: &PhysicsWorld, id: JointId) -> f32 {
    let joint = world.joint(id).unwrap();
    let place = |id: BodyId, v: Vec3| {
        let body = world.body(id).unwrap();
        body.position + body.rotation.rotate_vec3(v).unwrap()
    };
    let gap = |a: Vec3, b: Vec3| place(joint.body_a, a).distance(place(joint.body_b, b));
    match joint.kind {
        JointKind::Ball { anchor_a, anchor_b }
        | JointKind::Hinge {
            anchor_a, anchor_b, ..
        } => gap(anchor_a, anchor_b),
        JointKind::Distance {
            anchor_a,
            anchor_b,
            length,
        } => (gap(anchor_a, anchor_b) - length).abs(),
    }
}

/// Runs the world and returns the largest energy and joint error on the way.
fn run(world: &mut PhysicsWorld, joints: &[JointId], steps: usize) -> (f64, f32) {
    let mut worst = (f64::MIN, 0.0_f32);
    for _ in 0..steps {
        world.step(DT);
        worst.0 = worst.0.max(energy(world));
        for id in joints {
            worst.1 = worst.1.max(error(world, *id));
        }
    }
    worst
}

/// A chain of capsules that starts level, so that it falls and swings.
fn chain(world: &mut PhysicsWorld, links: usize, load: f32) -> Vec<JointId> {
    let mut last = world.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.05)));
    let mut joints = Vec::new();
    for i in 0..links {
        let mut link =
            RigidBody::dynamic_capsule(Vec3::X * (i as f32 + 0.5) * 0.4, 0.05, 0.15, 1.0);
        link.rotation = tria_math::Quat::from_axis_angle(Vec3::Z, 1.570_796_4).unwrap();
        let link = world.add_body(free(link));
        joints.push(
            world
                .join_ball(last, link, Vec3::X * i as f32 * 0.4)
                .unwrap(),
        );
        last = link;
    }
    if load > 0.0 {
        let at = Vec3::X * links as f32 * 0.4;
        let ball = RigidBody::dynamic_sphere(at + Vec3::X * 0.3, 0.3, load);
        let ball = world.add_body(free(ball));
        joints.push(world.join_ball(last, ball, at).unwrap());
    }
    joints
}

#[test]
fn a_pendulum_keeps_its_length_and_never_gains_energy() {
    for rod in [false, true] {
        let mut world = PhysicsWorld::default();
        let hook = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
        let bob = world.add_body(free(RigidBody::dynamic_sphere(Vec3::X * 2.0, 0.2, 3.0)));
        let joint = if rod {
            world.join_distance(hook, bob, Vec3::ZERO, Vec3::X * 2.0)
        } else {
            world.join_ball(hook, bob, Vec3::ZERO)
        };
        let joint = joint.unwrap();
        // It falls 2 units from its start, where the energy is 0.
        let lowest = -3.0 * 9.81 * 2.0;
        let (most, off) = run(&mut world, &[joint], 600);
        assert!(most < 0.01 && off < 1e-4, "rod {rod}: {most}, {off}");
        // Ten seconds of swinging take less than a tenth of the energy.
        assert!(
            energy(&world) > lowest * 0.1,
            "rod {rod}: {}",
            energy(&world)
        );
        let start = energy(&world);
        let (most, off) = run(&mut world, &[joint], 10_000);
        assert!(
            most < start + 0.02 && off < 1e-4,
            "rod {rod}: {most}, {off}"
        );
    }
}

#[test]
fn a_falling_chain_holds_and_never_gains_energy() {
    // The ball at the end weighs as much as all twenty links.
    let mut world = PhysicsWorld::default();
    let joints = chain(&mut world, 20, 20.0);
    let mut before = 0.05;
    for _ in 0..10 {
        let (most, off) = run(&mut world, &joints, 1_000);
        assert!(most < before, "{most} after {before}");
        assert!(off < 0.05, "a joint opened by {off}");
        // Small swings between the two forms of energy are within the rounding of a step.
        before = energy(&world) * 0.99;
    }
}

#[test]
fn a_hanging_chain_comes_to_rest_and_wakes_as_a_whole() {
    let mut world = PhysicsWorld::default();
    let joints = chain(&mut world, 20, 0.0);
    let links = 1..=20;
    for i in links.clone() {
        let body = world.body_mut(BodyId(i)).unwrap();
        (body.linear_damping, body.angular_damping) = (1.5, 1.5);
    }
    run(&mut world, &joints, 3_000);
    for i in links.clone() {
        let body = world.body(BodyId(i)).unwrap();
        let place = Vec3::Y * -0.4 * (i as f32 - 0.5);
        assert!(body.is_sleeping, "link {i}");
        assert!(body.position.distance(place) < 0.2, "{:?}", body.position);
    }
    world.body_mut(BodyId(20)).unwrap().apply_impulse(Vec3::X);
    run(&mut world, &joints, 2);
    assert!(
        links
            .clone()
            .all(|i| !world.body(BodyId(i)).unwrap().is_sleeping)
    );

    // Without its upper joint the chain falls, and its links stay together on the floor.
    world.add_body(RigidBody::static_plane(Vec3::Y, -12.0));
    assert!(world.remove_joint(joints[0]).is_some());
    assert!(world.remove_joint(joints[0]).is_none() && world.joint(joints[0]).is_none());
    let start = energy(&world);
    let (most, off) = run(&mut world, &joints[1..], 3_000);
    assert!(most < start + 0.1 && off < 0.05, "{most} of {start}, {off}");
    for i in links {
        let body = world.body(BodyId(i)).unwrap();
        assert!((-12.05..-11.6).contains(&body.position.y), "{body:?}");
    }
}

#[test]
fn a_door_swings_around_its_hinge_only() {
    let mut world = PhysicsWorld::default();
    let frame = RigidBody::static_box(Vec3::Y, Vec3::new(0.05, 1.0, 0.05));
    let frame = world.add_body(frame);
    let half = Vec3::new(0.45, 1.0, 0.03);
    let door = RigidBody::dynamic_box(Vec3::new(0.5, 1.0, 0.0), half, 20.0);
    let door = world.add_body(free(door));
    let joint = world.join_hinge(frame, door, Vec3::Y, Vec3::Y).unwrap();
    let handle = Vec3::new(0.9, 1.0, 0.0);
    let body = world.body_mut(door).unwrap();
    body.apply_impulse_at_point(Vec3::Z * 60.0, handle);
    let mut before = energy(&world);
    let mut turns = 0.0;
    for _ in 0..10 {
        for _ in 0..1_000 {
            world.step(DT);
            let body = world.body(door).unwrap();
            turns += body.angular_velocity.y * DT / std::f32::consts::TAU;
            let up = body.rotation.rotate_vec3(Vec3::Y).unwrap();
            assert!(up.distance(Vec3::Y) < 1e-3, "{up:?}");
            assert!((body.position.y - 1.0).abs() < 1e-3, "{:?}", body.position);
            assert!(error(&world, joint) < 1e-3);
            assert!(energy(&world) < before + 0.1, "{} {before}", energy(&world));
        }
        before = energy(&world);
    }
    // It passes through the frame that it is joined to.
    assert!(turns < -30.0, "{turns}");
}

#[test]
fn a_turning_platform_drags_what_is_joined_to_it() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let wheel = world.add_body(RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(0.5)));
    let rider = world.add_body(RigidBody::dynamic_box(Vec3::X * 2.0, Vec3::splat(0.2), 1.0));
    let joint = world.join_ball(wheel, rider, Vec3::X * 1.5).unwrap();
    // Everything sleeps while the wheel stands still.
    run(&mut world, &[joint], 60);
    assert!(world.body(rider).unwrap().is_sleeping);
    world.body_mut(wheel).unwrap().angular_velocity = Vec3::Y * 0.02;
    let (_, off) = run(&mut world, &[joint], 1_200);
    assert!(off < 1e-3, "{off}");
    assert!(!world.body(rider).unwrap().is_sleeping);
}

#[test]
fn wrong_joints_are_refused() {
    let mut world = PhysicsWorld::default();
    let a = world.add_body(RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1.0));
    let b = world.add_body(RigidBody::dynamic_sphere(Vec3::X, 0.5, 1.0));
    let far = BodyId(7);
    assert_eq!(world.join_ball(a, a, Vec3::ZERO), Err(JointError::SameBody));
    assert_eq!(
        world.join_ball(a, far, Vec3::ZERO),
        Err(JointError::MissingBody(far))
    );
    for wrong in [
        world.join_ball(a, b, Vec3::X * f32::NAN),
        world.join_hinge(a, b, Vec3::ZERO, Vec3::ZERO),
        world.join_distance(a, b, Vec3::ZERO, Vec3::ZERO),
        world.add_joint(Joint {
            body_a: a,
            body_b: b,
            kind: JointKind::Distance {
                anchor_a: Vec3::ZERO,
                anchor_b: Vec3::ZERO,
                length: -1.0,
            },
        }),
    ] {
        assert_eq!(wrong, Err(JointError::InvalidFrame));
    }
}

#[test]
fn heavy_and_light_bodies_can_be_joined() {
    // The inverse of a fixed threshold took bodies of a ton for unsolvable.
    for mass in [1e-3, 1.0, 1e4] {
        let mut world = PhysicsWorld::default();
        let hook = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
        let bob = world.add_body(RigidBody::dynamic_sphere(Vec3::X, 0.3, mass));
        let joint = world.join_ball(hook, bob, Vec3::ZERO).unwrap();
        let (_, off) = run(&mut world, &[joint], 300);
        assert!(off < 1e-4, "{mass}: {off}");
    }
}

/// Boxes in a row along X, each held at half way to the next. Returns the joints.
fn row(world: &mut PhysicsWorld, kind: usize, parts: &[(f32, f32)]) -> Vec<JointId> {
    let mut last = world.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::splat(0.05)));
    let (mut at, mut joints) = (Vec3::ZERO, Vec::new());
    for &(size, mass) in parts {
        let next = at + Vec3::X * size * 2.4;
        let part = RigidBody::dynamic_box(next, Vec3::splat(size), mass);
        let (part, middle) = (world.add_body(part), (at + next) * 0.5);
        let joint = match kind {
            0 => world.join_ball(last, part, middle),
            1 => world.join_hinge(last, part, middle, Vec3::Z),
            _ => world.join_distance(last, part, at, next),
        };
        joints.push(joint.unwrap());
        (last, at) = (part, next);
    }
    joints
}

/// Small, light and overloaded parts made the bodies fly off with up to 1e34 units per second.
#[test]
fn light_and_small_parts_between_heavy_ones_hold() {
    let mut rope = [(0.25, 1.0); 10];
    rope[9].1 = 1e4;
    let cases: [&[(f32, f32)]; 5] = [
        &rope,
        // A body of 5 millimeters with the mass of its neighbours, and one of 2.
        &[(0.25, 1.0), (0.005, 1.0), (0.25, 1.0)],
        &[(0.25, 1.0), (0.002, 1.0), (0.25, 1.0)],
        // Two centimeters, and as heavy as it should be for that.
        &[(0.25, 1.0), (0.02, 5.12e-4), (0.25, 1.0)],
        // Links that weigh nothing in comparison.
        &[
            (0.2, 100.0),
            (0.2, 1e-3),
            (0.2, 1e-2),
            (0.2, 1e-3),
            (0.2, 100.0),
        ],
    ];
    for (i, parts) in cases.into_iter().enumerate() {
        for kind in 0..3 {
            let mut world = PhysicsWorld::default();
            let joints = row(&mut world, kind, parts);
            let length: f32 = parts.iter().map(|(size, _)| size * 2.4).sum();
            for step in 0..600 {
                world.step(DT);
                let fastest = world.bodies().iter().map(|b| b.velocity.length());
                let fastest = fastest.fold(0.0, f32::max);
                // The end of a whip is faster than a body that falls this deep.
                let limit = 3.0 * (2.0 * 9.81 * length).sqrt();
                assert!(
                    fastest < limit,
                    "case {i}, kind {kind}, step {step}: {fastest}"
                );
            }
            let off = joints
                .iter()
                .map(|id| error(&world, *id))
                .fold(0.0, f32::max);
            assert!(off < 0.05 * length, "case {i}, kind {kind}: {off}");
        }
    }
}

/// What hangs on one joint alone pulls with its own weight and no more.
#[test]
fn a_light_pendant_does_not_pull_like_a_heavy_one() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let heavy = world.add_body(free(RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1000.0)));
    let mut light = free(RigidBody::dynamic_sphere(Vec3::X, 0.2, 0.01));
    light.velocity = Vec3::X * 10.0;
    let light = world.add_body(light);
    world.join_ball(heavy, light, Vec3::X * 0.6).unwrap();
    world.step(DT);
    let speed = world.body(heavy).unwrap().velocity.x;
    assert!((speed - 1e-4).abs() < 1e-5, "{speed}");
}
