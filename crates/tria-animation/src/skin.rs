use std::collections::{HashMap, HashSet};
use std::sync::Arc;

use tria_geometry::{MeshData, MeshError, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{NodeId, Scene, WorldNode};

use crate::AnimationError;

/// Four joint indices and nonnegative linear blend weights for one vertex.
/// Weight sums are normalized at deformation time. Zero-weight slots are ignored.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Influences {
    /// Indices into the skin's joint list, not scene node IDs.
    pub joints: [u16; 4],
    /// Finite, nonnegative weights with a positive sum.
    pub weights: [f32; 4],
}

/// A scene-bound skin. Joint order corresponds to vertex influence indices.
/// Inverse bind matrices map rest mesh-local vertices into each joint's space.
#[derive(Clone, Debug, PartialEq)]
pub struct Skin {
    joints: Vec<NodeId>,
    inverse_bind_matrices: Arc<[Mat4]>,
}

impl Skin {
    /// Validates distinct joints and one invertible affine inverse bind per joint.
    pub fn new(
        joints: Vec<NodeId>,
        inverse_bind_matrices: Vec<Mat4>,
    ) -> Result<Self, AnimationError> {
        if joints.is_empty()
            || joints.len() > usize::from(u16::MAX) + 1
            || joints.len() != inverse_bind_matrices.len()
            || joints.iter().collect::<HashSet<_>>().len() != joints.len()
            || inverse_bind_matrices
                .iter()
                .any(|m| !m.is_affine() || m.inverse().is_none())
        {
            return Err(AnimationError::InvalidSkin);
        }
        Ok(Self {
            joints,
            inverse_bind_matrices: inverse_bind_matrices.into(),
        })
    }

    /// The same skin for a copy of the skeleton. `joints` are distinct and in the order of
    /// [`Self::joints`]. Both skins share the inverse bind matrices.
    pub fn with_joints(&self, joints: Vec<NodeId>) -> Result<Self, AnimationError> {
        if joints.len() != self.joints.len()
            || joints.iter().collect::<HashSet<_>>().len() != joints.len()
        {
            return Err(AnimationError::InvalidSkin);
        }
        Ok(Self {
            joints,
            inverse_bind_matrices: self.inverse_bind_matrices.clone(),
        })
    }

    /// Captures inverse bind matrices from the current scene pose.
    pub fn bind(
        scene: &Scene,
        mesh_node: NodeId,
        joints: Vec<NodeId>,
    ) -> Result<Self, AnimationError> {
        let world = scene.world_nodes().map_err(AnimationError::Scene)?;
        let poses = world_map(&world);
        let mesh_world = lookup(&poses, mesh_node)?;
        let mut inverse_binds = Vec::with_capacity(joints.len());
        for &id in &joints {
            let inverse = lookup(&poses, id)?
                .inverse()
                .ok_or(AnimationError::SingularTransform)?;
            inverse_binds.push(inverse.mul_mat4(mesh_world));
        }
        Self::new(joints, inverse_binds)
    }

    /// Joint nodes in influence-index order.
    #[must_use]
    pub fn joints(&self) -> &[NodeId] {
        &self.joints
    }

    /// Inverse bind matrices in matching joint order.
    #[must_use]
    pub fn inverse_bind_matrices(&self) -> &[Mat4] {
        &self.inverse_bind_matrices
    }

    /// Computes one mesh-local transform per joint for the current pose.
    pub fn palette(
        &self,
        scene: &Scene,
        mesh_node: NodeId,
    ) -> Result<JointPalette, AnimationError> {
        self.palette_from_world(
            &scene.world_nodes().map_err(AnimationError::Scene)?,
            mesh_node,
        )
    }

    /// Reuses an existing scene snapshot for this skin. The palette entry is
    /// `inverse(mesh_world) × joint_world × inverse_bind`.
    pub fn palette_from_world(
        &self,
        world: &[WorldNode],
        mesh_node: NodeId,
    ) -> Result<JointPalette, AnimationError> {
        let poses = world_map(world);
        let inverse_mesh = lookup(&poses, mesh_node)?
            .inverse()
            .ok_or(AnimationError::SingularTransform)?;
        let mut matrices = Vec::with_capacity(self.joints.len());
        for (&joint, &inverse_bind) in self.joints.iter().zip(self.inverse_bind_matrices.iter()) {
            let entry = inverse_mesh
                .mul_mat4(lookup(&poses, joint)?)
                .mul_mat4(inverse_bind);
            if !entry.is_affine() {
                return Err(AnimationError::InvalidSkin);
            }
            matrices.push(entry);
        }
        Ok(JointPalette { matrices })
    }

    /// Convenience path for one mesh. Feed the immutable rest mesh each frame.
    pub fn deform(
        &self,
        scene: &Scene,
        mesh_node: NodeId,
        mesh: &MeshData,
        influences: &[Influences],
    ) -> Result<MeshData, AnimationError> {
        self.palette(scene, mesh_node)?.deform(mesh, influences)
    }
}

fn world_map(world: &[WorldNode]) -> HashMap<NodeId, Mat4> {
    world.iter().map(|node| (node.id, node.world)).collect()
}

fn lookup(poses: &HashMap<NodeId, Mat4>, id: NodeId) -> Result<Mat4, AnimationError> {
    poses
        .get(&id)
        .copied()
        .ok_or(AnimationError::MissingTarget(id))
}

/// Named-pose snapshot of joint matrices, independent of the live scene.
#[derive(Clone, Debug, PartialEq)]
pub struct JointPalette {
    matrices: Vec<Mat4>,
}

impl JointPalette {
    /// Mesh-local matrices for CPU processing or upload as column-major floats.
    #[must_use]
    pub fn matrices(&self) -> &[Mat4] {
        &self.matrices
    }

    fn blend(&self, influence: Influences) -> Result<Mat4, AnimationError> {
        let mut total = 0.0;
        let mut matrix = [0.0_f64; 16];
        for (index, weight) in influence.joints.into_iter().zip(influence.weights) {
            if !weight.is_finite() || weight < 0.0 {
                return Err(AnimationError::InvalidInfluences);
            }
            if weight == 0.0 {
                continue;
            }
            let joint = self
                .matrices
                .get(usize::from(index))
                .ok_or(AnimationError::InvalidInfluences)?;
            total += f64::from(weight);
            for (entry, component) in matrix.iter_mut().zip(joint.elements) {
                *entry += f64::from(component) * f64::from(weight);
            }
        }
        if total == 0.0 {
            return Err(AnimationError::InvalidInfluences);
        }
        Ok(Mat4::from_cols(matrix.map(|v| (v / total) as f32)))
    }

    /// Linearly blends joint matrices for each rest vertex. Normals use the
    /// inverse transpose of that vertex's blended linear transform, holding
    /// its weights constant. A singular blend with a nonzero normal is an error.
    ///
    /// Topology, both UV sets, colors and skin weights are copied. Tangents and morph
    /// targets turn with their vertex, so morphing the result equals morphing first. Bounds
    /// are recomputed. The result is posed already, so do not skin it again.
    pub fn deform(
        &self,
        mesh: &MeshData,
        influences: &[Influences],
    ) -> Result<MeshData, AnimationError> {
        if mesh.vertices().len() != influences.len() {
            return Err(AnimationError::InvalidInfluences);
        }
        let mut vertices = Vec::with_capacity(influences.len());
        let mut blends = Vec::with_capacity(influences.len());
        for (rest, &influence) in mesh.vertices().iter().zip(influences) {
            let matrix = self.blend(influence)?;
            let position = matrix
                .transform_point(rest.position)
                .ok_or(AnimationError::InvalidPose)?;
            let normal = if rest.normal == Vec3::ZERO {
                Vec3::ZERO
            } else {
                matrix
                    .transform_normal(rest.normal)
                    .ok_or(AnimationError::SingularTransform)?
            };
            vertices.push(Vertex {
                position,
                normal,
                uv: rest.uv,
            });
            blends.push(matrix);
        }
        let posed = MeshData::from_vertices_with_topology(
            vertices,
            mesh.indices().to_vec(),
            mesh.topology(),
        );
        posed
            .and_then(|posed| copy_streams(posed, mesh, &blends))
            .map_err(AnimationError::Mesh)
    }
}

/// Adds the optional streams of `rest` to its posed vertices. `blends` has the matrix of
/// each vertex.
fn copy_streams(
    mut posed: MeshData,
    rest: &MeshData,
    blends: &[Mat4],
) -> Result<MeshData, MeshError> {
    let xyz = |t: [f32; 4]| Vec3::new(t[0], t[1], t[2]);
    let tangents = rest.tangents().map(|tangents| {
        let turned = tangents.iter().zip(blends).map(|(t, m)| {
            let axis = |v: Vec3| m.transform_vector(v);
            let v = axis(xyz(*t)).try_normalize().unwrap_or(Vec3::ZERO);
            let mirrored = axis(Vec3::X).cross(axis(Vec3::Y)).dot(axis(Vec3::Z)) < 0.0;
            [v.x, v.y, v.z, if mirrored { -t[3] } else { t[3] }]
        });
        turned.collect()
    });
    posed.set_tangents(tangents)?;
    posed.set_uv1(rest.uv1().map(<[_]>::to_vec))?;
    posed.set_source_uv0(rest.source_uv0().map(<[_]>::to_vec))?;
    posed.set_colors(rest.colors().map(<[_]>::to_vec))?;
    posed.set_joints(rest.joints().map(<[_]>::to_vec))?;
    posed.set_weights(rest.weights().map(<[_]>::to_vec))?;

    // Normals and tangents were normalized, so what is added to them shrinks alike.
    let share = |m: Mat4, along: Vec3, delta: &[f32; 3]| {
        let length = m.transform_vector(along).length();
        let scale = if length > 0.0 { 1.0 / length } else { 1.0 };
        (m.transform_vector(Vec3::from_array(*delta)) * scale).to_array()
    };
    let morphs = rest.morph_targets().iter().map(|target| {
        let positions = target.position_deltas.iter().zip(blends);
        let normals = target.normal_deltas.iter().zip(blends).enumerate();
        let tangents = target.tangent_deltas.iter().zip(blends).enumerate();
        MorphTarget {
            name: target.name.clone(),
            position_deltas: positions
                .map(|(d, m)| m.transform_vector(Vec3::from_array(*d)).to_array())
                .collect(),
            normal_deltas: normals
                .map(|(i, (d, m))| {
                    m.inverse_transpose_affine()
                        .map_or([0.0; 3], |m| share(m, rest.vertices()[i].normal, d))
                })
                .collect(),
            tangent_deltas: tangents
                .map(|(i, (d, m))| {
                    let along = rest.tangents().map_or(Vec3::ZERO, |t| xyz(t[i]));
                    share(*m, along, d)
                })
                .collect(),
        }
    });
    posed.set_morph_targets(morphs.collect())?;
    Ok(posed)
}
