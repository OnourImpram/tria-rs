//! R47: zero-response kinematic joints must not rewrite an authored angular
//! script. A centered anchor is unaffected by driver rotation, so no dynamic
//! correction or contact can justify changing the script or the load state.

use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const STEPS: usize = 1200;
const INITIAL: Quat = Quat::new(0.5, 0.5, 0.5, 0.5);
const SCRIPT: Vec3 = Vec3::new(0.75, -1.25, 0.5);
const POSE_TOL: f64 = 0.002;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode {
    Ball,
    Distance,
    Unjoined,
    Frozen,
    Zero,
}

impl Mode {
    fn name(self) -> &'static str {
        match self {
            Self::Ball => "ball",
            Self::Distance => "distance",
            Self::Unjoined => "unjoined",
            Self::Frozen => "frozen",
            Self::Zero => "zero",
        }
    }

    fn script(self) -> Vec3 {
        if self == Self::Zero {
            Vec3::ZERO
        } else {
            SCRIPT
        }
    }

    fn center(self) -> Vec3 {
        match self {
            Self::Distance => Vec3::X,
            Self::Unjoined => Vec3::X * 2.,
            _ => Vec3::ZERO,
        }
    }

    fn substeps(self) -> usize {
        if self == Self::Unjoined { 1 } else { 8 }
    }
}

fn bits(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn norm(v: [f64; 3]) -> f64 {
    (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt()
}

fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

// Independent real-arithmetic normalized-Euler oracle. A constant world
// angular velocity gives a normalized quaternion increment whose actual
// rotation angle is 2 atan(|omega| * substep / 2). Use an accumulated
// f64 Rodrigues rotation of the authored basis instead of the solver's
// f32 quaternion recurrence. The tolerance permits integration roundoff,
// not any change to the prescribed script (checked separately by bits).
fn expected_basis(mode: Mode, step: usize, initial_axis: [f64; 3]) -> [f64; 3] {
    let w = mode.script().to_array().map(f64::from);
    let speed = norm(w);
    if mode == Mode::Frozen || speed == 0.0 {
        return initial_axis;
    }
    let parts = mode.substeps();
    let part = f64::from(DT) / parts as f64;
    let angle = 2.0 * (speed * part * 0.5).atan() * (step * parts) as f64;
    let (s, c) = angle.sin_cos();
    let axis = w.map(|x| x / speed);
    let perpendicular = cross(axis, initial_axis);
    let parallel = dot(axis, initial_axis);
    core::array::from_fn(|i| {
        initial_axis[i] * c + perpendicular[i] * s + axis[i] * parallel * (1.0 - c)
    })
}

fn pose_error(q: Quat, mode: Mode, step: usize) -> f64 {
    // INITIAL=(.5,.5,.5,.5) is exactly the cyclic basis X→Y→Z→X.
    [Vec3::X, Vec3::Y, Vec3::Z]
        .into_iter()
        .zip([[0., 1., 0.], [0., 0., 1.], [1., 0., 0.]])
        .map(|(axis, initial)| {
            let actual = q
                .rotate_vec3(axis)
                .expect("finite unit rotation")
                .to_array()
                .map(f64::from);
            let expected = expected_basis(mode, step, initial);
            norm(core::array::from_fn(|i| actual[i] - expected[i]))
        })
        .fold(0.0, f64::max)
}

fn add_pair(
    world: &mut PhysicsWorld,
    driver: RigidBody,
    load: RigidBody,
    reverse: bool,
) -> (BodyId, BodyId) {
    if reverse {
        let load = world.add_body(load);
        let driver = world.add_body(driver);
        (driver, load)
    } else {
        (world.add_body(driver), world.add_body(load))
    }
}

#[test]
fn prescribed_angular_script_is_immutable_at_zero_response_joint_endpoints() {
    let mut failures = Vec::new();
    let mut rows = 0;
    for mode in [
        Mode::Ball,
        Mode::Distance,
        Mode::Unjoined,
        Mode::Frozen,
        Mode::Zero,
    ] {
        for reverse in [false, true] {
            for swapped in [false, true] {
                if mode == Mode::Unjoined && swapped {
                    continue;
                }
                let mut world = PhysicsWorld::new(Vec3::ZERO);
                world.sleep_enabled = false;
                let mut driver = RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(0.25));
                driver.rotation = INITIAL;
                driver.angular_velocity = mode.script();
                if mode == Mode::Frozen {
                    driver = driver.with_kinematic(false);
                }
                let mut load = RigidBody::try_dynamic(
                    mode.center(),
                    ColliderShape::Sphere { radius: 0.125 },
                    1.,
                )
                .expect("checked solid");
                load.linear_damping = 0.;
                load.angular_damping = 0.;
                let (driver_id, load_id) = add_pair(&mut world, driver, load, reverse);
                let (a, b) = if swapped {
                    (load_id, driver_id)
                } else {
                    (driver_id, load_id)
                };
                let joint = match mode {
                    Mode::Distance => {
                        let (pa, pb) = if swapped {
                            (mode.center(), Vec3::ZERO)
                        } else {
                            (Vec3::ZERO, mode.center())
                        };
                        Some(
                            world
                                .join_distance(a, b, pa, pb)
                                .expect("positive centered distance"),
                        )
                    }
                    Mode::Unjoined => None,
                    _ => Some(world.join_ball(a, b, Vec3::ZERO).expect("centered ball")),
                };
                let initial_bits = bits(mode.script());
                let mut first_drift = 0;
                let mut drift_steps = 0;
                let mut max_script_error = 0.0_f64;
                let mut max_pose_error = 0.0_f64;
                for step in 1..=STEPS {
                    world.step(DT);
                    let d = world.body(driver_id).expect("driver exists");
                    let l = world.body(load_id).expect("load exists");
                    // Guard the geometry, solver role and unrelated exact
                    // load behavior independently of the candidate invariant.
                    assert_eq!(d.inv_mass, 0.);
                    assert_eq!(d.inv_inertia_local, Vec3::ZERO);
                    assert_eq!(d.is_kinematic, mode != Mode::Frozen);
                    assert!(!d.is_sensor && !d.is_sleeping);
                    assert_eq!(d.position, Vec3::ZERO);
                    assert_eq!(d.velocity, Vec3::ZERO);
                    assert!(d.angular_velocity.is_finite());
                    assert!((d.rotation.dot(d.rotation) - 1.).abs() < 1.0e-5);
                    assert_eq!(d.force, Vec3::ZERO);
                    assert_eq!(d.torque, Vec3::ZERO);
                    assert_eq!(l.position, mode.center());
                    assert_eq!(l.velocity, Vec3::ZERO);
                    assert_eq!(l.angular_velocity, Vec3::ZERO);
                    assert_eq!(l.rotation, Quat::IDENTITY);
                    assert_eq!(l.inv_mass, load.inv_mass);
                    assert_eq!(l.inv_inertia_local, load.inv_inertia_local);
                    assert!(!l.is_sleeping && !l.is_sensor && !l.is_kinematic);
                    assert!(world.last_contacts().is_empty());
                    assert!(world.trigger_overlaps().is_empty());
                    if let Some(id) = joint {
                        let current = world.joint(id).expect("held joint exists");
                        assert_eq!((current.body_a, current.body_b), (a, b));
                    }
                    if bits(d.angular_velocity) != initial_bits {
                        if first_drift == 0 {
                            first_drift = step;
                        }
                        drift_steps += 1;
                    }
                    let actual = d.angular_velocity.to_array().map(f64::from);
                    let expected = mode.script().to_array().map(f64::from);
                    max_script_error = max_script_error
                        .max(norm(core::array::from_fn(|i| actual[i] - expected[i])));
                    if [1, 8, 64, 300, STEPS].contains(&step) {
                        max_pose_error = max_pose_error.max(pose_error(d.rotation, mode, step));
                    }
                }
                let d = world.body(driver_id).unwrap();
                let actual_bits = bits(d.angular_velocity);
                let okay = first_drift == 0 && max_pose_error < POSE_TOL;
                println!(
                    "R47_JOINT_SCRIPT_ROW mode={} reverse={} swapped={} steps={} checkpoints=5 first_drift={} drift_steps={} script_error={:.12e} pose_error={:.12e} initial_bits={:08x},{:08x},{:08x} actual_bits={:08x},{:08x},{:08x} guard=valid agrees={okay}",
                    mode.name(),
                    u8::from(reverse),
                    u8::from(swapped),
                    STEPS,
                    first_drift,
                    drift_steps,
                    max_script_error,
                    max_pose_error,
                    initial_bits[0],
                    initial_bits[1],
                    initial_bits[2],
                    actual_bits[0],
                    actual_bits[1],
                    actual_bits[2]
                );
                rows += 1;
                if !okay {
                    failures.push((
                        mode.name(),
                        reverse,
                        swapped,
                        first_drift,
                        max_script_error,
                        max_pose_error,
                    ));
                }
            }
        }
    }
    assert_eq!(rows, 18);
    println!(
        "R47_JOINT_SCRIPT_COMPLETE rows={rows} failures={}",
        failures.len()
    );
    assert!(
        failures.is_empty(),
        "zero-response kinematic angular script changed: {failures:?}"
    );
}
