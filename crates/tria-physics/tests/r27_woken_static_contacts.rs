//! A post-narrowphase wake must include fixed contacts omitted while dormant.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1. / 60.;

fn material(body: &mut RigidBody) {
    body.material.friction = 0.;
    body.material.restitution = 0.;
}
fn sphere(p: Vec3) -> RigidBody {
    let mut body = RigidBody::try_dynamic(p, ColliderShape::Sphere { radius: 0.2 }, 1.).unwrap();
    body.linear_damping = 0.;
    body.angular_damping = 0.;
    material(&mut body);
    body
}
#[derive(Clone, Copy, Debug)]
enum Wall {
    Box,
    Plane,
    Mesh,
    StationaryKinematic,
}
fn wall(w: &mut PhysicsWorld, kind: Wall) -> BodyId {
    if matches!(kind, Wall::Mesh) {
        let mesh = MeshData::cuboid(1., 2., 2.).unwrap();
        let id = w
            .add_static_mesh(&mesh, Vec3::new(2.695, 0., 0.), Quat::IDENTITY)
            .unwrap();
        material(w.body_mut(id).unwrap());
        return id;
    }
    let mut body = if matches!(kind, Wall::Plane) {
        RigidBody::static_plane(-Vec3::X, -2.195)
    } else {
        RigidBody::static_box(Vec3::new(2.695, 0., 0.), Vec3::new(0.5, 1., 1.))
            .with_kinematic(matches!(kind, Wall::StationaryKinematic))
    };
    material(&mut body);
    w.add_body(body)
}
fn settle(w: &mut PhysicsWorld, ids: &[BodyId]) {
    for _ in 0..180 {
        w.step(DT);
    }
    for &id in ids {
        assert!(w.body(id).unwrap().is_sleeping, "did not settle {id:?}");
    }
}
fn contact(w: &PhysicsWorld, a: BodyId, b: BodyId) -> usize {
    w.last_contacts()
        .iter()
        .filter(|c| (c.body_a, c.body_b) == (a, b) || (c.body_a, c.body_b) == (b, a))
        .count()
}
fn same(w: &PhysicsWorld, control: &PhysicsWorld, step: usize) {
    assert_eq!(w.bodies(), control.bodies(), "step {step}");
    assert_eq!(w.last_contacts(), control.last_contacts(), "step {step}");
    assert_eq!(
        w.trigger_overlaps(),
        control.trigger_overlaps(),
        "step {step}"
    );
}

fn exercise(joint: bool, reverse: bool, kind: Wall, kinematic_striker: bool) {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let (a, b, support) = if reverse {
        let support = wall(&mut w, kind);
        let b = w.add_body(sphere(Vec3::X * 2.));
        let a = if joint {
            w.add_body(sphere(Vec3::ZERO))
        } else {
            b
        };
        (a, b, support)
    } else {
        let a = joint.then(|| w.add_body(sphere(Vec3::ZERO)));
        let b = w.add_body(sphere(Vec3::X * 2.));
        (a.unwrap_or(b), b, wall(&mut w, kind))
    };
    if joint {
        w.join_distance(a, b, Vec3::ZERO, Vec3::X * 2.).unwrap();
    }
    // Unrelated fixed support and dormant trigger control on the allowed
    // side of both the finite wall and the infinite plane.
    let far = w.add_body(sphere(Vec3::new(-10., 10., 0.)));
    let mut far_support = RigidBody::static_box(Vec3::new(-10., 9.305, 0.), Vec3::new(1., 0.5, 1.));
    material(&mut far_support);
    let far_support = w.add_body(far_support);
    let far_sensor = w.add_body(RigidBody::sensor_sphere(Vec3::new(-10., 10., 0.), 0.5));
    let local_sensor = w.add_body(RigidBody::sensor_sphere(Vec3::X * 2., 0.4).with_kinematic(true));
    settle(&mut w, &[a, b, far]);
    let old_far = *w.body(far).unwrap();
    let overlap = w.body(b).unwrap().position.x + 0.2 - 2.195;
    assert!(overlap > 0. && overlap < 0.01, "overlap {overlap}");
    let mut projectile =
        sphere(w.body(a).unwrap().position - Vec3::X * 0.5).with_kinematic(kinematic_striker);
    projectile.velocity = Vec3::X * 12.;
    // The kinematic must begin separated, so R25's old-pose support
    // pre-wake cannot make this a different (already-awake) case.
    assert!(
        !projectile
            .world_aabb()
            .unwrap()
            .touches(w.body(a).unwrap().world_aabb().unwrap())
    );
    let c = w.add_body(projectile);
    w.body_mut(local_sensor).unwrap().velocity = Vec3::Y * 0.03;
    let mut control = w.clone();
    control.body_mut(a).unwrap().wake();
    control.body_mut(b).unwrap().wake();
    // Ordinary explicitly awake control, not a second integration of the
    // newly woken body's current step.
    w.step(DT);
    control.step(DT);
    let ids = if joint { vec![a, b, c] } else { vec![b, c] };
    let velocity = |world: &PhysicsWorld| {
        ids.iter()
            .map(|&id| world.body(id).unwrap().velocity.x)
            .collect::<Vec<_>>()
    };
    let actual = velocity(&w);
    let expected = velocity(&control);
    println!(
        "{kind:?} joint={joint} reverse={reverse} kinematic_striker={kinematic_striker}: overlap={overlap}, contacts={}/{}, wall={}/{}, vx={actual:?}, manual={expected:?}",
        w.last_contacts().len(),
        control.last_contacts().len(),
        contact(&w, b, support),
        contact(&control, b, support)
    );
    assert!(contact(&control, b, support) > 0);
    assert_eq!(contact(&w, b, support), contact(&control, b, support));
    if !kinematic_striker {
        assert!(w.body(b).unwrap().velocity.x.abs() < 1.0);
    }
    assert!(
        w.trigger_overlaps()
            .contains(&(far.min(far_sensor), far.max(far_sensor)))
    );
    assert!(
        w.trigger_overlaps()
            .contains(&(b.min(local_sensor), b.max(local_sensor)))
    );
    same(&w, &control, 0);
    let steps = if kinematic_striker { 3 } else { 15 };
    for step in 1..steps {
        w.step(DT);
        control.step(DT);
        same(&w, &control, step);
        assert_eq!(*w.body(far).unwrap(), old_far);
        assert_eq!(contact(&w, far, far_support), 0);
    }
}

#[test]
fn newly_woken_single_body_rechecks_fixed_box_and_plane_contacts_once() {
    for reverse in [false, true] {
        for kind in [Wall::Box, Wall::Plane] {
            exercise(false, reverse, kind, false);
        }
    }
}

#[test]
fn newly_woken_joint_peer_rechecks_fixed_box_and_plane_contacts_once() {
    for reverse in [false, true] {
        for kind in [Wall::Box, Wall::Plane] {
            exercise(true, reverse, kind, false);
        }
    }
}

#[test]
fn newly_woken_fixed_mesh_contacts_use_same_pair_ordering() {
    for reverse in [false, true] {
        for joint in [false, true] {
            exercise(joint, reverse, Wall::Mesh, false);
        }
    }
}

#[test]
fn already_eligible_stationary_kinematic_contact_is_not_duplicated() {
    for reverse in [false, true] {
        for joint in [false, true] {
            exercise(joint, reverse, Wall::StationaryKinematic, false);
        }
    }
}

#[test]
fn new_kinematic_hit_restores_fixed_supports_without_a_second_wake_pass() {
    for reverse in [false, true] {
        for joint in [false, true] {
            for kind in [Wall::Box, Wall::Plane] {
                exercise(joint, reverse, kind, true);
            }
        }
    }
}

#[test]
fn restored_static_contacts_still_exclude_directly_joined_pair() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let (a, support) = if reverse {
            let support = wall(&mut w, Wall::Box);
            (w.add_body(sphere(Vec3::X * 2.)), support)
        } else {
            let a = w.add_body(sphere(Vec3::X * 2.));
            (a, wall(&mut w, Wall::Box))
        };
        w.join_distance(support, a, Vec3::X * 2.695, Vec3::X * 2.)
            .unwrap();
        settle(&mut w, &[a]);
        assert!(
            w.body(a)
                .unwrap()
                .world_aabb()
                .unwrap()
                .touches(w.body(support).unwrap().world_aabb().unwrap())
        );
        let mut projectile = sphere(w.body(a).unwrap().position - Vec3::X * 0.5);
        projectile.velocity = Vec3::X * 12.;
        w.add_body(projectile);
        let mut control = w.clone();
        control.body_mut(a).unwrap().wake();
        w.step(DT);
        control.step(DT);
        assert_eq!(contact(&w, a, support), 0);
        same(&w, &control, 0);
    }
}

#[test]
fn restored_support_wake_timers_allow_resting_stack_to_stay_asleep() {
    // Identical geometry/material/step count to the original native stack
    // sleep regression. Check the result also remains stable for 900 steps.
    let mut w = PhysicsWorld::default();
    w.add_body(RigidBody::static_plane(Vec3::Y, 0.));
    let mut lower = RigidBody::dynamic_box(Vec3::Y * 0.5, Vec3::splat(0.5), 1.);
    lower.material.restitution = 0.05;
    let mut upper = RigidBody::dynamic_box(Vec3::Y * 1.55, Vec3::splat(0.5), 1.);
    upper.material.restitution = 0.05;
    let a = w.add_body(lower);
    let b = w.add_body(upper);
    for _ in 0..300 {
        w.step(DT);
    }
    let old = [*w.body(a).unwrap(), *w.body(b).unwrap()];
    assert!(old.iter().all(|body| body.is_sleeping));
    assert!((old[0].position.y - 0.5).abs() < 0.08);
    assert!((old[1].position.y - 1.5).abs() < 0.12);
    for step in 300..1200 {
        w.step(DT);
        assert_eq!(
            [*w.body(a).unwrap(), *w.body(b).unwrap()],
            old,
            "step {step}"
        );
        assert!(w.last_contacts().is_empty());
    }
}

#[test]
fn energetic_wake_without_restored_fixed_support_does_not_reset_source_timer() {
    // The light awake actor has genuinely accumulated rest time in zero
    // gravity. One later gravity increment is enough to wake the heavy
    // sleeper, but the collision makes both slow again. In the absence of
    // any restored fixed contact the old source timer behavior stays intact.
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let load = w.add_body(sphere(Vec3::ZERO));
    settle(&mut w, &[load]);
    let mut actor =
        RigidBody::try_dynamic(Vec3::Y * 0.401, ColliderShape::Sphere { radius: 0.2 }, 0.01)
            .unwrap();
    actor.linear_damping = 0.;
    actor.angular_damping = 0.;
    material(&mut actor);
    let actor = w.add_body(actor);
    for _ in 0..12 {
        w.step(DT);
    }
    let before = w.body(actor).unwrap().sleep_timer;
    assert!((before - 0.2).abs() < 1e-6);
    assert!(w.body(load).unwrap().is_sleeping);
    w.gravity = -Vec3::Y * 9.81;
    w.step(DT);
    assert_eq!(w.last_contacts().len(), 1);
    assert_eq!(contact(&w, load, actor), 1);
    assert!(!w.body(load).unwrap().is_sleeping);
    assert!(w.body(actor).unwrap().velocity.length() < 0.08);
    assert_eq!(w.body(actor).unwrap().sleep_timer, before + DT);
}
