//! Independent R4 adversarial regression and control fixtures.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, PhysicsWorld, RigidBody};
const DT: f32 = 1.0 / 60.0;
fn floor() -> MeshData {
    MeshData::from_positions(
        vec![
            Vec3::new(-1., 0., -1.),
            Vec3::new(-1., 0., 1.),
            Vec3::new(1., 0., -1.),
            Vec3::new(1., 0., 1.),
        ],
        vec![0, 1, 2, 2, 1, 3],
    )
    .unwrap()
}
fn setup(start: Vec3, delta: Vec3, r: f32) -> (PhysicsWorld, BodyId) {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_static_mesh(&floor(), Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let mut b = RigidBody::dynamic_sphere(start, r, 1.);
    b.velocity = delta / DT;
    b.linear_damping = 0.;
    b.material.restitution = 0.;
    let id = w.add_body(b);
    w.step(DT);
    (w, id)
}
#[test]
fn separated_sphere_large_travel_hits_front_edge() {
    let start = Vec3::new(-1024., 0.0006, 0.3);
    let (w, id) = setup(start, Vec3::new(2048., 0., 0.), 0.001);
    assert!(
        !w.last_contacts().is_empty() && w.body(id).unwrap().position.x < -1.,
        "at {:?}; contacts {:?}",
        w.body(id).unwrap().position,
        w.last_contacts()
    );
}
#[test]
fn inward_initial_overlap_of_front_edge_must_not_exit_through_backface() {
    let start = Vec3::new(-1.05, 0.06, 0.3);
    let (w, id) = setup(start, Vec3::new(0., -1., 0.), 0.1);
    assert!(
        !w.last_contacts().is_empty() && w.body(id).unwrap().position.y >= 0.,
        "at {:?}; contacts {:?}",
        w.body(id).unwrap().position,
        w.last_contacts()
    );
}
#[test]
fn ray_outside_small_distant_ball_does_not_hit() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.01));
    let result = w.raycast(Vec3::new(-128., 0.02, 0.), Vec3::X, 256.);
    assert!(result.is_none(), "unexpected {result:?}");
}
#[test]
fn ray_inside_capsule_returns_zero_like_box_and_sphere() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.25, 1., 1.));
    let result = w.raycast(Vec3::ZERO, Vec3::X, 2.);
    assert_eq!(result.map(|h| h.distance), Some(0.), "{result:?}");
}
#[test]
fn nonfinite_sphere_must_not_mask_valid_hit() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let valid = w.add_body(RigidBody::static_sphere(Vec3::new(2., 0., 0.), 0.5));
    w.add_body(RigidBody::static_sphere(Vec3::new(f32::NAN, 0., 0.), 0.1));
    let result = w.raycast(Vec3::ZERO, Vec3::X, 3.);
    assert_eq!(result.map(|h| h.body), Some(valid), "{result:?}");
}
#[test]
fn near_parallel_ray_still_meets_static_plane_within_cutoff() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.add_body(RigidBody::static_plane(Vec3::Y, 0.));
    let start = Vec3::new(0., 0.0005, 0.);
    let dir = Vec3::new(1., -0.00000005, 0.);
    let result = w.raycast(start, dir, 11_000.);
    assert!(
        result.is_some_and(|h| (h.distance - 10_000.).abs() < 0.02),
        "{result:?}"
    );
}
#[test]
fn seam_front_face_repeatability_sensor_and_tie_controls() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let face = floor();
    let rotation = Quat::IDENTITY;
    let sensor = w.add_static_mesh(&face, Vec3::Y * 0.5, rotation).unwrap();
    w.body_mut(sensor).unwrap().is_sensor = true;
    let a = w.add_static_mesh(&face, Vec3::ZERO, rotation).unwrap();
    let _b = w.add_static_mesh(&face, Vec3::ZERO, rotation).unwrap();
    for dir in [-Vec3::Y, Vec3::Y] {
        assert_eq!(w.raycast(-dir, dir, 1.).unwrap().body, a);
        assert!(w.raycast(-dir, dir, 0.99).is_none());
    }
    for bad in [
        Vec3::ZERO,
        Vec3::new(f32::NAN, 0., 0.),
        Vec3::new(f32::INFINITY, 0., 0.),
    ] {
        assert!(w.raycast(Vec3::Y, bad, 2.).is_none());
    }
    let mut ball = RigidBody::dynamic_sphere(Vec3::Y, 0.1, 1.);
    ball.velocity = -Vec3::Y * 240.;
    ball.linear_damping = 0.;
    let id = w.add_body(ball);
    let mut other = w.clone();
    w.step(DT);
    other.step(DT);
    assert!(w.body(id).unwrap().position.y > 0. && !w.last_contacts().is_empty());
    assert!(
        w.last_contacts()
            .iter()
            .all(|c| c.body_a != sensor && c.body_b != sensor)
    );
    assert_eq!(w.last_contacts(), other.last_contacts());
    assert_eq!(
        w.body(id).unwrap().position,
        other.body(id).unwrap().position
    );
}
#[test]
fn a_disjoint_oblique_trajectory_past_outer_edge_is_not_arrested() {
    // In x-y relative to x=1, edge-line clearance = (.01+8*.1)/sqrt(65) > r.
    let start = Vec3::new(0.93, 0.11, 0.3);
    let delta = Vec3::new(0.24, -0.03, 0.0);
    let (w, id) = setup(start, delta, 0.1);
    let b = w.body(id).unwrap();
    assert!(
        (b.position - (start + delta)).length() < 1e-5 && w.last_contacts().is_empty(),
        "at {:?} instead of {:?}; contacts {:?}",
        b.position,
        start + delta,
        w.last_contacts()
    );
}
#[test]
fn long_motion_sphere_still_hits_edge() {
    for start_x in [-100., -512., -1024., -2048., -4096., -10000.] {
        let start = Vec3::new(start_x, 0.0006, 0.3);
        let (w, id) = setup(start, Vec3::new(-2. * start_x, 0., 0.), 0.001);
        assert!(
            !w.last_contacts().is_empty() && w.body(id).unwrap().position.x < -1.,
            "from {start_x} at {:?}; contacts {:?}",
            w.body(id).unwrap().position,
            w.last_contacts()
        );
    }
}
#[test]
fn a_2048m_translation_of_scene_must_not_erase_a_local_4m_impact() {
    // All coordinates are representable, and the traveled distance stays 4 units.
    let cx = 2048.;
    let mut observations = Vec::new();
    for bake in [false, true] {
        let ox = if bake { cx } else { 0. };
        let m = MeshData::from_positions(
            vec![
                Vec3::new(ox - 1., 0., -1.),
                Vec3::new(ox - 1., 0., 1.),
                Vec3::new(ox + 1., 0., -1.),
                Vec3::new(ox + 1., 0., 1.),
            ],
            vec![0, 1, 2, 2, 1, 3],
        )
        .unwrap();
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.add_static_mesh(&m, Vec3::X * (cx - ox), Quat::IDENTITY)
            .unwrap();
        let start = Vec3::new(cx - 2., 0.0006, 0.3);
        let mut b = RigidBody::dynamic_sphere(start, 0.001, 1.);
        b.velocity = Vec3::X * 240.;
        b.linear_damping = 0.;
        let id = w.add_body(b);
        w.step(DT);
        let body = w.body(id).unwrap();
        observations.push((bake, body.position, w.last_contacts().len(), body.velocity));
    }
    assert!(
        observations.iter().all(|(_, p, n, v)| {
            *n > 0 && p.x < cx - 1. && v.dot(Vec3::new(-0.8, 0.6, 0.0)) >= -0.01
        }),
        "{observations:?}"
    );
}

#[test]
fn startup_overlap_moving_away_or_tangentially_does_not_arrest() {
    let start = Vec3::new(-1.05, 0.06, 0.3);
    for delta in [
        Vec3::new(-0.5, 0.5, 0.0),
        Vec3::new(0.0, 0.0, 1.2),
        Vec3::new(-0.5, 0.0, 0.0),
    ] {
        let (w, id) = setup(start, delta, 0.1);
        assert_eq!(w.body(id).unwrap().position, start + delta);
        assert!(w.last_contacts().is_empty());
    }
}

#[test]
fn capsule_raycast_preserves_cylinder_cap_seam_and_inside_distance() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let id = w.add_body(RigidBody::dynamic_capsule(Vec3::ZERO, 0.25, 1., 1.));
    for (start, dir, distance, normal) in [
        (Vec3::new(2., 0., 0.), -Vec3::X, 1.75, Vec3::X),
        (Vec3::new(2., 1., 0.), -Vec3::X, 1.75, Vec3::X),
        (Vec3::new(0., 2., 0.), -Vec3::Y, 0.75, Vec3::Y),
        (
            Vec3::new(0.15, 2., 0.),
            -Vec3::Y,
            0.8,
            Vec3::new(0.6, 0.8, 0.),
        ),
        (Vec3::new(0.1, 0., 0.), Vec3::Y, 0., Vec3::X),
        (Vec3::new(0., 1.1, 0.), Vec3::Y, 0., Vec3::Y),
    ] {
        let hit = w.raycast(start, dir, 2.).unwrap();
        assert_eq!(hit.body, id);
        assert!((hit.distance - distance).abs() < 1e-5, "{hit:?}");
        assert!(hit.normal.distance(normal) < 1e-5, "{hit:?}");
        if distance > 0.0 {
            assert!(w.raycast(start, dir, distance - 0.001).is_none());
        }
    }
    for y in [1.001, 1.15, 1.25] {
        let hit = w.raycast(Vec3::new(2., y, 0.), -Vec3::X, 3.).unwrap();
        let x = (0.25_f32.powi(2) - (y - 1.).powi(2)).sqrt();
        assert!((hit.distance - (2. - x)).abs() < 1e-5, "{hit:?}");
    }
    assert!(w.raycast(Vec3::new(2., 1.2501, 0.), -Vec3::X, 4.).is_none());
}

#[test]
fn distant_sphere_hit_miss_and_deep_inside_are_consistent() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let id = w.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.01));
    let hit = w
        .raycast(Vec3::new(-128., 0.005, 0.), Vec3::X, 129.)
        .unwrap();
    assert_eq!(hit.body, id);
    assert!(
        (hit.distance - (128. - (0.01_f32.powi(2) - 0.005_f32.powi(2)).sqrt())).abs() < 1e-5,
        "{hit:?}"
    );
    assert!((hit.normal.length() - 1.).abs() < 1e-6);
    assert!(
        w.raycast(Vec3::new(-128., 0.0101, 0.), Vec3::X, 129.)
            .is_none()
    );
    assert_eq!(w.raycast(Vec3::ZERO, Vec3::X, 0.).unwrap().distance, 0.);
}
