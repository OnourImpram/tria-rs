//! A ball joint's represented local anchors must remain a meaningful
//! position constraint even when individually rounded world points coincide.

use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, JointKind, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const STEPS: usize = 64;
const TOL: f64 = 1.0e-5;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode {
    OriginTilt,
    TranslatedTilt,
    VisibleY,
    ExactRest,
}

impl Mode {
    fn name(self) -> &'static str {
        match self {
            Self::OriginTilt => "origin",
            Self::TranslatedTilt => "translated",
            Self::VisibleY => "visible_y",
            Self::ExactRest => "rest",
        }
    }

    fn tilted(self) -> bool {
        matches!(self, Self::OriginTilt | Self::TranslatedTilt)
    }
}

fn length(v: [f64; 3]) -> f64 {
    (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt()
}

// This is the represented arm used by the native joint solver, evaluated
// separately from either rounded world anchor. Center differences are
// formed before adding relative arms, in f64.
fn represented_gap(fixed: &RigidBody, moving: &RigidBody) -> [f64; 3] {
    let a = fixed.position.to_array().map(f64::from);
    let b = moving.position.to_array().map(f64::from);
    let ra = fixed
        .rotation
        .rotate_vec3(Vec3::Y)
        .unwrap()
        .to_array()
        .map(f64::from);
    let rb = moving
        .rotation
        .rotate_vec3(Vec3::Y)
        .unwrap()
        .to_array()
        .map(f64::from);
    core::array::from_fn(|i| (b[i] - a[i]) + (rb[i] - ra[i]))
}

// Independent normalized binary64 rotation matrix's Y column; no native
// quaternion rotation/vector-point addition is used for this oracle.
fn analytic_arm(q: Quat) -> [f64; 3] {
    let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
    let n = (w * w + x * x + y * y + z * z).sqrt();
    let (w, x, y, z) = (w / n, x / n, y / n, z / n);
    [
        2.0 * (x * y - w * z),
        1.0 - 2.0 * (x * x + z * z),
        2.0 * (y * z + w * x),
    ]
}

fn analytic_gap(fixed: &RigidBody, moving: &RigidBody) -> [f64; 3] {
    let a = fixed.position.to_array().map(f64::from);
    let b = moving.position.to_array().map(f64::from);
    let ra = analytic_arm(fixed.rotation);
    let rb = analytic_arm(moving.rotation);
    core::array::from_fn(|i| (b[i] - a[i]) + (rb[i] - ra[i]))
}

fn rounded_gap(fixed: &RigidBody, moving: &RigidBody) -> Vec3 {
    let a = fixed.position + fixed.rotation.rotate_vec3(Vec3::Y).unwrap();
    let b = moving.position + moving.rotation.rotate_vec3(Vec3::Y).unwrap();
    b - a
}

fn add_pair(
    world: &mut PhysicsWorld,
    fixed: RigidBody,
    moving: RigidBody,
    reverse: bool,
) -> (BodyId, BodyId) {
    if reverse {
        let moving = world.add_body(moving);
        let fixed = world.add_body(fixed);
        (fixed, moving)
    } else {
        (world.add_body(fixed), world.add_body(moving))
    }
}

#[test]
fn translated_ball_joint_corrects_represented_anchor_gap_after_pose_edit() {
    let mut faults = Vec::new();
    let mut rows = 0;
    for (scale, translation, angle) in [
        (0, 65536.0_f32, 1.0 / 1024.0),
        (1, 1048576.0_f32, 1.0 / 64.0),
    ] {
        for mode in [
            Mode::OriginTilt,
            Mode::TranslatedTilt,
            Mode::VisibleY,
            Mode::ExactRest,
        ] {
            let signs: &[i32] = if mode.tilted() { &[-1, 1] } else { &[0] };
            for &sign in signs {
                for reverse in [false, true] {
                    for swapped in [false, true] {
                        let origin = if mode == Mode::OriginTilt {
                            Vec3::ZERO
                        } else {
                            Vec3::X * translation
                        };
                        let mut world = PhysicsWorld::new(Vec3::ZERO);
                        world.sleep_enabled = false;
                        let fixed = RigidBody::static_sphere(origin, 0.125);
                        let mut moving = RigidBody::try_dynamic(
                            origin,
                            ColliderShape::Box {
                                half_extents: Vec3::new(0.25, 1., 0.25),
                            },
                            1.,
                        )
                        .expect("finite admitted box");
                        moving.linear_damping = 0.;
                        moving.angular_damping = 0.;
                        let (fixed_id, moving_id) = add_pair(&mut world, fixed, moving, reverse);
                        let (a, b) = if swapped {
                            (moving_id, fixed_id)
                        } else {
                            (fixed_id, moving_id)
                        };
                        let joint_id = world
                            .join_ball(a, b, origin + Vec3::Y)
                            .expect("valid coincident ball anchors");
                        let joint = *world.joint(joint_id).unwrap();
                        let JointKind::Ball { anchor_a, anchor_b } = joint.kind else {
                            panic!("unexpected joint")
                        };
                        assert_eq!((anchor_a, anchor_b), (Vec3::Y, Vec3::Y));

                        // Edit an initially valid jointed pose, rather than
                        // constructing an arbitrarily inconsistent frame.
                        if mode.tilted() {
                            let rotation =
                                Quat::from_axis_angle(Vec3::Z, angle * sign as f32).unwrap();
                            let arm = rotation.rotate_vec3(Vec3::Y).unwrap();
                            let m = world.body_mut(moving_id).unwrap();
                            m.rotation = rotation;
                            m.position = origin + Vec3::Y * (1.0 - arm.y);
                        } else if mode == Mode::VisibleY {
                            world.body_mut(moving_id).unwrap().position = origin + Vec3::Y * 0.125;
                        }
                        let f = world.body(fixed_id).unwrap();
                        let m = world.body(moving_id).unwrap();
                        let represented = represented_gap(f, m);
                        let analytic = analytic_gap(f, m);
                        let absolute = rounded_gap(f, m);
                        let initial = length(represented);
                        let initial_analytic = length(analytic);
                        assert!(
                            length(core::array::from_fn(|i| represented[i] - analytic[i])) < 3.0e-7
                        );
                        if mode.tilted() {
                            assert!(
                                initial > 0.98 * f64::from(angle)
                                    && initial < 1.01 * f64::from(angle)
                            );
                            assert_eq!(represented[1], 0.);
                            assert_eq!(represented[2], 0.);
                            assert_eq!(represented[0].is_sign_negative(), sign > 0);
                            if mode == Mode::TranslatedTilt {
                                assert_eq!(
                                    absolute,
                                    Vec3::ZERO,
                                    "individually rounded world anchors must coincide"
                                );
                            } else {
                                assert_ne!(absolute, Vec3::ZERO);
                            }
                        } else if mode == Mode::VisibleY {
                            assert_eq!(represented, [0., 0.125, 0.]);
                            assert_eq!(absolute, Vec3::Y * 0.125);
                        } else {
                            assert_eq!(represented, [0.; 3]);
                            assert_eq!(absolute, Vec3::ZERO);
                        }
                        let mut first = 0.;
                        for step in 1..=STEPS {
                            world.step(DT);
                            let f = world.body(fixed_id).unwrap();
                            let m = world.body(moving_id).unwrap();
                            assert_eq!(f.position, origin);
                            assert_eq!(f.rotation, Quat::IDENTITY);
                            assert_eq!(f.inv_mass, 0.);
                            assert_eq!(m.inv_mass, moving.inv_mass);
                            assert_eq!(m.inv_inertia_local, moving.inv_inertia_local);
                            assert!(
                                m.position.is_finite()
                                    && (m.rotation.dot(m.rotation) - 1.).abs() < 1.0e-5
                            );
                            assert_eq!(m.velocity, Vec3::ZERO, "position-only constraint");
                            assert_eq!(m.angular_velocity, Vec3::ZERO);
                            assert!(!m.is_sleeping && !m.is_kinematic && !m.is_sensor);
                            assert!(
                                world.last_contacts().is_empty()
                                    && world.trigger_overlaps().is_empty()
                            );
                            assert_eq!(world.joint(joint_id), Some(&joint));
                            if step == 1 {
                                first = length(represented_gap(f, m));
                            }
                        }
                        let f = world.body(fixed_id).unwrap();
                        let m = world.body(moving_id).unwrap();
                        let final_gap = length(represented_gap(f, m));
                        let final_analytic = length(analytic_gap(f, m));
                        let agreement = final_gap < TOL && final_analytic < TOL;
                        println!(
                            "R48_BALL_GAP_ROW scale={scale} mode={} sign={sign} reverse={} swapped={} steps={STEPS} initial={initial:.12e} initial_analytic={initial_analytic:.12e} rounded_initial={:.12e} first={first:.12e} final_gap={final_gap:.12e} final_analytic={final_analytic:.12e} guard=valid agrees={agreement}",
                            mode.name(),
                            u8::from(reverse),
                            u8::from(swapped),
                            absolute.length()
                        );
                        if !agreement {
                            faults.push((
                                scale,
                                mode.name(),
                                sign,
                                reverse,
                                swapped,
                                initial,
                                final_gap,
                                final_analytic,
                            ));
                        }
                        rows += 1;
                    }
                }
            }
        }
    }
    assert_eq!(rows, 48);
    println!(
        "R48_BALL_GAP_COMPLETE rows={rows} failures={}",
        faults.len()
    );
    assert!(
        faults.is_empty(),
        "represented ball-anchor gap failed to converge: {faults:?}"
    );
}
