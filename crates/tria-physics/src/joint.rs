//! Joints that hold two bodies together.
use tria_math::{Mat3, Vec3};

use crate::{BodyId, RigidBody, orthonormal_basis};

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

/// Impulses of the last solution, a good first guess for the next one.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Impulse {
    /// Along the anchor row or rows.
    push: Vec3,
    /// Around the axis, for a hinge.
    twist: Vec3,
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

/// Solves `m * x = v` for a symmetric matrix of any scale.
fn solve(m: &Mat3, v: Vec3) -> Option<Vec3> {
    let [a, b, c] = [m.col(0), m.col(1), m.col(2)];
    let across = b.cross(c);
    let x = Vec3::new(v.dot(across), a.dot(v.cross(c)), a.dot(b.cross(v))) / a.dot(across);
    x.is_finite().then_some(x)
}

impl<'a> Pair<'a> {
    fn new(bodies: &'a mut [RigidBody], joint: &Joint) -> Option<Self> {
        let [a, b] = bodies
            .get_disjoint_mut([joint.body_a.0, joint.body_b.0])
            .ok()?;
        let moves = |body: &RigidBody| body.inv_mass > 0.0 && !body.is_sleeping;
        let inv_mass = [&*a, &*b].map(|body| if moves(body) { body.inv_mass } else { 0.0 });
        if inv_mass == [0.0; 2] {
            return None;
        }
        let inertia = |body: &RigidBody| {
            if moves(body) {
                body.world_inv_inertia()
            } else {
                Mat3::ZERO
            }
        };
        let (on_a, on_b) = joint.kind.anchors();
        Some(Self {
            inv_mass,
            inv_inertia: [inertia(a), inertia(b)],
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
        (self.b.velocity + self.b.angular_velocity.cross(self.arms[1]))
            - (self.a.velocity + self.a.angular_velocity.cross(self.arms[0]))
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
        let push = along * (change / self.give(along).dot(along));
        push.is_finite().then_some(push)
    }

    /// The twist that changes how the bodies turn against each other by the part of `change`
    /// across `axis`.
    fn twist_for(&self, axis: Vec3, change: Vec3) -> Option<Vec3> {
        let both = |v: Vec3| self.inv_inertia[0].mul_vec3(v) + self.inv_inertia[1].mul_vec3(v);
        let (s, t) = orthonormal_basis(axis);
        // Two equations for the parts along `s` and `t`.
        let (gs, gt) = (both(s), both(t));
        let (ss, st, tt) = (gs.dot(s), gs.dot(t), gt.dot(t));
        let (cs, ct) = (change.dot(s), change.dot(t));
        let det = ss * tt - st * st;
        let twist = s * ((cs * tt - ct * st) / det) + t * ((ct * ss - cs * st) / det);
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
        self.a.turn(-self.inv_inertia[0].mul_vec3(a), 1.0);
        self.b.position += push * self.inv_mass[1];
        self.b.turn(self.inv_inertia[1].mul_vec3(b), 1.0);
    }
}

/// Repeats the impulses of the last step, without the part that the joint leaves free now.
/// That part would drive the bodies on.
pub(crate) fn warm_start(bodies: &mut [RigidBody], joint: &Joint, impulse: &mut Impulse) {
    let Some(mut pair) = Pair::new(bodies, joint) else {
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
pub(crate) fn solve_velocity(bodies: &mut [RigidBody], joint: &Joint, total: &mut Impulse) {
    let Some(mut pair) = Pair::new(bodies, joint) else {
        return;
    };
    if let JointKind::Hinge { axis_a, .. } = joint.kind {
        let axis = turned(pair.a, axis_a).try_normalize().unwrap_or(Vec3::Y);
        let turning = pair.b.angular_velocity - pair.a.angular_velocity;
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

/// Moves the bodies back to where the joint holds, without a change of velocity.
pub(crate) fn solve_position(bodies: &mut [RigidBody], joint: &Joint) {
    let Some(mut pair) = Pair::new(bodies, joint) else {
        return;
    };
    if let JointKind::Hinge { axis_a, axis_b, .. } = joint.kind {
        let unit = |v: Vec3| v.try_normalize().unwrap_or(Vec3::Y);
        let axis = unit(turned(pair.a, axis_a));
        let off = axis.cross(unit(turned(pair.b, axis_b)));
        if let Some(twist) = pair.twist_for(axis, -off) {
            pair.shift(Vec3::ZERO, twist);
        }
        let Some(turned) = Pair::new(bodies, joint) else {
            return;
        };
        pair = turned;
    }
    let gap = pair.gap();
    let push = if let JointKind::Distance { length, .. } = joint.kind {
        let along = gap.try_normalize();
        along.and_then(|along| pair.push_along(along, length - gap.length()))
    } else {
        pair.push_for(-gap)
    };
    if let Some(push) = push {
        pair.shift(push, Vec3::ZERO);
    }
}
