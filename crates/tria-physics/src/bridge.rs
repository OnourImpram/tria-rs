//! Deterministic bridge synchronizing [`PhysicsWorld`] bodies with a [`tria_scene::Scene`].

use std::collections::BTreeMap;

use tria_math::{Mat4, Quat, Vec3};
use tria_scene::{NodeId, Scene, Transform};

use crate::{BodyId, PhysicsWorld};

/// Why a checked world-space bridge synchronization was not applied.
///
/// Checked synchronization is all-or-nothing; none of the bound nodes or
/// bodies are changed when an error is returned.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BridgeSyncError {
    /// The bridge references a body absent from this physics world.
    MissingBody(BodyId),
    /// The bridge or a required ancestor references a node absent from this scene.
    MissingNode(NodeId),
    /// A body's desired world-space position or rotation is invalid.
    InvalidBodyPose(BodyId),
    /// An authored node transform is nonfinite, has an invalid rotation,
    /// or has a zero or negative scale component.
    InvalidSceneTransform(NodeId),
    /// A required world transform is singular/sheared, or the desired pose
    /// cannot be represented using the existing local scale.
    UnrepresentableWorldPose(NodeId),
}

impl std::fmt::Display for BridgeSyncError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match *self {
            Self::MissingBody(id) => write!(f, "missing physics body {}", id.0),
            Self::MissingNode(id) => write!(f, "missing scene node {}", id.get()),
            Self::InvalidBodyPose(id) => write!(f, "invalid world pose of physics body {}", id.0),
            Self::InvalidSceneTransform(id) => write!(
                f,
                "scene node {} requires finite translation, a valid rotation and positive scale",
                id.get()
            ),
            Self::UnrepresentableWorldPose(id) => write!(
                f,
                "world pose of scene node {} is not representable by its local TRS",
                id.get()
            ),
        }
    }
}

impl std::error::Error for BridgeSyncError {}

#[derive(Clone, Copy, PartialEq, Eq)]
enum SyncDirection {
    ToScene,
    FromScene,
}

struct StagedBinding {
    body: BodyId,
    node: NodeId,
    local: Transform,
    world: Transform,
}

fn positive_scale(scale: Vec3) -> bool {
    scale.is_finite() && scale.x > 0.0 && scale.y > 0.0 && scale.z > 0.0
}

// Avoid replacing a quaternion solely by its equivalent negative.
fn same_hemisphere(rotation: Quat, reference: Quat) -> Quat {
    if rotation.dot(reference) < 0.0 {
        Quat::new(-rotation.w, -rotation.x, -rotation.y, -rotation.z)
    } else {
        rotation
    }
}

// Check the actual composed f32 transform, not just the inverse
// calculation. For instance, large inverse translations can cancel away
// a perfectly finite small requested world position.
fn matches_world_pose(actual: Transform, position: Vec3, rotation: Quat) -> bool {
    let position_ok = actual
        .translation()
        .to_array()
        .into_iter()
        .zip(position.to_array())
        .all(|(actual, target)| {
            let tolerance = 1e-5_f64.max(4.0 * f64::from(f32::EPSILON) * f64::from(target.abs()));
            (f64::from(actual) - f64::from(target)).abs() <= tolerance
        });
    position_ok
        && [Vec3::X, Vec3::Y, Vec3::Z].into_iter().all(|axis| {
            actual
                .rotation()
                .rotate_vec3(axis)
                .zip(rotation.rotate_vec3(axis))
                .is_some_and(|(actual, target)| actual.distance(target) <= 2e-5)
        })
}

/// Deterministic bidirectional mapping between [`BodyId`] and [`NodeId`].
///
/// Uses [`BTreeMap`] internally for stable binding order. The checked
/// world-space methods additionally synchronize parents before descendants.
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

    /// Copies simulated body positions and rotations directly into the bound
    /// node's local transform, without accounting for its ancestors. Preserves
    /// each node's authored local scale.
    ///
    /// This is the legacy local-space operation. For nested world-space pose
    /// synchronization use [`Self::sync_to_scene_world`].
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
    /// waking bodies whose pose changed, without accounting for ancestors.
    ///
    /// This is the legacy local-space operation. For nested world-space pose
    /// synchronization use [`Self::sync_from_scene_world`].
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

    /// Pushes body world-space poses into bound scene nodes, preserving each
    /// node's authored local scale and synchronizing ancestors first.
    ///
    /// Every bound node and its ancestors must have finite TRS with strictly
    /// positive scale components. Composed world transforms must be
    /// decomposable, without singular axes or shear. Nonuniform scale is
    /// allowed only when the requested world orientation remains representable
    /// with the preserved local scale. The recomposed f32 world position is
    /// checked per axis to within the larger of 1e-5 world units and
    /// `4 * f32::EPSILON * abs(target)`; rotation axes are checked to within
    /// 2e-5. These are representation checks, not physical precision claims.
    ///
    /// Missing bindings or unrepresentable poses return an error without
    /// changing any scene node or its revision. Unrelated branches are not
    /// examined. Returns the number of local transforms actually changed;
    /// repeating an identical synchronization does not edit the scene.
    /// This does not change collider dimensions or perform a physics step.
    ///
    /// ```
    /// use tria_math::{Quat, Vec3};
    /// use tria_physics::{PhysicsBridge, PhysicsWorld, RigidBody};
    /// use tria_scene::{Node, Scene, Transform};
    /// let mut scene = Scene::new();
    /// let mut parent = Node::new("parent");
    /// *parent.transform_mut() =
    ///     Transform::new(Vec3::X * 10., Quat::IDENTITY, Vec3::splat(2.));
    /// let parent = scene.add_root(parent)?;
    /// let child = scene.add_child(parent, Node::new("child"))?;
    /// let mut world = PhysicsWorld::default();
    /// let body = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 12., 0.5, 1.));
    /// let mut bridge = PhysicsBridge::new();
    /// bridge.bind(body, child);
    /// assert_eq!(bridge.sync_to_scene_world(&world, &mut scene)?, 1);
    /// assert_eq!(scene.world_matrix(child)?.transform_point(Vec3::ZERO), Some(Vec3::X * 12.));
    /// # Ok::<(), Box<dyn std::error::Error>>(())
    /// ```
    pub fn sync_to_scene_world(
        &self,
        world: &PhysicsWorld,
        scene: &mut Scene,
    ) -> Result<usize, BridgeSyncError> {
        let staged = self.stage_world_poses(world, scene, SyncDirection::ToScene)?;
        let mut changed = 0;
        for entry in staged {
            // Topology cannot change between staging and this commit: we
            // exclusively borrow the scene and only edit local transforms.
            let node = scene.node(entry.node).expect("validated scene node");
            if *node.transform() != entry.local {
                *scene
                    .node_mut(entry.node)
                    .expect("validated scene node")
                    .transform_mut() = entry.local;
                changed += 1;
            }
        }
        Ok(changed)
    }

    /// Pulls decomposed world-space positions and rotations into the bound
    /// physics bodies, waking only bodies whose represented pose changes.
    ///
    /// The bound nodes and their ancestors must have finite TRS with strictly
    /// positive scales and shear-free, nonsingular composed world transforms,
    /// as in [`Self::sync_to_scene_world`]. Missing bindings or invalid poses
    /// return an error without changing any body. Unrelated scene branches
    /// are not examined. Returns the count of bodies actually changed.
    /// Collider dimensions, velocities and accumulated forces are unchanged;
    /// this is a pose edit, not swept movement or a contact query.
    pub fn sync_from_scene_world(
        &self,
        scene: &Scene,
        world: &mut PhysicsWorld,
    ) -> Result<usize, BridgeSyncError> {
        let staged = self.stage_world_poses(world, scene, SyncDirection::FromScene)?;
        let mut changed = 0;
        for entry in staged {
            let body = world.body_mut(entry.body).expect("validated physics body");
            let position = entry.world.translation();
            let rotation = same_hemisphere(entry.world.rotation(), body.rotation);
            if body.position != position || body.rotation != rotation {
                body.position = position;
                body.rotation = rotation;
                body.wake();
                changed += 1;
            }
        }
        Ok(changed)
    }

    /// Only bound nodes and their ancestors, ordered by depth and node ID.
    /// Cache each previously visited path so no whole-scene traversal or
    /// recursive graph walk is required.
    fn relevant_nodes(
        &self,
        world: &PhysicsWorld,
        scene: &Scene,
    ) -> Result<Vec<NodeId>, BridgeSyncError> {
        let mut depths: BTreeMap<NodeId, usize> = BTreeMap::new();
        for (&body, &node) in &self.body_to_node {
            world.body(body).ok_or(BridgeSyncError::MissingBody(body))?;
            let mut path = Vec::new();
            let mut cursor = Some(node);
            while let Some(id) = cursor {
                if depths.contains_key(&id) {
                    break;
                }
                let at = scene.node(id).ok_or(BridgeSyncError::MissingNode(id))?;
                path.push(id);
                cursor = at.parent();
            }
            let depth = cursor.map_or(0, |id| depths[&id] + 1);
            for (offset, id) in path.into_iter().rev().enumerate() {
                depths.insert(id, depth + offset);
            }
        }
        let mut ordered: Vec<_> = depths.into_iter().map(|(id, depth)| (depth, id)).collect();
        ordered.sort_unstable();
        Ok(ordered.into_iter().map(|(_, id)| id).collect())
    }

    /// Evaluate all relevant authored or proposed local transforms in
    /// parent-first order. Neither scene nor physics state is mutated.
    fn stage_world_poses(
        &self,
        world: &PhysicsWorld,
        scene: &Scene,
        direction: SyncDirection,
    ) -> Result<Vec<StagedBinding>, BridgeSyncError> {
        let nodes = self.relevant_nodes(world, scene)?;
        let mut composed: BTreeMap<NodeId, (Mat4, Transform)> = BTreeMap::new();
        let mut staged = Vec::with_capacity(self.len());
        for id in nodes {
            let node = scene.node(id).ok_or(BridgeSyncError::MissingNode(id))?;
            let original = *node.transform();
            let original_matrix = original
                .matrix()
                .filter(|_| positive_scale(original.scale()))
                .ok_or(BridgeSyncError::InvalidSceneTransform(id))?;
            let parent = node.parent().map(|parent| composed[&parent]);
            let binding = self.body_for(id);
            let target = if direction == SyncDirection::ToScene
                && let Some(body_id) = binding
            {
                let body = world
                    .body(body_id)
                    .ok_or(BridgeSyncError::MissingBody(body_id))?;
                let rotation = body
                    .rotation
                    .try_normalize()
                    .filter(|_| body.position.is_finite())
                    .ok_or(BridgeSyncError::InvalidBodyPose(body_id))?;
                Some((body.position, rotation))
            } else {
                None
            };
            let local = if let Some((position, rotation)) = target {
                let (position, rotation) = if let Some((matrix, transform)) = parent {
                    let position = matrix
                        .inverse()
                        .and_then(|inverse| inverse.transform_point(position))
                        .ok_or(BridgeSyncError::UnrepresentableWorldPose(id))?;
                    let q = transform.rotation();
                    let rotation = (Quat::new(q.w, -q.x, -q.y, -q.z) * rotation)
                        .try_normalize()
                        .ok_or(BridgeSyncError::UnrepresentableWorldPose(id))?;
                    (position, rotation)
                } else {
                    (position, rotation)
                };
                Transform::new(
                    position,
                    same_hemisphere(rotation, original.rotation()),
                    original.scale(),
                )
            } else {
                original
            };
            let local_matrix = if target.is_some() {
                local
                    .matrix()
                    .ok_or(BridgeSyncError::UnrepresentableWorldPose(id))?
            } else {
                original_matrix
            };
            let matrix = parent.map_or(local_matrix, |(matrix, _)| matrix * local_matrix);
            let transform = Transform::from_matrix(matrix)
                .filter(|transform| positive_scale(transform.scale()))
                .ok_or(BridgeSyncError::UnrepresentableWorldPose(id))?;
            if let Some((position, rotation)) = target
                && !matches_world_pose(transform, position, rotation)
            {
                return Err(BridgeSyncError::UnrepresentableWorldPose(id));
            }
            composed.insert(id, (matrix, transform));
            if let Some(body) = binding {
                staged.push(StagedBinding {
                    body,
                    node: id,
                    local,
                    world: transform,
                });
            }
        }
        Ok(staged)
    }
}
