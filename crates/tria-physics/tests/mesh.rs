//! Bodies on triangle meshes behave as on the same solid shape.
use tria_geometry::{MeshData, MeshError, Topology};
use tria_math::{Mat3, Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 60.0;

/// Deterministic numbers in [-1, 1).
fn noise(seed: &mut u32) -> f32 {
    *seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
    (*seed >> 8) as f32 / (1 << 23) as f32 - 1.0
}

/// A square of `size` with a height for each point, and diagonals in both directions.
fn ground(cells: u32, size: f32, height: impl Fn(f32, f32) -> f32) -> MeshData {
    let at = |i: u32| (i as f32 / cells as f32 - 0.5) * size;
    let rows = (0..=cells).flat_map(|j| (0..=cells).map(move |i| (i, j)));
    let points = rows.map(|(i, j)| Vec3::new(at(i), height(at(i), at(j)), at(j)));
    let mut indices = Vec::new();
    for j in 0..cells {
        for i in 0..cells {
            let a = j * (cells + 1) + i;
            let (b, c, d) = (a + 1, a + cells + 1, a + cells + 2);
            indices.extend(if (i + j) % 2 == 0 {
                [a, c, b, b, c, d]
            } else {
                [a, c, d, a, d, b]
            });
        }
    }
    MeshData::from_positions(points.collect(), indices).unwrap()
}

/// A ball, a box and a lying capsule that reach 0.3 below `at`.
fn shapes(at: Vec3) -> [RigidBody; 3] {
    let mut capsule = RigidBody::dynamic_capsule(at, 0.3, 0.3, 1.0);
    capsule.rotation = Quat::from_axis_angle(Vec3::X, 1.570_796_4).unwrap();
    [
        RigidBody::dynamic_sphere(at, 0.3, 1.0),
        RigidBody::dynamic_box(at, Vec3::new(0.3, 0.3, 0.4), 1.0),
        capsule,
    ]
}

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

#[test]
fn inner_edges_of_a_flat_floor_do_not_disturb_a_moving_body() {
    let floor = ground(64, 40.0, |_, _| 0.0);
    for body in shapes(Vec3::new(-12.0, 0.3, 0.13)) {
        let mut body = body;
        body.velocity = Vec3::new(4.0, 0.0, 0.7);
        let run = |mesh: bool| {
            let mut world = PhysicsWorld::default();
            if mesh {
                let id = world.add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY);
                assert_eq!(id, Ok(BodyId(0)));
            } else {
                world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
            }
            let id = world.add_body(body);
            // The ball crosses about forty edges on its way.
            for _ in 0..300 {
                world.step(DT);
                for contact in world.last_contacts() {
                    assert!((contact.normal.y.abs() - 1.0).abs() < 1e-4, "{contact:?}");
                }
            }
            world.body(id).unwrap().position
        };
        let (smooth, faceted) = (run(false), run(true));
        assert!(smooth.distance(faceted) < 0.1, "{smooth:?} {faceted:?}");
        if body.shape == shapes(Vec3::ZERO)[0].shape {
            assert!(smooth.x > 0.0 && smooth.distance(faceted) < 1e-4);
        }
    }
}

#[test]
fn bodies_settle_on_hills_without_gaining_energy() {
    let hill = |x: f32, z: f32| (x * 0.9).sin() * (z * 0.7).cos() * 0.8 + (x * x + z * z) * 0.02;
    let mut world = PhysicsWorld::default();
    world.sleep_enabled = false;
    let hills = ground(48, 24.0, hill);
    world
        .add_static_mesh(&hills, Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let mut seed = 4;
    for _ in 0..4 {
        for body in shapes(Vec3::ZERO) {
            let mut n = || noise(&mut seed);
            let mut body = body;
            body.position = Vec3::new(n() * 6.0, 5.0 + n(), n() * 6.0);
            body.rotation = Quat::from_axis_angle(Vec3::new(n(), n(), n()), n() * 3.0).unwrap();
            // Without air, only contacts can take energy or add it.
            (body.linear_damping, body.angular_damping) = (0.0, 0.0);
            world.add_body(body);
        }
    }
    // Pushing a body out of the ground lifts it by some millimeters, on a plane as well.
    const LIFT: f64 = 0.3;
    let (start, mut before) = (energy(&world), energy(&world));
    for part in 0..10 {
        for _ in 0..1_000 {
            world.step(DT);
            assert!(energy(&world) < before + LIFT, "part {part}");
        }
        before = energy(&world);
        for body in &world.bodies()[1..] {
            let p = body.position;
            assert!(p.y > hill(p.x, p.z), "{body:?}");
        }
    }
    assert!(before < start * 0.2, "{before} of {start}");
}

/// Contacts between two bodies in their first pose.
fn touch(world: &mut PhysicsWorld, body: RigidBody) -> Vec<ContactManifold> {
    world.add_body(body);
    world.step(1e-6);
    world.last_contacts().to_vec()
}

#[test]
fn a_box_made_of_triangles_touches_what_a_solid_box_touches() {
    let mut seed = 9;
    let half = Vec3::new(1.0, 0.7, 1.3);
    let mesh = MeshData::cuboid(2.0, 1.4, 2.6).unwrap();
    let mut touched = 0;
    for round in 0..6_000 {
        let mut n = || noise(&mut seed);
        let turn = Quat::from_axis_angle(Vec3::new(n(), n(), n()), n() * 3.0).unwrap();
        let place = Vec3::new(n(), n(), n()) * 3.0;
        let offset = Vec3::new(n(), n(), n()) * 2.2;
        let inside = offset.to_array().map(f32::abs);
        if inside.iter().zip(half.to_array()).all(|(a, b)| *a < b) {
            continue;
        }
        let mut body = shapes(place + turn.rotate_vec3(offset).unwrap())[round % 2];
        body.rotation = Quat::from_axis_angle(Vec3::new(n(), n(), n()), n() * 3.0).unwrap();
        let mut solid = PhysicsWorld::new(Vec3::ZERO);
        let mut block = RigidBody::static_box(place, half);
        block.rotation = turn;
        solid.add_body(block);
        let mut faceted = PhysicsWorld::new(Vec3::ZERO);
        faceted.add_static_mesh(&mesh, place, turn).unwrap();
        let deepest = |contacts: &[ContactManifold]| {
            contacts.iter().map(|c| c.penetration).fold(0.0, f32::max)
        };
        let (a, b) = (touch(&mut solid, body), touch(&mut faceted, body));
        let (a, b) = (deepest(&a), deepest(&b));
        assert_eq!(a > 1e-4, b > 1e-4, "round {round}: {a} {b}");
        if round % 2 == 0 {
            assert!((a - b).abs() < 1e-4, "round {round}: {a} {b}");
        }
        touched += u32::from(a > 0.0);
    }
    assert!(touched > 500, "{touched}");
}

#[test]
fn bodies_that_went_through_the_surface_come_back_out() {
    let floor = ground(8, 8.0, |_, _| 0.0);
    // The centers are below the floor, and one end of the capsule is above it.
    let [ball, block, _] = shapes(Vec3::new(0.3, -0.1, 0.2));
    let capsule = RigidBody::dynamic_capsule(Vec3::new(0.3, 0.0, 0.2), 0.1, 0.5, 1.0);
    for body in [ball, block, capsule] {
        let mut world = PhysicsWorld::default();
        world
            .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let id = world.add_body(body);
        for _ in 0..240 {
            world.step(DT);
        }
        let y = world.body(id).unwrap().position.y;
        assert!(y > 0.08, "{:?} at {y}", body.shape);
    }
}

#[test]
fn meshes_stop_rays_and_refuse_what_is_not_a_surface() {
    let mut world = PhysicsWorld::default();
    let turn = Quat::from_axis_angle(Vec3::Z, 0.5).unwrap();
    let floor = ground(8, 8.0, |_, _| 0.0);
    let id = world.add_static_mesh(&floor, Vec3::Y * 2.0, turn).unwrap();
    for (start, side) in [(Vec3::Y * 5.0, 1.0), (Vec3::Y * -1.0, -1.0)] {
        let hit = world.raycast(start, Vec3::Y * -side, 10.0).unwrap();
        assert_eq!(hit.body, id);
        assert!((hit.distance - 3.0).abs() < 1e-5);
        assert!(
            hit.normal
                .distance(turn.rotate_vec3(Vec3::Y).unwrap() * side)
                < 1e-5
        );
    }
    assert!(world.raycast(Vec3::Y * 5.0, -Vec3::Y, 2.0).is_none());

    let lines = MeshData::cuboid(1.0, 1.0, 1.0)
        .unwrap()
        .wireframe()
        .unwrap();
    assert_eq!(lines.topology(), Topology::LineList);
    let flat = MeshData::from_positions(vec![Vec3::ZERO; 3], vec![0, 1, 2]).unwrap();
    for (mesh, error) in [
        (lines, MeshError::InvalidIndexCount),
        (flat, MeshError::InvalidPrimitive),
    ] {
        let result = world.add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY);
        assert_eq!(result, Err(error));
    }
}

#[test]
fn a_moving_mesh_carries_a_body() {
    let mut world = PhysicsWorld::default();
    let deck = MeshData::cuboid(4.0, 1.0, 4.0).unwrap();
    let deck = world
        .add_static_mesh(&deck, Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let load = world.add_body(RigidBody::dynamic_box(Vec3::Y * 0.8, Vec3::splat(0.3), 5.0));
    let lift = world.body_mut(deck).unwrap();
    (lift.is_kinematic, lift.velocity) = (true, Vec3::new(0.5, 1.0, 0.0));
    for _ in 0..240 {
        world.step(DT);
    }
    let place = world.body(load).unwrap().position;
    assert!(place.distance(Vec3::new(2.0, 4.8, 0.0)) < 0.1, "{place:?}");
}

/// Bodies of a few millimeters sank through, because less than 5 millimeters were let be.
#[test]
fn small_bodies_rest_on_a_mesh_too() {
    let mut seed = 5;
    for i in 0..90 {
        let mut world = PhysicsWorld::default();
        let floor = ground(1 + 7 * (i % 2), 4.0, |_, _| 0.0);
        world
            .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        // The smallest just stays above the way of a fall in one step.
        let size = 0.0035 + 0.0025 * (1.0 + noise(&mut seed));
        let mass = size * size * size * 4000.0;
        let at = Vec3::new(noise(&mut seed), size * 3.0, noise(&mut seed));
        let mut body = match i % 3 {
            0 => RigidBody::dynamic_sphere(at, size, mass),
            1 => RigidBody::dynamic_box(at, Vec3::new(size * 1.6, size, size * 1.2), mass),
            _ => RigidBody::dynamic_capsule(at, size, size, mass),
        };
        let axis = Vec3::new(noise(&mut seed), noise(&mut seed), 1.0);
        body.rotation = Quat::from_axis_angle(axis, noise(&mut seed) * 3.0).unwrap();
        let id = world.add_body(body);
        for _ in 0..600 {
            world.step(DT);
        }
        let low = world.body(id).unwrap().world_aabb().unwrap().min().y;
        assert!(low > -0.5 * size, "body {i} of {size} lies at {low}");
        assert!(low < 0.5 * size, "body {i} of {size} floats at {low}");
    }
}

/// A 1 mm body advances 2.72 mm under gravity in its very first 60 Hz step.
/// Check every frame with sleep disabled: a final pose alone can mask a missed contact.
#[test]
fn millimetre_bodies_stay_on_the_mesh_even_before_sleep() {
    let floor = ground(4, 4.0, |_, _| 0.0);
    let r = 0.001;
    for (x, z) in [(0.21, 0.13), (0.0, 0.0)] {
        let at = Vec3::new(x, r, z);
        let mut capsule = RigidBody::dynamic_capsule(at, r, r * 3.0, 0.1);
        capsule.rotation = Quat::from_axis_angle(Vec3::Z, core::f32::consts::FRAC_PI_2).unwrap();
        for body in [
            RigidBody::dynamic_sphere(at, r, 0.1),
            RigidBody::dynamic_box(at, Vec3::new(0.02, r, 0.02), 0.1),
            capsule,
        ] {
            let mut world = PhysicsWorld::default();
            world.sleep_enabled = false;
            world
                .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
            let id = world.add_body(body);
            for i in 0..180 {
                world.step(DT);
                let low = world.body(id).unwrap().world_aabb().unwrap().min().y;
                assert!(
                    low.abs() < r * 0.35,
                    "{:?}, frame {i}, bottom {low}",
                    body.shape
                );
            }
        }
    }
}

#[test]
fn fast_center_sweep_selects_the_first_solid_front_in_world_space() {
    let floor = ground(1, 2.0, |_, _| 0.0);
    let turn = Quat::from_axis_angle(Vec3::Z, 0.91).unwrap();
    let up = turn.rotate_vec3(Vec3::Y).unwrap();
    let base = Vec3::new(5.0, 7.0, -4.0);
    for reverse in [false, true] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let layers = if reverse { [0.2, -0.2] } else { [-0.2, 0.2] };
        for offset in layers {
            world
                .add_static_mesh(&floor, base + up * offset, turn)
                .unwrap();
        }
        // A sensor ahead of the solid must not arrest motion.
        let sensor = world
            .add_static_mesh(&floor, base + up * 0.4, turn)
            .unwrap();
        world.body_mut(sensor).unwrap().is_sensor = true;
        let mut body = RigidBody::dynamic_sphere(base + up * 0.6, 0.001, 1.0);
        body.velocity = -up * 70.0;
        body.material.restitution = 0.0;
        let id = world.add_body(body);
        world.step(DT);
        let hit = world.body(id).unwrap();
        let h = (hit.position - base).dot(up);
        assert!((h - 0.201).abs() < 0.0004, "{h}");
        assert!(hit.velocity.dot(up).abs() < 1e-3);
    }
}

#[test]
fn center_sweep_does_not_close_open_edges_or_stop_backface_motion() {
    let floor = ground(1, 2.0, |_, _| 0.0);
    for (start, speed, sensor) in [
        (Vec3::new(0.1, -0.3, 0.1), 60.0, false),
        (Vec3::new(1.1, 0.3, 0.1), -60.0, false),
        (Vec3::new(0.1, 0.3, 0.1), -60.0, true),
        (Vec3::new(0.1, 1.3, 0.1), -60.0, false),
    ] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world
            .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let mut body = RigidBody::dynamic_sphere(start, 0.001, 0.01);
        body.velocity = Vec3::Y * speed;
        body.linear_damping = 0.0;
        body.is_sensor = sensor;
        let id = world.add_body(body);
        world.step(DT);
        assert!(world.last_contacts().is_empty());
        assert_eq!(
            world.body(id).unwrap().position,
            start + Vec3::Y * (speed * DT)
        );
    }
}

#[test]
fn back_face_does_not_mask_a_later_front_face_in_the_same_mesh() {
    let surface = MeshData::from_positions(
        vec![
            Vec3::new(-1.0, 0.4, -1.0),
            Vec3::new(1.0, 0.4, -1.0),
            Vec3::new(0.0, 0.4, 1.0),
            Vec3::new(-1.0, 0.0, -1.0),
            Vec3::new(1.0, 0.0, -1.0),
            Vec3::new(0.0, 0.0, 1.0),
        ],
        vec![0, 1, 2, 3, 5, 4],
    )
    .unwrap();
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world
        .add_static_mesh(&surface, Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let start = Vec3::Y * 0.6;
    // The public raycast still sees both sides.
    assert!((world.raycast(start, -Vec3::Y, 1.0).unwrap().distance - 0.2).abs() < 1e-5);
    let mut body = RigidBody::dynamic_sphere(start, 0.001, 1.0);
    body.velocity = -Vec3::Y * 60.0;
    let id = world.add_body(body);
    world.step(DT);
    assert!((world.body(id).unwrap().position.y - 0.001).abs() < 0.0004);
}

/// Both the center ray and the end pose miss the mesh, but the moving sphere
/// clips the rounded front of an open edge (and, in the second case, a corner).
#[test]
fn fast_spheres_hit_open_front_edges_and_corners() {
    let floor = ground(1, 2.0, |_, _| 0.0);
    for (z, height) in [(0.3, 0.06), (1.08, 0.03)] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world
            .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let mut sphere = RigidBody::dynamic_sphere(Vec3::new(-2.0, height, z), 0.1, 1.0);
        sphere.velocity = Vec3::X * 240.0;
        sphere.linear_damping = 0.0;
        sphere.material.restitution = 0.0;
        let id = world.add_body(sphere);
        world.step(DT);
        let body = world.body(id).unwrap();
        assert!(body.position.x < -1.0, "missed edge or corner: {body:?}");
        let contact = world
            .last_contacts()
            .first()
            .expect("swept body has an actual contact");
        assert!(
            contact.normal.x < -0.3 && contact.normal.y > 0.0,
            "{contact:?}"
        );
        assert!(body.velocity.dot(contact.normal) > -1e-3, "{body:?}");
    }
}

#[test]
fn fast_sphere_sweep_preserves_one_sidedness_and_interior_seams() {
    let floor = ground(4, 2.0, |_, _| 0.0);
    for (start, speed) in [
        // Crossing the floor volume from below is not a front-face impact.
        (Vec3::new(-2.0, -0.06, 0.3), 240.0),
        // Passing outside the rounded edge does not touch the floor.
        (Vec3::new(-2.0, 0.11, 0.3), 240.0),
        // Already touching a floor: no hidden wall at its triangle seams.
        (Vec3::new(-0.85, 0.099, 0.15), 102.0),
        (Vec3::new(-0.85, 0.1, 0.15), 102.0),
        (
            Vec3::new(-0.85, f32::from_bits(0.1_f32.to_bits() - 2), 0.15),
            102.0,
        ),
    ] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world
            .add_static_mesh(&floor, Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let mut sphere = RigidBody::dynamic_sphere(start, 0.1, 1.0);
        sphere.velocity = Vec3::X * speed;
        sphere.linear_damping = 0.0;
        let id = world.add_body(sphere);
        world.step(DT);
        assert!((world.body(id).unwrap().position.x - (start.x + speed * DT)).abs() < 1e-4);
    }
}

#[test]
fn swept_edge_contacts_are_scaled_rotated_and_repeatable() {
    let floor = ground(3, 2.0, |_, _| 0.0);
    let turn = Quat::from_axis_angle(Vec3::new(1.0, -2.0, 3.0), 0.72).unwrap();
    let turn_vec = |v| turn.rotate_vec3(v).unwrap();
    let offset = Vec3::new(3.7, 4.2, -7.1);
    let along = turn_vec(Vec3::X);
    let up = turn_vec(Vec3::Y);
    for r in [0.001, 0.01, 0.1, 0.4] {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world.add_static_mesh(&floor, offset, turn).unwrap();
        let start = offset + turn_vec(Vec3::new(-2.0, 0.6 * r, 0.33));
        let mut sphere = RigidBody::dynamic_sphere(start, r, 1.0);
        sphere.velocity = along * 240.0;
        sphere.linear_damping = 0.0;
        let id = world.add_body(sphere);
        let mut replay = world.clone();
        world.step(DT);
        replay.step(DT);
        let body = world.body(id).unwrap();
        let contact = world.last_contacts().first().expect("edge impact");
        assert!((body.position - offset).dot(along) < -1.0);
        assert!(contact.normal.dot(along) < -0.3 && contact.normal.dot(up) > 0.1);
        assert_eq!(body.position, replay.body(id).unwrap().position);
        assert_eq!(body.velocity, replay.body(id).unwrap().velocity);
        assert_eq!(world.last_contacts().len(), replay.last_contacts().len());
        for (a, b) in world.last_contacts().iter().zip(replay.last_contacts()) {
            assert_eq!(a.normal, b.normal);
            assert_eq!(a.point, b.point);
            assert_eq!(a.penetration, b.penetration);
        }
    }
}
