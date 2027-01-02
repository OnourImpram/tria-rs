//! Scene layers, semantic tags, snapshot/diff telemetry, and query filters for Tria.rs.

use std::collections::{BTreeMap, BTreeSet};

use crate::{NodeId, Scene, Transform};

/// 32-bit visibility / culling layer bitmask.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct LayerMask(pub u32);

impl LayerMask {
    /// Default primary render layer (bit 0).
    pub const DEFAULT: Self = Self(1);
    /// Matches all 32 layers.
    pub const ALL: Self = Self(u32::MAX);
    /// Matches no layers.
    pub const NONE: Self = Self(0);

    /// Creates a mask containing a single layer index (`0..32`).
    #[must_use]
    pub const fn layer(index: u32) -> Self {
        if index < 32 {
            Self(1_u32 << index)
        } else {
            Self(0)
        }
    }

    /// Returns `true` if `self` and `other` share at least one active layer bit.
    #[must_use]
    pub const fn intersects(self, other: Self) -> bool {
        (self.0 & other.0) != 0
    }

    /// Returns the union of two layer masks.
    #[must_use]
    pub const fn union(self, other: Self) -> Self {
        Self(self.0 | other.0)
    }
}

impl Default for LayerMask {
    fn default() -> Self {
        Self::DEFAULT
    }
}

/// Optional metadata sidecar for scene nodes: visibility, layers, tags, and custom key-value attributes.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct NodeMetadata {
    /// Whether the node is visible for rendering.
    pub visible: bool,
    /// Layer bitmask for selective camera/pass filtering.
    pub layers: LayerMask,
    /// Semantic tags (e.g. `"hero"`, `"collider"`, `"static"`).
    pub tags: BTreeSet<String>,
    /// Arbitrary string properties.
    pub properties: BTreeMap<String, String>,
}

impl Default for NodeMetadata {
    fn default() -> Self {
        Self {
            visible: true,
            layers: LayerMask::DEFAULT,
            tags: BTreeSet::new(),
            properties: BTreeMap::new(),
        }
    }
}

/// Auxiliary metadata index keyed by [`NodeId`] that composes cleanly with [`Scene`].
#[derive(Clone, Debug, Default)]
pub struct SceneQueryIndex {
    meta: BTreeMap<u64, NodeMetadata>,
}

impl SceneQueryIndex {
    /// Creates an empty metadata index.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Gets or creates mutable [`NodeMetadata`] for `id`.
    pub fn entry_mut(&mut self, id: NodeId) -> &mut NodeMetadata {
        self.meta.entry(id.get()).or_default()
    }

    /// Returns metadata for `id` if present.
    #[must_use]
    pub fn get(&self, id: NodeId) -> Option<&NodeMetadata> {
        self.meta.get(&id.get())
    }

    /// Adds a semantic tag to `id`.
    pub fn add_tag(&mut self, id: NodeId, tag: impl Into<String>) {
        self.entry_mut(id).tags.insert(tag.into());
    }

    /// Returns `true` if `id` carries `tag`.
    #[must_use]
    pub fn has_tag(&self, id: NodeId, tag: &str) -> bool {
        self.get(id).is_some_and(|m| m.tags.contains(tag))
    }

    /// Sets metadata visibility for `id`.
    pub fn set_visible(&mut self, id: NodeId, visible: bool) {
        self.entry_mut(id).visible = visible;
    }

    /// Sets metadata layer mask for `id`.
    pub fn set_layers(&mut self, id: NodeId, layers: LayerMask) {
        self.entry_mut(id).layers = layers;
    }

    /// Removes metadata associated with `id`.
    pub fn remove(&mut self, id: NodeId) -> Option<NodeMetadata> {
        self.meta.remove(&id.get())
    }

    /// Drops metadata entries for nodes that no longer exist in `scene`.
    /// Retains all live IDs, independently of world-transform validity.
    pub fn prune(&mut self, scene: &Scene) {
        self.meta.retain(|id, _| scene.node(NodeId(*id)).is_some());
    }

    /// Queries all nodes in `scene` that are visible, match `layer_mask`, and contain `required_tag` (if any).
    /// Authored visibility is inherited from ancestors; metadata visibility,
    /// layers and tags are filters on each individual node.
    #[must_use]
    pub fn query_nodes(
        &self,
        scene: &Scene,
        layer_mask: LayerMask,
        required_tag: Option<&str>,
    ) -> Vec<NodeId> {
        let mut out = Vec::new();
        let _ = scene.visit_world(|wn, _node| {
            let id = wn.id;
            let meta = self.get(id);
            let visible = wn.visible && meta.is_none_or(|m| m.visible);
            let layers = meta.map_or(LayerMask::DEFAULT, |m| m.layers);
            if !visible || !layers.intersects(layer_mask) {
                return;
            }
            if let Some(tag) = required_tag {
                let has_tag = meta.is_some_and(|m| m.tags.contains(tag));
                if !has_tag {
                    return;
                }
            }
            out.push(id);
        });
        out
    }
}

/// Immutable transform snapshot of a [`Scene`] for deterministic undo/diff inspection.
#[derive(Clone, Debug, PartialEq)]
pub struct SceneSnapshot {
    /// Captured local transforms keyed by raw node ID.
    pub transforms: BTreeMap<u64, Transform>,
}

/// Structural and transform differences between two [`SceneSnapshot`]s.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SceneDiff {
    /// Node IDs added since the baseline snapshot.
    pub added: Vec<u64>,
    /// Node IDs removed since the baseline snapshot.
    pub removed: Vec<u64>,
    /// Node IDs whose local transform changed.
    pub transformed: Vec<u64>,
}

impl SceneSnapshot {
    /// Captures all current node local transforms from `scene`, independently
    /// of world-transform validity.
    #[must_use]
    pub fn capture(scene: &Scene) -> Self {
        let transforms = scene
            .authored_local_transforms()
            .map(|(id, transform)| (id.get(), transform))
            .collect();
        Self { transforms }
    }

    /// Computes a deterministic [`SceneDiff`] from `self` (before) to `after`.
    #[must_use]
    pub fn diff(&self, after: &Self) -> SceneDiff {
        let mut added = Vec::new();
        let mut removed = Vec::new();
        let mut transformed = Vec::new();

        for (&id, &t_after) in &after.transforms {
            match self.transforms.get(&id) {
                None => added.push(id),
                Some(&t_before) if t_before != t_after => transformed.push(id),
                Some(_) => {}
            }
        }
        for &id in self.transforms.keys() {
            if !after.transforms.contains_key(&id) {
                removed.push(id);
            }
        }

        SceneDiff {
            added,
            removed,
            transformed,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_math::Vec3;

    #[test]
    fn layer_tags_and_snapshot_diff_work() {
        let mut scene = Scene::new();
        let a = scene.add_root(crate::Node::new("hero")).unwrap();
        let b = scene.add_root(crate::Node::new("prop")).unwrap();

        let mut index = SceneQueryIndex::new();
        index.add_tag(a, "hero");
        index.entry_mut(b).layers = LayerMask::layer(2);

        let heroes = index.query_nodes(&scene, LayerMask::DEFAULT, Some("hero"));
        assert_eq!(heroes, vec![a]);

        let snap1 = SceneSnapshot::capture(&scene);
        *scene.node_mut(a).unwrap().transform_mut() = Transform::new(
            Vec3::new(1.0, 2.0, 3.0),
            tria_math::Quat::IDENTITY,
            Vec3::ONE,
        );
        let c = scene.add_root(crate::Node::new("new_item")).unwrap();
        let snap2 = SceneSnapshot::capture(&scene);

        let diff = snap1.diff(&snap2);
        assert_eq!(diff.added, vec![c.get()]);
        assert_eq!(diff.transformed, vec![a.get()]);
        assert!(diff.removed.is_empty());

        let _ = scene.remove_subtree(b);
        index.prune(&scene);
        assert!(index.get(b).is_none());
        assert!(index.has_tag(a, "hero"));
    }
}
