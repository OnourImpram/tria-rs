//! Guarded freeze of a previously kinematic body's stored motion.
//!
//! A cleared kinematic flag keeps scripted fields but stops pose advance.
//! Contact/constraint motion must agree with a stationary cleared-script
//! control, not with the genuinely moving (including re-enabled) body.

use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, JointKind, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 64.0;
const RADIUS: f32 = 0.25;
const TOL: f32 = 2e-5;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Script {
    Linear,
    Angular,
    Tangent,
}

impl Script {
    fn label(self) -> &'static str {
        match self {
            Self::Linear => "linear",
            Self::Angular => "angular",
            Self::Tangent => "tangent",
        }
    }

    fn motion(self) -> [Vec3; 2] {
        match self {
            Self::Linear | Self::Tangent => [Vec3::X * 2.0, Vec3::ZERO],
            Self::Angular => [Vec3::ZERO, -Vec3::Z * 4.0],
        }
    }

    fn center(self) -> Vec3 {
        match self {
            Self::Linear | Self::Angular => Vec3::new(0.6875, 0.25, 0.0),
            Self::Tangent => Vec3::Y * 0.6875,
        }
    }

    fn gravity(self) -> Vec3 {
        if self == Self::Tangent {
            -Vec3::Y * 8.0
        } else {
            Vec3::ZERO
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode {
    Clear,
    Frozen,
    Drive,
}

impl Mode {
    fn label(self) -> &'static str {
        match self {
            Self::Clear => "clear",
            Self::Frozen => "frozen",
            Self::Drive => "drive",
        }
    }
}

const MODES: [Mode; 3] = [Mode::Clear, Mode::Frozen, Mode::Drive];

fn near(a: Vec3, b: Vec3) -> bool {
    a.is_finite() && b.is_finite() && (a - b).length() <= TOL
}

fn sphere(position: Vec3, friction: f32) -> RigidBody {
    let mut body = RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: RADIUS }, 1.0)
        .expect("checked sphere");
    body.material.restitution = 0.0;
    body.material.friction = friction;
    body.linear_damping = 0.0;
    body.angular_damping = 0.0;
    body
}

fn platform(script: Script, mode: Mode) -> RigidBody {
    let mut original = RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(0.5));
    let [v, w] = script.motion();
    original.velocity = v;
    original.angular_velocity = w;
    original.material.restitution = 0.0;
    original.material.friction = if script == Script::Tangent { 1.0 } else { 0.0 };
    let mut fixed = original.with_kinematic(false);
    assert!(!fixed.is_kinematic);
    assert_eq!(fixed.inv_mass, 0.0);
    assert_eq!(fixed.inv_inertia_local, Vec3::ZERO);
    assert_eq!(fixed.position, original.position);
    assert_eq!(fixed.rotation, original.rotation);
    assert_eq!(fixed.velocity, v, "freeze must retain stored linear script");
    assert_eq!(fixed.angular_velocity, w, "freeze must retain stored angular script");
    match mode {
        Mode::Clear => {
            fixed.velocity = Vec3::ZERO;
            fixed.angular_velocity = Vec3::ZERO;
            fixed
        }
        Mode::Frozen => fixed,
        Mode::Drive => {
            let driven = fixed.with_kinematic(true);
            assert_eq!(driven, original, "re-enable must retain the original script");
            driven
        }
    }
}

fn add_pair(world: &mut PhysicsWorld, a: RigidBody, b: RigidBody, reverse: bool) -> [BodyId; 2] {
    if reverse {
        let b = world.add_body(b);
        let a = world.add_body(a);
        [a, b]
    } else {
        [world.add_body(a), world.add_body(b)]
    }
}

fn guard_platform(
    actual: &RigidBody,
    initial: RigidBody,
    position: Vec3,
    rotation: Quat,
    label: &str,
) {
    assert_eq!(actual.is_kinematic, initial.is_kinematic, "{label}: role");
    assert_eq!(actual.is_sensor, initial.is_sensor, "{label}: sensor role");
    assert_eq!(actual.inv_mass, 0.0, "{label}: immovable mass");
    assert_eq!(actual.inv_inertia_local, Vec3::ZERO, "{label}: immovable inertia");
    assert_eq!(actual.position, position, "{label}: platform position");
    assert_eq!(actual.rotation, rotation, "{label}: platform rotation");
    assert_eq!(actual.velocity, initial.velocity, "{label}: stored linear script");
    assert_eq!(
        actual.angular_velocity, initial.angular_velocity,
        "{label}: stored angular script"
    );
}

fn guard_load(actual: &RigidBody, initial: RigidBody, label: &str) {
    assert!(actual.position.is_finite(), "{label}: finite position");
    assert!(actual.velocity.is_finite(), "{label}: finite velocity");
    assert!(actual.angular_velocity.is_finite(), "{label}: finite angular velocity");
    assert!(actual.rotation.try_normalize().is_some(), "{label}: finite rotation");
    assert_eq!(actual.inv_mass, initial.inv_mass, "{label}: load mass");
    assert_eq!(actual.inv_inertia_local, initial.inv_inertia_local);
    assert!(!actual.is_sleeping && !actual.is_kinematic && !actual.is_sensor);
    assert_eq!(actual.force, Vec3::ZERO);
    assert_eq!(actual.torque, Vec3::ZERO);
}

struct ContactOracle {
    normal: Vec3,
    point: Vec3,
    penetration: f32,
    load_position: Vec3,
    script_velocity: Vec3,
    script_spin: Vec3,
    platform_position: Vec3,
    platform_rotation: Quat,
}

fn contact_oracle(script: Script, mode: Mode) -> ContactOracle {
    // The first integration pass advances the load only from gravity.
    // Friction fixture: vy=-.125, pre-contact y=.685546875, exact top-face
    // penetration .064453125. Other rows have no pre-contact load motion.
    let center = script.center() + script.gravity() * DT * DT;
    let driving = mode == Mode::Drive;
    let platform_position = if driving && script != Script::Angular {
        Vec3::X * (2.0 * DT)
    } else {
        Vec3::ZERO
    };
    let platform_rotation = if driving && script == Script::Angular {
        Quat::new(1.0, 0.0, 0.0, -2.0 * DT)
            .try_normalize()
            .unwrap()
    } else {
        Quat::IDENTITY
    };

    let (normal, point, penetration, script_velocity, script_spin) = match script {
        Script::Linear => {
            let face = 0.5 + platform_position.x;
            (
                Vec3::X,
                Vec3::new(face, center.y, 0.0),
                RADIUS - (center.x - face),
                Vec3::X * 2.0,
                Vec3::ZERO,
            )
        }
        Script::Angular if driving => {
            // Independently project the represented center into the
            // rotated XY rectangle using normalized f64 quaternion values.
            // The closest feature is the interior of its +X face.
            let w = f64::from(platform_rotation.w);
            let z = f64::from(platform_rotation.z);
            let norm = w.hypot(z);
            let (w, z) = (w / norm, z / norm);
            let c = 1.0 - 2.0 * z * z;
            let s = 2.0 * w * z;
            let (x, y) = (f64::from(center.x), f64::from(center.y));
            let local_x = c * x + s * y;
            let local_y = -s * x + c * y;
            assert!(local_x > 0.5 && local_x < 0.75 && local_y.abs() < 0.5);
            let n = Vec3::new(c as f32, s as f32, 0.0);
            let point = Vec3::new(
                (0.5 * c - local_y * s) as f32,
                (0.5 * s + local_y * c) as f32,
                0.0,
            );
            (
                n,
                point,
                (0.75 - local_x) as f32,
                n * (4.0 * local_y) as f32,
                Vec3::ZERO,
            )
        }
        Script::Angular => (
            Vec3::X,
            Vec3::new(0.5, center.y, 0.0),
            0.0625,
            // omega x (.5,.25,0)=(1,-2,0); friction is zero.
            Vec3::X,
            Vec3::ZERO,
        ),
        Script::Tangent => {
            let penetration = RADIUS - (center.y - 0.5);
            let normal_impulse = 8.0 * DT; // mass1, vy=-.125, restitution0
            let arm = RADIUS - penetration;
            let moment = 0.4 * RADIUS * RADIUS;
            let tangent_mass = 1.0 + arm * arm / moment;
            assert!(2.0 / tangent_mass > normal_impulse, "sliding Coulomb row");
            // mu=1, circular friction saturates at .125. Applying that
            // +X impulse below the sphere center spins it about +Z.
            (
                Vec3::Y,
                Vec3::new(center.x, 0.5, 0.0),
                penetration,
                Vec3::X * normal_impulse,
                Vec3::Z * (normal_impulse * arm / moment),
            )
        }
    };
    let depth = (penetration - 0.005).max(0.0) * 0.2;
    ContactOracle {
        normal,
        point,
        penetration,
        load_position: center + normal * depth,
        script_velocity,
        script_spin,
        platform_position,
        platform_rotation,
    }
}

fn classify_motion(
    mode: Mode,
    actual: [Vec3; 2],
    expected_script: [Vec3; 2],
    exact_script: bool,
    label: &str,
) -> &'static str {
    let matches_script = if exact_script {
        actual == expected_script
    } else {
        near(actual[0], expected_script[0]) && near(actual[1], expected_script[1])
    };
    assert!(expected_script[0].length() > 0.05, "{label}: nontrivial script");
    match mode {
        Mode::Clear => {
            assert_eq!(actual, [Vec3::ZERO; 2], "{label}: stationary control");
            "control"
        }
        Mode::Drive => {
            assert!(matches_script, "{label}: moving control {actual:?}");
            "control"
        }
        Mode::Frozen if actual == [Vec3::ZERO; 2] => "corrected",
        Mode::Frozen => {
            assert!(matches_script, "{label}: unexpected response {actual:?}");
            "phantom"
        }
    }
}

fn contact_case(script: Script, mode: Mode, reverse: bool) -> Option<String> {
    let label = format!("contact/{}/{}/{reverse}", script.label(), mode.label());
    let mut world = PhysicsWorld::new(script.gravity());
    world.sleep_enabled = false;
    let initial_platform = platform(script, mode);
    let initial_load = sphere(script.center(), initial_platform.material.friction);
    let ids = add_pair(&mut world, initial_platform, initial_load, reverse);
    let expected = contact_oracle(script, mode);
    world.step(DT);
    let deck = world.body(ids[0]).unwrap();
    let load = world.body(ids[1]).unwrap();
    guard_platform(
        deck,
        initial_platform,
        expected.platform_position,
        expected.platform_rotation,
        &label,
    );
    guard_load(load, initial_load, &label);
    assert_eq!(load.rotation, initial_load.rotation, "{label}: precontact integration");
    assert_eq!(world.last_contacts().len(), 1, "{label}: single contact");
    assert!(world.trigger_overlaps().is_empty(), "{label}: no trigger");
    let c = world.last_contacts()[0];
    let normal = if [c.body_a, c.body_b] == ids {
        c.normal
    } else {
        assert_eq!([c.body_b, c.body_a], ids, "{label}: contact IDs");
        -c.normal
    };
    let rotated = script == Script::Angular && mode == Mode::Drive;
    if rotated {
        assert!(near(normal, expected.normal), "{label}: normal {normal:?}");
        assert!(
            near(c.point, expected.point),
            "{label}: contact point {:?}",
            c.point
        );
        assert!(
            (c.penetration - expected.penetration).abs() <= TOL,
            "{label}: penetration {} vs {}",
            c.penetration,
            expected.penetration
        );
        assert!(
            near(load.position, expected.load_position),
            "{label}: position {:?} vs {:?}",
            load.position,
            expected.load_position
        );
    } else {
        assert_eq!(normal, expected.normal, "{label}: exact normal");
        assert_eq!(c.point, expected.point, "{label}: exact point");
        assert_eq!(c.penetration, expected.penetration, "{label}: exact penetration");
        assert_eq!(load.position, expected.load_position, "{label}: exact position");
    }
    let actual = [load.velocity, load.angular_velocity];
    let observed = classify_motion(
        mode,
        actual,
        [expected.script_velocity, expected.script_spin],
        !rotated && script != Script::Tangent,
        &label,
    );
    println!(
        "R35_CONTACT case={} mode={} reverse={reverse} observed={observed} contacts=1 triggers=0 penetration={:?} normal={:?} point={:?} platform_position={:?} platform_velocity={:?} platform_omega={:?} load_position={:?} load_velocity={:?} load_omega={:?} script_velocity={:?} script_omega={:?}",
        script.label(), mode.label(), c.penetration, normal.to_array(), c.point.to_array(),
        deck.position.to_array(), deck.velocity.to_array(), deck.angular_velocity.to_array(),
        load.position.to_array(), load.velocity.to_array(), load.angular_velocity.to_array(),
        expected.script_velocity.to_array(), expected.script_spin.to_array(),
    );
    (observed == "phantom").then_some(label)
}

fn negative_contact(sensor: bool, reverse: bool) {
    let name = if sensor { "sensor" } else { "miss" };
    let label = format!("{name}/{reverse}");
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let initial_platform = platform(Script::Linear, Mode::Frozen).with_sensor(sensor);
    let center = if sensor {
        Script::Linear.center()
    } else {
        Vec3::X * 1.5
    };
    let initial_load = sphere(center, 0.0);
    let ids = add_pair(&mut world, initial_platform, initial_load, reverse);
    world.step(DT);
    let deck = world.body(ids[0]).unwrap();
    let load = world.body(ids[1]).unwrap();
    guard_platform(deck, initial_platform, Vec3::ZERO, Quat::IDENTITY, &label);
    guard_load(load, initial_load, &label);
    assert_eq!(load.position, center, "{label}: no positional response");
    assert_eq!(load.velocity, Vec3::ZERO, "{label}: no linear response");
    assert_eq!(load.angular_velocity, Vec3::ZERO, "{label}: no angular response");
    assert!(world.last_contacts().is_empty(), "{label}: no solid contact");
    if sensor {
        let pair = (ids[0].min(ids[1]), ids[0].max(ids[1]));
        assert_eq!(world.trigger_overlaps(), &[pair], "{label}: one trigger");
    } else {
        assert!(world.trigger_overlaps().is_empty(), "{label}: no trigger");
    }
    println!(
        "R35_NEG mode={name} reverse={reverse} contacts=0 triggers={} load_position={:?} load_velocity={:?} load_omega={:?} platform_velocity={:?}",
        world.trigger_overlaps().len(),
        load.position.to_array(),
        load.velocity.to_array(),
        load.angular_velocity.to_array(),
        deck.velocity.to_array(),
    );
}

fn joint_case(mode: Mode, reverse: bool, swapped: bool) -> Option<String> {
    let label = format!("joint/{}/{reverse}/{swapped}", mode.label());
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let initial_platform = platform(Script::Linear, mode);
    let initial_load = sphere(Vec3::X, 0.0);
    let ids = add_pair(&mut world, initial_platform, initial_load, reverse);
    let joint_ids = if swapped { [ids[1], ids[0]] } else { ids };
    let id = world.join_ball(joint_ids[0], joint_ids[1], Vec3::X).unwrap();
    let joint = *world.joint(id).unwrap();
    assert_eq!([joint.body_a, joint.body_b], joint_ids);
    let expected_anchors = if swapped {
        [Vec3::ZERO, Vec3::X]
    } else {
        [Vec3::X, Vec3::ZERO]
    };
    assert_eq!(
        joint.kind,
        JointKind::Ball {
            anchor_a: expected_anchors[0],
            anchor_b: expected_anchors[1],
        },
        "{label}: explicit COM anchor"
    );

    world.step(DT);
    let deck = world.body(ids[0]).unwrap();
    let load = world.body(ids[1]).unwrap();
    let expected_platform = if mode == Mode::Drive {
        Vec3::X * (2.0 * DT)
    } else {
        Vec3::ZERO
    };
    guard_platform(deck, initial_platform, expected_platform, Quat::IDENTITY, &label);
    guard_load(load, initial_load, &label);
    assert_eq!(load.rotation, Quat::IDENTITY, "{label}: no angular constraint drive");
    assert!(world.last_contacts().is_empty(), "{label}: held pair excluded");
    assert!(world.trigger_overlaps().is_empty(), "{label}: no trigger");
    assert_eq!(*world.joint(id).unwrap(), joint, "{label}: same joint");
    let gap = load.position - (deck.position + Vec3::X);
    assert_eq!(gap, Vec3::ZERO, "{label}: exact anchor gap");
    assert_eq!(load.position, expected_platform + Vec3::X, "{label}: exact joint pose");
    let observed = classify_motion(
        mode,
        [load.velocity, load.angular_velocity],
        [Vec3::X * 2.0, Vec3::ZERO],
        true,
        &label,
    );
    println!(
        "R35_JOINT mode={} reverse={reverse} swapped={swapped} observed={observed} contacts=0 triggers=0 platform_position={:?} platform_velocity={:?} platform_omega={:?} load_position={:?} load_velocity={:?} load_omega={:?} gap={:?}",
        mode.label(), deck.position.to_array(), deck.velocity.to_array(),
        deck.angular_velocity.to_array(), load.position.to_array(),
        load.velocity.to_array(), load.angular_velocity.to_array(), gap.to_array(),
    );
    (observed == "phantom").then_some(label)
}

#[test]
fn frozen_kinematic_scripts_do_not_drive_fixed_contacts_or_ball_joints() {
    let mut faults = Vec::new();
    for script in [Script::Linear, Script::Angular, Script::Tangent] {
        for reverse in [false, true] {
            for mode in MODES {
                faults.extend(contact_case(script, mode, reverse));
            }
        }
    }
    for sensor in [false, true] {
        for reverse in [false, true] {
            negative_contact(sensor, reverse);
        }
    }
    for reverse in [false, true] {
        for swapped in [false, true] {
            for mode in MODES {
                faults.extend(joint_case(mode, reverse, swapped));
            }
        }
    }
    println!("R35_FROZEN_COMPLETE contact_rows=18 joint_rows=12 negatives=4 controls=24 candidates=10 faults={faults:?}");
    assert!(
        faults.is_empty(),
        "R35 guarded frozen kinematic phantom motion: {faults:?}"
    );
}
