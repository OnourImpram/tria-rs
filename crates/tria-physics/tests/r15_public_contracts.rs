//! Executable boundary checks for the public simulation contract.
use tria_geometry::Aabb;
use tria_math::Vec3;
use tria_physics::{BodyId, Broadphase, PhysicsWorld, RigidBody};

#[test]
fn invalid_steps_preserve_contact_and_trigger_snapshots() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.add_body(RigidBody::static_plane(Vec3::Y, 0.));
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::Y * 0.25, 1.));
    let body = world.add_body(RigidBody::dynamic_sphere(Vec3::Y * 0.25, 0.5, 1.));
    world.step(1. / 64.);
    assert!(!world.last_contacts().is_empty());
    assert_eq!(world.trigger_overlaps(), &[(sensor, body)]);
    assert_eq!(world.step_fixed(1. / 128., 1. / 64., 4), 0);
    let snapshot = world.bodies().to_vec();
    let contacts = world.last_contacts().to_vec();
    let triggers = world.trigger_overlaps().to_vec();
    for dt in [0., -0.01, f32::INFINITY, f32::NEG_INFINITY, f32::NAN] {
        world.step(dt);
        assert_eq!(world.step_fixed(dt, 1. / 64., 4), 0);
        assert_eq!(world.step_fixed(1. / 64., dt, 4), 0);
        assert_eq!(world.bodies(), snapshot);
        assert_eq!(world.last_contacts(), contacts);
        assert_eq!(world.trigger_overlaps(), triggers);
        assert_eq!(world.accumulator(), 1. / 128.);
    }
    assert_eq!(world.step_fixed(1., 1. / 64., 0), 0);
    assert_eq!(world.accumulator(), 1. / 128.);
}

#[test]
fn explicit_small_cap_bounds_the_work_of_a_huge_finite_frame_time() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let mut body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1.);
    body.velocity = Vec3::X;
    body.linear_damping = 0.;
    let id = world.add_body(body);
    for (frame, cap) in [(f32::MAX, 4), (1e30, 2)] {
        let before = world.body(id).unwrap().position;
        assert_eq!(world.step_fixed(frame, 1. / 64., cap), cap);
        assert_eq!(world.accumulator(), 0.);
        assert_eq!(
            world.body(id).unwrap().position - before,
            Vec3::X * (cap as f32 / 64.)
        );
    }
}

#[test]
fn public_broadphase_returns_all_dense_pairs_not_just_active_simulation_pairs() {
    let mut broadphase = Broadphase::default();
    let n = 48;
    for i in (0..n).rev() {
        broadphase.insert(BodyId(i), Aabb::new(-Vec3::ONE, Vec3::ONE).unwrap());
    }
    let expected: Vec<_> = (0..n)
        .flat_map(|a| (a + 1..n).map(move |b| (BodyId(a), BodyId(b))))
        .collect();
    assert_eq!(expected.len(), n * (n - 1) / 2);
    assert_eq!(broadphase.candidate_pairs(), expected);
    broadphase.clear();
    assert!(broadphase.candidate_pairs().is_empty());
}

#[test]
fn kinematic_flag_can_be_cleared_but_does_not_restore_mass_or_inertia() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut body = RigidBody::dynamic_box(Vec3::ZERO, Vec3::ONE, 2.);
    body.velocity = Vec3::X * 0.25;
    let id = world.add_body(body.with_kinematic(true));
    world.step(1.);
    let kinematic = *world.body(id).unwrap();
    assert_eq!(kinematic.position, Vec3::X * 0.25);
    assert_eq!(kinematic.inv_mass, 0.);
    assert_eq!(kinematic.inv_inertia_local, Vec3::ZERO);
    *world.body_mut(id).unwrap() = kinematic.with_kinematic(false);
    world.step(1.);
    let fixed = world.body(id).unwrap();
    assert!(!fixed.is_kinematic);
    assert_eq!(fixed.inv_mass, 0.);
    assert_eq!(fixed.inv_inertia_local, Vec3::ZERO);
    assert_eq!(fixed.position, kinematic.position);
}

#[test]
fn nonfinite_query_inputs_are_rejected_and_nonunit_rays_use_world_units() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.5));
    let origin = Vec3::X * 2.;
    // Direction is not normalized by callers, including very small and very
    // large finite magnitudes representable on the f32 public API.
    for power in [f32::from_bits(1), 1., f32::MAX] {
        let hit = world.raycast(origin, -Vec3::X * power, 1.5).unwrap();
        assert_eq!(hit.body, id);
        assert_eq!(hit.distance, 1.5);
        assert_eq!(hit.point, Vec3::X * 0.5);
        assert_eq!(hit.normal, Vec3::X);
    }
    for bad in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        assert!(
            world
                .raycast(Vec3::new(bad, 0., 0.), -Vec3::X, 2.)
                .is_none()
        );
        assert!(world.raycast(origin, Vec3::new(bad, 0., 0.), 2.).is_none());
        assert!(world.raycast(origin, -Vec3::X, bad).is_none());
    }
    assert!(world.raycast(origin, Vec3::ZERO, 2.).is_none());
    assert!(world.raycast(origin, -Vec3::X, -1.).is_none());
}
