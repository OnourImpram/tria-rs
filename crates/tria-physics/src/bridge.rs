//! Deterministic bridge synchronizing [`PhysicsWorld`] bodies with a [`tria_scene::Scene`].

use std::collections::BTreeMap;

use tria_scene::{NodeId, Scene};

use crate::{BodyId, PhysicsWorld};

/// Deterministic bidirectional mapping between [`BodyId`] and [`NodeId`].
///
/// Uses [`BTreeMap`] internally so synchronization order is invariant across runs
/// and platforms.
#[derive(Clone, Debug, Default)]
pub struct PhysicsBridge {
    body_to_node: BTreeMap<BodyId, NodeId>,
    node_to_body: BTreeMap<NodeId, BodyId>,
}

impl PhysicsBridge {
    /// Creates an empty bridge.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Associates a physics body with a scene node, replacing any prior pairing for either ID.
    pub fn bind(&mut self, body: BodyId, node: NodeId) {
        if let Some(old_node) = self.body_to_node.insert(body, node)
            && old_node != node
        {
            self.node_to_body.remove(&old_node);
        }
        if let Some(old_body) = self.node_to_body.insert(node, body)
            && old_body != body
        {
            self.body_to_node.remove(&old_body);
        }
    }

    /// Removes any mapping referencing `body`.
    pub fn unbind_body(&mut self, body: BodyId) -> Option<NodeId> {
        let node = self.body_to_node.remove(&body)?;
        self.node_to_body.remove(&node);
        Some(node)
    }

    /// Removes any mapping referencing `node`.
    pub fn unbind_node(&mut self, node: NodeId) -> Option<BodyId> {
        let body = self.node_to_body.remove(&node)?;
        self.body_to_node.remove(&body);
        Some(body)
    }

    /// Returns the scene node bound to `body`, if any.
    #[must_use]
    pub fn node_for(&self, body: BodyId) -> Option<NodeId> {
        self.body_to_node.get(&body).copied()
    }

    /// Returns the physics body bound to `node`, if any.
    #[must_use]
    pub fn body_for(&self, node: NodeId) -> Option<BodyId> {
        self.node_to_body.get(&node).copied()
    }

    /// Number of active body-to-node bindings.
    #[must_use]
    pub fn len(&self) -> usize {
        self.body_to_node.len()
    }

    /// Returns `true` when no bindings are registered.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.body_to_node.is_empty()
    }

    /// Read-only view of all bindings in deterministic [`BodyId`] order.
    #[must_use]
    pub fn bindings(&self) -> &BTreeMap<BodyId, NodeId> {
        &self.body_to_node
    }

    /// Pushes simulated body positions and rotations into the bound scene nodes,
    /// preserving each node's authored local scale.
    ///
    /// Returns the count of nodes updated.
    pub fn sync_to_scene(&self, world: &PhysicsWorld, scene: &mut Scene) -> usize {
        let mut updated = 0;
        for (&body_id, &node_id) in &self.body_to_node {
            let Some(body) = world.body(body_id) else {
                continue;
            };
            let Some(mut node) = scene.node_mut(node_id) else {
                continue;
            };
            let tr = node.transform_mut();
            tr.set_translation(body.position);
            tr.set_rotation(body.rotation);
            updated += 1;
        }
        updated
    }

    /// Pulls local node translations and rotations from `scene` into the bound physics bodies,
    /// waking bodies whose pose changed.
    ///
    /// Returns the count of bodies updated.
    pub fn sync_from_scene(&self, scene: &Scene, world: &mut PhysicsWorld) -> usize {
        let mut updated = 0;
        for (&body_id, &node_id) in &self.body_to_node {
            let Some(node) = scene.node(node_id) else {
                continue;
            };
            let Some(body) = world.body_mut(body_id) else {
                continue;
            };
            let tr = *node.transform();
            if body.position != tr.translation() || body.rotation != tr.rotation() {
                body.position = tr.translation();
                body.rotation = tr.rotation();
                body.wake();
                updated += 1;
            }
        }
        updated
    }
}
