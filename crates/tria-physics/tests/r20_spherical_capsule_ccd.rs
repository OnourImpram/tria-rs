//! Only an exact zero-height capsule reuses existing spherical mesh CCD.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const SPHERE: ColliderShape = ColliderShape::Sphere { radius: 0.1 };
const ZERO_CAPSULE: ColliderShape = ColliderShape::Capsule {
    radius: 0.1,
    half_height: 0.,
};
const POSITIVE_CAPSULE: ColliderShape = ColliderShape::Capsule {
    radius: 0.1,
    half_height: 0.2,
};

fn tile() -> MeshData {
    MeshData::from_positions(
        vec![
            Vec3::new(0., 0., -1.),
            Vec3::new(0., 0., 1.),
            Vec3::new(2., 0., 0.),
        ],
        vec![0, 1, 2],
    )
    .unwrap()
}

#[derive(Clone, Copy, Debug)]
enum Path {
    Face,
    Edge,
    Corner,
}

fn body(shape: ColliderShape, position: Vec3, velocity: Vec3) -> RigidBody {
    let mut body = RigidBody::try_dynamic(position, shape, 1.).unwrap();
    body.velocity = velocity;
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    body.material.restitution = 0.;
    body
}

fn sweep_world(
    shape: ColliderShape,
    path: Path,
    base: Vec3,
    turn: Quat,
    reverse: bool,
) -> (PhysicsWorld, BodyId) {
    let (local, velocity) = match path {
        Path::Face => (Vec3::new(0.5, 0.5, 0.), -Vec3::Y * 60.),
        Path::Edge => (Vec3::new(-1., 0.06, 0.), Vec3::X * 240.),
        Path::Corner => (Vec3::new(-1., 0.03, 1.05), Vec3::X * 240.),
    };
    let actor = body(
        shape,
        base + turn.rotate_vec3(local).unwrap(),
        turn.rotate_vec3(velocity).unwrap(),
    );
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    let mesh = tile();
    let id = if reverse {
        let id = w.add_body(actor);
        w.add_static_mesh(&mesh, base, turn).unwrap();
        id
    } else {
        w.add_static_mesh(&mesh, base, turn).unwrap();
        w.add_body(actor)
    };
    (w, id)
}

fn assert_same_pose(a: &RigidBody, b: &RigidBody) {
    assert!(matches!(a.shape, ColliderShape::Sphere { .. }));
    assert!(matches!(
        b.shape,
        ColliderShape::Capsule {
            half_height: 0.0,
            ..
        }
    ));
    assert_eq!(a.position, b.position);
    assert_eq!(a.velocity, b.velocity);
    assert_eq!(a.rotation, b.rotation);
    assert_eq!(a.angular_velocity, b.angular_velocity);
}

#[test]
fn spherical_capsule_uses_same_existing_face_edge_corner_sweep_as_sphere() {
    for path in [Path::Face, Path::Edge, Path::Corner] {
        for (base, turn) in [
            (Vec3::ZERO, Quat::IDENTITY),
            (
                Vec3::new(5., 7., -4.),
                Quat::from_axis_angle(Vec3::Z, 0.5).unwrap(),
            ),
            (
                Vec3::splat(2048.),
                Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.7).unwrap(),
            ),
        ] {
            for reverse in [false, true] {
                let (mut a, ia) = sweep_world(SPHERE, path, base, turn, reverse);
                let (mut b, ib) = sweep_world(ZERO_CAPSULE, path, base, turn, reverse);
                a.step(1. / 60.);
                b.step(1. / 60.);
                assert!(!a.last_contacts().is_empty(), "{path:?}, base={base:?}");
                assert_eq!(
                    a.last_contacts(),
                    b.last_contacts(),
                    "{path:?}, base={base:?}, reverse={reverse}"
                );
                assert_same_pose(a.body(ia).unwrap(), b.body(ib).unwrap());
                if base == Vec3::ZERO && !reverse {
                    let actor = b.body(ib).unwrap();
                    println!(
                        "{path:?}: pos={:?}, velocity={:?}, contacts={}",
                        actor.position,
                        actor.velocity,
                        b.last_contacts().len()
                    );
                }
            }
        }
    }
}

#[test]
fn spherical_capsule_candidate_bounds_include_swept_radius_in_large_sparse_scene() {
    // R14 threshold: 64 surfaces × 64 fast movers = 4096 pairs. Their
    // disjoint tiles force the candidate tree path. Center paths stay .06
    // above each mesh, so the radius must be included in candidate bounds.
    let world = |shape| {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        w.sleep_enabled = false;
        let mesh = tile();
        for i in 0..64 {
            let base = Vec3::X * (i as f32 * 8.);
            w.add_static_mesh(&mesh, base, Quat::IDENTITY).unwrap();
        }
        for i in 0..64 {
            let base = Vec3::X * (i as f32 * 8.);
            w.add_body(body(shape, base + Vec3::new(-1., 0.06, 0.), Vec3::X * 240.));
        }
        w
    };
    let mut a = world(SPHERE);
    let mut b = world(ZERO_CAPSULE);
    a.step(1. / 60.);
    b.step(1. / 60.);
    assert_eq!(a.last_contacts().len(), 64);
    assert_eq!(a.last_contacts(), b.last_contacts());
    println!(
        "indexed spherical and h=0 capsule sweeps: {} vs {} contacts",
        a.last_contacts().len(),
        b.last_contacts().len()
    );
    for i in 0..64 {
        assert_same_pose(&a.bodies()[i + 64], &b.bodies()[i + 64]);
        assert!(b.bodies()[i + 64].position.x < i as f32 * 8.);
    }
}

#[test]
fn positive_height_capsule_keeps_existing_center_path_only_edge_limit() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    w.sleep_enabled = false;
    w.add_static_mesh(&tile(), Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    // The lower capsule end would clip the exposed mesh edge, but a
    // positive-height capsule has no swept-volume path. Its center path
    // and end pose both miss the mesh.
    let actor = body(POSITIVE_CAPSULE, Vec3::new(-1., 0.25, 0.), Vec3::X * 240.);
    let id = w.add_body(actor);
    w.step(1. / 60.);
    assert!(w.last_contacts().is_empty());
    assert_eq!(
        w.body(id).unwrap().position,
        actor.position + actor.velocity * (1. / 60.)
    );
    assert_eq!(w.body(id).unwrap().velocity, actor.velocity);
}

#[test]
fn spherical_capsule_does_not_expand_discrete_sensor_semantics() {
    for shape in [SPHERE, ZERO_CAPSULE] {
        for actor_sensor in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            w.sleep_enabled = false;
            let surface = w
                .add_static_mesh(&tile(), Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
            w.body_mut(surface).unwrap().is_sensor = !actor_sensor;
            let mut actor = body(shape, Vec3::new(-1., 0.06, 0.), Vec3::X * 240.);
            actor.is_sensor = actor_sensor;
            let id = w.add_body(actor);
            w.step(1. / 60.);
            assert!(w.last_contacts().is_empty() && w.trigger_overlaps().is_empty());
            let after = w.body(id).unwrap();
            assert_eq!(after.position, actor.position + actor.velocity * (1. / 60.));
            assert_eq!(after.velocity, actor.velocity);
        }
    }
}
