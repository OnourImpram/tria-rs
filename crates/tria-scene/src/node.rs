use crate::Transform;

/// Stable process-local identifier. IDs are never recycled or shared across scenes.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq, Ord, PartialOrd)]
pub struct NodeId(pub(crate) u64);

impl NodeId {
    /// Returns a process-local number for diagnostics, not for persistence.
    #[must_use]
    pub const fn get(self) -> u64 {
        self.0
    }
}

/// A node in the authoring scene graph.
#[derive(Clone, Debug)]
pub struct Node {
    id: Option<NodeId>,
    name: String,
    transform: Transform,
    parent: Option<NodeId>,
    children: Vec<NodeId>,
    visible: bool,
}

impl Node {
    /// Creates an unattached node.
    #[must_use]
    pub fn new(name: impl Into<String>) -> Self {
        Self {
            id: None,
            name: name.into(),
            transform: Transform::IDENTITY,
            parent: None,
            children: Vec::new(),
            visible: true,
        }
    }

    /// Node identifier, available after insertion into a scene.
    #[must_use]
    pub const fn id(&self) -> Option<NodeId> {
        self.id
    }

    /// Human-readable node name.
    #[must_use]
    pub fn name(&self) -> &str {
        &self.name
    }

    /// Replaces the display name without changing the node's identity.
    pub fn set_name(&mut self, name: impl Into<String>) {
        self.name = name.into();
    }

    /// Local transform.
    #[must_use]
    pub const fn transform(&self) -> &Transform {
        &self.transform
    }

    /// Mutable local transform.
    pub fn transform_mut(&mut self) -> &mut Transform {
        &mut self.transform
    }

    /// Parent node identifier.
    #[must_use]
    pub const fn parent(&self) -> Option<NodeId> {
        self.parent
    }

    /// Child node identifiers in insertion order.
    #[must_use]
    pub fn children(&self) -> &[NodeId] {
        &self.children
    }

    /// Visibility flag.
    #[must_use]
    pub const fn is_visible(&self) -> bool {
        self.visible
    }

    /// Sets visibility.
    pub fn set_visible(&mut self, visible: bool) {
        self.visible = visible;
    }

    pub(crate) fn attach(&mut self, id: NodeId, parent: Option<NodeId>) {
        self.id = Some(id);
        self.parent = parent;
        // Cloning an attached node must not import the old hierarchy.
        self.children.clear();
    }

    pub(crate) fn assign_parent(&mut self, parent: Option<NodeId>) {
        self.parent = parent;
    }

    pub(crate) fn push_child(&mut self, child: NodeId) {
        self.children.push(child);
    }

    pub(crate) fn detach_child(&mut self, child: NodeId) {
        self.children.retain(|id| *id != child);
    }
}

/// A node edit guard. It exposes authored fields and all read-only queries,
/// while leaving structural edits to [`crate::Scene`].
///
/// A bare `&mut Node` would allow replacing the whole node, including its
/// ID and links, using safe operations such as `std::mem::swap`.
#[derive(Debug)]
pub struct NodeMut<'a>(pub(crate) &'a mut Node);

impl core::ops::Deref for NodeMut<'_> {
    type Target = Node;

    fn deref(&self) -> &Node {
        self.0
    }
}

impl NodeMut<'_> {
    /// Mutable local transform.
    pub fn transform_mut(&mut self) -> &mut Transform {
        self.0.transform_mut()
    }

    /// Replaces the local visibility flag.
    pub fn set_visible(&mut self, visible: bool) {
        self.0.set_visible(visible);
    }

    /// Replaces the display name.
    pub fn set_name(&mut self, name: impl Into<String>) {
        self.0.set_name(name);
    }
}
