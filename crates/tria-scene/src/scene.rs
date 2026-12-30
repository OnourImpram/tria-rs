use std::{
    collections::{BTreeSet, HashSet},
    sync::atomic::{AtomicU64, Ordering},
};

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

/// Validation failures from [`Scene::reparent_many_preserving_world`].
/// Every returned error leaves the entire authoring scene unchanged.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BatchReparentError {
    /// A selected ID appeared more than once.
    DuplicateSelection(NodeId),
    /// Both a root and one of its descendants are selected.
    OverlappingSelection {
        /// Selected ancestor.
        ancestor: NodeId,
        /// Selected descendant.
        descendant: NodeId,
    },
    /// The new parent is missing, invalid or noninvertible.
    Destination {
        /// Requested destination parent.
        parent: NodeId,
        /// Underlying scene error.
        error: SceneError,
    },
    /// A selected subtree cannot be moved without invalidating its world pose.
    Move {
        /// Selected subtree root, including when a descendant fails validation.
        node: NodeId,
        /// Underlying scene error.
        error: SceneError,
    },
}

impl std::fmt::Display for BatchReparentError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::DuplicateSelection(id) => write!(f, "duplicate selected node {}", id.get()),
            Self::OverlappingSelection {
                ancestor,
                descendant,
            } => write!(
                f,
                "selected node {} is a descendant of selected node {}",
                descendant.get(),
                ancestor.get()
            ),
            Self::Destination { parent, error } => {
                write!(f, "batch reparent destination {}: {error}", parent.get())
            }
            Self::Move { node, error } => write!(f, "batch reparent node {}: {error}", node.get()),
        }
    }
}

impl std::error::Error for BatchReparentError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Destination { error, .. } | Self::Move { error, .. } => Some(error),
            _ => None,
        }
    }
}

/// Validation failures from [`Scene::set_world_matrix_checked`].
/// Every returned error leaves authored scene state and revision unchanged.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WorldMatrixEditError {
    /// The explicit visit limit is outside 1..=16384.
    InvalidLimit,
    /// The affected hierarchy exceeds the supplied visit limit.
    VisitLimitExceeded,
    /// The requested node is missing, retired or belongs to another scene.
    MissingNode,
    /// A visited node or hierarchy link is inconsistent.
    InvalidHierarchy,
    /// The requested matrix is not finite and affine.
    InvalidTarget,
    /// A current affected authored world matrix is invalid.
    InvalidCurrentWorld,
    /// The represented parent world cannot be inverted.
    SingularParent,
    /// The desired local TRS or its represented world cannot be reconstructed.
    UnrepresentableLocal,
    /// A descendant's staged authored world matrix is invalid.
    InvalidDescendantWorld,
    /// The bounded traversal workspace could not be reserved.
    Allocation,
}

impl std::fmt::Display for WorldMatrixEditError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::InvalidLimit => "world matrix edit limit must be an integer from 1 to 16384",
            Self::VisitLimitExceeded => "world matrix edit exceeds maxVisited",
            Self::MissingNode => "world matrix edit node is not in this scene",
            Self::InvalidHierarchy => "world matrix edit encountered an invalid hierarchy",
            Self::InvalidTarget => "world matrix edit requires a finite affine matrix",
            Self::InvalidCurrentWorld => {
                "world matrix edit encountered an invalid current world matrix"
            }
            Self::SingularParent => "world matrix edit parent is singular or unrepresentable",
            Self::UnrepresentableLocal => {
                "world matrix edit cannot reconstruct a local TRS and desired world"
            }
            Self::InvalidDescendantWorld => {
                "world matrix edit would invalidate a descendant world matrix"
            }
            Self::Allocation => "world matrix edit could not reserve traversal workspace",
        })
    }
}

impl std::error::Error for WorldMatrixEditError {}

/// Validation failures from [`Scene::authored_world_snapshot`].
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WorldSnapshotError {
    /// The explicit visit limit is outside 1..=16384.
    InvalidLimit,
    /// The selected nodes and outside ancestors exceed the visit limit.
    VisitLimitExceeded,
    /// The selected node is missing, retired or belongs to another scene.
    MissingNode,
    /// A visited node or hierarchy link is inconsistent.
    InvalidHierarchy,
    /// A visited authored world matrix is not finite and affine.
    InvalidWorld,
    /// The bounded traversal workspace could not be reserved.
    Allocation,
}

impl std::fmt::Display for WorldSnapshotError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::InvalidLimit => {
                "authored world snapshot limit must be an integer from 1 to 16384"
            }
            Self::VisitLimitExceeded => "authored world snapshot exceeds maxVisited",
            Self::MissingNode => "authored world snapshot node is not in this scene",
            Self::InvalidHierarchy => "authored world snapshot encountered an invalid hierarchy",
            Self::InvalidWorld => "authored world snapshot encountered an invalid world matrix",
            Self::Allocation => "authored world snapshot could not reserve traversal workspace",
        })
    }
}

impl std::error::Error for WorldSnapshotError {}

/// Owned, bounded authored world-space rows and their outside ancestry.
#[derive(Clone, Debug, PartialEq)]
pub struct AuthoredWorldSnapshot {
    /// The selected node and descendants, or the whole forest, in root/child preorder.
    pub nodes: Vec<WorldNode>,
    /// The selected root's outside ancestors, from the forest root to its parent.
    /// Empty when there is no selected root or that root has no parent.
    pub outside_ancestors: Vec<NodeId>,
}

/// One evaluated node in a world-space snapshot.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WorldNode {
    /// Stable node identifier.
    pub id: NodeId,
    /// Actual parent, which appears earlier in a whole forest snapshot but may
    /// be outside a selected subtree.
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

// Only uniqueness needs synchronization. Each scene owns its own nodes.
static NEXT_NODE_ID: AtomicU64 = AtomicU64::new(0);

fn reserve_ids(counter: &AtomicU64, count: u64) -> Result<u64, SceneError> {
    let mut current = counter.load(Ordering::Relaxed);
    loop {
        let next = current.checked_add(count).ok_or(SceneError::IdExhausted)?;
        match counter.compare_exchange_weak(current, next, Ordering::Relaxed, Ordering::Relaxed) {
            Ok(_) => return Ok(current),
            Err(observed) => current = observed,
        }
    }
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

    fn insert(&mut self, node: Node, parent: Option<NodeId>) -> Result<NodeId, SceneError> {
        let id = NodeId(reserve_ids(&NEXT_NODE_ID, 1)?);
        self.insert_reserved(id, node, parent);
        Ok(id)
    }

    fn insert_reserved(&mut self, id: NodeId, mut node: Node, parent: Option<NodeId>) {
        node.attach(id, parent);
        self.nodes.insert(id, node);
        self.link(id, parent);
    }

    /// Duplicate an authored subtree under `destination_parent`, or as a new root for `None`.
    ///
    /// Returns the original-to-new IDs in depth-first preorder (the first pair is the root).
    /// Nodes receive fresh process-local IDs and keep their authored name, local TRS, own
    /// visibility, and child order; the new root is appended to the destination's children.
    /// Local transforms are copied, not decomposed or adjusted to preserve world transforms
    /// under a different parent. Cloning into the original subtree is allowed and copies
    /// the original nodes exactly once. No external NodeId-keyed data is copied.
    ///
    /// Missing nodes/parents, nonrepresentable destination world transforms and exhausted IDs
    /// are rejected before mutation; a typed failure leaves hierarchy and revision unchanged.
    /// The traversal is iterative. Like insertion, allocation failure is not a recoverable error.
    pub fn duplicate_subtree(
        &mut self,
        source: NodeId,
        destination_parent: Option<NodeId>,
    ) -> Result<Vec<(NodeId, NodeId)>, SceneError> {
        struct CopyNode {
            source: NodeId,
            parent: Option<usize>,
            world: Mat4,
            node: Node,
        }
        self.node(source).ok_or(SceneError::MissingNode)?;
        let parent_world = destination_parent
            .map(|parent| {
                self.node(parent).ok_or(SceneError::MissingParent)?;
                self.world_matrix(parent)
            })
            .transpose()?;
        let mut pending = vec![(source, None::<usize>)];
        let mut copies: Vec<CopyNode> = Vec::new();
        while let Some((id, parent)) = pending.pop() {
            let node = self.node(id).ok_or(SceneError::MissingNode)?;
            let local = node
                .transform()
                .matrix()
                .ok_or(SceneError::InvalidTransform)?;
            let base = parent.map(|i| copies[i].world).or(parent_world);
            let world = base.map_or(local, |base| base.mul_mat4(local));
            if !world.is_finite() {
                return Err(SceneError::InvalidTransform);
            }
            let index = copies.len();
            pending.extend(
                node.children()
                    .iter()
                    .rev()
                    .map(|&child| (child, Some(index))),
            );
            copies.push(CopyNode {
                source: id,
                parent,
                world,
                node: node.clone(),
            });
        }

        // Reserve the entire range before linking a single node. Use the same process-wide
        // allocator as ordinary insertion so exhausted IDs cannot leave a partial subtree.
        let count = u64::try_from(copies.len()).map_err(|_| SceneError::IdExhausted)?;
        let first = reserve_ids(&NEXT_NODE_ID, count)?;
        let mut mapping = Vec::with_capacity(copies.len());
        for (index, copy) in copies.into_iter().enumerate() {
            let id = NodeId(first + index as u64);
            let parent = copy
                .parent
                .map(|p| NodeId(first + p as u64))
                .or(destination_parent);
            self.insert_reserved(id, copy.node, parent);
            mapping.push((copy.source, id));
        }
        Ok(mapping)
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

    /// Moves disjoint selected subtrees into an existing parent (or promotes
    /// them for `None`) in one world-preserving authoring transaction.
    ///
    /// Duplicate and overlapping selection roots, stale or foreign IDs, cycles,
    /// missing parents, singular destinations and unrepresentable local TRS
    /// return an error before any edit. Changed roots append in caller order,
    /// preserving the order of all other siblings. Same-parent selections
    /// remain exactly where they are, without decomposing their transforms.
    /// An empty selection is a no-op, even with an otherwise invalid parent.
    ///
    /// Each moved subtree's original and staged world matrices must be finite.
    /// A conservative reconstruction check compares each translation component
    /// within `2e-5 * max(1, |old|, |new|)` and each basis-column component
    /// within `2e-5 * max(1, max absolute component of either column)`.
    /// This validates represented matrices, not exact real-arithmetic world
    /// preservation at arbitrary scales. The original single-node method
    /// retains its existing semantics. Descendant local TRS, names, visibility
    /// flags, IDs and internal child order are not rewritten. External physics,
    /// animation and other attachment state is not automatically adapted.
    ///
    /// ```
    /// use tria_scene::{BatchReparentError, Node, Scene};
    ///
    /// let mut scene = Scene::new();
    /// let group = scene.add_root(Node::new("group"))?;
    /// let a = scene.add_root(Node::new("part A"))?;
    /// let b = scene.add_root(Node::new("part B"))?;
    /// assert_eq!(
    ///     scene.reparent_many_preserving_world(&[a, a], Some(group)),
    ///     Err(BatchReparentError::DuplicateSelection(a))
    /// );
    /// scene.reparent_many_preserving_world(&[a, b], Some(group))?;
    /// assert_eq!(scene.node(group).unwrap().children(), &[a, b]);
    /// # Ok::<(), Box<dyn std::error::Error>>(())
    /// ```
    pub fn reparent_many_preserving_world(
        &mut self,
        roots: &[NodeId],
        parent: Option<NodeId>,
    ) -> Result<(), BatchReparentError> {
        if roots.is_empty() {
            return Ok(());
        }

        let mut selected = BTreeSet::new();
        for &root in roots {
            self.node(root).ok_or(BatchReparentError::Move {
                node: root,
                error: SceneError::MissingNode,
            })?;
            if !selected.insert(root) {
                return Err(BatchReparentError::DuplicateSelection(root));
            }
        }
        // No selected subtree may be independently detached from another.
        for &root in roots {
            let mut cursor = self.node(root).expect("validated root").parent();
            while let Some(ancestor) = cursor {
                if selected.contains(&ancestor) {
                    return Err(BatchReparentError::OverlappingSelection {
                        ancestor,
                        descendant: root,
                    });
                }
                cursor = self.node(ancestor).expect("linked ancestor").parent();
            }
        }
        if let Some(destination) = parent {
            let mut cursor = Some(destination);
            while let Some(ancestor) = cursor {
                let node = self.node(ancestor).ok_or(BatchReparentError::Destination {
                    parent: destination,
                    error: SceneError::MissingParent,
                })?;
                if selected.contains(&ancestor) {
                    return Err(BatchReparentError::Move {
                        node: ancestor,
                        error: SceneError::Cycle,
                    });
                }
                cursor = node.parent();
            }
        }

        let changed: Vec<_> = roots
            .iter()
            .filter_map(|&root| {
                let old = self.node(root).expect("validated root").parent();
                (old != parent).then_some((root, old))
            })
            .collect();
        if changed.is_empty() {
            return Ok(());
        }
        let destination = parent
            .map(|id| {
                let fail = |error| BatchReparentError::Destination { parent: id, error };
                let world = self.world_matrix(id).map_err(fail)?;
                let inverse = world
                    .inverse()
                    .ok_or_else(|| fail(SceneError::InvalidTransform))?;
                Ok((world, inverse))
            })
            .transpose()?;

        // Stage every local transform and check all affected descendant
        // worlds against the immutable original scene before changing links.
        let mut staged = Vec::with_capacity(changed.len());
        for (root, old_parent) in changed {
            let fail = |error| BatchReparentError::Move { node: root, error };
            let original = self.world_matrix(root).map_err(fail)?;
            let local_matrix = match destination {
                Some((_, inverse)) => inverse.mul_mat4(original),
                None => original,
            };
            let local = Transform::from_matrix(local_matrix)
                .ok_or_else(|| fail(SceneError::InvalidTransform))?;
            let represented = local
                .matrix()
                .ok_or_else(|| fail(SceneError::InvalidTransform))?;
            let candidate = match destination {
                Some((world, _)) => world.mul_mat4(represented),
                None => represented,
            };
            self.check_batch_subtree(root, original, candidate)
                .map_err(fail)?;
            staged.push((root, old_parent, local));
        }

        // The roots are disjoint and destination ancestry excludes all of
        // them. No further fallible semantic operation is needed.
        for (root, old_parent, local) in staged {
            self.unlink(root, old_parent);
            self.link(root, parent);
            let node = self.nodes.get_mut(&root).expect("validated root");
            node.assign_parent(parent);
            *node.transform_mut() = local;
        }
        Ok(())
    }

    fn check_batch_subtree(
        &self,
        root: NodeId,
        original: Mat4,
        candidate: Mat4,
    ) -> Result<(), SceneError> {
        if !batch_world_preserved(original, candidate) {
            return Err(SceneError::InvalidTransform);
        }
        // One iterator per active depth, as with visit_world. Do not scan
        // unrelated roots or require any no-op selection to be decomposable.
        let root = self.node(root).expect("validated root");
        let mut stack = vec![(root.children().iter(), original, candidate)];
        while let Some((children, old_parent, new_parent)) = stack.last_mut() {
            let Some(&id) = children.next() else {
                stack.pop();
                continue;
            };
            let node = self.node(id).ok_or(SceneError::MissingNode)?;
            let old = compose(*old_parent, node)?;
            let new = compose(*new_parent, node)?;
            if !batch_world_preserved(old, new) {
                return Err(SceneError::InvalidTransform);
            }
            if !node.children().is_empty() {
                stack.push((node.children().iter(), old, new));
            }
        }
        Ok(())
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

    /// Iterates live authored local transforms without evaluating the hierarchy.
    pub(crate) fn authored_local_transforms(
        &self,
    ) -> impl Iterator<Item = (NodeId, Transform)> + '_ {
        self.nodes.iter().map(|(&id, node)| (id, *node.transform()))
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

    /// Sets the desired authored world matrix without changing the node's parent.
    ///
    /// The explicit limit (1..=16384) counts the selected node, all its current
    /// ancestors and all descendants, including hidden nodes. Unrelated roots
    /// and siblings are not visited. Validates both old and staged authored
    /// worlds before one local TRS edit; a bit-identical desired/current world
    /// is a validated no-op, preserving exact authored TRS bits and revision.
    ///
    /// The finite affine target must be representable by a nonsingular local TRS
    /// under the current invertible parent. Reconstruction uses the represented
    /// f32 matrices: a per-basis-column and per-translation-component relative
    /// tolerance of 2e-5 with magnitude floor 1. Descendant local transforms,
    /// hierarchy, names and visibility are unchanged. This is not a pose,
    /// animation, physics or rendering transaction; subsequent systems may
    /// evaluate or override the authored transform.
    pub fn set_world_matrix_checked(
        &mut self,
        id: NodeId,
        desired: Mat4,
        max_visited: u32,
    ) -> Result<(), WorldMatrixEditError> {
        use WorldMatrixEditError as Error;
        if !(1..=16_384).contains(&max_visited) {
            return Err(Error::InvalidLimit);
        }
        if !desired.is_affine() {
            return Err(Error::InvalidTarget);
        }
        let limit = max_visited as usize;
        let selected = self.node(id).ok_or(Error::MissingNode)?;
        if selected.id() != Some(id) {
            return Err(Error::InvalidHierarchy);
        }

        // Count and reserve before each insertion. No scan of the parent's
        // unrelated siblings: Scene owns the structural links. Descendant
        // edges visited below additionally check their exact child backlink.
        let mut visited = HashSet::new();
        world_edit_visit(&mut visited, id, limit)?;
        let mut ancestors = Vec::new();
        let mut cursor = selected.parent();
        while let Some(parent) = cursor {
            world_edit_visit(&mut visited, parent, limit)?;
            let node = self.node(parent).ok_or(Error::InvalidHierarchy)?;
            if node.id() != Some(parent) {
                return Err(Error::InvalidHierarchy);
            }
            ancestors.try_reserve(1).map_err(|_| Error::Allocation)?;
            ancestors.push(node);
            cursor = node.parent();
        }
        let mut parent_world = Mat4::IDENTITY;
        for node in ancestors.into_iter().rev() {
            parent_world = compose(parent_world, node).map_err(|_| Error::InvalidCurrentWorld)?;
            if !parent_world.is_affine() {
                return Err(Error::InvalidCurrentWorld);
            }
        }
        let original = compose(parent_world, selected).map_err(|_| Error::InvalidCurrentWorld)?;
        if !original.is_affine() {
            return Err(Error::InvalidCurrentWorld);
        }
        let local_matrix = if selected.parent().is_some() {
            let inverse = parent_world.inverse().ok_or(Error::SingularParent)?;
            inverse.mul_mat4(desired)
        } else {
            // Exact direct root semantics, including signed zero.
            desired
        };
        let local = Transform::from_matrix(local_matrix).ok_or(Error::UnrepresentableLocal)?;
        let represented = local.matrix().ok_or(Error::UnrepresentableLocal)?;
        if !represented.is_affine() || !batch_world_preserved(local_matrix, represented) {
            return Err(Error::UnrepresentableLocal);
        }
        let candidate = if selected.parent().is_some() {
            parent_world.mul_mat4(represented)
        } else {
            represented
        };
        if !candidate.is_affine() || !batch_world_preserved(desired, candidate) {
            return Err(Error::UnrepresentableLocal);
        }
        let no_op = original.elements.map(f32::to_bits) == desired.elements.map(f32::to_bits);
        let staged = if no_op { original } else { candidate };

        // One iterator per active depth, not a queue that stages all siblings.
        // Validate both represented authored subtree worlds with unchanged
        // local descendants before any authoring state can be modified.
        let mut stack = Vec::new();
        if !selected.children().is_empty() {
            stack.try_reserve(1).map_err(|_| Error::Allocation)?;
            stack.push((id, selected.children().iter(), original, staged));
        }
        while let Some((parent, children, old_parent, new_parent)) = stack.last_mut() {
            let Some(&child) = children.next() else {
                stack.pop();
                continue;
            };
            world_edit_visit(&mut visited, child, limit)?;
            let node = self.node(child).ok_or(Error::InvalidHierarchy)?;
            if node.id() != Some(child) || node.parent() != Some(*parent) {
                return Err(Error::InvalidHierarchy);
            }
            let old = compose(*old_parent, node).map_err(|_| Error::InvalidCurrentWorld)?;
            if !old.is_affine() {
                return Err(Error::InvalidCurrentWorld);
            }
            let new = compose(*new_parent, node).map_err(|_| Error::InvalidDescendantWorld)?;
            if !new.is_affine() {
                return Err(Error::InvalidDescendantWorld);
            }
            if !node.children().is_empty() {
                stack.try_reserve(1).map_err(|_| Error::Allocation)?;
                stack.push((child, node.children().iter(), old, new));
            }
        }
        if !no_op {
            *self
                .node_mut(id)
                .expect("validated world matrix edit node")
                .transform_mut() = local;
        }
        Ok(())
    }

    /// Captures finite authored world matrices and inherited visibility in root/child preorder.
    ///
    /// The explicit 1..=16384 visit limit counts returned nodes and all outside
    /// ancestors of a selected root. Hidden descendants are included; unrelated
    /// roots and siblings are not visited for a subtree. The returned rows keep
    /// their actual parent IDs and singular or sheared finite forward worlds.
    /// No scene edit, pose evaluation or render occurs. Any error returns no
    /// partial snapshot, and does not change the scene's revision.
    pub fn authored_world_snapshot(
        &self,
        under: Option<NodeId>,
        max_visited: u32,
    ) -> Result<AuthoredWorldSnapshot, WorldSnapshotError> {
        use WorldSnapshotError as Error;
        if !(1..=16_384).contains(&max_visited) {
            return Err(Error::InvalidLimit);
        }
        let limit = max_visited as usize;
        if under.is_none() && self.len() > limit {
            return Err(Error::VisitLimitExceeded);
        }

        let mut seen = HashSet::new();
        let mut outside_ancestors = Vec::new();
        let mut pending = Vec::new();
        if let Some(start) = under {
            let selected = self.node(start).ok_or(Error::MissingNode)?;
            if selected.id() != Some(start) {
                return Err(Error::InvalidHierarchy);
            }
            let mut cursor = selected.parent();
            // Leave one visit for the selected root. Follow the authoritative
            // parent links without scanning unrelated siblings or roots.
            while let Some(id) = cursor {
                if id == start || seen.contains(&id) {
                    return Err(Error::InvalidHierarchy);
                }
                if seen.len() >= limit - 1 {
                    return Err(Error::VisitLimitExceeded);
                }
                let node = self.node(id).ok_or(Error::InvalidHierarchy)?;
                if node.id() != Some(id) {
                    return Err(Error::InvalidHierarchy);
                }
                seen.try_reserve(1).map_err(|_| Error::Allocation)?;
                outside_ancestors
                    .try_reserve(1)
                    .map_err(|_| Error::Allocation)?;
                seen.insert(id);
                outside_ancestors.push(id);
                cursor = node.parent();
            }
            outside_ancestors.reverse();
            let mut parent_world = Mat4::IDENTITY;
            let mut inherited = true;
            for &id in &outside_ancestors {
                let node = self.node(id).ok_or(Error::InvalidHierarchy)?;
                parent_world = compose(parent_world, node).map_err(|_| Error::InvalidWorld)?;
                if !parent_world.is_affine() {
                    return Err(Error::InvalidWorld);
                }
                inherited &= node.is_visible();
            }
            pending.try_reserve(1).map_err(|_| Error::Allocation)?;
            pending.push((start, selected.parent(), parent_world, inherited));
        } else {
            if self.roots().len() > limit {
                return Err(Error::VisitLimitExceeded);
            }
            pending
                .try_reserve(self.roots().len())
                .map_err(|_| Error::Allocation)?;
            pending.extend(
                self.roots()
                    .iter()
                    .rev()
                    .map(|&id| (id, None, Mat4::IDENTITY, true)),
            );
        }

        let mut nodes = Vec::new();
        while let Some((id, parent, parent_world, inherited)) = pending.pop() {
            if seen.contains(&id) {
                return Err(Error::InvalidHierarchy);
            }
            if seen.len() == limit {
                return Err(Error::VisitLimitExceeded);
            }
            let node = self.node(id).ok_or(Error::InvalidHierarchy)?;
            if node.id() != Some(id) || node.parent() != parent {
                return Err(Error::InvalidHierarchy);
            }
            seen.try_reserve(1).map_err(|_| Error::Allocation)?;
            seen.insert(id);
            let world = compose(parent_world, node).map_err(|_| Error::InvalidWorld)?;
            if !world.is_affine() {
                return Err(Error::InvalidWorld);
            }
            let visible = inherited && node.is_visible();
            let children = node.children();
            // The pending frontier plus all visited nodes (including outside
            // ancestry) must fit before reserving or scanning a child list.
            if children.len() > limit - seen.len() - pending.len() {
                return Err(Error::VisitLimitExceeded);
            }
            nodes.try_reserve(1).map_err(|_| Error::Allocation)?;
            nodes.push(WorldNode {
                id,
                parent,
                world,
                visible,
            });
            pending
                .try_reserve(children.len())
                .map_err(|_| Error::Allocation)?;
            pending.extend(
                children
                    .iter()
                    .rev()
                    .map(|&child| (child, Some(id), world, visible)),
            );
        }
        if under.is_none() && nodes.len() != self.len() {
            return Err(Error::InvalidHierarchy);
        }
        Ok(AuthoredWorldSnapshot {
            nodes,
            outside_ancestors,
        })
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

// The bounded edit visits only ancestors and the selected subtree. A duplicate
// also detects a malformed cycle without an unbounded ancestor walk.
fn world_edit_visit(
    visited: &mut HashSet<NodeId>,
    id: NodeId,
    limit: usize,
) -> Result<(), WorldMatrixEditError> {
    use WorldMatrixEditError as Error;
    if visited.contains(&id) {
        return Err(Error::InvalidHierarchy);
    }
    if visited.len() == limit {
        return Err(Error::VisitLimitExceeded);
    }
    visited.try_reserve(1).map_err(|_| Error::Allocation)?;
    visited.insert(id);
    Ok(())
}

// Batch authoring checks use the represented f32 matrices, with widened
// subtraction so a large opposite-signed difference cannot overflow.
// Translation uses per-component scaling to avoid a huge orthogonal
// coordinate hiding a materially lost small coordinate. A basis column
// uses a shared scale to allow ordinary near-zero entries from rotation.
fn batch_world_preserved(old: Mat4, new: Mat4) -> bool {
    if !old.is_finite() || !new.is_finite() {
        return false;
    }
    const TOLERANCE: f64 = 2e-5;
    let a = old.elements.map(f64::from);
    let b = new.elements.map(f64::from);
    for col in [0, 4, 8] {
        let magnitude = a[col..col + 3]
            .iter()
            .chain(&b[col..col + 3])
            .fold(1.0_f64, |m, v| m.max(v.abs()));
        for i in col..col + 3 {
            if (a[i] - b[i]).abs() > TOLERANCE * magnitude {
                return false;
            }
        }
    }
    (12..15).all(|i| {
        let magnitude = 1.0_f64.max(a[i].abs()).max(b[i].abs());
        (a[i] - b[i]).abs() <= TOLERANCE * magnitude
    })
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
    fn id_ranges_reserve_atomically_with_single_insert_and_exhaustion_controls() {
        use std::sync::atomic::{AtomicU64, Ordering};
        let counter = AtomicU64::new(u64::MAX - 3);
        assert_eq!(
            super::reserve_ids(&counter, 4),
            Err(SceneError::IdExhausted)
        );
        assert_eq!(counter.load(Ordering::Relaxed), u64::MAX - 3);
        assert_eq!(super::reserve_ids(&counter, 1), Ok(u64::MAX - 3));
        assert_eq!(super::reserve_ids(&counter, 2), Ok(u64::MAX - 2));
        assert_eq!(counter.load(Ordering::Relaxed), u64::MAX);
        assert_eq!(
            super::reserve_ids(&counter, 1),
            Err(SceneError::IdExhausted)
        );
        assert_eq!(counter.load(Ordering::Relaxed), u64::MAX);
    }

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

#[cfg(test)]
mod r98_world_matrix_controls;

#[cfg(test)]
mod r98_world_matrix_tests;

#[cfg(test)]
mod r99_hierarchy_controls;

#[cfg(test)]
mod r99_hierarchy_tests;
