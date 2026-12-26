//! Desired additive ordered all-collider query. Missing on the old contract.
mod r65_ordered_raycast_support;
use r65_ordered_raycast_support as support;
use tria_math::Vec3;
use tria_physics::{BodyId, PhysicsWorld, RaycastHit, RigidBody};

// Exactly one deliberate missing-method diagnostic site in the old baseline.
fn query(
    world: &PhysicsWorld,
    origin: Vec3,
    direction: Vec3,
    cutoff: f32,
    include: &mut dyn FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<RaycastHit> {
    world.raycast_all_filtered(origin, direction, cutoff, include)
}

#[test]
fn r65_desired_ordered_raycast_ordinary() {
    support::ordinary(query, "desired");
}

#[test]
fn r65_desired_ordered_raycast_numeric_ties() {
    support::numeric_ties(query, "desired");
}

#[test]
fn r65_desired_ordered_raycast_long_cutoff() {
    support::long_cutoff(query, "desired");
}

#[test]
fn r65_desired_ordered_raycast_domain_state() {
    support::domain_state(query, "desired");
}
