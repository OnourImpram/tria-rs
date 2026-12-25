//! Joints that hold two bodies together.
use tria_math::{Mat3, Vec3};

use crate::{BodyId, RigidBody, collision::unturned, orthonormal_basis, precision::Wide};

/// Unique identifier for a [`Joint`] in a [`crate::PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct JointId(pub usize);

/// What a [`Joint`] keeps. Anchors and axes are in the local space of their body.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum JointKind {
    /// Both anchors stay in one place, and the bodies turn freely around it.
    Ball {
        /// Anchor on the first body.
        anchor_a: Vec3,
        /// Anchor on the second body.
        anchor_b: Vec3,
    },
    /// Both anchors stay in one place and both axes parallel, like the hinge of a door.
    /// The constraint treats each axis as a line, not an oriented ray.
    Hinge {
        /// Anchor on the first body.
        anchor_a: Vec3,
        /// Anchor on the second body.
        anchor_b: Vec3,
        /// Axis on the first body.
        axis_a: Vec3,
        /// Axis on the second body.
        axis_b: Vec3,
    },
    /// The anchors keep their distance, as with a rigid rod between two ball joints.
    Distance {
        /// Anchor on the first body.
        anchor_a: Vec3,
        /// Anchor on the second body.
        anchor_b: Vec3,
        /// Distance between the anchors.
        length: f32,
    },
}

/// Holds two bodies together. Joined bodies do not collide with each other.
///
/// To stabilize a light body between much heavier joint-connected bodies,
/// the solver increases its effective mass when the intermediate-body
/// load-to-mass ratio exceeds about 100. Light-link chains can then swing
/// less freely than their physical mass would imply. This heuristic is not
/// a general stability guarantee for arbitrary chains or time steps. A
/// single-joint load is not subject to this mass-ratio heuristic, but still
/// requires finite, representable simulation state.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Joint {
    /// First body.
    pub body_a: BodyId,
    /// Second body.
    pub body_b: BodyId,
    /// What the joint keeps.
    pub kind: JointKind,
}

/// Why a [`Joint`] was not accepted.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum JointError {
    /// The world has no body with this ID.
    MissingBody(BodyId),
    /// Both ends are on the same body.
    SameBody,
    /// An anchor or axis is not finite, an axis has no direction, or a length is not positive.
    InvalidFrame,
}

impl std::fmt::Display for JointError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::MissingBody(id) => write!(f, "missing body {}", id.0),
            Self::SameBody => f.write_str("a joint needs two different bodies"),
            Self::InvalidFrame => f.write_str(
                "expected finite anchors, an axis with a direction and a positive length",
            ),
        }
    }
}

impl std::error::Error for JointError {}

impl Joint {
    pub(crate) fn validate(&self, bodies: usize) -> Result<(), JointError> {
        if let Some(id) = [self.body_a, self.body_b]
            .into_iter()
            .find(|id| id.0 >= bodies)
        {
            return Err(JointError::MissingBody(id));
        }
        if self.body_a == self.body_b {
            return Err(JointError::SameBody);
        }
        let (a, b) = self.kind.anchors();
        let shaped = match self.kind {
            JointKind::Ball { .. } => true,
            JointKind::Hinge { axis_a, axis_b, .. } => {
                axis_a.try_normalize().is_some() && axis_b.try_normalize().is_some()
            }
            JointKind::Distance { length, .. } => length.is_finite() && length > 0.0,
        };
        if a.is_finite() && b.is_finite() && shaped {
            Ok(())
        } else {
            Err(JointError::InvalidFrame)
        }
    }
}

impl JointKind {
    fn anchors(&self) -> (Vec3, Vec3) {
        match *self {
            Self::Ball { anchor_a, anchor_b }
            | Self::Hinge {
                anchor_a, anchor_b, ..
            }
            | Self::Distance {
                anchor_a, anchor_b, ..
            } => (anchor_a, anchor_b),
        }
    }
}

/// Smaller steps for joined bodies within one step of the world. Joints lose energy with the
/// square of the angle a body turns per step, and long chains stretch with it.
pub(crate) const SUBSTEPS: usize = 8;

/// How many times more mass a body may carry through its joints than it has. A light link
/// between heavy parts would swing faster than the steps can follow, so it answers its joints
/// and contacts as if it had this share of the load. What only hangs on one joint keeps its
/// mass, however light it is.
const MASS_RATIO: f32 = 100.0;

/// The same for the turning of a body between joints: how much more its anchors may give by
/// turning than by moving. Only a body far smaller than the way to its anchors is above it.
const TURN_RATIO: f32 = 200.0;

/// Largest turn in radians by which one correction of a joint moves a body. A small angle
/// moves an anchor straight, a large one swings it to another wrong place.
const MAX_TURN: f32 = 0.5;

/// Impulses of the last solution, a good first guess for the next one.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Impulse {
    /// Along the anchor row or rows.
    push: Vec3,
    /// Around the axis, for a hinge.
    twist: Vec3,
}

/// The share of its inverse mass and inverse inertia with which a body answers.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Ease {
    pub mass: f32,
    pub inertia: f32,
}

impl Ease {
    /// World-space inverse inertia with this share.
    pub fn inv_inertia(self, body: &RigidBody) -> Mat3 {
        let full = body.world_inv_inertia();
        let [x, y, z] = [0, 1, 2].map(|i| full.col(i) * self.inertia);
        Mat3::from_cols(x, y, z)
    }
}

/// The masses that pull at one body.
#[derive(Clone, Copy)]
struct Load {
    own: f32,
    /// The two joints with the heaviest body behind them. A fixed body is infinitely heavy.
    sides: [(f32, Option<usize>); 2],
    /// The heaviest body that moves.
    moving: f32,
}

impl Load {
    fn new(body: &RigidBody) -> Self {
        let own = 1.0 / body.inv_mass;
        Self {
            own,
            sides: [(0.0, None); 2],
            moving: if own.is_finite() { own } else { 0.0 },
        }
    }

    /// The heaviest and the heaviest moving body on this side of `joint`.
    fn behind(&self, joint: usize) -> [f32; 2] {
        let other = self.sides.iter().find(|side| side.1 != Some(joint));
        [
            other.map_or(self.own, |side| side.0.max(self.own)),
            self.moving,
        ]
    }

    /// Takes in what is behind `joint`. Returns whether that was new.
    fn add(&mut self, joint: usize, [mass, moving]: [f32; 2]) -> bool {
        let before = (self.sides, self.moving);
        self.moving = self.moving.max(moving);
        let through = Some(joint);
        let [first, second] = &mut self.sides;
        if first.1 == through {
            first.0 = first.0.max(mass);
        } else if mass > first.0 {
            (*first, *second) = ((mass, through), *first);
        } else if mass > second.0 {
            *second = (mass, through);
        }
        before != (self.sides, self.moving)
    }

    /// The mass that hangs on the rest through this body.
    fn carried(&self) -> f32 {
        self.sides[1].0.min(self.moving)
    }
}

/// How each body answers its joints. The same numbers hold for everything in a step, so that
/// one joint gives what the next one takes.
pub(crate) fn ease(bodies: &[RigidBody], joints: &[&Joint]) -> Vec<Ease> {
    let mut loads: Vec<Load> = bodies.iter().map(Load::new).collect();
    // Forward and back again passes the loads along a chain. Few other orders need more, and
    // a load that is not found leaves a body as it is.
    for _ in 0..8 {
        let mut news = false;
        for i in (0..joints.len()).chain((0..joints.len()).rev()) {
            let [a, b] = [joints[i].body_a.0, joints[i].body_b.0];
            let sides = [loads[a].behind(i), loads[b].behind(i)];
            news |= loads[b].add(i, sides[0]) | loads[a].add(i, sides[1]);
        }
        if !news {
            break;
        }
    }
    // The number of joints, and how far the anchors give by turning for the way they move.
    let mut turning = vec![(0_usize, 0.0_f32); bodies.len()];
    for joint in joints {
        let (on_a, on_b) = joint.kind.anchors();
        for (id, arm) in [(joint.body_a, on_a), (joint.body_b, on_b)] {
            let body = &bodies[id.0];
            let [x, y, z] = arm.to_array().map(|v| v * v);
            let give = body.inv_inertia_local.dot(Vec3::new(y + z, x + z, x + y));
            let (count, most) = &mut turning[id.0];
            *count += 1;
            *most = most.max(give / body.inv_mass);
        }
    }
    let share = |((body, load), (count, give)): ((&RigidBody, Load), (usize, f32))| {
        let mass = (MASS_RATIO / (load.carried() * body.inv_mass)).min(1.0);
        let turn = if count > 1 {
            (TURN_RATIO / give).min(1.0)
        } else {
            1.0
        };
        Ease {
            mass,
            inertia: mass * turn,
        }
    };
    bodies.iter().zip(loads).zip(turning).map(share).collect()
}

/// The motion of a group of joined bodies as a whole, against which its energy counts.
#[derive(Clone, Copy)]
enum Frame {
    /// Nothing holds the group, so it moves with its center of mass.
    Free,
    /// Every joint to a body that is not free ends at this one, or all those bodies rest.
    Held(BodyId),
    /// Several bodies that are not free move it, and may add any energy.
    Driven,
}

/// Keeps the energy of joined bodies from growing while their joints are solved. Impulses that
/// hold a joint only take energy, but those repeated from the last step can miss when the
/// bodies have turned since.
pub(crate) struct Brake<'a> {
    /// The first body of its group for each body.
    group: &'a [usize],
    frames: Vec<Frame>,
    ease: &'a [Ease],
    /// Velocity, turning and center of the frame, then the energy, for each group.
    before: Vec<([Vec3; 3], f64)>,
}

impl<'a> Brake<'a> {
    pub fn new(
        bodies: &[RigidBody],
        joints: &[&Joint],
        group: &'a [usize],
        ease: &'a [Ease],
    ) -> Self {
        let mut frames = vec![Frame::Free; bodies.len()];
        let rests = |id: BodyId| bodies[id.0].solver_motion() == (Vec3::ZERO, Vec3::ZERO);
        for joint in joints {
            for (free, fixed) in [(joint.body_a, joint.body_b), (joint.body_b, joint.body_a)] {
                if bodies[free.0].inv_mass > 0.0 && bodies[fixed.0].inv_mass <= 0.0 {
                    let frame = &mut frames[group[free.0]];
                    *frame = match *frame {
                        Frame::Free => Frame::Held(fixed),
                        Frame::Held(id) if id == fixed || (rests(id) && rests(fixed)) => {
                            Frame::Held(id)
                        }
                        _ => Frame::Driven,
                    };
                }
            }
        }
        Self {
            group,
            frames,
            ease,
            before: Vec::new(),
        }
    }

    fn moving<'b>(&self, bodies: &'b [RigidBody]) -> impl Iterator<Item = (usize, &'b RigidBody)> {
        let moves = |(_, b): &(usize, &RigidBody)| b.inv_mass > 0.0 && !b.is_sleeping;
        bodies.iter().enumerate().filter(moves)
    }

    /// Remembers the energy.
    pub fn start(&mut self, bodies: &[RigidBody]) {
        let mut sums = vec![(Vec3::ZERO, 0.0_f32); bodies.len()];
        for (i, body) in self.moving(bodies) {
            let mass = 1.0 / (body.inv_mass * self.ease[i].mass);
            let (push, total) = &mut sums[self.group[i]];
            *push += body.velocity * mass;
            *total += mass;
        }
        let frame = |(frame, (push, mass)): (&Frame, (Vec3, f32))| match *frame {
            Frame::Held(BodyId(id)) => {
                let body = &bodies[id];
                let (velocity, turning) = body.solver_motion();
                [velocity, turning, body.position]
            }
            _ => [push / mass, Vec3::ZERO, Vec3::ZERO],
        };
        let frames = self.frames.iter().zip(sums).map(frame);
        self.before = frames.map(|frame| (frame, 0.0)).collect();
        for (slot, energy) in self.energy(bodies).into_iter().enumerate() {
            self.before[slot].1 = energy;
        }
    }

    /// Velocity and turning of a body within the frame of its group.
    fn relative(&self, i: usize, body: &RigidBody) -> [Vec3; 2] {
        let [velocity, turning, center] = self.before[self.group[i]].0;
        [
            body.velocity - velocity - turning.cross(body.position - center),
            body.angular_velocity - turning,
        ]
    }

    /// Twice the energy of motion of each group.
    fn energy(&self, bodies: &[RigidBody]) -> Vec<f64> {
        let mut sums = vec![0.0; bodies.len()];
        for (i, body) in self.moving(bodies) {
            let [velocity, turning] = self.relative(i, body);
            let ease = self.ease[i];
            let turning = unturned(body).rotate_vec3(turning).unwrap_or(turning);
            let round: f64 = (turning.to_array().into_iter())
                .zip(body.inv_inertia_local.to_array())
                .filter(|(_, inverse)| *inverse > 0.0)
                .map(|(w, inverse)| f64::from(w).powi(2) / f64::from(inverse * ease.inertia))
                .sum();
            sums[self.group[i]] +=
                f64::from(velocity.length()).powi(2) / f64::from(body.inv_mass * ease.mass) + round;
        }
        sums
    }

    /// Slows down every group that has gained energy since [`Self::start`].
    pub fn stop(&self, bodies: &mut [RigidBody]) {
        let after = self.energy(bodies);
        for i in 0..bodies.len() {
            let slot = self.group[i];
            let (now, before) = (after[slot], self.before[slot].1);
            let body = &mut bodies[i];
            let idle = body.inv_mass <= 0.0 || body.is_sleeping;
            let gained = now > before;
            if idle || !gained || matches!(self.frames[slot], Frame::Driven) {
                continue;
            }
            let cut = 1.0 - (before / now).sqrt() as f32;
            let [velocity, turning] = self.relative(i, body);
            body.velocity -= velocity * cut;
            body.angular_velocity -= turning * cut;
        }
    }
}

/// One joint between two bodies in their present pose.
struct Pair<'a> {
    a: &'a mut RigidBody,
    b: &'a mut RigidBody,
    inv_mass: [f32; 2],
    inv_inertia: [Mat3; 2],
    /// From the centers to the anchors.
    arms: [Vec3; 2],
}

fn turned(body: &RigidBody, v: Vec3) -> Vec3 {
    body.rotation.rotate_vec3(v).unwrap_or(v)
}

/// Turns a body to where a joint holds. It keeps the axis in itself around which it spins, so
/// that the correction does not change its energy.
fn correct(body: &mut RigidBody, turn: Vec3) {
    // A zero-inverse-mass endpoint has no position-solver turn, whether
    // static or live kinematic. Do not round-trip its retained/prescribed
    // angular velocity through local/world rotation for a zero response.
    if body.inv_mass == 0.0 {
        return;
    }
    let angle = turn.length();
    let turn = if angle > MAX_TURN {
        turn * (MAX_TURN / angle)
    } else {
        turn
    };
    let spin = unturned(body).rotate_vec3(body.angular_velocity);
    body.turn(turn, 1.0);
    if let Some(spin) = spin {
        body.angular_velocity = turned(body, spin);
    }
}

/// Solve the positive-definite translational effective mass matrix in f64.
/// Normalizing the symmetric matrix before LDLᵀ factorization avoids a raw
/// f32 determinant that underflows/overflows for otherwise representable
/// inverse masses. A nonpositive pivot denotes an unsolvable numerical frame.
fn solve(m: &Mat3, v: Vec3) -> Option<Vec3> {
    let cols = [0, 1, 2].map(|i| m.col(i).to_array().map(f64::from));
    if !cols.iter().flatten().all(|x| x.is_finite()) || !v.is_finite() {
        return None;
    }
    let scale = cols.iter().flatten().map(|x| x.abs()).fold(0.0, f64::max);
    if scale == 0.0 {
        return None;
    }
    // The columns originate in separate response evaluations, so average
    // their off-diagonal terms to remove insignificant numerical asymmetry.
    let at = |i: usize, j: usize| (cols[i][j] + cols[j][i]) * 0.5 / scale;
    let (a, b, c, d, e, f) = (at(0, 0), at(0, 1), at(0, 2), at(1, 1), at(1, 2), at(2, 2));
    if a <= 0.0 {
        return None;
    }
    let (l10, l20) = (b / a, c / a);
    let d1 = d - l10 * b;
    if d1 <= 0.0 {
        return None;
    }
    let remainder = e - l20 * b;
    let l21 = remainder / d1;
    let d2 = f - l20 * c - l21 * remainder;
    if d2 <= 0.0 {
        return None;
    }
    let [x, y, z] = v.to_array().map(|value| f64::from(value) / scale);
    let y1 = y - l10 * x;
    let y2 = z - l20 * x - l21 * y1;
    let z2 = y2 / d2;
    let z1 = y1 / d1 - l21 * z2;
    let z0 = x / a - l10 * z1 - l20 * z2;
    let result = Wide([z0, z1, z2]).narrow();
    result.is_finite().then_some(result)
}

/// Solve the two hinge rows in the plane perpendicular to the hinge axis.
/// A rank-deficient angular effective mass can still answer one row. Use the
/// symmetric pseudoinverse on its positive eigenvector; directions below the
/// precision of the source f32 matrix are treated as numerical nullspace.
fn solve_planar(m: [f64; 3], v: [f64; 2]) -> Option<[f64; 2]> {
    if !m.iter().chain(&v).all(|x| x.is_finite()) {
        return None;
    }
    let scale = m.iter().map(|x| x.abs()).fold(0.0, f64::max);
    if scale == 0.0 {
        return None;
    }
    let [a, b, c] = m.map(|x| x / scale);
    let [x, y] = v.map(|x| x / scale);
    let largest = (a + c) * 0.5 + ((a - c) * 0.5).hypot(b);
    if largest <= 0.0 {
        return None;
    }
    let det = a * c - b * b;
    let smallest = det / largest;
    let tolerance = largest * 8.0 * f64::from(f32::EPSILON);
    let result = if smallest > tolerance {
        [(c * x - b * y) / det, (a * y - b * x) / det]
    } else if smallest >= -tolerance {
        // Pick the longer of the two analytic principal eigenvectors to
        // avoid cancellation when either coordinate dominates.
        let q = [b, largest - a];
        let r = [largest - c, b];
        let norm = |v: [f64; 2]| v[0].hypot(v[1]);
        let q = if norm(q) >= norm(r) { q } else { r };
        let length = norm(q);
        if length == 0.0 {
            return None;
        }
        let q = q.map(|v| v / length);
        let amplitude = (q[0] * x + q[1] * y) / largest;
        q.map(|v| v * amplitude)
    } else {
        // Indefinite matrices cannot arise from a valid inverse inertia.
        return None;
    };
    result.iter().all(|x| x.is_finite()).then_some(result)
}

impl<'a> Pair<'a> {
    fn new(bodies: &'a mut [RigidBody], joint: &Joint, ease: &[Ease]) -> Option<Self> {
        let [a, b] = bodies
            .get_disjoint_mut([joint.body_a.0, joint.body_b.0])
            .ok()?;
        let moves = |body: &RigidBody| body.inv_mass > 0.0 && !body.is_sleeping;
        let sides = [(&*a, joint.body_a), (&*b, joint.body_b)];
        let inv_mass = sides.map(|(body, id)| {
            if moves(body) {
                body.inv_mass * ease[id.0].mass
            } else {
                0.0
            }
        });
        if inv_mass == [0.0; 2] {
            return None;
        }
        let inv_inertia = sides.map(|(body, id)| {
            if moves(body) {
                ease[id.0].inv_inertia(body)
            } else {
                Mat3::ZERO
            }
        });
        let (on_a, on_b) = joint.kind.anchors();
        Some(Self {
            inv_mass,
            inv_inertia,
            arms: [turned(a, on_a), turned(b, on_b)],
            a,
            b,
        })
    }

    /// From the anchor on the first body to the one on the second.
    fn gap(&self) -> Vec3 {
        (self.b.position + self.arms[1]) - (self.a.position + self.arms[0])
    }

    /// Velocity of the second anchor seen from the first.
    fn drift(&self) -> Vec3 {
        self.b.solver_velocity_at(self.arms[1]) - self.a.solver_velocity_at(self.arms[0])
    }

    /// Change of the gap for a unit push along `v`.
    fn give(&self, v: Vec3) -> Vec3 {
        let part = |i: usize| {
            self.inv_inertia[i]
                .mul_vec3(self.arms[i].cross(v))
                .cross(self.arms[i])
        };
        v * (self.inv_mass[0] + self.inv_mass[1]) + part(0) + part(1)
    }

    /// The push at the anchors that changes the gap by `change`.
    fn push_for(&self, change: Vec3) -> Option<Vec3> {
        let give = Mat3::from_cols(self.give(Vec3::X), self.give(Vec3::Y), self.give(Vec3::Z));
        solve(&give, change)
    }

    /// The push along unit `along` that changes the length of the gap by `change`.
    fn push_along(&self, along: Vec3, change: f32) -> Option<Vec3> {
        let along64 = Wide::from(along);
        let give = Wide::from(self.give(along)).dot(along64);
        if give <= 0.0 || !give.is_finite() {
            return None;
        }
        let push = (along64 * (f64::from(change) / give)).narrow();
        push.is_finite().then_some(push)
    }

    /// The twist that changes how the bodies turn against each other by the part of `change`
    /// across `axis`.
    fn twist_for(&self, axis: Vec3, change: Vec3) -> Option<Vec3> {
        let both = |v: Vec3| self.inv_inertia[0].mul_vec3(v) + self.inv_inertia[1].mul_vec3(v);
        let (s, t) = orthonormal_basis(axis);
        // Two equations for the parts along `s` and `t`.
        let (gs, gt) = (both(s), both(t));
        let (s, t, gs, gt, change) = (
            Wide::from(s),
            Wide::from(t),
            Wide::from(gs),
            Wide::from(gt),
            Wide::from(change),
        );
        let (ss, st, tt) = (gs.dot(s), (gs.dot(t) + gt.dot(s)) * 0.5, gt.dot(t));
        let [x, y] = solve_planar([ss, st, tt], [change.dot(s), change.dot(t)])?;
        let twist = (s * x + t * y).narrow();
        twist.is_finite().then_some(twist)
    }

    fn push(&mut self, push: Vec3, twist: Vec3) {
        let [a, b] = self.arms.map(|arm| arm.cross(push) + twist);
        self.a.velocity -= push * self.inv_mass[0];
        self.a.angular_velocity -= self.inv_inertia[0].mul_vec3(a);
        self.b.velocity += push * self.inv_mass[1];
        self.b.angular_velocity += self.inv_inertia[1].mul_vec3(b);
    }

    fn shift(&mut self, push: Vec3, twist: Vec3) {
        let [a, b] = self.arms.map(|arm| arm.cross(push) + twist);
        self.a.position -= push * self.inv_mass[0];
        correct(self.a, -self.inv_inertia[0].mul_vec3(a));
        self.b.position += push * self.inv_mass[1];
        correct(self.b, self.inv_inertia[1].mul_vec3(b));
    }
}

/// Repeats the impulses of the last step, without the part that the joint leaves free now.
/// That part would drive the bodies on.
pub(crate) fn warm_start(
    bodies: &mut [RigidBody],
    joint: &Joint,
    ease: &[Ease],
    impulse: &mut Impulse,
) {
    let Some(mut pair) = Pair::new(bodies, joint, ease) else {
        return;
    };
    match joint.kind {
        JointKind::Ball { .. } => {}
        JointKind::Hinge { axis_a, .. } => {
            let axis = turned(pair.a, axis_a).try_normalize().unwrap_or(Vec3::Y);
            impulse.twist -= axis * impulse.twist.dot(axis);
        }
        JointKind::Distance { .. } => {
            let along = pair.gap().try_normalize().unwrap_or(Vec3::ZERO);
            impulse.push = along * impulse.push.dot(along);
        }
    }
    pair.push(impulse.push, impulse.twist);
}

/// Removes the velocity that would break the joint, and adds the impulse to `total`.
pub(crate) fn solve_velocity(
    bodies: &mut [RigidBody],
    joint: &Joint,
    ease: &[Ease],
    total: &mut Impulse,
) {
    let Some(mut pair) = Pair::new(bodies, joint, ease) else {
        return;
    };
    if let JointKind::Hinge { axis_a, .. } = joint.kind {
        let axis = turned(pair.a, axis_a).try_normalize().unwrap_or(Vec3::Y);
        let turning = pair.b.solver_motion().1 - pair.a.solver_motion().1;
        if let Some(twist) = pair.twist_for(axis, -turning) {
            pair.push(Vec3::ZERO, twist);
            total.twist += twist;
        }
    }
    let push = if let JointKind::Distance { .. } = joint.kind {
        let along = pair.gap().try_normalize();
        along.and_then(|along| pair.push_along(along, -pair.drift().dot(along)))
    } else {
        pair.push_for(-pair.drift())
    };
    if let Some(push) = push {
        pair.push(push, Vec3::ZERO);
        total.push += push;
    }
}

// Error-free TwoSum of two finite represented f32 values in f64.
// Their sum and its residual are within the f64 exponent range, even
// when one term is many orders of magnitude larger than the other.
fn exact_anchor_sum(center: f32, arm: f32) -> (f64, f64) {
    let (a, b) = (f64::from(center), f64::from(arm));
    let hi = a + b;
    let b_virtual = hi - a;
    let a_virtual = hi - b_virtual;
    let lo = (a - a_virtual) + (b - b_virtual);
    (hi, lo)
}

// At an exactly collapsed distance joint, choose the line of distinct
// finite body centers for a position-only recovery. Compare the exact
// represented anchor sums, not rounded world positions or rounded
// relative differences: either can hide a nonzero gap. Leave ambiguous
// centers and unrepresentable directions alone.
fn collapsed_distance_axis(centers: [Vec3; 2], arms: [Vec3; 2]) -> Option<Vec3> {
    if !centers.iter().chain(&arms).all(|v| v.is_finite()) {
        return None;
    }
    let [a, b] = centers.map(Vec3::to_array);
    let [ra, rb] = arms.map(Vec3::to_array);
    if (0..3).any(|i| exact_anchor_sum(a[i], ra[i]) != exact_anchor_sum(b[i], rb[i])) {
        return None;
    }
    (centers[1] - centers[0]).try_normalize()
}

// The legacy position row can vanish when two rounded world-space anchors
// coincide. Recover a decisive represented relative gap only for the ball
// position solver. Exact equal anchor expansions are genuinely zero. If
// either subtraction is numerically ambiguous (or cannot be narrowed),
// leave the old zero row rather than invent a direction at extreme scales.
fn hidden_ball_gap(centers: [Vec3; 2], arms: [Vec3; 2]) -> Option<Vec3> {
    if !centers.iter().chain(&arms).all(|v| v.is_finite()) {
        return None;
    }
    let [a, b] = centers.map(Vec3::to_array);
    let [ra, rb] = arms.map(Vec3::to_array);
    let mut relative = [0.0; 3];
    for i in 0..3 {
        let (ah, al) = exact_anchor_sum(a[i], ra[i]);
        let (bh, bl) = exact_anchor_sum(b[i], rb[i]);
        if (ah, al) == (bh, bl) {
            continue;
        }
        let gap = (bh - ah) + (bl - al);
        let uncertainty = 8.0 * f64::EPSILON * (ah.abs() + bh.abs() + al.abs() + bl.abs());
        if !gap.is_finite() || gap.abs() <= uncertainty {
            return None;
        }
        relative[i] = gap;
    }
    let gap = Wide(relative);
    if gap.0 == [0.0; 3] {
        return None;
    }
    // The arms themselves were rotated in f32. Do not introduce another
    // position response for residuals on the scale of their arithmetic
    // noise. The allowance is relative to the local lever arms and center
    // separation, not the absolute world translation.
    let local_scale = (Wide::from(centers[1]) - Wide::from(centers[0])).length()
        + Wide::from(arms[0]).length()
        + Wide::from(arms[1]).length();
    if !local_scale.is_finite() || gap.length() <= 8.0 * f64::from(f32::EPSILON) * local_scale {
        return None;
    }
    let narrowed = gap.narrow();
    (narrowed.is_finite() && narrowed != Vec3::ZERO).then_some(narrowed)
}

// A hinge holds a parallel line, so choose the nearer orientation of the
// second axis. Otherwise a small perturbation of an antiparallel pose
// drives a body through a full half-turn. At the exactly perpendicular tie
// retain the old cross product, and at parallel/antiparallel retain zero.
fn hinge_axis_error(axis: Vec3, other: Vec3) -> Vec3 {
    let nearest = if axis.dot(other) < 0.0 { -other } else { other };
    axis.cross(nearest)
}

/// Moves the bodies back to where the joint holds, without a change of velocity.
pub(crate) fn solve_position(bodies: &mut [RigidBody], joint: &Joint, ease: &[Ease]) {
    let Some(mut pair) = Pair::new(bodies, joint, ease) else {
        return;
    };
    if let JointKind::Hinge { axis_a, axis_b, .. } = joint.kind {
        let unit = |v: Vec3| v.try_normalize().unwrap_or(Vec3::Y);
        let axis = unit(turned(pair.a, axis_a));
        let off = hinge_axis_error(axis, unit(turned(pair.b, axis_b)));
        if let Some(twist) = pair.twist_for(axis, -off) {
            pair.shift(Vec3::ZERO, twist);
        }
        let Some(turned) = Pair::new(bodies, joint, ease) else {
            return;
        };
        pair = turned;
    }
    let mut gap = pair.gap();
    if gap == Vec3::ZERO
        && matches!(joint.kind, JointKind::Ball { .. })
        && let Some(relative) = hidden_ball_gap([pair.a.position, pair.b.position], pair.arms)
        && pair.a.rotation.try_normalize().is_some()
        && pair.b.rotation.try_normalize().is_some()
    {
        gap = relative;
    }
    let push = if let JointKind::Distance { length, .. } = joint.kind {
        let along = if gap == Vec3::ZERO {
            collapsed_distance_axis([pair.a.position, pair.b.position], pair.arms)
        } else {
            gap.try_normalize()
        };
        along.and_then(|along| pair.push_along(along, length - gap.length()))
    } else {
        pair.push_for(-gap)
    };
    if let Some(push) = push {
        pair.shift(push, Vec3::ZERO);
    }
}

#[cfg(test)]
mod numerical_tests {
    use super::*;

    #[test]
    fn hinge_axis_error_keeps_parallel_zero_and_perpendicular_tie() {
        assert_eq!(hinge_axis_error(Vec3::Y, Vec3::Y), Vec3::ZERO);
        assert_eq!(hinge_axis_error(Vec3::Y, -Vec3::Y), Vec3::ZERO);
        assert_eq!(hinge_axis_error(-Vec3::Y, Vec3::Y), Vec3::ZERO);
        assert_eq!(hinge_axis_error(Vec3::Y, Vec3::X), -Vec3::Z);
        assert_eq!(hinge_axis_error(Vec3::Y, -Vec3::X), Vec3::Z);
        let other = Vec3::new(0.25, 1.0, 0.5).try_normalize().unwrap();
        let error = Vec3::Y.cross(other);
        assert_eq!(hinge_axis_error(Vec3::Y, other), error);
        assert_eq!(hinge_axis_error(Vec3::Y, -other), error);
        assert_eq!(hinge_axis_error(-Vec3::Y, other), error);
        assert_eq!(hinge_axis_error(-Vec3::Y, -other), error);
    }

    #[test]
    fn hidden_ball_gap_rejects_exact_zero_local_noise_and_uncertainty() {
        let base = Vec3::X * 65_536.0;
        let centers = [base; 2];
        let arms = [Vec3::Y, Vec3::new(1.0 / 1024.0, 1.0, 0.0)];
        assert_eq!(centers[0] + arms[0], centers[1] + arms[1]);
        assert_eq!(hidden_ball_gap(centers, arms), Some(Vec3::X / 1024.0));
        assert_eq!(
            hidden_ball_gap([centers[1], centers[0]], [arms[1], arms[0]]),
            Some(-Vec3::X / 1024.0)
        );
        assert!(hidden_ball_gap(centers, [Vec3::Y; 2]).is_none());

        // A tiny locally rounded residual at ordinary coordinates is not
        // a decisive missing position row.
        let centers = [Vec3::X; 2];
        let noise = [Vec3::Y, Vec3::new(2.0_f32.powi(-27), 1.0, 0.0)];
        assert_eq!(centers[0] + noise[0], centers[1] + noise[1]);
        assert!(hidden_ball_gap(centers, noise).is_none());

        let huge = Vec3::X * 2.0_f32.powi(56);
        let centers = [huge; 2];
        let small = [Vec3::X, Vec3::X * 2.0];
        assert_eq!(centers[0] + small[0], centers[1] + small[1]);
        assert!(hidden_ball_gap(centers, small).is_none());
        let invalid = Vec3::new(f32::NAN, 0.0, 0.0);
        assert!(hidden_ball_gap([invalid, base], arms).is_none());
    }

    #[test]
    fn collapsed_distance_axis_uses_ordered_distinct_centers() {
        for (origin, arm, direction) in [
            (Vec3::ZERO, Vec3::X * 0.5, Vec3::X),
            (Vec3::new(3.0, -2.0, 1.0), -Vec3::Y * 0.5, -Vec3::Y),
            (
                Vec3::new(-2.0, 4.0, 1.0),
                Vec3::new(1.5, 2.0, 0.0),
                Vec3::new(0.6, 0.8, 0.0),
            ),
        ] {
            let centers = [origin - arm, origin + arm];
            let arms = [arm, -arm];
            assert_eq!(centers[0] + arms[0], centers[1] + arms[1]);
            assert_eq!(collapsed_distance_axis(centers, arms), Some(direction));
            assert_eq!(
                collapsed_distance_axis([centers[1], centers[0]], [arms[1], arms[0]]),
                Some(-direction)
            );
        }
        // The exact anchor sums share a nonzero residual that would
        // disappear in an ordinary f64 addition. Equality must still
        // hold in both endpoint orders for H+1 == 1+H.
        let h = 2.0_f32.powi(56);
        let centers = [Vec3::X, Vec3::X * h];
        let arms = [Vec3::X * h, Vec3::X];
        assert_eq!(exact_anchor_sum(1.0, h), (f64::from(h), 1.0));
        assert_eq!(exact_anchor_sum(h, 1.0), (f64::from(h), 1.0));
        assert_eq!(centers[0] + arms[0], centers[1] + arms[1]);
        assert_eq!(collapsed_distance_axis(centers, arms), Some(Vec3::X));
        assert_eq!(
            collapsed_distance_axis([centers[1], centers[0]], [arms[1], arms[0]]),
            Some(-Vec3::X)
        );
        // Large opposite center/arm values exactly cancel.
        let axis = Vec3::X * h;
        assert_eq!(
            collapsed_distance_axis([-axis, axis], [axis, -axis]),
            Some(Vec3::X)
        );
        assert_eq!(
            collapsed_distance_axis([axis, -axis], [-axis, axis]),
            Some(-Vec3::X)
        );
    }

    #[test]
    fn collapsed_distance_axis_rejects_rounded_gap_and_invalid_directions() {
        // These f32 world anchors round to the same point, although the
        // represented relative coordinates still have a positive gap.
        let base = Vec3::X * 1_048_576.0;
        let c = [base, base + Vec3::X * 0.25];
        let arms = [Vec3::X * 0.125, -Vec3::X * 0.09375];
        assert_eq!(c[0] + arms[0], c[1] + arms[1]);
        let relative =
            (Wide::from(c[1]) - Wide::from(c[0])) + (Wide::from(arms[1]) - Wide::from(arms[0]));
        assert_eq!(relative.0, [0.03125, 0.0, 0.0]);
        assert!(collapsed_distance_axis(c, arms).is_none());
        assert!(collapsed_distance_axis([c[1], c[0]], [arms[1], arms[0]]).is_none());

        // A widened subtraction of relative parts can also lose the
        // gap: (H-1) + (2-H) rounds to zero in f64, despite the exact
        // represented anchor sums H+1 and H+2 being distinct.
        let h = 2.0_f32.powi(56);
        let c = [Vec3::X, Vec3::X * h];
        let arms = [Vec3::X * h, Vec3::X * 2.0];
        assert_eq!(c[0] + arms[0], c[1] + arms[1]);
        let rounded_relative =
            (Wide::from(c[1]) - Wide::from(c[0])) + (Wide::from(arms[1]) - Wide::from(arms[0]));
        assert_eq!(rounded_relative.0, [0.0; 3]);
        assert_eq!(exact_anchor_sum(1.0, h), (f64::from(h), 1.0));
        assert_eq!(exact_anchor_sum(h, 2.0), (f64::from(h), 2.0));
        assert!(collapsed_distance_axis(c, arms).is_none());
        assert!(collapsed_distance_axis([c[1], c[0]], [arms[1], arms[0]]).is_none());

        let c = [-Vec3::X * 0.5, Vec3::X * 0.5];
        let arms = [Vec3::X * 0.5, Vec3::X * (-0.5 + 1.0 / 1_048_576.0)];
        assert!(collapsed_distance_axis(c, arms).is_none());
        assert!(collapsed_distance_axis([Vec3::ZERO; 2], [Vec3::ZERO; 2]).is_none());

        let invalid = Vec3::new(f32::NAN, 0.0, 0.0);
        assert!(collapsed_distance_axis([invalid, Vec3::X], [Vec3::ZERO; 2]).is_none());
        assert!(collapsed_distance_axis(c, [invalid, Vec3::ZERO]).is_none());

        // Even an exactly collapsed widened frame does not admit a
        // nonrepresentable f32 center difference as a new solver row.
        let huge = Vec3::X * f32::MAX;
        assert!(!(huge - -huge).is_finite());
        assert!(collapsed_distance_axis([-huge, huge], [huge, -huge]).is_none());
    }

    #[test]
    fn fixed_joint_brake_frame_ignores_stored_motion() {
        let mut fixed = RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(0.5));
        fixed.velocity = Vec3::X * 2.0;
        fixed.angular_velocity = Vec3::Z * 3.0;
        let script = (fixed.velocity, fixed.angular_velocity);
        assert_eq!(fixed.solver_motion(), script);
        let fixed = fixed.with_kinematic(false);
        assert_eq!(fixed.solver_motion(), (Vec3::ZERO, Vec3::ZERO));

        let mut dynamic = RigidBody::dynamic_sphere(Vec3::X, 0.25, 1.0);
        dynamic.velocity = script.0;
        dynamic.angular_velocity = script.1;
        dynamic.is_sleeping = true;
        assert_eq!(dynamic.solver_motion(), script);
        dynamic.is_sleeping = false;
        let mut bodies = [
            fixed,
            RigidBody::static_box(Vec3::Y, Vec3::splat(0.5)),
            dynamic,
        ];
        let joints = [0, 1].map(|i| Joint {
            body_a: BodyId(2),
            body_b: BodyId(i),
            kind: JointKind::Ball {
                anchor_a: Vec3::ZERO,
                anchor_b: Vec3::ZERO,
            },
        });
        let refs = [&joints[0], &joints[1]];
        let groups = [0, 1, 2];
        let ease = [Ease {
            mass: 1.0,
            inertia: 1.0,
        }; 3];
        let mut brake = Brake::new(&bodies, &refs, &groups, &ease);
        assert!(matches!(brake.frames[2], Frame::Held(BodyId(0))));
        brake.start(&bodies);
        assert_eq!(brake.before[2].0, [Vec3::ZERO; 3]);
        assert_eq!(bodies[0], fixed);

        bodies[0] = fixed.with_kinematic(true);
        let brake = Brake::new(&bodies, &refs, &groups, &ease);
        assert!(matches!(brake.frames[2], Frame::Driven));
        let mut brake = Brake::new(&bodies, &refs[..1], &groups, &ease);
        assert!(matches!(brake.frames[2], Frame::Held(BodyId(0))));
        brake.start(&bodies);
        assert_eq!(brake.before[2].0, [script.0, script.1, Vec3::ZERO]);
    }

    #[test]
    fn normalized_anchor_ldlt_solves_coupled_matrices_across_scales() {
        let expected = Vec3::new(1.0, -2.0, 0.5);
        for scale in [1e-30, 1e-18, 1.0, 1e18, 1e30] {
            let matrix = Mat3::from_cols(
                Vec3::new(4.0, 1.0, 0.5) * scale,
                Vec3::new(1.0, 3.0, 0.2) * scale,
                Vec3::new(0.5, 0.2, 2.0) * scale,
            );
            let rhs = matrix.mul_vec3(expected);
            let actual = solve(&matrix, rhs).unwrap();
            assert!(
                actual.distance(expected) < 1e-5,
                "scale {scale}: {actual:?}"
            );
        }
        assert!(solve(&Mat3::ZERO, Vec3::X).is_none());
    }

    #[test]
    fn planar_pseudoinverse_corrects_only_positive_eigenspace() {
        for scale in [1e-30, 1., 1e30] {
            let q = [0.6, 0.8];
            let v = [q[0] * 0.5 - q[1] * 0.7, q[1] * 0.5 + q[0] * 0.7];
            let result = solve_planar(
                [
                    q[0] * q[0] * scale,
                    q[0] * q[1] * scale,
                    q[1] * q[1] * scale,
                ],
                v.map(|x| x * scale),
            )
            .unwrap();
            assert!(
                (result[0] - 0.5 * q[0]).hypot(result[1] - 0.5 * q[1]) < 1e-10,
                "{result:?}"
            );
            assert!(
                (-q[1] * result[0] + q[0] * result[1]).abs() < 1e-10,
                "null impulse"
            );
            let full =
                solve_planar([2. * scale, scale, 3. * scale], [4. * scale, 7. * scale]).unwrap();
            assert!((full[0] - 1.).hypot(full[1] - 2.) < 1e-10);
        }
        assert!(solve_planar([0.; 3], [1., 1.]).is_none());
        assert!(solve_planar([1., 2., 1.], [1., 1.]).is_none());
    }
}
