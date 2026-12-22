//! Immutable per-frame scene extraction for rendering.

use tria_math::Mat4;
use tria_scene::{NodeId, Scene, SceneError};

/// A node copied into an immutable render-world snapshot.
#[derive(Clone, Debug, PartialEq)]
pub struct RenderNode {
    /// Stable authoring-scene node identifier.
    pub node_id: NodeId,
    /// Parent node, if any.
    pub parent_id: Option<NodeId>,
    /// Debug/display name copied from the authoring scene.
    pub name: String,
    /// World transform at extraction time.
    pub world_transform: Mat4,
    /// Effective visibility, including invisible ancestors.
    pub visible: bool,
}

/// Failure while extracting the authoring scene.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WorldExtractError {
    /// A scene node had an invalid transform or a broken hierarchy.
    InvalidScene {
        /// Underlying scene graph or transform error.
        source: SceneError,
    },
}

impl std::fmt::Display for WorldExtractError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let Self::InvalidScene { source } = self;
        write!(f, "{source}")
    }
}

impl std::error::Error for WorldExtractError {}

/// Immutable, contiguous scene snapshot intended for renderer consumption.
///
/// The snapshot owns copied names and transforms. It does not borrow the mutable
/// authoring scene, allowing subsequent render preparation without borrowing application state.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct RenderWorld {
    nodes: Vec<RenderNode>,
}

impl RenderWorld {
    /// Extracts all nodes in deterministic depth-first order.
    ///
    /// Effective visibility is inherited: an invisible parent hides all descendants.
    pub fn extract(scene: &Scene) -> Result<Self, WorldExtractError> {
        let mut nodes = Vec::with_capacity(scene.len());
        scene
            .visit_world(|item, node| {
                nodes.push(RenderNode {
                    node_id: item.id,
                    parent_id: item.parent,
                    name: node.name().to_owned(),
                    world_transform: item.world,
                    visible: item.visible,
                });
            })
            .map_err(|source| WorldExtractError::InvalidScene { source })?;
        Ok(Self { nodes })
    }

    /// Nodes in stable depth-first preorder.
    #[must_use]
    pub fn nodes(&self) -> &[RenderNode] {
        &self.nodes
    }

    /// Number of extracted nodes.
    #[must_use]
    pub fn len(&self) -> usize {
        self.nodes.len()
    }

    /// Whether the snapshot is empty.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.nodes.is_empty()
    }

    /// Number of effectively visible nodes.
    #[must_use]
    pub fn visible_count(&self) -> usize {
        self.nodes.iter().filter(|node| node.visible).count()
    }
}

#[cfg(test)]
mod tests {
    use super::RenderWorld;
    use tria_scene::{Node, Scene};

    #[test]
    fn extracts_immutable_depth_first_snapshot() {
        let mut scene = Scene::new();
        let root = scene.add_root(Node::new("root")).unwrap();
        scene.add_child(root, Node::new("mesh")).unwrap();
        let world = RenderWorld::extract(&scene).unwrap();

        let names: Vec<_> = world
            .nodes()
            .iter()
            .map(|node| node.name.as_str())
            .collect();
        assert_eq!(names, vec!["root", "mesh"]);
        assert_eq!(world.visible_count(), 2);
    }

    #[test]
    fn invisible_ancestor_hides_descendants() {
        let mut scene = Scene::new();
        let mut root = Node::new("hidden-root");
        root.set_visible(false);
        let root_id = scene.add_root(root).unwrap();
        scene.add_child(root_id, Node::new("child")).unwrap();
        let world = RenderWorld::extract(&scene).unwrap();

        assert_eq!(world.visible_count(), 0);
        assert!(!world.nodes()[1].visible);
    }
}
