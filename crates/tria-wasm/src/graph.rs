//! The node tree: groups, names, transforms, bounds and picking.
use std::{collections::HashMap, sync::Arc};

use tria::geometry::{Aabb, MeshData, Ray, Topology, Vertex};
use tria::math::{Euler, EulerOrder, Mat4, Quat, Vec3};
use tria::render::{
    Draw, Frame, Handle, Material, NodeBinding, NodeShadows, PickPrimitive, RawRayPickSettings,
    RawRayPrimitive, SkinPalette,
};
use tria::scene::{Node, NodeId, Transform};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, finite, node_transform};

/// `[x, y, z]` position, `[x, y, z, w]` rotation, `[x, y, z]` scale.
pub(crate) fn transform_from(trs: &[f32]) -> Result<Transform> {
    let [px, py, pz, x, y, z, w, sx, sy, sz] = <[f32; 10]>::try_from(trs)
        .map_err(|_| "a transform has 10 numbers: position, rotation, scale")?;
    node_transform(
        Vec3::new(px, py, pz),
        Quat::new(w, x, y, z),
        Vec3::new(sx, sy, sz),
    )
}

fn euler_order(name: &str) -> Result<EulerOrder> {
    Ok(match name {
        "XYZ" => EulerOrder::XYZ,
        "YXZ" => EulerOrder::YXZ,
        "ZXY" => EulerOrder::ZXY,
        "ZYX" => EulerOrder::ZYX,
        "YZX" => EulerOrder::YZX,
        "XZY" => EulerOrder::XZY,
        _ => {
            let message = format!("`order` is \"{name}\", use XYZ, YXZ, ZXY, ZYX, YZX or XZY");
            return Err(Failure(message));
        }
    })
}

/// Vertex positions as drawn, after morph targets and skinning.
fn posed(draw: &Draw, palettes: &[SkinPalette]) -> Option<MeshData> {
    let mesh = &draw.mesh;
    let palette = draw
        .skin_index
        .and_then(|i| palettes.get(i as usize))
        .filter(|palette| !palette.matrices.is_empty());
    let skin = palette.zip(mesh.joints().zip(mesh.weights()));
    let morphs: Vec<_> = mesh
        .morph_targets()
        .iter()
        .zip(&draw.morph_weights)
        .collect();
    if skin.is_none() && morphs.is_empty() {
        return None;
    }
    let vertices = mesh.vertices().iter().enumerate().map(|(i, vertex)| {
        let mut position = vertex.position;
        for (target, weight) in &morphs {
            if let Some(delta) = target.position_deltas.get(i) {
                position += Vec3::from_array(*delta) * **weight;
            }
        }
        if let Some((palette, (joints, weights))) = skin {
            let total: f32 = weights[i].iter().sum();
            if total > 1e-5 {
                let mut blend = [0.0; 16];
                for (joint, weight) in joints[i].iter().zip(weights[i]) {
                    let Some(matrix) = palette.matrices.get(usize::from(*joint)) else {
                        continue;
                    };
                    for (sum, entry) in blend.iter_mut().zip(matrix.elements) {
                        *sum += entry * weight / total;
                    }
                }
                let blend = Mat4::from_cols(blend);
                position = blend.transform_point(position).unwrap_or(position);
            }
        }
        Vertex {
            position,
            ..*vertex
        }
    });
    let (vertices, indices) = (vertices.collect(), mesh.indices().to_vec());
    MeshData::from_vertices_with_topology(vertices, indices, mesh.topology()).ok()
}

// Resolve the authored hierarchy at call time. This is a point operation, not
// a direction/normal transform or a query of the rendered/skinned geometry.
fn transform_node_point(
    engine: &TriaEngine,
    id: u32,
    point: &[f32],
    to_local: bool,
) -> Result<Vec<f32>> {
    let node = *engine.nodes.get(id)?;
    let [x, y, z] = <[f32; 3]>::try_from(point).map_err(|_| "a point has three numbers")?;
    finite("point", point)?;
    let world = engine.stage.scene.world_matrix(node)?;
    let matrix = if to_local {
        world
            .inverse()
            .ok_or("node world transform has no representable inverse")?
    } else {
        world
    };
    let converted = matrix
        .transform_point(Vec3::new(x, y, z))
        .ok_or("transformed point is outside the finite range")?;
    Ok(converted.to_array().to_vec())
}

// Transform authored surface normals, not points or posed geometry. Both
// directions require the same invertible, finite represented linear basis.
fn transform_node_normal(
    engine: &TriaEngine,
    id: u32,
    normal: &[f32],
    to_local: bool,
) -> Result<Vec<f32>> {
    let node = *engine.nodes.get(id)?;
    let normal = <[f32; 3]>::try_from(normal).map_err(|_| "a normal has three numbers")?;
    finite("normal", &normal)?;
    if normal.iter().all(|&value| value == 0.0) {
        return Err("normal must be nonzero".into());
    }
    let world = engine.stage.scene.world_matrix(node)?;
    if !world.is_affine() {
        return Err("node world transform must be finite and affine".into());
    }
    // Removing translation before the inverse keeps distant, valid linear
    // bases usable even when a position inverse would overflow.
    let mut linear = world;
    linear.elements[12..15].fill(0.0);
    let inverse = linear
        .inverse()
        .ok_or("node world linear transform has no representable inverse")?;
    let matrix = if to_local {
        linear.transpose()
    } else {
        inverse.transpose()
    };
    // Widen the products and norm: finite nonzero f32 normal magnitudes,
    // including MAX and subnormals, must not overflow or underflow before
    // normalization. The checked represented inverse also preserves reflection.
    let n = normal.map(f64::from);
    let m = matrix.elements.map(f64::from);
    let transformed: [f64; 3] =
        core::array::from_fn(|row| m[row] * n[0] + m[row + 4] * n[1] + m[row + 8] * n[2]);
    let length = transformed[0].hypot(transformed[1]).hypot(transformed[2]);
    if !length.is_finite() || length == 0.0 {
        return Err("transformed normal has no finite nonzero direction".into());
    }
    Ok(transformed.map(|value| (value / length) as f32).to_vec())
}

// Convert an authored linear direction, not an affine point or a surface
// normal. A singular basis is admissible forward if the selected direction
// does not collapse. Only the reverse direction needs a represented inverse.
fn transform_node_direction(
    engine: &TriaEngine,
    id: u32,
    direction: &[f32],
    to_local: bool,
) -> Result<Vec<f32>> {
    let node = *engine.nodes.get(id)?;
    let direction = <[f32; 3]>::try_from(direction).map_err(|_| "a direction has three numbers")?;
    finite("direction", &direction)?;
    if direction.iter().all(|&value| value == 0.0) {
        return Err("direction must be nonzero".into());
    }
    let mut linear = engine.stage.scene.world_matrix(node)?;
    if !linear.is_affine() {
        return Err("node world transform must be finite and affine".into());
    }
    // Strip translation before inversion, so even a distant origin whose
    // inverse position overflows remains usable for a linear direction.
    linear.elements[12..15].fill(0.0);
    let matrix = if to_local {
        linear
            .inverse()
            .ok_or("node world linear transform has no representable inverse")?
    } else {
        linear
    };
    // Products of finite f32 components fit in f64, including products of
    // subnormals. Normalize before narrowing; neither the intermediate
    // length nor linear coordinates need be representable in f32.
    let d = direction.map(f64::from);
    let m = matrix.elements.map(f64::from);
    let transformed: [f64; 3] =
        core::array::from_fn(|row| m[row] * d[0] + m[row + 4] * d[1] + m[row + 8] * d[2]);
    let length = transformed[0].hypot(transformed[1]).hypot(transformed[2]);
    if !length.is_finite() || length == 0.0 {
        return Err("transformed direction has no finite nonzero direction".into());
    }
    Ok(transformed.map(|value| (value / length) as f32).to_vec())
}

#[wasm_bindgen]
impl TriaEngine {
    /// Adds a node below `parent`, or at the top, and returns its id.
    ///
    /// Without a geometry it is a group. `trs` holds position, rotation as `[x, y, z, w]` and
    /// scale.
    pub fn add_node(
        &mut self,
        name: &str,
        parent: Option<u32>,
        geometry: Option<u32>,
        material: Option<u32>,
        trs: &[f32],
        visible: bool,
    ) -> Result<u32> {
        let parent = parent.map(|id| self.nodes.get(id).copied()).transpose()?;
        let mesh = match (geometry, material) {
            (Some(geometry), Some(material)) => Some((
                self.geometries.get(geometry)?.handle,
                *self.materials.get(material)?,
            )),
            (None, None) => None,
            _ => return Err(Failure("a mesh needs a geometry and a material".into())),
        };
        let mut node = Node::new(name);
        *node.transform_mut() = transform_from(trs)?;
        node.set_visible(visible);
        self.insert_node(node, parent, mesh)
    }

    pub(crate) fn insert_node(
        &mut self,
        node: Node,
        parent: Option<NodeId>,
        mesh: Option<(Handle<MeshData>, Handle<Material>)>,
    ) -> Result<u32> {
        let node = match parent {
            Some(parent) => self.stage.scene.add_child(parent, node)?,
            None => self.stage.scene.add_root(node)?,
        };
        if let Some((mesh, material)) = mesh {
            self.stage.attach(node, mesh, material)?;
        }
        Ok(self.register_node(node))
    }

    pub(crate) fn register_node(&mut self, node: NodeId) -> u32 {
        let id = self.nodes.insert(node);
        self.node_numbers.insert(node, id);
        id
    }

    /// Duplicates the authored unskinned subtree under `parent`, or at the top.
    /// Returns flattened original/new JS node ID pairs in original preorder.
    /// Mesh/material/shader resources stay shared; local pose and current morph
    /// weights are copied independently. External model playback, physics,
    /// lights, selection and other node-keyed attachments are not duplicated.
    /// The full ID bridge is preflighted before the native scene transaction.
    pub fn duplicate_unskinned_subtree(
        &mut self,
        source: u32,
        parent: Option<u32>,
    ) -> Result<Vec<u32>> {
        let root = *self.nodes.get(source)?;
        let destination = parent
            .map(|id| {
                let node = *self.nodes.get(id)?;
                if self.node_numbers.get(&node) != Some(&id) {
                    return Err(Failure(
                        "destination node has no consistent registered ID".into(),
                    ));
                }
                Ok(node)
            })
            .transpose()?;
        let originals = self.subtree(Some(source))?;
        let mut original_ids = Vec::with_capacity(originals.len());
        for node in &originals {
            let id = *self
                .node_numbers
                .get(node)
                .ok_or("subtree node has no registered ID")?;
            if self.nodes.get(id)? != node {
                return Err(Failure(
                    "subtree node has no consistent registered ID".into(),
                ));
            }
            original_ids.push(id);
        }
        if original_ids.first() != Some(&source) {
            return Err(Failure(
                "source node has no consistent registered ID".into(),
            ));
        }
        let mapping = self.stage.duplicate_unskinned_subtree(root, destination)?;
        debug_assert_eq!(mapping.len(), original_ids.len());
        let mut result = Vec::with_capacity(mapping.len() * 2);
        for ((original, copy), (expected, id)) in mapping
            .into_iter()
            .zip(originals.into_iter().zip(original_ids))
        {
            debug_assert_eq!(original, expected);
            result.extend([id, self.register_node(copy)]);
        }
        Ok(result)
    }

    /// Removes a node with everything below it and returns how many nodes that were.
    ///
    /// Lights and physics bodies that belong to them go too. The root of a loaded model also
    /// frees what the model brought, unless something else shows it.
    pub fn remove_node(&mut self, id: u32) -> Result<u32> {
        let node = *self.nodes.get(id)?;
        let retired = self.stage.scene.remove_subtree(node)?;
        for node in &retired {
            self.stage.detach(*node);
            self.stage.set_node_shadows(*node, NodeShadows::default())?;
            if let Some(id) = self.node_numbers.remove(node) {
                self.nodes.remove(id);
            }
        }
        self.drop_bodies();
        for light in self.lights.following(&retired) {
            self.remove_light(light)?;
        }
        #[cfg(feature = "assets")]
        {
            self.remove_model_suns(&retired);
            self.forget_models(&retired);
        }
        Ok(retired.len() as u32)
    }

    /// Nodes that have a part for which `test` holds.
    pub(crate) fn nodes_where(&self, test: impl Fn(&NodeBinding) -> bool) -> usize {
        self.nodes
            .iter()
            .filter(|(_, node)| self.stage.node_bindings(**node).iter().any(&test))
            .count()
    }

    fn node(&self, id: u32) -> Result<&Node> {
        let node = *self.nodes.get(id)?;
        Ok(self.stage.scene.node(node).ok_or("missing node")?)
    }

    fn edit_transform(&mut self, id: u32, edit: impl FnOnce(&mut Transform)) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let mut node = self.stage.scene.node_mut(node).ok_or("missing node")?;
        let mut next = *node.transform();
        edit(&mut next);
        *node.transform_mut() = node_transform(next.translation(), next.rotation(), next.scale())?;
        Ok(())
    }

    /// Moves a node within its parent.
    pub fn set_node_position(&mut self, id: u32, x: f32, y: f32, z: f32) -> Result<()> {
        self.edit_transform(id, |t| t.set_translation(Vec3::new(x, y, z)))
    }

    /// Turns a node within its parent.
    pub fn set_node_rotation(&mut self, id: u32, x: f32, y: f32, z: f32, w: f32) -> Result<()> {
        self.edit_transform(id, |t| t.set_rotation(Quat::new(w, x, y, z)))
    }

    /// Resizes a node within its parent.
    pub fn set_node_scale(&mut self, id: u32, x: f32, y: f32, z: f32) -> Result<()> {
        self.edit_transform(id, |t| t.set_scale(Vec3::new(x, y, z)))
    }

    /// Rotation `[x, y, z, w]` of three angles in radians, as three.js reads them.
    pub fn euler_rotation(&self, x: f32, y: f32, z: f32, order: &str) -> Result<Vec<f32>> {
        finite("euler", &[x, y, z])?;
        let q = Euler::new(x, y, z, euler_order(order)?).to_quat();
        Ok(vec![q.x, q.y, q.z, q.w])
    }

    /// Position, rotation as `[x, y, z, w]` and scale of a node within its parent.
    pub fn node_values(&self, id: u32) -> Result<Vec<f32>> {
        let t = self.node(id)?.transform();
        let q = t.rotation();
        let mut all = t.translation().to_array().to_vec();
        all.extend([q.x, q.y, q.z, q.w]);
        all.extend(t.scale().to_array());
        Ok(all)
    }

    /// Reads selected authored local transforms, without resolving world matrices.
    ///
    /// The explicit payload limit is 0..=16 MiB, with 44 bytes per record;
    /// the fixed eight-byte header and transport allocations are additional.
    /// The owned packet contains BTS1, the record count, then the public ID
    /// and ten exact f32 words (position xyz, quaternion xyzw, scale xyz)
    /// for each requested ID in order, including duplicates. Empty requests
    /// return only the header. No scene state, animation or pose is changed.
    pub fn node_transforms_batch(&self, ids: &[u32], max_bytes: u32) -> Result<Vec<u32>> {
        const MAX_BYTES: u32 = 16 * 1024 * 1024;
        const ROW_BYTES: usize = 44;
        const ROW_WORDS: usize = 11;
        if max_bytes > MAX_BYTES {
            return Err("transform batch maxBytes must be from 0 to 16 MiB".into());
        }
        let payload = ids
            .len()
            .checked_mul(ROW_BYTES)
            .ok_or("transform batch payload overflow")?;
        if payload > max_bytes as usize {
            return Err("transform batch exceeds maxBytes".into());
        }

        // All selected public/native associations must exist before allocating
        // the bounded output. No traversal of parents or unrelated nodes.
        for &id in ids {
            let node = *self.nodes.get(id)?;
            if self.node_numbers.get(&node) != Some(&id) {
                return Err("node has no consistent registered ID".into());
            }
            self.stage.scene.node(node).ok_or("missing node")?;
        }

        let count = u32::try_from(ids.len()).map_err(|_| "too many transform batch records")?;
        let words = ids
            .len()
            .checked_mul(ROW_WORDS)
            .and_then(|n| n.checked_add(2))
            .ok_or("transform batch word count overflow")?;
        let mut packet = Vec::new();
        packet.try_reserve_exact(words)?;
        packet.extend([0x3153_5442, count]); // BTS1
        for &id in ids {
            let t = self.node(id)?.transform();
            let p = t.translation().to_array();
            let q = t.rotation();
            let s = t.scale().to_array();
            let record = [p[0], p[1], p[2], q.x, q.y, q.z, q.w, s[0], s[1], s[2]];
            if !record.iter().all(|v| v.is_finite())
                || record[3..7].iter().all(|&v| v == 0.0)
            {
                return Err("node has an invalid authored local transform".into());
            }
            packet.push(id);
            packet.extend(record.map(f32::to_bits));
        }
        Ok(packet)
    }

    /// Column-major matrix from the space of a node to the world.
    pub fn node_world(&self, id: u32) -> Result<Vec<f32>> {
        let node = *self.nodes.get(id)?;
        Ok(self.stage.scene.world_matrix(node)?.elements.to_vec())
    }

    /// Checked authored world-space edit, without reparenting or rendering.
    /// The matrix has exactly sixteen finite column-major f32 values with an
    /// affine bottom row. The explicit 1..=16384 limit covers current ancestors
    /// and the selected subtree; hidden descendants are included. Validates
    /// the represented local TRS and every affected old and new authored
    /// world before a single scene edit. Exact current world is a checked no-op.
    pub fn set_node_world_matrix(
        &mut self,
        id: u32,
        matrix: &[f32],
        max_visited: u32,
    ) -> Result<()> {
        if !(1..=16_384).contains(&max_visited) {
            return Err("world matrix edit limit must be an integer from 1 to 16384".into());
        }
        let elements = <[f32; 16]>::try_from(matrix)
            .map_err(|_| "world matrix edit requires exactly 16 column-major numbers")?;
        let desired = Mat4::from_cols(elements);
        if !desired.is_affine() {
            return Err("world matrix edit requires a finite affine matrix".into());
        }
        let node = *self.nodes.get(id)?;
        if self.node_numbers.get(&node) != Some(&id) {
            return Err("inconsistent registered world matrix edit node".into());
        }
        self.stage
            .scene
            .set_world_matrix_checked(node, desired, max_visited)?;
        Ok(())
    }

    /// Converts a local point through the current authored world transform.
    /// Returns an owned finite position. A singular forward transform can
    /// collapse axes and remains valid when the resulting point is finite.
    pub fn node_local_to_world(&self, id: u32, point: &[f32]) -> Result<Vec<f32>> {
        transform_node_point(self, id, point, false)
    }

    /// Converts a world point through the inverse current authored transform.
    /// Numerically singular or unrepresentable inverses and nonfinite results
    /// are errors. This does not change or render the scene.
    pub fn node_world_to_local(&self, id: u32, point: &[f32]) -> Result<Vec<f32>> {
        transform_node_point(self, id, point, true)
    }

    /// Converts an authored local normal with the inverse-transpose world linear basis.
    /// Returns an owned unit normal; translation is ignored, reflections and shear
    /// are preserved. Rejects singular or unrepresentable linear inverses.
    pub fn node_local_normal_to_world(&self, id: u32, normal: &[f32]) -> Result<Vec<f32>> {
        transform_node_normal(self, id, normal, false)
    }

    /// Converts a world normal to the current authored local space with the
    /// transposed world linear basis. Shares the same checked linear inverse
    /// admission as the forward conversion. Does not change or render the scene.
    pub fn node_world_normal_to_local(&self, id: u32, normal: &[f32]) -> Result<Vec<f32>> {
        transform_node_normal(self, id, normal, true)
    }

    /// Converts an authored local direction through its world linear basis.
    /// Returns an owned unit vector; ignores translation, preserves reflection
    /// and shear, and allows singular forward bases only for nonzero results.
    pub fn node_local_direction_to_world(&self, id: u32, direction: &[f32]) -> Result<Vec<f32>> {
        transform_node_direction(self, id, direction, false)
    }

    /// Converts a world direction through the inverse authored linear basis.
    /// Rejects singular or unrepresentable linear inverses and zero/nonfinite
    /// directions. Returns an owned unit vector without changing or rendering.
    pub fn node_world_direction_to_local(&self, id: u32, direction: &[f32]) -> Result<Vec<f32>> {
        transform_node_direction(self, id, direction, true)
    }

    /// Name of a node.
    pub fn node_name(&self, id: u32) -> Result<String> {
        Ok(self.node(id)?.name().to_string())
    }

    /// Renames a node.
    pub fn set_node_name(&mut self, id: u32, name: &str) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let mut node = self.stage.scene.node_mut(node).ok_or("missing node")?;
        node.set_name(name);
        Ok(())
    }

    /// Whether a node is switched on, independently of its draw-layer masks.
    pub fn node_visible(&self, id: u32) -> Result<bool> {
        Ok(self.node(id)?.is_visible())
    }

    /// Returns owned authored visibility rows in root/child preorder, including
    /// hidden descendants and nodes outside the camera or active draw layers.
    ///
    /// Rows contain [id, has_parent, parent_or_zero, local, effective] (five
    /// unsigned words). A root has no parent; zero is a valid node ID.
    /// The explicit 1..=16384 limit counts every selected node and ancestors
    /// outside a selected subtree. Invalid or inconsistently registered nodes,
    /// or a selection exceeding that limit, fail without a partial result.
    /// Does not resolve transforms, pose or render the scene.
    pub fn node_visibility_snapshot(
        &self,
        max_visited: u32,
        under: Option<u32>,
    ) -> Result<Vec<u32>> {
        if !(1..=16_384).contains(&max_visited) {
            return Err("visibility snapshot limit must be an integer from 1 to 16384".into());
        }
        let limit = max_visited as usize;
        let scene = &self.stage.scene;
        let number = |node: NodeId| -> Result<u32> {
            let id = *self
                .node_numbers
                .get(&node)
                .ok_or("node has no registered ID")?;
            if *self.nodes.get(id)? != node {
                return Err("node has no consistent registered ID".into());
            }
            Ok(id)
        };
        let limit_error = "visibility snapshot exceeds its visited node limit";
        let allocation_error = "visibility snapshot allocation failed";
        let mut seen = std::collections::HashSet::new();
        let mut pending = Vec::new();
        if let Some(id) = under {
            let start = *self.nodes.get(id)?;
            if number(start)? != id {
                return Err("node has no consistent registered ID".into());
            }
            let mut ancestor = scene.node(start).ok_or("missing node")?.parent();
            let mut parent = None;
            let mut inherited = true;
            // Count and validate all external ancestors, even when one is
            // hidden. Leave one visited slot for the selected root.
            while let Some(next) = ancestor {
                if seen.len() >= limit - 1 {
                    return Err(limit_error.into());
                }
                seen.try_reserve(1).map_err(|_| allocation_error)?;
                if next == start || !seen.insert(next) {
                    return Err("invalid visibility hierarchy cycle".into());
                }
                let node = scene.node(next).ok_or("missing node")?;
                let next_id = number(next)?;
                if parent.is_none() {
                    parent = Some((next, next_id));
                }
                inherited &= node.is_visible();
                ancestor = node.parent();
            }
            pending.try_reserve(1).map_err(|_| allocation_error)?;
            pending.push((start, parent, inherited));
        } else {
            let roots = scene.roots();
            if roots.len() > limit {
                return Err(limit_error.into());
            }
            pending
                .try_reserve(roots.len())
                .map_err(|_| allocation_error)?;
            pending.extend(roots.iter().rev().map(|&node| (node, None, true)));
        }

        let mut words = Vec::new();
        while let Some((next, parent, inherited)) = pending.pop() {
            // Pending nodes and external ancestors together are always bounded
            // before expanding a child list. No unbounded subtree traversal.
            if seen.len() >= limit {
                return Err(limit_error.into());
            }
            seen.try_reserve(1).map_err(|_| allocation_error)?;
            if !seen.insert(next) {
                return Err("invalid visibility hierarchy cycle or duplicate".into());
            }
            let node = scene.node(next).ok_or("missing node")?;
            let id = number(next)?;
            if node.parent() != parent.map(|(parent, _)| parent) {
                return Err("inconsistent visibility hierarchy parent".into());
            }
            let local = node.is_visible();
            let effective = inherited && local;
            let children = node.children();
            if children.len() > limit - seen.len() - pending.len() {
                return Err(limit_error.into());
            }
            words.try_reserve(5).map_err(|_| allocation_error)?;
            words.extend_from_slice(&[
                id,
                u32::from(parent.is_some()),
                parent.map_or(0, |(_, id)| id),
                u32::from(local),
                u32::from(effective),
            ]);
            pending
                .try_reserve(children.len())
                .map_err(|_| allocation_error)?;
            pending.extend(
                children
                    .iter()
                    .rev()
                    .map(|&child| (child, Some((next, id)), effective)),
            );
        }
        Ok(words)
    }

    /// Captures owned authored hierarchy rows as the bounded little-endian THS1 packet.
    ///
    /// Header: magic THS1, row count, UTF-8 name-table byte count, visited
    /// count. Each 124-byte row has ID, actual parent or zero, flags (parent
    /// present, local visible, inherited visible), name offset and byte length,
    /// ten local TRS and sixteen column-major world f32 values. The final name
    /// table is contiguous, in row order. Zero is a valid registered node ID.
    /// Visit limits are 1..=16384; byte limits are 16..=16777216, including the
    /// header. Hidden nodes and outside ancestors count, but the latter are
    /// not returned. No pose, rendering or authoring state is changed.
    pub fn node_hierarchy_snapshot(
        &self,
        max_visited: u32,
        max_bytes: u32,
        under: Option<u32>,
    ) -> Result<Vec<u8>> {
        const HEADER: usize = 16;
        const ROW: usize = 124;
        if !(1..=16_384).contains(&max_visited) {
            return Err("hierarchy snapshot limit must be an integer from 1 to 16384".into());
        }
        if !(16..=16_777_216).contains(&max_bytes) {
            return Err(
                "hierarchy snapshot byte limit must be an integer from 16 to 16777216".into(),
            );
        }
        let scene = &self.stage.scene;
        let number = |node: NodeId| -> Result<u32> {
            let id = *self
                .node_numbers
                .get(&node)
                .ok_or("node has no registered ID")?;
            if *self.nodes.get(id)? != node {
                return Err("node has no consistent registered ID".into());
            }
            Ok(id)
        };
        let selected = if let Some(id) = under {
            let node = *self.nodes.get(id)?;
            if number(node)? != id {
                return Err("node has no consistent registered ID".into());
            }
            Some(node)
        } else {
            if scene.len() != self.nodes.len() || scene.len() != self.node_numbers.len() {
                return Err("inconsistent registered hierarchy".into());
            }
            None
        };
        let snapshot = scene.authored_world_snapshot(selected, max_visited)?;
        let rows = &snapshot.nodes;
        let visited = rows.len() + snapshot.outside_ancestors.len();
        for &ancestor in &snapshot.outside_ancestors {
            number(ancestor)?;
        }

        let fixed = HEADER + ROW * rows.len();
        let cap = max_bytes as usize;
        let too_large = "hierarchy snapshot exceeds its byte limit";
        if fixed > cap {
            return Err(too_large.into());
        }
        // Validate all returned registry links and exact UTF-8 extents before
        // reserving the one owned packet. Names of outside ancestors are not copied.
        let mut name_bytes = 0usize;
        for row in rows {
            number(row.id)?;
            if let Some(parent) = row.parent {
                number(parent)?;
            }
            let node = scene.node(row.id).ok_or("missing hierarchy node")?;
            let len = node.name().len();
            if len > cap - fixed - name_bytes {
                return Err(too_large.into());
            }
            name_bytes += len;
        }
        let total = fixed + name_bytes;
        let mut packet = Vec::new();
        packet.try_reserve_exact(total)?;
        packet.extend_from_slice(b"THS1");
        for value in [rows.len() as u32, name_bytes as u32, visited as u32] {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        let mut offset = 0usize;
        for row in rows {
            let node = scene.node(row.id).ok_or("missing hierarchy node")?;
            let id = number(row.id)?;
            let parent = row.parent.map(number).transpose()?;
            let flags = u32::from(parent.is_some())
                | (u32::from(node.is_visible()) << 1)
                | (u32::from(row.visible) << 2);
            let name = node.name();
            for value in [
                id,
                parent.unwrap_or(0),
                flags,
                offset as u32,
                name.len() as u32,
            ] {
                packet.extend_from_slice(&value.to_le_bytes());
            }
            let t = node.transform();
            let q = t.rotation();
            for value in t
                .translation()
                .to_array()
                .into_iter()
                .chain([q.x, q.y, q.z, q.w])
                .chain(t.scale().to_array())
                .chain(row.world.elements)
            {
                packet.extend_from_slice(&value.to_le_bytes());
            }
            offset += name.len();
        }
        for row in rows {
            let node = scene.node(row.id).ok_or("missing hierarchy node")?;
            packet.extend_from_slice(node.name().as_bytes());
        }
        debug_assert_eq!(packet.len(), total);
        Ok(packet)
    }

    /// Shows or hides a node with everything below it.
    pub fn set_node_visible(&mut self, id: u32, visible: bool) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let mut node = self.stage.scene.node_mut(node).ok_or("missing node")?;
        node.set_visible(visible);
        Ok(())
    }

    /// Sets the draw-layer mask of every current attachment on one live mesh
    /// node. Does not change authored visibility, descendants or resources.
    /// A group with no attachments is an error.
    pub fn set_node_draw_layer_mask(&mut self, id: u32, mask: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        let parts = self.stage.node_bindings(node);
        if parts.is_empty() {
            return Err(Failure(format!("node {id} is a group and shows no mesh")));
        }
        if parts.iter().any(|part| part.layer_mask != mask) {
            self.stage.set_node_layer_mask(node, mask);
        }
        Ok(())
    }

    /// Sets the layer mask of one zero-based draw attachment on a live mesh
    /// node. Preserves the order and all other fields of every attachment,
    /// including skin and morph bindings, as well as authored visibility.
    /// Invalid indices or stale mesh/material handles anywhere on this node
    /// fail atomically, including when the selected mask is unchanged.
    pub fn set_node_draw_layer_mask_at(
        &mut self,
        id: u32,
        part_index: u32,
        mask: u32,
    ) -> Result<()> {
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        let parts = self.stage.node_bindings(node);
        let index = part_index as usize;
        let part = parts.get(index).ok_or_else(|| {
            Failure(format!(
                "`partIndex` is {part_index}, node {id} has {} mesh parts",
                parts.len()
            ))
        })?;
        // Validate the complete binding list before the no-op or the edit.
        for binding in parts {
            self.stage.meshes.get(binding.mesh).ok_or("missing mesh")?;
            self.stage
                .materials
                .get(binding.material)
                .ok_or("missing material")?;
        }
        if part.layer_mask == mask {
            return Ok(());
        }

        let mut replacement = parts.to_vec();
        replacement[index].layer_mask = mask;
        self.stage.restore_node_bindings(node, replacement)?;
        Ok(())
    }

    /// Owned draw-layer masks in attachment order. A live group has no masks.
    pub fn node_draw_layer_masks(&self, id: u32) -> Result<Vec<u32>> {
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        Ok(self
            .stage
            .node_bindings(node)
            .iter()
            .map(|part| part.layer_mask)
            .collect())
    }

    /// Sets the stage-wide active draw-layer mask. Draw attachments participate
    /// when their mask intersects this one, subject to authored visibility.
    /// All bits are active by default. This is not camera-specific.
    pub fn set_active_draw_layer_mask(&mut self, mask: u32) {
        self.stage.layer_mask = mask;
    }

    /// The current stage-wide active draw-layer mask.
    pub fn active_draw_layer_mask(&self) -> u32 {
        self.stage.layer_mask
    }

    /// Node above `id`, if any.
    pub fn node_parent(&self, id: u32) -> Result<Option<u32>> {
        let parent = self.node(id)?.parent();
        Ok(parent.and_then(|node| self.node_numbers.get(&node).copied()))
    }

    /// Nodes directly below `id`, or at the top without one.
    pub fn node_children(&self, id: Option<u32>) -> Result<Vec<u32>> {
        let children = match id {
            Some(id) => self.node(id)?.children(),
            None => self.stage.scene.roots(),
        };
        let number = |node| self.node_numbers.get(node).copied();
        Ok(children.iter().filter_map(number).collect())
    }

    /// Moves a node below another one, or to the top. With `keep_world` it stays where it is.
    pub fn set_node_parent(
        &mut self,
        id: u32,
        parent: Option<u32>,
        keep_world: bool,
    ) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let parent = parent.map(|id| self.nodes.get(id).copied()).transpose()?;
        if keep_world {
            self.stage.scene.reparent_preserving_world(node, parent)?;
        } else {
            self.stage.scene.reparent(node, parent)?;
        }
        Ok(())
    }

    /// Atomically moves disjoint selected subtrees beneath one existing parent
    /// (or to roots), preserving their current world transforms within the
    /// native represented-matrix tolerance. Empty selections are no-ops.
    /// Native validation happens before any graph edit or transform change.
    pub fn reparent_many_preserving_world(
        &mut self,
        ids: &[u32],
        parent: Option<u32>,
    ) -> Result<()> {
        if ids.is_empty() {
            return Ok(());
        }
        // Resolve every public number, including the destination, to a
        // consistently registered native node before the one transaction.
        let resolve = |id| {
            let node = *self.nodes.get(id)?;
            if self.node_numbers.get(&node) != Some(&id) {
                return Err(Failure("node has no consistent registered ID".into()));
            }
            Ok(node)
        };
        let roots = ids
            .iter()
            .map(|&id| resolve(id))
            .collect::<Result<Vec<_>>>()?;
        let destination = parent.map(resolve).transpose()?;
        self.stage
            .scene
            .reparent_many_preserving_world(&roots, destination)?;
        Ok(())
    }

    /// `id` and all nodes below it, or all nodes, each before its children.
    fn subtree(&self, id: Option<u32>) -> Result<Vec<NodeId>> {
        let mut pending: Vec<NodeId> = match id {
            Some(id) => vec![*self.nodes.get(id)?],
            None => self.stage.scene.roots().iter().rev().copied().collect(),
        };
        let mut all = Vec::new();
        while let Some(next) = pending.pop() {
            all.push(next);
            let node = self.stage.scene.node(next).ok_or("missing node")?;
            pending.extend(node.children().iter().rev());
        }
        Ok(all)
    }

    /// Nodes with exactly this name at or below `under`, or in the whole scene, in the order
    /// of the tree. All nodes without a name.
    pub fn find_nodes(&self, name: Option<String>, under: Option<u32>) -> Result<Vec<u32>> {
        let nodes = self.subtree(under)?.into_iter().filter(|node| {
            let node = self.stage.scene.node(*node);
            name.is_none() || node.map(Node::name) == name.as_deref()
        });
        Ok(nodes
            .filter_map(|node| self.node_numbers.get(&node).copied())
            .collect())
    }

    /// Gives every part of a node this material.
    pub fn set_node_material(&mut self, id: u32, material: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let material = *self.materials.get(material)?;
        let mut parts = self.stage.node_bindings(node).to_vec();
        if parts.is_empty() {
            return Err(Failure(format!("node {id} is a group and shows no mesh")));
        }
        for part in &mut parts {
            part.material = material;
        }
        self.stage.restore_node_bindings(node, parts)?;
        Ok(())
    }

    /// Gives one zero-based attachment of a mesh node another material.
    ///
    /// Leaves every other attachment, skin palette, morph driver, layer,
    /// geometry and owned resource in place.
    pub fn set_node_material_at(&mut self, id: u32, part_index: u32, material: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let material = *self.materials.get(material)?;
        let parts = self.stage.node_bindings(node);
        let index = part_index as usize;
        let part = parts.get(index).ok_or_else(|| {
            Failure(format!(
                "`partIndex` is {part_index}, node {id} has {} mesh parts",
                parts.len()
            ))
        })?;
        let mesh = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
        self.stage
            .materials
            .get(material)
            .ok_or("missing material")?
            .validate_secondary_uv(mesh)?;

        if part.material == material {
            return Ok(());
        }
        let mut replacement = parts.to_vec();
        replacement[index].material = material;
        self.stage.restore_node_bindings(node, replacement)?;
        Ok(())
    }

    /// Rebinds one zero-based static triangular attachment to an existing mesh.
    ///
    /// The current and replacement attachment must be triangle lists. No
    /// binding at this node may use skinning or morph targets/weights. Other
    /// parts, materials, render layers, hierarchy and resource ownership stay
    /// unchanged. The selected material must accept the replacement's UVs.
    pub fn set_node_geometry_at(&mut self, id: u32, part_index: u32, geometry: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        if self.stage.scene.node(node).is_none() {
            return Err("missing node".into());
        }
        let handle = self.geometries.get(geometry)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let parts = self.stage.node_bindings(node);
        let index = part_index as usize;
        let part = parts.get(index).ok_or_else(|| {
            Failure(format!(
                "`partIndex` is {part_index}, node {id} has {} mesh parts",
                parts.len()
            ))
        })?;
        let is_static = |mesh: &MeshData| {
            mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty()
        };
        if mesh.topology() != Topology::TriangleList || !is_static(mesh) {
            return Err("replacement geometry must be a static triangle list".into());
        }
        if self.stage.node_morph_weights(node).is_some() {
            return Err(
                "geometry attachment replacement does not support node morph weights".into(),
            );
        }
        // Deformation belongs to the node's current mesh bindings. Reject
        // even hidden siblings; a per-part replacement must not detach any
        // skin or authored morph driver, including an inactive rest pose.
        for binding in parts {
            let current = self.stage.meshes.get(binding.mesh).ok_or("missing mesh")?;
            if binding.skin_index.is_some() || !is_static(current) {
                return Err(
                    "geometry attachment replacement does not support skin or morph bindings"
                        .into(),
                );
            }
            if self.stage.materials.get(binding.material).is_none() {
                return Err("missing material".into());
            }
        }
        let current = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
        if current.topology() != Topology::TriangleList {
            return Err("current geometry must be a static triangle list".into());
        }
        self.stage
            .materials
            .get(part.material)
            .ok_or("missing material")?
            .validate_secondary_uv(mesh)?;

        if part.mesh == handle {
            return Ok(());
        }
        let mut replacement = parts.to_vec();
        replacement[index].mesh = handle;
        self.stage.restore_node_bindings(node, replacement)?;
        Ok(())
    }

    /// Atomically replaces one zero-based static triangular attachment's
    /// geometry, material and unsigned draw-layer mask.
    ///
    /// The explicit part limit is 1..=4096 and bounds the complete current
    /// attachment list. Selected meshes must be triangle lists; no attachment
    /// on this node may carry skinning or morph targets/weights. All current
    /// handles must be live, and the final material must accept the replacement
    /// mesh's UVs. A fully validated equal tuple is a no-op.
    /// No other attachment, node state or resource ownership changes.
    pub fn replace_node_part_binding(
        &mut self,
        id: u32,
        part_index: u32,
        geometry: u32,
        material: u32,
        mask: u32,
        max_parts: u32,
    ) -> Result<()> {
        if !(1..=4096).contains(&max_parts) {
            return Err("part replacement limit must be from 1 to 4096".into());
        }
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        let parts = self.stage.node_bindings(node);
        if parts.len() > max_parts as usize {
            return Err("part replacement limit exceeded".into());
        }
        let index = part_index as usize;
        let part = parts.get(index).ok_or_else(|| {
            Failure(format!(
                "`partIndex` is {part_index}, node {id} has {} mesh parts",
                parts.len()
            ))
        })?;

        let mesh_handle = self.geometries.get(geometry)?.handle;
        let material_handle = *self.materials.get(material)?;
        let mesh = self.stage.meshes.get(mesh_handle).ok_or("missing mesh")?;
        let material = self
            .stage
            .materials
            .get(material_handle)
            .ok_or("missing material")?;
        let is_static = |mesh: &MeshData| {
            mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty()
        };
        if mesh.topology() != Topology::TriangleList || !is_static(mesh) {
            return Err("replacement geometry must be a static triangle list".into());
        }
        if self.stage.node_morph_weights(node).is_some() {
            return Err("part replacement does not support node morph weights".into());
        }

        // Validate every current attachment, including hidden siblings, before
        // either the no-op or edit. Do not detach any authored deformation.
        for binding in parts {
            let current = self.stage.meshes.get(binding.mesh).ok_or("missing mesh")?;
            self.stage
                .materials
                .get(binding.material)
                .ok_or("missing material")?;
            if binding.skin_index.is_some() || !is_static(current) {
                return Err("part replacement does not support skin or morph bindings".into());
            }
        }
        let current = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
        if current.topology() != Topology::TriangleList {
            return Err("current geometry must be a static triangle list".into());
        }
        material.validate_secondary_uv(mesh)?;
        let next = NodeBinding {
            mesh: mesh_handle,
            material: material_handle,
            layer_mask: mask,
            ..*part
        };
        if *part == next {
            return Ok(());
        }

        // One bounded allocation and one Stage commit; all checks precede it.
        let mut replacement = Vec::new();
        replacement
            .try_reserve_exact(parts.len())
            .map_err(|_| "could not allocate part replacement")?;
        replacement.extend_from_slice(parts);
        replacement[index] = next;
        self.stage.restore_node_bindings(node, replacement)?;
        Ok(())
    }

    /// Atomically replaces a nonempty subset of one live node's authored
    /// attachments: [part index, geometry id, material id, layer mask] per row.
    ///
    /// The explicit 1..=4096 part limit bounds both the complete current list
    /// and the number of replacement rows. Indices may be unsorted, but must
    /// be unique. All current and replacement resources must be live, uniquely
    /// registered handles. Selected meshes before and after must be static
    /// triangle lists; no binding on the node may have skin or morph data.
    /// Final materials must accept their replacement meshes' UVs.
    /// All validation precedes any edit; equal tuples are a no-op.
    pub fn replace_node_part_bindings(
        &mut self,
        id: u32,
        replacements: &[u32],
        max_parts: u32,
    ) -> Result<()> {
        if !(1..=4096).contains(&max_parts) {
            return Err("part replacement limit must be from 1 to 4096".into());
        }
        let (records, remainder) = replacements.as_chunks::<4>();
        if records.is_empty() || !remainder.is_empty() || records.len() > max_parts as usize {
            return Err(
                "part replacements must be nonempty quadruples within the part limit".into(),
            );
        }
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        if self.node_numbers.get(&node) != Some(&id) {
            return Err("inconsistent node registration".into());
        }
        let parts = self.stage.node_bindings(node);
        if parts.len() > max_parts as usize || records.len() > parts.len() {
            return Err("part replacement limit exceeded or missing attachment".into());
        }
        if self.stage.node_morph_weights(node).is_some() {
            return Err("part replacement does not support node morph weights".into());
        }
        let is_static = |mesh: &MeshData| {
            mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty()
        };

        // Track only handles used by this node or its requested replacements.
        // Each auxiliary map has at most twice the explicit part bound.
        let allocation_error = "could not allocate part replacement";
        let mut meshes: HashMap<Handle<MeshData>, bool> = HashMap::new();
        let mut materials: HashMap<Handle<Material>, bool> = HashMap::new();
        let handles = parts.len() + records.len();
        meshes.try_reserve(handles).map_err(|_| allocation_error)?;
        materials
            .try_reserve(handles)
            .map_err(|_| allocation_error)?;
        for part in parts {
            let mesh = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
            self.stage
                .materials
                .get(part.material)
                .ok_or("missing material")?;
            if part.skin_index.is_some() || !is_static(mesh) {
                return Err("part replacement does not support skin or morph bindings".into());
            }
            meshes.entry(part.mesh).or_insert(false);
            materials.entry(part.material).or_insert(false);
        }

        let mut seen = [false; 4096];
        let mut changed = false;
        for &[part_index, geometry, material, mask] in records {
            let index = part_index as usize;
            let part = parts.get(index).ok_or("invalid part replacement index")?;
            if std::mem::replace(&mut seen[index], true) {
                return Err("duplicate part replacement index".into());
            }
            let mesh_handle = self.geometries.get(geometry)?.handle;
            let material_handle = *self.materials.get(material)?;
            let current = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
            let mesh = self.stage.meshes.get(mesh_handle).ok_or("missing mesh")?;
            let material = self
                .stage
                .materials
                .get(material_handle)
                .ok_or("missing material")?;
            if current.topology() != Topology::TriangleList
                || mesh.topology() != Topology::TriangleList
                || !is_static(mesh)
            {
                return Err(
                    "selected and replacement geometry must be static triangle lists".into(),
                );
            }
            material.validate_secondary_uv(mesh)?;
            meshes.entry(mesh_handle).or_insert(false);
            materials.entry(material_handle).or_insert(false);
            changed |= part.mesh != mesh_handle
                || part.material != material_handle
                || part.layer_mask != mask;
        }

        // One immutable scan per live registry; reject stale or ambiguous
        // registrations even for unselected siblings or a requested no-op.
        for (_, geometry) in self.geometries.iter() {
            if let Some(found) = meshes.get_mut(&geometry.handle)
                && std::mem::replace(found, true)
            {
                return Err("ambiguous selected geometry registration".into());
            }
        }
        for (_, material) in self.materials.iter() {
            if let Some(found) = materials.get_mut(material)
                && std::mem::replace(found, true)
            {
                return Err("ambiguous selected material registration".into());
            }
        }
        if meshes.values().any(|found| !found) || materials.values().any(|found| !found) {
            return Err("missing selected resource registration".into());
        }
        if !changed {
            return Ok(());
        }

        // Immutable validation is complete. Copy the bounded current list,
        // replace only the requested ordinals, and commit to Stage once.
        let mut replacement = Vec::new();
        replacement
            .try_reserve_exact(parts.len())
            .map_err(|_| allocation_error)?;
        replacement.extend_from_slice(parts);
        for &[part_index, geometry, material, mask] in records {
            let part = &mut replacement[part_index as usize];
            part.mesh = self.geometries.get(geometry)?.handle;
            part.material = *self.materials.get(material)?;
            part.layer_mask = mask;
        }
        self.stage.restore_node_bindings(node, replacement)?;
        Ok(())
    }

    /// Shows one mesh at a node in place of what it showed, detaching the old
    /// mesh's skin and morph animation bindings (not the node's transform).
    pub fn set_node_mesh(&mut self, id: u32, geometry: u32, material: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let binding = NodeBinding {
            mesh: self.geometries.get(geometry)?.handle,
            material: *self.materials.get(material)?,
            skin_index: None,
            layer_mask: u32::MAX,
        };
        self.stage.restore_node_bindings(node, vec![binding])?;
        // Only after replacement succeeds. Imported model deformation belongs
        // to the old mesh, not to the new geometry at this node.
        if self.stage.node_morph_weights(node).is_some() {
            self.stage.set_node_morph_weights(node, Vec::new());
        }
        #[cfg(feature = "assets")]
        self.forget_mesh_deformation(node);
        Ok(())
    }

    /// Lets the meshes of a node and of everything below it cast and receive shadows, or not.
    /// `None` keeps a setting.
    pub fn set_node_shadows(
        &mut self,
        id: u32,
        cast: Option<bool>,
        receive: Option<bool>,
    ) -> Result<()> {
        for node in self.subtree(Some(id))? {
            let now = self.stage.node_shadows(node);
            let shadows = NodeShadows {
                cast: cast.unwrap_or(now.cast),
                receive: receive.unwrap_or(now.receive),
            };
            self.stage.set_node_shadows(node, shadows)?;
        }
        Ok(())
    }

    /// Whether the mesh of a node casts shadows.
    pub fn node_casts_shadow(&self, id: u32) -> Result<bool> {
        Ok(self.stage.node_shadows(*self.nodes.get(id)?).cast)
    }

    /// Whether shadows darken the mesh of a node.
    pub fn node_receives_shadow(&self, id: u32) -> Result<bool> {
        Ok(self.stage.node_shadows(*self.nodes.get(id)?).receive)
    }

    /// Ids of the materials that a node shows, one for each part.
    pub fn node_materials(&self, id: u32) -> Result<Vec<u32>> {
        let parts = self.stage.node_bindings(*self.nodes.get(id)?);
        let number = |part: &NodeBinding| self.materials.find(|handle| *handle == part.material);
        Ok(parts.iter().filter_map(number).collect())
    }

    /// Ids of the geometries that a node shows, one for each part.
    pub fn node_geometries(&self, id: u32) -> Result<Vec<u32>> {
        let parts = self.stage.node_bindings(*self.nodes.get(id)?);
        let number = |part: &NodeBinding| self.geometries.find(|g| g.handle == part.mesh);
        Ok(parts.iter().filter_map(number).collect())
    }

    /// One owned, ordered packet of a live node's authored draw attachments:
    /// `[part index, geometry id, material id, layer mask]` per part.
    ///
    /// The explicit limits are 1..=4096 parts and 1..=65536 live geometry plus
    /// material registrations. A group returns no rows without scanning resources.
    /// Missing, ambiguous or stale selected resources fail without partial output.
    /// Visibility, pose, active masks and rendering are not evaluated.
    pub fn node_part_bindings_snapshot(
        &self,
        id: u32,
        max_parts: u32,
        max_resources: u32,
    ) -> Result<Vec<u32>> {
        if !(1..=4096).contains(&max_parts) {
            return Err("part snapshot limit must be from 1 to 4096".into());
        }
        if !(1..=65536).contains(&max_resources) {
            return Err("resource snapshot limit must be from 1 to 65536".into());
        }
        let node = *self.nodes.get(id)?;
        self.stage.scene.node(node).ok_or("missing node")?;
        let parts = self.stage.node_bindings(node);
        if parts.len() > max_parts as usize {
            return Err("part snapshot limit exceeded".into());
        }
        if parts.is_empty() {
            return Ok(Vec::new());
        }
        let resource_count = self
            .geometries
            .len()
            .checked_add(self.materials.len())
            .ok_or("resource snapshot count overflow")?;
        if resource_count > max_resources as usize {
            return Err("resource snapshot limit exceeded".into());
        }

        // Keep only selected handles, so auxiliary storage is bounded by the
        // part limit rather than by every resource registered with this engine.
        let allocation_error = "could not allocate part binding snapshot";
        let mut geometry_ids: HashMap<Handle<MeshData>, Option<u32>> = HashMap::new();
        let mut material_ids: HashMap<Handle<Material>, Option<u32>> = HashMap::new();
        geometry_ids
            .try_reserve(parts.len())
            .map_err(|_| allocation_error)?;
        material_ids
            .try_reserve(parts.len())
            .map_err(|_| allocation_error)?;
        for part in parts {
            self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
            self.stage
                .materials
                .get(part.material)
                .ok_or("missing material")?;
            geometry_ids.entry(part.mesh).or_insert(None);
            material_ids.entry(part.material).or_insert(None);
        }

        // One traversal of each bounded live registry, not one unbounded
        // reverse lookup per part. Ambiguity in a selected handle is an error.
        for (id, geometry) in self.geometries.iter() {
            if let Some(number) = geometry_ids.get_mut(&geometry.handle)
                && number.replace(id).is_some()
            {
                return Err("ambiguous selected geometry registration".into());
            }
        }
        for (id, material) in self.materials.iter() {
            if let Some(number) = material_ids.get_mut(material)
                && number.replace(id).is_some()
            {
                return Err("ambiguous selected material registration".into());
            }
        }

        let mut packet = Vec::new();
        packet
            .try_reserve_exact(parts.len() * 4)
            .map_err(|_| allocation_error)?;
        for (i, part) in parts.iter().enumerate() {
            let geometry = geometry_ids
                .get(&part.mesh)
                .copied()
                .flatten()
                .ok_or("missing selected geometry registration")?;
            let material = material_ids
                .get(&part.material)
                .copied()
                .flatten()
                .ok_or("missing selected material registration")?;
            packet.extend_from_slice(&[i as u32, geometry, material, part.layer_mask]);
        }
        Ok(packet)
    }

    /// Owned reverse-use rows `[node id, part index, layer mask]` for one
    /// registered geometry (kind 0) or material (kind 1), by handle identity.
    ///
    /// Both explicit limits are 0..=65536 and count all live registered nodes
    /// and authored parts, including nonmatches, hidden and inactive nodes.
    /// Missing or stale selected resources, inconsistent node registrations,
    /// stale matching counterparts and exceeded limits fail as a whole.
    /// This does not evaluate visibility, pose, transforms or rendering.
    pub fn resource_node_uses(
        &self,
        kind: u32,
        id: u32,
        max_nodes: u32,
        max_parts: u32,
    ) -> Result<Vec<u32>> {
        if max_nodes > 65536 || max_parts > 65536 {
            return Err("resource use limits must be from 0 to 65536".into());
        }
        let (mesh, material) = match kind {
            0 => {
                let handle = self.geometries.get(id)?.handle;
                self.stage.meshes.get(handle).ok_or("missing mesh")?;
                (Some(handle), None)
            }
            1 => {
                let handle = *self.materials.get(id)?;
                self.stage.materials.get(handle).ok_or("missing material")?;
                (None, Some(handle))
            }
            _ => return Err("resource use kind must be geometry (0) or material (1)".into()),
        };
        if self.nodes.len() > max_nodes as usize {
            return Err("resource use node limit exceeded".into());
        }
        if self.node_numbers.len() != self.nodes.len() {
            return Err("inconsistent node registrations".into());
        }
        let references =
            |part: &NodeBinding| mesh == Some(part.mesh) || material == Some(part.material);

        // Validate the bounded authored registry before allocating any result.
        // Count every part, but only resolve the counterpart of a matching
        // attachment: unrelated stale resources are outside this query.
        let mut total_parts = 0usize;
        let mut matches = 0usize;
        for (number, &node) in self.nodes.iter() {
            self.stage.scene.node(node).ok_or("missing node")?;
            if self.node_numbers.get(&node) != Some(&number) {
                return Err("inconsistent node registration".into());
            }
            let parts = self.stage.node_bindings(node);
            total_parts = total_parts
                .checked_add(parts.len())
                .ok_or("resource use part count overflow")?;
            if total_parts > max_parts as usize {
                return Err("resource use part limit exceeded".into());
            }
            for part in parts {
                if references(part) {
                    if mesh.is_some() {
                        self.stage
                            .materials
                            .get(part.material)
                            .ok_or("missing material")?;
                    } else {
                        self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
                    }
                    matches += 1;
                }
            }
        }

        // No mutable scene access between validation and this second pass.
        // The global part cap bounds both the output and every part ordinal.
        let mut rows = Vec::new();
        rows.try_reserve_exact(matches)
            .map_err(|_| "could not allocate resource use snapshot")?;
        for (number, &node) in self.nodes.iter() {
            for (index, part) in self.stage.node_bindings(node).iter().enumerate() {
                if references(part) {
                    rows.push([number, index as u32, part.layer_mask]);
                }
            }
        }
        rows.sort_unstable_by_key(|row| (row[0], row[1]));
        Ok(rows.into_flattened())
    }

    /// `[min x, y, z, max x, y, z]` in the world of a node with everything below it, or of the
    /// scene. Hidden nodes count. Empty if there is no mesh.
    pub fn world_bounds(&mut self, id: Option<u32>) -> Result<Vec<f32>> {
        self.pose_skins()?;
        Ok(self.bounds(id)?.map_or(Vec::new(), |bounds| {
            [bounds.min().to_array(), bounds.max().to_array()].concat()
        }))
    }

    pub(crate) fn bounds(&self, id: Option<u32>) -> Result<Option<Aabb>> {
        let mut total: Option<Aabb> = None;
        for node in self.subtree(id)? {
            let parts = self.stage.node_bindings(node);
            if parts.is_empty() {
                continue;
            }
            let world = self.stage.scene.world_matrix(node)?;
            for part in parts {
                let mesh = self.stage.meshes.get(part.mesh).ok_or("missing mesh")?;
                let Some(local) = self.part_bounds(node, part, mesh) else {
                    continue;
                };
                let part = local
                    .transformed(world)
                    .ok_or("the bounds are too large for a number")?;
                total = Some(total.map_or(part, |all| all.union(part)));
            }
        }
        Ok(total)
    }

    /// Box of one mesh as drawn. For a skinned one the box around its box under every joint,
    /// which holds the pose and is somewhat larger.
    fn part_bounds(&self, node: NodeId, part: &NodeBinding, mesh: &MeshData) -> Option<Aabb> {
        let rest = match self.stage.node_morph_weights(node) {
            Some(weights) => mesh.morphed_bounds(weights)?,
            None => mesh.bounds()?,
        };
        let palette = part
            .skin_index
            .and_then(|i| self.stage.skin_palettes.get(i as usize))
            .filter(|_| mesh.joints().is_some() && mesh.weights().is_some());
        let mut boxes = palette
            .into_iter()
            .flat_map(|palette| &palette.matrices)
            .filter_map(|joint| rest.transformed(*joint));
        match boxes.next() {
            Some(first) => Some(boxes.fold(first, Aabb::union)),
            None => Some(rest),
        }
    }

    /// Casts a ray through normalized device coordinates, -1 to 1 with y up.
    ///
    /// Returns `[node id, distance, x, y, z, u, v, triangle]` of the nearest surface, as drawn
    /// with skins and morph targets, or an empty list.
    pub fn pick_ndc(&mut self, ndc_x: f32, ndc_y: f32) -> Result<Vec<f64>> {
        self.pose_skins()?;
        let ray = self.active_camera_ray(ndc_x, ndc_y)?;
        let vp = self.active_view_projection()?;
        let mut frame: Frame = self.stage.extract(vp, self.active_camera_eye(), false)?;
        for draw in &mut frame.draws {
            if let Some(mesh) = posed(draw, &frame.skin_palettes) {
                draw.mesh = Arc::new(mesh);
            }
        }
        let Some(hit) = frame.pick(ray) else {
            return Ok(Vec::new());
        };
        let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
        let [x, y, z] = hit.position.to_array().map(f64::from);
        let [u, v] = hit.uv.map(f64::from);
        Ok(vec![
            f64::from(*node),
            f64::from(hit.distance),
            x,
            y,
            z,
            u,
            v,
            hit.triangle as f64,
        ])
    }

    /// Returns one nearest double-sided geometric triangle hit per retained
    /// draw, ordered by nonnegative world-ray distance, then retained draw
    /// ordinal. Different attachments of the same node remain separate.
    /// The caller supplies a world ray and a retained draw limit (1..=4096).
    /// The limit counts every retained draw (including non-triangles); excess
    /// rejects the query before building the complete validated frame picker,
    /// not after truncating results. It is not a scene extraction budget.
    /// No camera culling, alpha/occlusion or custom displacement is evaluated.
    /// Does not render or advance frame history.
    ///
    /// The flat packet contains nine numbers per hit: node id, retained draw
    /// ordinal, distance, world x/y/z, source u/v, original triangle ordinal.
    pub fn pick_draw_hits(
        &mut self,
        origin: &[f32],
        direction: &[f32],
        max_draws: u32,
    ) -> Result<Vec<f64>> {
        let origin = <[f32; 3]>::try_from(origin)
            .map_err(|_| "draw hit ray origin must contain three numbers")?;
        let direction = <[f32; 3]>::try_from(direction)
            .map_err(|_| "draw hit ray direction must contain three numbers")?;
        finite("draw hit ray origin", &origin)?;
        finite("draw hit ray direction", &direction)?;
        let ray = Ray::new(Vec3::from_array(origin), Vec3::from_array(direction))
            .ok_or("draw hit ray requires a finite nonzero direction")?;
        if !(1..=4096).contains(&max_draws) {
            return Err("draw hit limit must be from 1 to 4096 retained draws".into());
        }

        self.pose_skins()?;
        let (view, projection, eye) = self.active_camera_matrices()?;
        let frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        if frame.draws.len() > max_draws as usize {
            return Err("retained draw count exceeds draw hit limit".into());
        }
        // Reuse the native validated snapshot index, including its current
        // skin/morph pose, original triangle order and draw-distance ties.
        let hits = frame.picker()?.pick_draw_hits(ray);
        let mut packet = Vec::with_capacity(hits.len() * 9);
        for hit in hits {
            let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
            let draw = u32::try_from(hit.draw).map_err(|_| "draw hit ordinal overflow")?;
            let triangle = u32::try_from(hit.triangle).map_err(|_| "draw hit triangle overflow")?;
            if !hit.position.is_finite() || hit.uv.iter().any(|x| !x.is_finite()) {
                return Err("nonrepresentable draw hit".into());
            }
            let [x, y, z] = hit.position.to_array().map(f64::from);
            let [u, v] = hit.uv.map(f64::from);
            packet.extend_from_slice(&[
                f64::from(*node),
                f64::from(draw),
                f64::from(hit.distance),
                x,
                y,
                z,
                u,
                v,
                f64::from(triangle),
            ]);
        }
        Ok(packet)
    }

    /// Supplements the nearest geometric triangle per retained draw with
    /// original stored vertex indices and weights on the current posed triangle.
    /// Uses the same unculled frame and explicit 1..=4096 retained-draw budget
    /// as [`Self::pick_draw_hits`]. Does not render or advance frame history.
    ///
    /// Each hit contains 15 numbers: the original nine draw-hit fields,
    /// three index-buffer vertex indices and three corresponding barycentric
    /// weights. An empty packet is a miss, not coverage of every triangle.
    pub fn pick_draw_surface_hits(
        &mut self,
        origin: &[f32],
        direction: &[f32],
        max_draws: u32,
    ) -> Result<Vec<f64>> {
        let origin = <[f32; 3]>::try_from(origin)
            .map_err(|_| "draw surface ray origin must contain three numbers")?;
        let direction = <[f32; 3]>::try_from(direction)
            .map_err(|_| "draw surface ray direction must contain three numbers")?;
        finite("draw surface ray origin", &origin)?;
        finite("draw surface ray direction", &direction)?;
        let ray = Ray::new(Vec3::from_array(origin), Vec3::from_array(direction))
            .ok_or("draw surface ray requires a finite nonzero direction")?;
        if !(1..=4096).contains(&max_draws) {
            return Err("draw surface limit must be from 1 to 4096 retained draws".into());
        }

        self.pose_skins()?;
        let (view, projection, eye) = self.active_camera_matrices()?;
        let frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        if frame.draws.len() > max_draws as usize {
            return Err("retained draw count exceeds draw surface limit".into());
        }
        let hits = frame.picker()?.pick_draw_surface_hits(ray);
        let mut packet = Vec::with_capacity(hits.len() * 15);
        for surface in hits {
            let hit = surface.hit;
            let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
            let draw = u32::try_from(hit.draw).map_err(|_| "draw surface ordinal overflow")?;
            let triangle =
                u32::try_from(hit.triangle).map_err(|_| "draw surface triangle overflow")?;
            let weights = surface.barycentric.map(f64::from);
            if !hit.position.is_finite()
                || hit.uv.iter().any(|x| !x.is_finite())
                || weights.iter().any(|w| !(0.0..=1.0).contains(w))
                || (weights.iter().sum::<f64>() - 1.0).abs() > f64::from(f32::EPSILON) * 2.0
            {
                return Err("nonrepresentable draw surface hit".into());
            }
            let [x, y, z] = hit.position.to_array().map(f64::from);
            let [u, v] = hit.uv.map(f64::from);
            let [a, b, c] = surface.vertices.map(f64::from);
            let [wa, wb, wc] = weights;
            packet.extend_from_slice(&[
                f64::from(*node),
                f64::from(draw),
                f64::from(hit.distance),
                x,
                y,
                z,
                u,
                v,
                f64::from(triangle),
                a,
                b,
                c,
                wa,
                wb,
                wc,
            ]);
        }
        Ok(packet)
    }

    /// Bounded world-radius geometric query of retained unstyled indexed line
    /// segments and point occurrences. Does not draw or advance frame history.
    ///
    /// Returns an empty array or exactly 14 numbers: node id, retained draw
    /// ordinal, primitive tag, source ordinal, first vertex, second vertex,
    /// source fraction, ray distance, separation, world x/y/z, source u/v.
    /// Tag 0 is a point (second vertex and fraction are reserved zero);
    /// tag 1 is a line in original ordered endpoint order.
    pub fn pick_raw_ray(
        &mut self,
        origin: &[f32],
        direction: &[f32],
        radius: f32,
        near: f32,
        far: f32,
    ) -> Result<Vec<f64>> {
        let origin = <[f32; 3]>::try_from(origin)
            .map_err(|_| "raw ray origin must contain three numbers")?;
        let direction = <[f32; 3]>::try_from(direction)
            .map_err(|_| "raw ray direction must contain three numbers")?;
        finite("raw ray origin", &origin)?;
        finite("raw ray direction", &direction)?;
        let ray = Ray::new(Vec3::from_array(origin), Vec3::from_array(direction))
            .ok_or("raw ray requires a finite nonzero direction")?;
        let settings = RawRayPickSettings::new(radius, near, far)
            .ok_or("raw ray requires a finite nonnegative radius and closed forward interval")?;

        self.pose_skins()?;
        // The caller supplies a world ray, not a screen sample. Keep retained
        // off-camera draws and let the existing frame query enforce its
        // topology, pose, layer and styled-primitive rules.
        let (view, projection, eye) = self.active_camera_matrices()?;
        let frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        let Some(hit) = frame.pick_raw_ray(ray, settings)? else {
            return Ok(Vec::new());
        };
        let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
        let (tag, ordinal, first, second, fraction) = match hit.primitive {
            RawRayPrimitive::Point { occurrence, vertex } => (0.0, occurrence, vertex, 0, 0.0),
            RawRayPrimitive::Line { segment, vertices } => (
                1.0,
                segment,
                vertices[0],
                vertices[1],
                hit.segment_fraction
                    .ok_or("raw ray line fraction missing")?,
            ),
        };
        let [x, y, z] = hit.position.to_array().map(f64::from);
        let [u, v] = hit.uv.map(f64::from);
        Ok(vec![
            f64::from(*node),
            hit.draw as f64,
            tag,
            ordinal as f64,
            f64::from(first),
            f64::from(second),
            fraction,
            hit.ray_distance,
            hit.separation,
            x,
            y,
            z,
            u,
            v,
        ])
    }

    /// One-off geometric query of retained unstyled indexed PointList draws at
    /// an integer physical viewport pixel, measured from the top left.
    /// Uses the current posed frame and the unjittered CPU raw-point raster
    /// convention. Nearest depth wins, with original draw/occurrence ties.
    /// This is not a framebuffer visibility, alpha, world-radius or styled
    /// primitive query and does not render or advance frame history.
    ///
    /// Returns an empty list or ten numbers: live node id, retained draw
    /// ordinal, original index occurrence, source vertex index, depth in
    /// [0, 1), posed world x/y/z and source u/v before material transforms.
    pub fn pick_raw_point_pixel(&mut self, x: u32, y: u32) -> Result<Vec<f64>> {
        crate::check_viewport(self.width, self.height)?;
        if x >= self.width || y >= self.height {
            return Ok(Vec::new());
        }
        self.pose_skins()?;
        let (view, projection, eye) = self.active_camera_matrices()?;
        let frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        let Some(hit) = frame.pick_raw_point_pixel([x, y], [self.width, self.height])? else {
            return Ok(Vec::new());
        };
        let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
        let draw = u32::try_from(hit.draw).map_err(|_| "raw point draw ordinal overflow")?;
        let occurrence =
            u32::try_from(hit.occurrence).map_err(|_| "raw point index occurrence overflow")?;
        if !hit.position.is_finite()
            || hit.uv.iter().any(|v| !v.is_finite())
            || !(0.0..1.0).contains(&hit.depth)
        {
            return Err("nonrepresentable raw point pixel hit".into());
        }
        let [x, y, z] = hit.position.to_array().map(f64::from);
        let [u, v] = hit.uv.map(f64::from);
        Ok(vec![
            f64::from(*node),
            f64::from(draw),
            f64::from(occurrence),
            f64::from(hit.vertex),
            f64::from(hit.depth),
            x,
            y,
            z,
            u,
            v,
        ])
    }

    /// Geometric selection at the center of a viewport pixel (top-left origin).
    ///
    /// Returns `[node id, primitive tag, ordinal, depth, x, y, z, u, v]` or
    /// an empty list. Tag 0 is a mesh triangle, tag 1 a viewport-expanded
    /// triangle of a styled line or sprite. Ignores alpha and custom shader
    /// displacement; does not cover unstyled lines/points, splats or particles.
    pub fn pick_pixel(&mut self, x: u32, y: u32) -> Result<Vec<f64>> {
        crate::check_viewport(self.width, self.height)?;
        if x >= self.width || y >= self.height {
            return Ok(Vec::new());
        }
        self.pose_skins()?;
        // This is a query, not a rendered frame. Don't mutate temporal history
        // or telemetry, and retain screen-expanded geometry at viewport edges.
        let (view, projection, eye) = self.active_camera_matrices()?;
        let frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        let Some(hit) = frame.pick_pixel([x, y], [self.width, self.height])? else {
            return Ok(Vec::new());
        };
        let node = self.node_numbers.get(&hit.node).ok_or("missing node")?;
        let (tag, ordinal) = match hit.primitive {
            PickPrimitive::Triangle(i) => (0.0, i),
            PickPrimitive::FlatTriangle(i) => (1.0, i),
        };
        let [x, y, z] = hit.position.to_array().map(f64::from);
        let [u, v] = hit.uv.map(f64::from);
        Ok(vec![
            f64::from(*node),
            tag,
            ordinal as f64,
            f64::from(hit.depth),
            x,
            y,
            z,
            u,
            v,
        ])
    }

    /// Where a world point is in the picture: `[x, y, depth]` in pixels from the top left and
    /// clip depth from 0 to 1. Empty for a point beside or behind the camera plane.
    pub fn project_point(&self, x: f32, y: f32, z: f32) -> Result<Vec<f32>> {
        finite("point", &[x, y, z])?;
        // Orthographic clip W is constant; explicitly reject on or behind the
        // eye plane instead of treating every such point as in front.
        if let Some(camera) = self.orthographic_camera {
            let depth = camera.view_matrix()?.transform_vec4([x, y, z, 1.0])[2];
            if depth >= 0.0 {
                return Ok(Vec::new());
            }
        }
        let vp = self.active_view_projection()?;
        let [cx, cy, cz, cw] = vp.transform_vec4([x, y, z, 1.0]);
        if cw <= 0.0 {
            return Ok(Vec::new());
        }
        Ok(vec![
            (cx / cw * 0.5 + 0.5) * self.width as f32,
            (0.5 - cy / cw * 0.5) * self.height as f32,
            cz / cw,
        ])
    }

    /// Inverse of an unjittered projected point at continuous physical viewport
    /// pixels (top-left origin), with explicit WebGPU clip depth in `[0, 1]`.
    /// Finite offscreen coordinates are allowed. Uses the active perspective or
    /// orthographic camera; unrepresentable homogeneous inverses return an error.
    /// This query does not render, pose the scene or advance frame history.
    pub fn unproject_point(&self, x: f32, y: f32, depth: f32) -> Result<Vec<f32>> {
        finite("screen point", &[x, y, depth])?;
        if !(0.0..=1.0).contains(&depth) {
            return Err("clip depth must be between 0 and 1".into());
        }
        crate::check_viewport(self.width, self.height)?;
        let [nx, ny] = tria::camera::screen_to_ndc(x, y, self.width, self.height)?;
        let (view, projection, _) = self.active_camera_matrices()?;
        // Invert in view space first, as the existing camera ray does. Unlike
        // the ray, this operation must use the caller's exact clip depth, even
        // when the represented perspective inverse has zero W at the far plane.
        let point = projection
            .inverse()
            .and_then(|inverse| inverse.transform_point(Vec3::new(nx, ny, depth)))
            .ok_or("screen point has no finite view-space inverse")?;
        let world = view
            .inverse()
            .and_then(|inverse| inverse.transform_point(point))
            .ok_or("screen point has no finite world-space inverse")?;
        Ok(world.to_array().to_vec())
    }
}

#[cfg(test)]
mod r55_subtree_copy_tests;

#[cfg(test)]
mod r70_raw_ray_controls;
#[cfg(test)]
mod r70_raw_ray_tests;

#[cfg(test)]
mod r71_draw_layer_controls;
#[cfg(test)]
mod r71_draw_layer_tests;

#[cfg(test)]
mod r72_local_world_controls;
#[cfg(test)]
mod r72_local_world_tests;

#[cfg(test)]
mod r74_draw_hits_controls;
#[cfg(test)]
mod r74_draw_hits_tests;

#[cfg(test)]
mod r75_geometry_at_controls;
#[cfg(test)]
mod r75_geometry_at_tests;

#[cfg(test)]
mod r78_raw_point_pixel_controls;
#[cfg(test)]
mod r78_raw_point_pixel_tests;

#[cfg(test)]
mod r81_screen_world_controls;
#[cfg(test)]
mod r81_screen_world_tests;

#[cfg(test)]
mod r82_normal_world_controls;
#[cfg(test)]
mod r82_normal_world_tests;

#[cfg(test)]
mod r83_part_layer_controls;
#[cfg(test)]
mod r83_part_layer_tests;

#[cfg(test)]
mod r85_draw_surface_controls;
#[cfg(test)]
mod r85_draw_surface_tests;

#[cfg(test)]
mod r89_visibility_snapshot_controls;
#[cfg(test)]
mod r89_visibility_snapshot_tests;

#[cfg(test)]
mod r91_part_bindings_controls;

#[cfg(test)]
mod r91_part_bindings_tests;

#[cfg(test)]
mod r92_part_replacement_controls;

#[cfg(test)]
mod r92_part_replacement_tests;

#[cfg(test)]
mod r96_resource_uses_controls;

#[cfg(test)]
mod r96_resource_uses_tests;

#[cfg(test)]
mod r97_part_batch_controls;

#[cfg(test)]
mod r97_part_batch_tests;

#[cfg(test)]
mod r98_world_matrix_controls;

#[cfg(test)]
mod r98_world_matrix_tests;

#[cfg(test)]
mod r99_hierarchy_controls;

#[cfg(test)]
mod r99_hierarchy_tests;

#[cfg(test)]
mod r105_node_direction_tests;

#[cfg(test)]
mod r106_transform_batch_tests;
