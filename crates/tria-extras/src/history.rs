//! Authoritative Undo/Redo command stack operating directly on [`tria_render::Stage`].
//!
//! Features drag-transaction coalescing, handle-preserving material updates via
//! [`tria_render::Store::replace`], and soft-delete tombstone deletion/restoration that
//! preserves exact [`tria_scene::NodeId`] identity, hierarchy order, primitive bindings,
//! and morph weights across undo/redo cycles.

use std::collections::BTreeSet;
use std::fmt;

use tria_render::{FrameError, Handle, Material, NodeBinding, Stage};
use tria_scene::{NodeId, Transform};

/// Errors emitted while applying or reverting an [`EditCommand`].
#[derive(Clone, Debug, PartialEq)]
pub enum EditHistoryError {
    /// Target scene node does not exist in `Stage::scene`.
    MissingNode(NodeId),
    /// Target material handle does not exist in `Stage::materials`.
    MissingMaterial(Handle<Material>),
    /// Underlying [`Stage`] binding restoration failure.
    Frame(FrameError),
}

impl fmt::Display for EditHistoryError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::MissingNode(id) => write!(f, "missing scene node {}", id.get()),
            Self::MissingMaterial(h) => write!(f, "missing material handle {h:?}"),
            Self::Frame(err) => write!(f, "stage frame error: {err}"),
        }
    }
}

impl std::error::Error for EditHistoryError {}

/// Snapshot of a single node soft-deleted into a tombstone so [`NodeId`] identity is never lost.
#[derive(Clone, Debug, PartialEq)]
pub struct TombstoneEntry {
    /// Preserved node identifier.
    pub node: NodeId,
    /// Original local visibility flag before soft-deletion.
    pub was_visible: bool,
    /// Detached primitive bindings restored on undo.
    pub bindings: Vec<NodeBinding>,
    /// Detached morph-target weights restored on undo.
    pub morph_weights: Option<Vec<f32>>,
}

/// Reversible editing operation executed against an authoritative [`Stage`].
#[derive(Clone, Debug)]
pub enum EditCommand {
    /// Updates a node's local TRS transform. Adjacent commands sharing the same `node` and
    /// `Some(transaction_id)` coalesce into one atomic undo step.
    SetTransform {
        /// Target scene node.
        node: NodeId,
        /// Transform prior to the edit.
        before: Transform,
        /// Transform after the edit.
        after: Transform,
        /// Optional drag/scrub transaction ID for automatic coalescing.
        transaction_id: Option<u64>,
    },
    /// Updates a node's local visibility flag.
    SetVisibility {
        /// Target scene node.
        node: NodeId,
        /// Visibility prior to the edit.
        before: bool,
        /// Visibility after the edit.
        after: bool,
    },
    /// Updates a node's display name.
    SetName {
        /// Target scene node.
        node: NodeId,
        /// Display name prior to the edit.
        before: String,
        /// Display name after the edit.
        after: String,
    },
    /// Updates a [`Material`] in-place via [`tria_render::Store::replace`], preserving its
    /// [`Handle<Material>`] across every bound primitive.
    SetMaterial {
        /// Stable material resource handle.
        handle: Handle<Material>,
        /// Material state prior to the edit.
        before: Box<Material>,
        /// Material state after the edit.
        after: Box<Material>,
    },
    /// Soft-deletes a node subtree by hiding its root and detaching all primitive bindings
    /// while retaining every [`NodeId`] in the hierarchy so Undo restores exact identities.
    DeleteNode {
        /// Root node of the tombstoned subtree.
        root: NodeId,
        /// Depth-first preorder snapshot of all nodes in the subtree.
        subtree: Vec<TombstoneEntry>,
    },
    /// Groups multiple commands into one atomic undo/redo transaction.
    Batch {
        /// Human-readable transaction label.
        label: String,
        /// Ordered list of child commands.
        commands: Vec<EditCommand>,
    },
}

impl EditCommand {
    /// Builds a tombstone [`EditCommand::DeleteNode`] by snapshotting `root` and all descendants
    /// on `stage` without mutating `stage` yet.
    pub fn delete_node(stage: &Stage, root: NodeId) -> Result<Self, EditHistoryError> {
        if stage.scene.node(root).is_none() {
            return Err(EditHistoryError::MissingNode(root));
        }
        let mut pending = vec![root];
        let mut subtree = Vec::new();
        while let Some(id) = pending.pop() {
            let node = stage
                .scene
                .node(id)
                .ok_or(EditHistoryError::MissingNode(id))?;
            subtree.push(TombstoneEntry {
                node: id,
                was_visible: node.is_visible(),
                bindings: stage.node_bindings(id).to_vec(),
                morph_weights: stage.node_morph_weights(id).map(<[f32]>::to_vec),
            });
            pending.extend(node.children().iter().rev().copied());
        }
        Ok(Self::DeleteNode { root, subtree })
    }

    fn apply(
        &self,
        stage: &mut Stage,
        tombstones: &mut BTreeSet<NodeId>,
    ) -> Result<(), EditHistoryError> {
        match self {
            Self::SetTransform { node, after, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                *n.transform_mut() = *after;
                Ok(())
            }
            Self::SetVisibility { node, after, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                n.set_visible(*after);
                Ok(())
            }
            Self::SetName { node, after, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                n.set_name(after.clone());
                Ok(())
            }
            Self::SetMaterial { handle, after, .. } => {
                if stage
                    .materials
                    .replace(*handle, (**after).clone())
                    .is_none()
                {
                    return Err(EditHistoryError::MissingMaterial(*handle));
                }
                Ok(())
            }
            Self::DeleteNode { root, subtree } => {
                if stage.scene.node(*root).is_none() {
                    return Err(EditHistoryError::MissingNode(*root));
                }
                for entry in subtree {
                    if let Some(mut n) = stage.scene.node_mut(entry.node) {
                        n.set_visible(false);
                    }
                    stage.detach(entry.node);
                    tombstones.insert(entry.node);
                }
                Ok(())
            }
            Self::Batch { commands, .. } => {
                for cmd in commands {
                    cmd.apply(stage, tombstones)?;
                }
                Ok(())
            }
        }
    }

    fn revert(
        &self,
        stage: &mut Stage,
        tombstones: &mut BTreeSet<NodeId>,
    ) -> Result<(), EditHistoryError> {
        match self {
            Self::SetTransform { node, before, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                *n.transform_mut() = *before;
                Ok(())
            }
            Self::SetVisibility { node, before, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                n.set_visible(*before);
                Ok(())
            }
            Self::SetName { node, before, .. } => {
                let mut n = stage
                    .scene
                    .node_mut(*node)
                    .ok_or(EditHistoryError::MissingNode(*node))?;
                n.set_name(before.clone());
                Ok(())
            }
            Self::SetMaterial { handle, before, .. } => {
                if stage
                    .materials
                    .replace(*handle, (**before).clone())
                    .is_none()
                {
                    return Err(EditHistoryError::MissingMaterial(*handle));
                }
                Ok(())
            }
            Self::DeleteNode { root, subtree } => {
                if stage.scene.node(*root).is_none() {
                    return Err(EditHistoryError::MissingNode(*root));
                }
                for entry in subtree {
                    if let Some(mut n) = stage.scene.node_mut(entry.node) {
                        n.set_visible(entry.was_visible);
                    }
                    stage
                        .restore_node_bindings(entry.node, entry.bindings.clone())
                        .map_err(EditHistoryError::Frame)?;
                    if let Some(weights) = &entry.morph_weights {
                        stage.set_node_morph_weights(entry.node, weights.clone());
                    }
                    tombstones.remove(&entry.node);
                }
                Ok(())
            }
            Self::Batch { commands, .. } => {
                for cmd in commands.iter().rev() {
                    cmd.revert(stage, tombstones)?;
                }
                Ok(())
            }
        }
    }
}

/// Fixed category of an existing history command, without its payload.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EditHistoryKind {
    /// Node translation, rotation or scale edit, including coalesced drags.
    Transform,
    /// Node display name edit.
    Rename,
    /// Local visibility edit (not soft-deletion).
    Visibility,
    /// Authored material edit.
    Material,
    /// Soft-deletion of a subtree.
    HideSubtree,
    /// Grouped command, regardless of its private label or children.
    Batch,
}

impl EditHistoryKind {
    fn of(command: &EditCommand) -> Self {
        match command {
            EditCommand::SetTransform { .. } => Self::Transform,
            EditCommand::SetName { .. } => Self::Rename,
            EditCommand::SetVisibility { .. } => Self::Visibility,
            EditCommand::SetMaterial { .. } => Self::Material,
            EditCommand::DeleteNode { .. } => Self::HideSubtree,
            EditCommand::Batch { .. } => Self::Batch,
        }
    }
}

/// Read-only projection of the two bounded history stacks.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct EditHistoryPreview {
    /// Number of committed commands available to undo.
    pub undo_count: usize,
    /// Number of commands available to redo.
    pub redo_count: usize,
    /// Category of the next undo operation, or none when empty.
    pub next_undo: Option<EditHistoryKind>,
    /// Category of the next redo operation, or none when empty.
    pub next_redo: Option<EditHistoryKind>,
}

/// Bounded undo/redo history with drag coalescing and tombstone tracking.
///
/// Reset via [`Self::clear`] when switching scenes or exhibits.
#[derive(Clone, Debug)]
pub struct EditHistory {
    undo_stack: Vec<EditCommand>,
    redo_stack: Vec<EditCommand>,
    tombstones: BTreeSet<NodeId>,
    max_depth: usize,
    next_tx: u64,
}

impl Default for EditHistory {
    fn default() -> Self {
        Self::new()
    }
}

impl EditHistory {
    /// Creates an empty history stack with a default depth cap of 256 commands.
    #[must_use]
    pub fn new() -> Self {
        Self::with_max_depth(256)
    }

    /// Creates an empty history stack with an explicit maximum undo depth (minimum 1).
    #[must_use]
    pub fn with_max_depth(max_depth: usize) -> Self {
        Self {
            undo_stack: Vec::new(),
            redo_stack: Vec::new(),
            tombstones: BTreeSet::new(),
            max_depth: max_depth.max(1),
            next_tx: 1,
        }
    }

    /// Allocates a unique transaction ID for coalescing continuous drag/scrub edits.
    pub fn begin_transaction(&mut self) -> u64 {
        let id = self.next_tx;
        self.next_tx = self.next_tx.wrapping_add(1).max(1);
        id
    }

    /// Applies `cmd` to `stage`, records it on the undo stack (coalescing matching
    /// drag transactions), and clears the redo branch.
    pub fn execute(&mut self, stage: &mut Stage, cmd: EditCommand) -> Result<(), EditHistoryError> {
        cmd.apply(stage, &mut self.tombstones)?;
        self.push_command(cmd);
        Ok(())
    }

    /// Records a command whose effect has already been applied to `stage` (such as a
    /// completed [`crate::TransformGizmo`] drag) without re-applying it.
    pub fn record_applied(&mut self, cmd: EditCommand) {
        if let EditCommand::DeleteNode { ref subtree, .. } = cmd {
            for entry in subtree {
                self.tombstones.insert(entry.node);
            }
        }
        self.push_command(cmd);
    }

    fn push_command(&mut self, cmd: EditCommand) {
        self.redo_stack.clear();
        if let EditCommand::SetTransform {
            node,
            after,
            transaction_id: Some(tx),
            ..
        } = cmd
            && let Some(EditCommand::SetTransform {
                node: prev_node,
                after: prev_after,
                transaction_id: Some(prev_tx),
                ..
            }) = self.undo_stack.last_mut()
            && *prev_node == node
            && *prev_tx == tx
        {
            *prev_after = after;
            return;
        }
        if self.undo_stack.len() >= self.max_depth {
            let overflow = self.undo_stack.len() + 1 - self.max_depth;
            self.undo_stack.drain(0..overflow);
        }
        self.undo_stack.push(cmd);
    }

    /// Reverts the most recent command on `stage`. Returns `Ok(false)` if undo stack is empty.
    pub fn undo(&mut self, stage: &mut Stage) -> Result<bool, EditHistoryError> {
        let Some(cmd) = self.undo_stack.pop() else {
            return Ok(false);
        };
        if let Err(err) = cmd.revert(stage, &mut self.tombstones) {
            self.undo_stack.push(cmd);
            return Err(err);
        }
        self.redo_stack.push(cmd);
        Ok(true)
    }

    /// Re-applies the most recently undone command on `stage`. Returns `Ok(false)` if redo stack is empty.
    pub fn redo(&mut self, stage: &mut Stage) -> Result<bool, EditHistoryError> {
        let Some(cmd) = self.redo_stack.pop() else {
            return Ok(false);
        };
        if let Err(err) = cmd.apply(stage, &mut self.tombstones) {
            self.redo_stack.push(cmd);
            return Err(err);
        }
        self.undo_stack.push(cmd);
        Ok(true)
    }

    /// Returns `true` if at least one command can be undone.
    #[must_use]
    pub fn can_undo(&self) -> bool {
        !self.undo_stack.is_empty()
    }

    /// Returns `true` if at least one command can be redone.
    #[must_use]
    pub fn can_redo(&self) -> bool {
        !self.redo_stack.is_empty()
    }

    /// Number of commands currently in the undo stack.
    #[must_use]
    pub fn undo_len(&self) -> usize {
        self.undo_stack.len()
    }

    /// Number of commands currently in the redo stack.
    #[must_use]
    pub fn redo_len(&self) -> usize {
        self.redo_stack.len()
    }

    /// Inspects only the lengths and next command categories of the actual
    /// stacks. Does not execute, clone, allocate, or expose command payloads.
    #[must_use]
    pub fn preview(&self) -> EditHistoryPreview {
        EditHistoryPreview {
            undo_count: self.undo_stack.len(),
            redo_count: self.redo_stack.len(),
            next_undo: self.undo_stack.last().map(EditHistoryKind::of),
            next_redo: self.redo_stack.last().map(EditHistoryKind::of),
        }
    }

    /// Returns `true` if `node` is currently soft-deleted as a tombstone.
    #[must_use]
    pub fn is_tombstoned(&self, node: NodeId) -> bool {
        self.tombstones.contains(&node)
    }

    /// Read-only set of all currently tombstoned node identifiers.
    #[must_use]
    pub fn tombstoned_nodes(&self) -> &BTreeSet<NodeId> {
        &self.tombstones
    }

    /// Clears undo/redo stacks and tombstone tracking (call when switching scenes/exhibits).
    pub fn clear(&mut self) {
        self.undo_stack.clear();
        self.redo_stack.clear();
        self.tombstones.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_geometry::MeshData;
    use tria_math::{Mat4, Quat, Vec3};
    use tria_scene::Node;

    #[test]
    fn coalesces_drag_transactions_updates_materials_and_tombstone_restores_exact_node_ids() {
        let mut stage = Stage::default();
        let root = stage.scene.add_root(Node::new("hero")).unwrap();
        let child = stage.scene.add_child(root, Node::new("turret")).unwrap();
        let mesh = stage
            .meshes
            .insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
        let mat_orig = Material {
            base_color: [0.8, 0.2, 0.1, 1.0],
            roughness: 0.4,
            ..Default::default()
        };
        let mat_handle = stage.materials.insert(mat_orig.clone());
        stage.attach(root, mesh, mat_handle).unwrap();
        stage.attach(child, mesh, mat_handle).unwrap();
        stage.set_node_morph_weights(child, vec![0.3, 0.7]);

        let mut history = EditHistory::new();

        // 1. Continuous drag coalesces 3 updates into 1 atomic command
        let tx = history.begin_transaction();
        let t0 = *stage.scene.node(root).unwrap().transform();
        let t1 = Transform::new(Vec3::new(1.0, 0.0, 0.0), Quat::IDENTITY, Vec3::ONE);
        let t2 = Transform::new(Vec3::new(2.5, 0.0, 0.0), Quat::IDENTITY, Vec3::ONE);
        let t3 = Transform::new(Vec3::new(4.0, 0.0, 0.0), Quat::IDENTITY, Vec3::ONE);
        history
            .execute(
                &mut stage,
                EditCommand::SetTransform {
                    node: root,
                    before: t0,
                    after: t1,
                    transaction_id: Some(tx),
                },
            )
            .unwrap();
        history
            .execute(
                &mut stage,
                EditCommand::SetTransform {
                    node: root,
                    before: t1,
                    after: t2,
                    transaction_id: Some(tx),
                },
            )
            .unwrap();
        history
            .execute(
                &mut stage,
                EditCommand::SetTransform {
                    node: root,
                    before: t2,
                    after: t3,
                    transaction_id: Some(tx),
                },
            )
            .unwrap();
        assert_eq!(history.undo_len(), 1);
        assert_eq!(
            stage.scene.node(root).unwrap().transform().translation().x,
            4.0
        );

        // 2. Material replacement preserves handle across bound nodes
        let mat_gold = Material {
            base_color: [0.95, 0.78, 0.28, 1.0],
            metallic: 1.0,
            roughness: 0.15,
            ..Default::default()
        };
        history
            .execute(
                &mut stage,
                EditCommand::SetMaterial {
                    handle: mat_handle,
                    before: Box::new(mat_orig),
                    after: Box::new(mat_gold),
                },
            )
            .unwrap();
        assert_eq!(stage.materials.get(mat_handle).unwrap().metallic, 1.0);

        // 3. Soft-delete tombstone hides subtree & detaches bindings, keeping exact NodeIds
        let del_cmd = EditCommand::delete_node(&stage, root).unwrap();
        history.execute(&mut stage, del_cmd).unwrap();
        assert!(history.is_tombstoned(root));
        assert!(history.is_tombstoned(child));
        assert!(stage.node_bindings(root).is_empty());
        assert!(stage.node_bindings(child).is_empty());
        let f_deleted = stage.extract(Mat4::IDENTITY, Vec3::Z * 5.0, false).unwrap();
        assert!(f_deleted.draws.is_empty());

        // 4. Undo DeleteNode restores exact NodeId bindings, visibility, and morph weights
        assert!(history.undo(&mut stage).unwrap());
        assert!(!history.is_tombstoned(root));
        assert!(!history.is_tombstoned(child));
        assert_eq!(stage.node_bindings(root).len(), 1);
        assert_eq!(stage.node_bindings(child).len(), 1);
        assert_eq!(stage.node_morph_weights(child), Some(&[0.3, 0.7][..]));
        let f_restored = stage.extract(Mat4::IDENTITY, Vec3::Z * 5.0, false).unwrap();
        assert_eq!(f_restored.draws.len(), 2);
        assert_eq!(f_restored.draws[0].material.metallic, 1.0);

        // 5. Undo Material + Undo coalesced drag -> exact original state
        assert!(history.undo(&mut stage).unwrap());
        assert_eq!(stage.materials.get(mat_handle).unwrap().metallic, 0.0);
        assert!(history.undo(&mut stage).unwrap());
        assert_eq!(
            stage.scene.node(root).unwrap().transform().translation().x,
            0.0
        );
        assert!(!history.can_undo());
        assert_eq!(history.redo_len(), 3);

        // 6. Redo drag, then new edit truncates redo branch cleanly
        assert!(history.redo(&mut stage).unwrap());
        assert_eq!(
            stage.scene.node(root).unwrap().transform().translation().x,
            4.0
        );
        history
            .execute(
                &mut stage,
                EditCommand::SetName {
                    node: root,
                    before: "hero".to_owned(),
                    after: "hero_renamed".to_owned(),
                },
            )
            .unwrap();
        assert!(!history.can_redo());
        assert_eq!(stage.scene.node(root).unwrap().name(), "hero_renamed");
    }
}
