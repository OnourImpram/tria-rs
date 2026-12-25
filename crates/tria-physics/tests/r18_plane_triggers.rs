//! Sensor planes and finite sensor bounds share movable-solid eligibility.
use tria_math::Vec3;
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const SHAPES: [ColliderShape; 3] = [
    ColliderShape::Sphere { radius: 0.25 },
    ColliderShape::Box {
        half_extents: Vec3::new(0.25, 0.25, 0.25),
    },
    ColliderShape::Capsule {
        radius: 0.25,
        half_height: 0.2,
    },
];

fn plane_trigger() -> RigidBody {
    RigidBody::static_plane(Vec3::Y, 0.).with_sensor(true)
}

fn insert(
    w: &mut PhysicsWorld,
    sensor: RigidBody,
    solid: RigidBody,
    reverse: bool,
) -> (BodyId, BodyId) {
    if reverse {
        let solid = w.add_body(solid);
        (w.add_body(sensor), solid)
    } else {
        (w.add_body(sensor), w.add_body(solid))
    }
}

#[test]
fn plane_and_finite_triggers_both_see_dynamic_and_kinematic_primitives() {
    let mut hits = 0;
    for shape in SHAPES {
        for reverse in [false, true] {
            for moving in [false, true] {
                for plane in [false, true] {
                    for kinematic in [false, true] {
                        let mut w = PhysicsWorld::new(Vec3::ZERO);
                        w.sleep_enabled = false;
                        let trigger = if plane {
                            plane_trigger()
                        } else {
                            RigidBody::sensor_box(Vec3::new(0., -0.5, 0.), Vec3::new(2., 0.5, 2.))
                        };
                        let mut actor = RigidBody::try_dynamic(Vec3::Y * 0.2, shape, 1.).unwrap();
                        if kinematic {
                            actor = actor.with_kinematic(true);
                        }
                        actor.linear_damping = 0.;
                        actor.velocity = if moving { -Vec3::Y * 0.1 } else { Vec3::ZERO };
                        let (sensor, body) = insert(&mut w, trigger, actor, reverse);
                        let dt = 1. / 60.;
                        w.step(dt);
                        let expected_pair = if plane {
                            // Preserve the existing plane-pair tuple order.
                            (body, sensor)
                        } else {
                            (sensor.min(body), sensor.max(body))
                        };
                        assert_eq!(
                            w.trigger_overlaps(),
                            &[expected_pair],
                            "{shape:?} plane={plane}, kinematic={kinematic}, moving={moving}, reverse={reverse}",
                        );
                        hits += 1;
                        assert!(w.last_contacts().is_empty());
                        let after = w.body(body).unwrap();
                        assert_eq!(after.position, actor.position + actor.velocity * dt);
                        assert_eq!(after.velocity, actor.velocity);
                        assert_eq!(after.angular_velocity, Vec3::ZERO);
                    }
                }
            }
        }
    }
    println!("{hits} eligible trigger cases");
    assert_eq!(hits, 48);
}

#[test]
fn moving_kinematic_solid_enters_and_exits_plane_trigger_without_impulses() {
    for reverse in [false, true] {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut solid = RigidBody::kinematic_box(Vec3::Y, Vec3::splat(0.25));
        solid.velocity = -Vec3::Y;
        let (sensor, body) = insert(&mut w, plane_trigger(), solid, reverse);
        let mut duplicate = w.clone();
        let pair = [(body, sensor)];
        // Exact quarter-unit translations. Tangency alone is not penetration.
        for (y, overlapping) in [
            (0.75, false),
            (0.5, false),
            (0.25, false),
            (0., true),
            (-0.25, true),
        ] {
            w.step(0.25);
            duplicate.step(0.25);
            assert_eq!(w.body(body), duplicate.body(body));
            assert_eq!(w.trigger_overlaps(), duplicate.trigger_overlaps());
            assert_eq!(w.body(body).unwrap().position.y, y);
            assert_eq!(w.body(body).unwrap().velocity, -Vec3::Y);
            assert_eq!(
                w.trigger_overlaps(),
                if overlapping { &pair[..] } else { &[] }
            );
            assert!(w.last_contacts().is_empty());
        }
        w.body_mut(body).unwrap().velocity = Vec3::Y;
        for (y, overlapping) in [(0., true), (0.25, false), (0.5, false)] {
            w.step(0.25);
            assert_eq!(w.body(body).unwrap().position.y, y);
            assert_eq!(w.body(body).unwrap().velocity, Vec3::Y);
            assert_eq!(
                w.trigger_overlaps(),
                if overlapping { &pair[..] } else { &[] }
            );
            assert!(w.last_contacts().is_empty());
        }
    }
}

#[test]
fn plane_trigger_preserves_sleep_ray_static_sensor_and_joint_filters() {
    let mut w = PhysicsWorld::new(Vec3::ZERO);
    let trigger = w.add_body(plane_trigger());
    let mut sleeper = RigidBody::dynamic_sphere(Vec3::Y * 0.2, 0.25, 1.);
    sleeper.is_sleeping = true;
    let sleeping = w.add_body(sleeper);
    // Static solids, other sensors (even moving) and a directly jointed
    // kinematic solid must not create trigger pairs with this plane.
    w.add_body(RigidBody::static_sphere(Vec3::new(2., 0.2, 0.), 0.25));
    w.add_body(
        RigidBody::kinematic_box(Vec3::new(4., 0.2, 0.), Vec3::splat(0.25)).with_sensor(true),
    );
    let held = w.add_body(RigidBody::kinematic_box(
        Vec3::new(6., 0.2, 0.),
        Vec3::splat(0.25),
    ));
    w.join_ball(trigger, held, Vec3::new(6., 0.2, 0.)).unwrap();
    w.step(1. / 60.);
    assert_eq!(w.trigger_overlaps(), &[(sleeping, trigger)]);
    assert!(w.body(sleeping).unwrap().is_sleeping);
    assert!(w.last_contacts().is_empty());
    assert!(
        w.raycast(Vec3::new(10., 1., 0.), -Vec3::Y, 2.).is_none(),
        "sensor plane must not block a solid ray query"
    );

    // The converse is ineligible: a kinematic sensor against a static
    // solid plane. Neither may produce a contact impulse.
    let mut other = PhysicsWorld::new(Vec3::ZERO);
    other.add_body(RigidBody::static_plane(Vec3::Y, 0.));
    other.add_body(RigidBody::kinematic_box(Vec3::Y * 0.2, Vec3::splat(0.25)).with_sensor(true));
    other.step(1. / 60.);
    assert!(other.trigger_overlaps().is_empty() && other.last_contacts().is_empty());
}
