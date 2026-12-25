//! Guarded unit-scale positive-distance joint at exact coincident anchors.
//!
//! Distinct finite body centers give an ordinary movable separation
//! direction when the world anchor gap has collapsed to zero. The test
//! does not prescribe recovery for arbitrary underdetermined frames.

use tria_math::{Quat, Vec3};
use tria_physics::{
    BodyId, ColliderShape, Joint, JointError, JointId, JointKind, PhysicsWorld, RigidBody,
};

const DT: f32 = 1.0 / 64.0;
const LENGTH: f32 = 0.75;
const RADIUS: f32 = 0.0625;
const TINY: f32 = 3.0 / 1_048_576.0;
const STEPS: usize = 64;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Case {
    CollapsedDirect,
    CollapsedReset,
    PositiveGap,
    CrossedGap,
    TinyCrossedGap,
    AmbiguousCenters,
    FixedPair,
}

const CASES: [Case; 7] = [
    Case::CollapsedDirect,
    Case::CollapsedReset,
    Case::PositiveGap,
    Case::CrossedGap,
    Case::TinyCrossedGap,
    Case::AmbiguousCenters,
    Case::FixedPair,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::CollapsedDirect => "collapsed_direct",
            Self::CollapsedReset => "collapsed_reset",
            Self::PositiveGap => "positive_gap",
            Self::CrossedGap => "crossed_gap",
            Self::TinyCrossedGap => "tiny_crossed_gap",
            Self::AmbiguousCenters => "ambiguous_centers",
            Self::FixedPair => "fixed_pair",
        }
    }

    fn candidate(self) -> bool {
        matches!(self, Self::CollapsedDirect | Self::CollapsedReset)
    }

    fn gap(self) -> f32 {
        match self {
            Self::PositiveGap => 0.375,
            Self::CrossedGap => -0.375,
            Self::TinyCrossedGap => -TINY,
            _ => 0.0,
        }
    }

    fn unchanged_boundary(self) -> bool {
        matches!(self, Self::FixedPair | Self::AmbiguousCenters)
    }

    fn centers(self, origin: Vec3, direction: Vec3, gap: f32) -> [Vec3; 2] {
        if self == Self::AmbiguousCenters {
            [origin; 2]
        } else {
            [origin - direction * 0.5, origin + direction * (0.5 + gap)]
        }
    }

    fn local_anchors(self, direction: Vec3) -> [Vec3; 2] {
        if self == Self::AmbiguousCenters {
            [Vec3::ZERO; 2]
        } else {
            [direction * 0.5, -direction * 0.5]
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode {
    FixedA,
    Equal,
    Unequal,
    BothFixed,
}

const MODES: [Mode; 4] = [Mode::FixedA, Mode::Equal, Mode::Unequal, Mode::BothFixed];

impl Mode {
    fn label(self) -> &'static str {
        match self {
            Self::FixedA => "fixed_a",
            Self::Equal => "equal",
            Self::Unequal => "unequal",
            Self::BothFixed => "both_fixed",
        }
    }

    fn masses(self) -> [f32; 2] {
        match self {
            Self::FixedA => [0.0, 1.0],
            Self::Equal => [1.0, 1.0],
            Self::Unequal => [1.0, 2.0],
            Self::BothFixed => [0.0, 0.0],
        }
    }

    fn inverse(self) -> [f64; 2] {
        self.masses().map(|mass| {
            if mass > 0.0 {
                1.0 / f64::from(mass)
            } else {
                0.0
            }
        })
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Placement {
    OriginX,
    TranslatedNegativeY,
}

const PLACEMENTS: [Placement; 2] = [Placement::OriginX, Placement::TranslatedNegativeY];

impl Placement {
    fn label(self) -> &'static str {
        match self {
            Self::OriginX => "origin_x",
            Self::TranslatedNegativeY => "translated_neg_y",
        }
    }

    fn frame(self) -> (Vec3, Vec3) {
        match self {
            Self::OriginX => (Vec3::ZERO, Vec3::X),
            Self::TranslatedNegativeY => (Vec3::new(3.0, -2.0, 1.0), -Vec3::Y),
        }
    }
}

fn body(position: Vec3, mass: f32) -> RigidBody {
    let mut b = RigidBody::try_dynamic(position, ColliderShape::Sphere { radius: RADIUS }, mass)
        .expect("ordinary finite primitive");
    b.linear_damping = 0.0;
    b.angular_damping = 0.0;
    b.material.friction = 0.0;
    b.material.restitution = 0.0;
    assert_eq!(b.rotation, Quat::IDENTITY);
    assert_eq!(b.velocity, Vec3::ZERO);
    assert_eq!(b.angular_velocity, Vec3::ZERO);
    assert!(!b.is_sleeping && !b.is_kinematic && !b.is_sensor);
    b
}

fn bodies(world: &PhysicsWorld, ids: [BodyId; 2]) -> [RigidBody; 2] {
    ids.map(|id| *world.body(id).unwrap())
}

fn positions(bodies: [RigidBody; 2]) -> [Vec3; 2] {
    bodies.map(|b| b.position)
}

fn arrays(v: [Vec3; 2]) -> [[f32; 3]; 2] {
    v.map(Vec3::to_array)
}

fn anchors(b: [RigidBody; 2], local: [Vec3; 2]) -> [Vec3; 2] {
    [0, 1].map(|i| b[i].position + b[i].rotation.rotate_vec3(local[i]).unwrap())
}

fn gap(anchors: [Vec3; 2]) -> Vec3 {
    anchors[1] - anchors[0]
}

fn explicit_joint(ids: [BodyId; 2], local: [Vec3; 2], swapped: bool) -> Joint {
    let [a, b] = if swapped { [1, 0] } else { [0, 1] };
    Joint {
        body_a: ids[a],
        body_b: ids[b],
        kind: JointKind::Distance {
            anchor_a: local[a],
            anchor_b: local[b],
            length: LENGTH,
        },
    }
}

fn rejected_frames(world: &mut PhysicsWorld, ids: [BodyId; 2], origin: Vec3, local: [Vec3; 2]) {
    let before = bodies(world, ids);
    assert_eq!(
        world.join_distance(ids[0], ids[1], origin, origin),
        Err(JointError::InvalidFrame)
    );
    for (anchor_a, anchor_b, length) in [
        (local[0], local[1], 0.0),
        (local[0], local[1], f32::NAN),
        (local[0], local[1], f32::INFINITY),
        (Vec3::new(f32::NAN, 0.0, 0.0), local[1], LENGTH),
        (local[0], Vec3::new(0.0, f32::INFINITY, 0.0), LENGTH),
    ] {
        assert_eq!(
            world.add_joint(Joint {
                body_a: ids[0],
                body_b: ids[1],
                kind: JointKind::Distance {
                    anchor_a,
                    anchor_b,
                    length
                },
            }),
            Err(JointError::InvalidFrame)
        );
    }
    assert_eq!(bodies(world, ids), before);
    assert!(world.joint(JointId(0)).is_none());
}

fn exact_target(
    initial: [Vec3; 2],
    inverse: [f64; 2],
    direction: Vec3,
    g: f32,
    unchanged_boundary: bool,
) -> [Vec3; 2] {
    if unchanged_boundary {
        // Fixed-pair and coincident-center direction ambiguity are
        // compatibility boundaries, not a claim of a solvable frame.
        return initial;
    }
    let signed = if g < 0.0 { -LENGTH } else { LENGTH };
    let change = f64::from(signed) - f64::from(g);
    let sum = inverse[0] + inverse[1];
    assert!(sum > 0.0 && sum.is_finite());
    // Independent represented-coordinate solution: both anchor arms
    // are parallel to the center direction, hence no rotational lever.
    [0, 1].map(|i| {
        let sign = if i == 0 { -1.0 } else { 1.0 };
        let share = sign * change * inverse[i] / sum;
        let p = initial[i].to_array();
        let d = direction.to_array();
        Vec3::from_array(core::array::from_fn(|k| {
            let expected = f64::from(p[k]) + share * f64::from(d[k]);
            let narrowed = expected as f32;
            assert_eq!(f64::from(narrowed), expected, "binary representable oracle");
            narrowed
        }))
    })
}

fn center_of_mass_moment(mode: Mode, p: [Vec3; 2]) -> Option<[f64; 3]> {
    let masses = mode.masses();
    if masses[0] == 0.0 || masses[1] == 0.0 {
        return None;
    }
    let [a, b] = arrays(p);
    Some(core::array::from_fn(|i| {
        f64::from(masses[0]) * f64::from(a[i]) + f64::from(masses[1]) * f64::from(b[i])
    }))
}

struct Reference {
    ids: [BodyId; 2],
    joint_id: JointId,
    joint: Joint,
    initial: [RigidBody; 2],
    unrelated: (BodyId, RigidBody),
}

impl Reference {
    fn check(&self, world: &PhysicsWorld, target: [Vec3; 2], label: &str) {
        assert_eq!(world.bodies().len(), 3);
        assert_eq!(world.joint(self.joint_id), Some(&self.joint));
        assert!(world.joint(JointId(1)).is_none());
        assert!(
            world.last_contacts().is_empty(),
            "{label}: no joined pair collision"
        );
        assert!(world.trigger_overlaps().is_empty());
        assert_eq!(*world.body(self.unrelated.0).unwrap(), self.unrelated.1);
        let actual = bodies(world, self.ids);
        for i in 0..2 {
            assert!(actual[i].position.is_finite());
            let mut expected = self.initial[i];
            expected.position = target[i];
            // The positional solution must not inject momentum, rotate
            // a collinear arm, change material/mass, wake unrelated
            // bodies, or alter any other part of this finite free state.
            assert_eq!(actual[i], expected, "{label}: body role {i}");
            assert_eq!(actual[i].velocity, Vec3::ZERO);
            assert_eq!(actual[i].angular_velocity, Vec3::ZERO);
            assert_eq!(actual[i].rotation, Quat::IDENTITY);
            assert_eq!(actual[i].force, Vec3::ZERO);
            assert_eq!(actual[i].torque, Vec3::ZERO);
        }
    }
}

fn run_case(
    case: Case,
    mode: Mode,
    placement: Placement,
    reverse: bool,
    swapped: bool,
) -> Option<String> {
    let label = format!(
        "{}/{}/{}/{reverse}/{swapped}",
        case.label(),
        mode.label(),
        placement.label()
    );
    let (origin, direction) = placement.frame();
    let local = case.local_anchors(direction);
    let initial_positions = case.centers(origin, direction, case.gap());
    let new_positions = if case == Case::CollapsedReset {
        case.centers(origin, direction, LENGTH)
    } else {
        initial_positions
    };
    let expected_target = exact_target(
        initial_positions,
        mode.inverse(),
        direction,
        case.gap(),
        case.unchanged_boundary(),
    );
    let [a, b] = [0, 1].map(|i| body(new_positions[i], mode.masses()[i]));
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let ids = if reverse {
        let ib = world.add_body(b);
        [world.add_body(a), ib]
    } else {
        [world.add_body(a), world.add_body(b)]
    };
    let unrelated = body(origin + Vec3::Z * 8.0, 1.0);
    let unrelated_id = world.add_body(unrelated);
    rejected_frames(&mut world, ids, origin, local);
    let joint = explicit_joint(ids, local, swapped);
    let jid = if case == Case::CollapsedReset {
        let at = anchors(bodies(&world, ids), local);
        assert_eq!(at, [origin, origin + direction * LENGTH]);
        assert_eq!(gap(at), direction * LENGTH);
        let [a, b] = if swapped { [1, 0] } else { [0, 1] };
        world
            .join_distance(ids[a], ids[b], at[a], at[b])
            .expect("valid prior rod")
    } else {
        world
            .add_joint(joint)
            .expect("accepted finite positive length")
    };
    assert_eq!(jid, JointId(0));
    assert_eq!(world.joint(jid), Some(&joint));
    if case == Case::CollapsedReset {
        let initial = bodies(&world, ids);
        let reference = Reference {
            ids,
            joint_id: jid,
            joint,
            initial,
            unrelated: (unrelated_id, unrelated),
        };
        for _ in 0..8 {
            world.step(DT);
            reference.check(&world, new_positions, &label);
        }
        let moved = world.body_mut(ids[1]).unwrap();
        moved.position = initial_positions[1];
        moved.wake(); // Public pose-edit responsibility, not a swept movement.
        assert_eq!(world.joint(jid), Some(&joint));
    }
    let initial = bodies(&world, ids);
    assert_eq!(
        positions(initial),
        initial_positions,
        "{label}: represented initial centers"
    );
    assert_eq!(initial.map(|b| f64::from(b.inv_mass)), mode.inverse());
    let start_anchors = anchors(initial, local);
    assert_eq!(start_anchors, [origin, origin + direction * case.gap()]);
    assert_eq!(gap(start_anchors), direction * case.gap());
    if case == Case::AmbiguousCenters {
        assert_eq!(initial_positions[0], initial_positions[1]);
        assert_eq!(local, [Vec3::ZERO; 2]);
    } else {
        assert!((initial_positions[1] - initial_positions[0]).dot(direction) > 0.5);
        assert_eq!(local, [direction * 0.5, -direction * 0.5]);
    }
    if case == Case::TinyCrossedGap {
        assert_eq!(gap(start_anchors).length(), TINY);
        const { assert!(TINY > 0.0 && TINY < 1e-5) };
    }
    let reference = Reference {
        ids,
        joint_id: jid,
        joint,
        initial,
        unrelated: (unrelated_id, unrelated),
    };
    reference.check(&world, initial_positions, &label);
    let moment = center_of_mass_moment(mode, initial_positions);
    world.step(DT);
    let first = bodies(&world, ids);
    let first_positions = positions(first);
    let first_anchors = anchors(first, local);
    let observed = if case.candidate() {
        assert_ne!(expected_target, initial_positions);
        if first_positions == expected_target {
            "restored"
        } else {
            assert_eq!(
                first_positions, initial_positions,
                "{label}: exact collapsed fault"
            );
            "collapsed"
        }
    } else {
        assert_eq!(
            first_positions, expected_target,
            "{label}: compatibility control"
        );
        "control"
    };
    let selected = if observed == "collapsed" {
        initial_positions
    } else {
        expected_target
    };
    let want_gap = if observed == "collapsed" || case.unchanged_boundary() {
        Vec3::ZERO
    } else {
        direction * if case.gap() < 0.0 { -LENGTH } else { LENGTH }
    };
    assert_eq!(gap(first_anchors), want_gap);
    reference.check(&world, selected, &label);
    assert_eq!(center_of_mass_moment(mode, selected), moment);
    for _ in 1..STEPS {
        world.step(DT);
        reference.check(&world, selected, &label);
        assert_eq!(gap(anchors(bodies(&world, ids), local)), want_gap);
    }
    let final_bodies = bodies(&world, ids);
    let final_positions = positions(final_bodies);
    let final_anchors = anchors(final_bodies, local);
    assert_eq!(final_positions, first_positions);
    assert_eq!(final_anchors, first_anchors);
    assert_eq!(center_of_mass_moment(mode, final_positions), moment);
    if !case.unchanged_boundary() && observed != "collapsed" {
        assert_eq!(gap(final_anchors).length(), LENGTH);
    } else {
        assert_eq!(gap(final_anchors).length(), 0.0);
    }
    println!(
        "R38_DISTANCE case={} mass={} placement={} reverse={reverse} swapped={swapped} observed={observed} steps={STEPS} admitted=true rejected_invalid=true unrelated=true contacts=0 triggers=0 target_length={LENGTH:?} inverse={:?} direction={:?} local={:?} initial_positions={:?} initial_anchors={:?} target_positions={:?} first_positions={:?} first_anchors={:?} final_positions={:?} final_anchors={:?} final_gap={:?} gap_length={:?} velocity={:?} omega={:?}",
        case.label(),
        mode.label(),
        placement.label(),
        mode.inverse(),
        direction.to_array(),
        arrays(local),
        arrays(initial_positions),
        arrays(start_anchors),
        arrays(expected_target),
        arrays(first_positions),
        arrays(first_anchors),
        arrays(final_positions),
        arrays(final_anchors),
        gap(final_anchors).to_array(),
        gap(final_anchors).length(),
        arrays(final_bodies.map(|b| b.velocity)),
        arrays(final_bodies.map(|b| b.angular_velocity)),
    );
    (observed == "collapsed").then_some(label)
}

#[test]
fn distance_joint_positive_length_recovers_coincident_distinct_centers() {
    let mut faults = Vec::new();
    for case in CASES {
        for mode in MODES {
            if (case == Case::FixedPair) != (mode == Mode::BothFixed) {
                continue;
            }
            for placement in PLACEMENTS {
                for reverse in [false, true] {
                    for swapped in [false, true] {
                        faults.extend(run_case(case, mode, placement, reverse, swapped));
                    }
                }
            }
        }
    }
    println!("R38_DISTANCE_COMPLETE rows=152 controls=104 candidates=48 faults={faults:?}");
    assert!(
        faults.is_empty(),
        "R38 guarded positive-distance joint remains collapsed with distinct centers: {faults:?}"
    );
}
