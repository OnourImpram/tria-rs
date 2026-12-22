use std::sync::atomic::{AtomicU64, Ordering};

use tria_math::Mat4;

use crate::{Node, NodeId, NodeMap, NodeMut, Transform};

/// Errors returned by scene graph operations and world-transform evaluation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SceneError {
    /// The referenced parent node does not exist in this scene.
    MissingParent,
    /// The requested node does not exist in this scene.
    MissingNode,
    /// A transform is invalid or cannot be represented by a local TRS.
    InvalidTransform,
    /// Moving a node beneath itself or one of its descendants would form a cycle.
    Cycle,
    /// All process-local identifiers have been allocated.
    IdExhausted,
}

impl std::fmt::Display for SceneError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::MissingParent => "parent is not in this scene. Add it first, and use NodeIds only with the scene that made them",
            Self::MissingNode => "node is not in this scene. It was removed, or its NodeId belongs to another scene",
            Self::InvalidTransform => "invalid transform: translation, rotation and scale must be finite and the rotation quaternion must not be zero",
            Self::Cycle => "cannot move a node under itself or one of its descendants",
            Self::IdExhausted => "node identifier space exhausted",
        })
    }
}

impl std::error::Error for SceneError {}

/// One evaluated node in a world-space snapshot.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WorldNode {
    /// Stable node identifier.
    pub id: NodeId,
    /// Parent, which appears earlier in a depth-first snapshot.
    pub parent: Option<NodeId>,
    /// Parent world multiplied by the authored local transform.
    pub world: Mat4,
    /// Effective visibility, including all ancestors.
    pub visible: bool,
}

/// State of a [`Scene`] for caches. Equal values stand for the same scene without an edit in
/// between, in this process.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SceneRevision {
    scene: u64,
    edits: u64,
}

impl Default for SceneRevision {
    fn default() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        Self {
            scene: NEXT.fetch_add(1, Ordering::Relaxed),
            edits: 0,
        }
    }
}

/// Forest with stable, process-local identifiers and ordered siblings.
#[derive(Debug, Default)]
pub struct Scene {
    nodes: NodeMap<Node>,
    roots: Vec<NodeId>,
    // Every method that takes `&mut self` and may edit counts up.
    revision: SceneRevision,
}

impl Scene {
    /// Creates an empty scene.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Changes with every edit of a node or of the hierarchy, also with [`Self::node_mut`]
    /// alone. A cache of world transforms is valid while this stays equal.
    #[must_use]
    pub const fn revision(&self) -> SceneRevision {
        self.revision
    }

    /// Inserts a root. Cloning an existing node copies only its authored properties.
    pub fn add_root(&mut self, node: Node) -> Result<NodeId, SceneError> {
        self.insert(node, None)
    }

    /// Inserts a node beneath an existing parent.
    pub fn add_child(&mut self, parent: NodeId, node: Node) -> Result<NodeId, SceneError> {
        if !self.nodes.contains_key(&parent) {
            return Err(SceneError::MissingParent);
        }
        self.insert(node, Some(parent))
    }

    fn insert(&mut self, mut node: Node, parent: Option<NodeId>) -> Result<NodeId, SceneError> {
        // Only uniqueness needs synchronization. Each scene owns its own nodes.
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let mut current = NEXT.load(Ordering::Relaxed);
        let number = loop {
            let next = current.checked_add(1).ok_or(SceneError::IdExhausted)?;
            match NEXT.compare_exchange_weak(current, next, Ordering::Relaxed, Ordering::Relaxed) {
                Ok(_) => break current,
                Err(observed) => current = observed,
            }
        };
        let id = NodeId(number);
        node.attach(id, parent);
        self.nodes.insert(id, node);
        self.link(id, parent);
        Ok(id)
    }

    fn link(&mut self, id: NodeId, parent: Option<NodeId>) {
        self.revision.edits += 1;
        if let Some(parent) = parent {
            self.nodes
                .get_mut(&parent)
                .expect("validated parent")
                .push_child(id);
        } else {
            self.roots.push(id);
        }
    }

    fn unlink(&mut self, id: NodeId, parent: Option<NodeId>) {
        self.revision.edits += 1;
        if let Some(parent) = parent {
            self.nodes
                .get_mut(&parent)
                .expect("linked parent")
                .detach_child(id);
        } else {
            self.roots.retain(|root| *root != id);
        }
    }

    /// Moves a subtree to the end of its new sibling list. Local TRS is unchanged.
    /// Pass `None` to promote a node to a root. Same-parent moves are no-ops.
    pub fn reparent(&mut self, id: NodeId, parent: Option<NodeId>) -> Result<(), SceneError> {
        self.move_node(id, parent, false)
    }

    /// Reparents a node while preserving its world matrix to floating-point precision.
    ///
    /// Returns [`SceneError::InvalidTransform`] if the new parent is singular or
    /// the resulting local transform cannot be decomposed to a non-singular TRS.
    /// Failed operations leave all links, order and transforms intact.
    pub fn reparent_preserving_world(
        &mut self,
        id: NodeId,
        parent: Option<NodeId>,
    ) -> Result<(), SceneError> {
        self.move_node(id, parent, true)
    }

    fn move_node(
        &mut self,
        id: NodeId,
        parent: Option<NodeId>,
        preserve: bool,
    ) -> Result<(), SceneError> {
        let old = self.node(id).ok_or(SceneError::MissingNode)?.parent();
        if old == parent {
            return Ok(());
        }
        let mut cursor = parent;
        while let Some(ancestor) = cursor {
            if ancestor == id {
                return Err(SceneError::Cycle);
            }
            cursor = self
                .node(ancestor)
                .ok_or(SceneError::MissingParent)?
                .parent();
        }
        let local = if preserve {
            let world = self.world_matrix(id)?;
            let local_matrix = match parent {
                Some(parent) => self
                    .world_matrix(parent)?
                    .inverse()
                    .ok_or(SceneError::InvalidTransform)?
                    .mul_mat4(world),
                None => world,
            };
            Some(Transform::from_matrix(local_matrix).ok_or(SceneError::InvalidTransform)?)
        } else {
            None
        };
        self.unlink(id, old);
        self.link(id, parent);
        let node = self.nodes.get_mut(&id).expect("validated node");
        node.assign_parent(parent);
        if let Some(transform) = local {
            *node.transform_mut() = transform;
        }
        Ok(())
    }

    /// Removes an entire subtree. Returns retired IDs in depth-first preorder
    /// so callers can remove corresponding render bindings and animation tracks.
    pub fn remove_subtree(&mut self, id: NodeId) -> Result<Vec<NodeId>, SceneError> {
        let parent = self.node(id).ok_or(SceneError::MissingNode)?.parent();
        self.unlink(id, parent);
        let mut pending = vec![id];
        let mut retired = Vec::new();
        while let Some(next) = pending.pop() {
            let node = self.nodes.remove(&next).expect("linked node");
            pending.extend(node.children().iter().rev().copied());
            retired.push(next);
        }
        Ok(retired)
    }

    /// Looks up a node by identifier.
    #[must_use]
    pub fn node(&self, id: NodeId) -> Option<&Node> {
        self.nodes.get(&id)
    }

    /// Mutably accesses authored properties without exposing structural mutation.
    pub fn node_mut(&mut self, id: NodeId) -> Option<NodeMut<'_>> {
        self.revision.edits += 1;
        self.nodes.get_mut(&id).map(NodeMut)
    }

    /// Root node identifiers in insertion order.
    #[must_use]
    pub fn roots(&self) -> &[NodeId] {
        &self.roots
    }

    /// Number of nodes in the scene.
    #[must_use]
    pub fn len(&self) -> usize {
        self.nodes.len()
    }

    /// Whether the scene contains no nodes.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.nodes.is_empty()
    }

    /// Computes a single world matrix by composing ancestors from the root down.
    pub fn world_matrix(&self, id: NodeId) -> Result<Mat4, SceneError> {
        let mut chain = Vec::new();
        let mut cursor = Some(id);
        while let Some(current) = cursor {
            let node = self.node(current).ok_or(SceneError::MissingNode)?;
            chain.push(node);
            cursor = node.parent();
        }
        chain.into_iter().rev().try_fold(Mat4::IDENTITY, compose)
    }

    /// Visits all nodes in deterministic depth-first preorder without recursion.
    /// A callback may see a partial traversal if a later transform is invalid.
    pub fn visit_world(&self, mut visit: impl FnMut(WorldNode, &Node)) -> Result<(), SceneError> {
        // Keep one iterator per active depth. A wide, flat forest needs
        // just the root iterator, regardless of how many objects it holds.
        let mut stack = vec![(self.roots.iter(), Mat4::IDENTITY, true)];
        while let Some((siblings, parent_world, parent_visible)) = stack.last_mut() {
            let Some(&id) = siblings.next() else {
                stack.pop();
                continue;
            };
            let node = self.node(id).ok_or(SceneError::MissingNode)?;
            let world = compose(*parent_world, node)?;
            let visible = *parent_visible && node.is_visible();
            visit(
                WorldNode {
                    id,
                    parent: node.parent(),
                    world,
                    visible,
                },
                node,
            );
            if !node.children().is_empty() {
                stack.push((node.children().iter(), world, visible));
            }
        }
        Ok(())
    }

    /// Returns transforms and inherited visibility in depth-first preorder.
    pub fn world_nodes(&self) -> Result<Vec<WorldNode>, SceneError> {
        let mut result = Vec::with_capacity(self.len());
        self.visit_world(|item, _| result.push(item))?;
        Ok(result)
    }

    /// Returns world matrices in deterministic depth-first preorder.
    pub fn world_matrices(&self) -> Result<Vec<(NodeId, Mat4)>, SceneError> {
        let mut result = Vec::with_capacity(self.len());
        self.visit_world(|item, _| result.push((item.id, item.world)))?;
        Ok(result)
    }
}

fn compose(parent_world: Mat4, node: &Node) -> Result<Mat4, SceneError> {
    let local = node
        .transform()
        .matrix()
        .ok_or(SceneError::InvalidTransform)?;
    if node.parent().is_none() {
        return Ok(local);
    }
    let world = parent_world.mul_mat4(local);
    world
        .is_finite()
        .then_some(world)
        .ok_or(SceneError::InvalidTransform)
}

#[cfg(test)]
mod tests {
    use super::{Node, Scene, SceneError};

    #[test]
    fn inserts_root_and_child_with_stable_relationships() {
        let mut scene = Scene::new();
        let root = scene.add_root(Node::new("root")).unwrap();
        let child = scene.add_child(root, Node::new("child")).unwrap();

        assert_eq!(scene.node(child).unwrap().parent(), Some(root));
        assert_eq!(scene.node(root).unwrap().children(), &[child]);
        assert_eq!(scene.len(), 2);
    }

    #[test]
    fn every_edit_changes_the_revision() {
        let mut scene = Scene::new();
        let mut last = scene.revision();
        let mut changed = |scene: &Scene| {
            let now = scene.revision();
            std::mem::replace(&mut last, now) != now
        };
        assert!(!changed(&scene));
        let a = scene.add_root(Node::new("a")).unwrap();
        assert!(changed(&scene));
        let b = scene.add_child(a, Node::new("b")).unwrap();
        assert!(changed(&scene));
        scene.node_mut(b).unwrap().set_visible(false);
        assert!(changed(&scene));
        scene.reparent(b, None).unwrap();
        assert!(changed(&scene));
        scene.reparent_preserving_world(b, Some(a)).unwrap();
        assert!(changed(&scene));
        scene.remove_subtree(a).unwrap();
        assert!(changed(&scene));

        // Reading does not count, and two scenes never agree.
        assert!(scene.world_nodes().unwrap().is_empty() && !changed(&scene));
        assert_ne!(Scene::new().revision(), Scene::new().revision());
    }

    #[test]
    fn world_matrix_composes_parent_and_child() {
        use tria_math::Vec3;

        let mut scene = Scene::new();
        let mut parent = Node::new("parent");
        parent
            .transform_mut()
            .set_translation(Vec3::new(2.0, 0.0, 0.0));
        let parent_id = scene.add_root(parent).unwrap();

        let mut child = Node::new("child");
        child
            .transform_mut()
            .set_translation(Vec3::new(0.0, 3.0, 0.0));
        let child_id = scene.add_child(parent_id, child).unwrap();

        assert_eq!(
            scene
                .world_matrix(child_id)
                .unwrap()
                .transform_point(Vec3::ZERO),
            Some(Vec3::new(2.0, 3.0, 0.0))
        );
    }

    #[test]
    fn rejects_non_normalizable_rotation_during_world_evaluation() {
        use tria_math::Quat;

        let mut scene = Scene::new();
        let mut node = Node::new("invalid-rotation");
        node.transform_mut()
            .set_rotation(Quat::new(0.0, 0.0, 0.0, 0.0));
        let id = scene.add_root(node).unwrap();

        assert_eq!(scene.world_matrix(id), Err(SceneError::InvalidTransform));
    }

    #[test]
    fn world_matrix_list_is_depth_first() {
        let mut scene = Scene::new();
        let a = scene.add_root(Node::new("a")).unwrap();
        let b = scene.add_child(a, Node::new("b")).unwrap();
        let c = scene.add_root(Node::new("c")).unwrap();

        let ids: Vec<_> = scene
            .world_matrices()
            .unwrap()
            .into_iter()
            .map(|entry| entry.0)
            .collect();
        assert_eq!(ids, vec![a, b, c]);
    }

    #[test]
    fn rejects_unknown_parent_without_mutating_scene() {
        let mut scene = Scene::new();
        assert_eq!(
            scene.add_child(super::NodeId(999), Node::new("orphan")),
            Err(SceneError::MissingParent)
        );
        assert!(scene.is_empty());
    }
}
