//! Debug `LineList` mesh generators (`MeshData::from_lines`) and `DebugLineBatch` helpers.

use core::f32::consts::TAU;

use tria_geometry::{Aabb, MeshData, MeshError, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, DebugLineVertex, FrameError, Material, ShadingModel, Stage};
use tria_scene::{Node, NodeId};

/// Descriptor for generating a directional, point, or spot light wireframe gizmo.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum LightGizmoDesc {
    /// Omnidirectional point light sphere wireframe.
    Point {
        /// World-space light position.
        position: Vec3,
        /// Visual radius.
        radius: f32,
        /// Circle tessellation segments.
        segments: u32,
    },
    /// Focused cone spotlight wireframe.
    Spot {
        /// World-space light position.
        position: Vec3,
        /// Forward cone direction.
        direction: Vec3,
        /// Cone length.
        range: f32,
        /// Outer half-angle in radians.
        outer_angle: f32,
        /// Rim circle tessellation segments.
        segments: u32,
    },
    /// Directional sun arrow wireframe.
    Directional {
        /// Arrow origin.
        origin: Vec3,
        /// Direction vector.
        direction: Vec3,
        /// Arrow shaft length.
        length: f32,
    },
}

fn line_vert(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Y,
        uv: [0.0, 0.0],
    }
}

fn push_segment(verts: &mut Vec<Vertex>, indices: &mut Vec<u32>, a: Vec3, b: Vec3) {
    let base = verts.len() as u32;
    verts.push(line_vert(a));
    verts.push(line_vert(b));
    indices.push(base);
    indices.push(base + 1);
}

fn push_circle(
    verts: &mut Vec<Vertex>,
    indices: &mut Vec<u32>,
    center: Vec3,
    axis_u: Vec3,
    axis_v: Vec3,
    radius: f32,
    segments: u32,
) {
    let segs = segments.max(6);
    for i in 0..segs {
        let a0 = (i as f32 / segs as f32) * TAU;
        let a1 = ((i + 1) as f32 / segs as f32) * TAU;
        let p0 = center + axis_u * (a0.cos() * radius) + axis_v * (a0.sin() * radius);
        let p1 = center + axis_u * (a1.cos() * radius) + axis_v * (a1.sin() * radius);
        push_segment(verts, indices, p0, p1);
    }
}

/// Generates a world-space XZ reference grid as a [`DebugLineBatch`].
#[must_use]
pub fn grid_helper(half_extent: f32, divisions: u32, color: [f32; 4]) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::new(),
        depth_test: true,
    };
    if !half_extent.is_finite() || half_extent <= 0.0 || divisions == 0 {
        return batch;
    }
    let step = (half_extent * 2.0) / divisions as f32;
    for i in 0..=divisions {
        let offset = -half_extent + step * i as f32;
        batch.vertices.push(DebugLineVertex {
            position: [offset, 0.0, -half_extent],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [offset, 0.0, half_extent],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [-half_extent, 0.0, offset],
            color,
        });
        batch.vertices.push(DebugLineVertex {
            position: [half_extent, 0.0, offset],
            color,
        });
    }
    batch
}

/// Generates a world-space XZ reference grid as a `Topology::LineList` [`MeshData`].
pub fn grid_line_mesh(half_extent: f32, divisions: u32) -> Result<MeshData, MeshError> {
    if !half_extent.is_finite() || half_extent <= 0.0 || divisions == 0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let mut verts = Vec::with_capacity((divisions as usize + 1) * 4);
    let mut indices = Vec::with_capacity((divisions as usize + 1) * 4);
    let step = (half_extent * 2.0) / divisions as f32;
    for i in 0..=divisions {
        let offset = -half_extent + step * i as f32;
        push_segment(
            &mut verts,
            &mut indices,
            Vec3::new(offset, 0.0, -half_extent),
            Vec3::new(offset, 0.0, half_extent),
        );
        push_segment(
            &mut verts,
            &mut indices,
            Vec3::new(-half_extent, 0.0, offset),
            Vec3::new(half_extent, 0.0, offset),
        );
    }
    MeshData::from_lines(verts, indices)
}

/// Generates RGB coordinate axes (`+X` red, `+Y` green, `+Z` blue) at `origin`.
#[must_use]
pub fn axes_helper(origin: Vec3, length: f32) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::with_capacity(6),
        depth_test: true,
    };
    if !origin.is_finite() || !length.is_finite() || length <= 0.0 {
        return batch;
    }
    let axes = [
        (Vec3::X * length, [1.0, 0.15, 0.15, 1.0]),
        (Vec3::Y * length, [0.15, 1.0, 0.15, 1.0]),
        (Vec3::Z * length, [0.15, 0.45, 1.0, 1.0]),
    ];
    for (dir, color) in axes {
        batch.push_line(origin, origin + dir, color);
    }
    batch
}

/// Generates RGB coordinate axes as a colored `Topology::LineList` [`MeshData`].
pub fn axes_line_mesh(origin: Vec3, length: f32) -> Result<MeshData, MeshError> {
    if !origin.is_finite() || !length.is_finite() || length <= 0.0 {
        return Err(MeshError::InvalidPrimitive);
    }
    let mut verts = Vec::with_capacity(6);
    let mut indices = Vec::with_capacity(6);
    let mut colors = Vec::with_capacity(6);
    for (dir, color) in [
        (Vec3::X * length, [1.0, 0.15, 0.15, 1.0]),
        (Vec3::Y * length, [0.15, 1.0, 0.15, 1.0]),
        (Vec3::Z * length, [0.15, 0.45, 1.0, 1.0]),
    ] {
        push_segment(&mut verts, &mut indices, origin, origin + dir);
        colors.push(color);
        colors.push(color);
    }
    MeshData::from_lines(verts, indices)?.with_colors(colors)
}

/// Generates a 12-edge wireframe box for an [`Aabb`] as a [`DebugLineBatch`].
#[must_use]
pub fn aabb_helper(aabb: Aabb, color: [f32; 4]) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::with_capacity(24),
        depth_test: true,
    };
    batch.push_aabb(aabb, color);
    batch
}

/// Generates a 12-edge wireframe box for an [`Aabb`] as a `Topology::LineList` [`MeshData`].
pub fn bounding_box_helper(aabb: Aabb) -> Result<MeshData, MeshError> {
    let lo = aabb.min();
    let hi = aabb.max();
    let corners = [
        Vec3::new(lo.x, lo.y, lo.z),
        Vec3::new(hi.x, lo.y, lo.z),
        Vec3::new(hi.x, hi.y, lo.z),
        Vec3::new(lo.x, hi.y, lo.z),
        Vec3::new(lo.x, lo.y, hi.z),
        Vec3::new(hi.x, lo.y, hi.z),
        Vec3::new(hi.x, hi.y, hi.z),
        Vec3::new(lo.x, hi.y, hi.z),
    ];
    let verts: Vec<Vertex> = corners.into_iter().map(line_vert).collect();
    let indices = vec![
        0, 1, 1, 2, 2, 3, 3, 0, // near face
        4, 5, 5, 6, 6, 7, 7, 4, // far face
        0, 4, 1, 5, 2, 6, 3, 7, // side edges
    ];
    MeshData::from_lines(verts, indices)
}

/// Generates a bone wireframe connecting each joint to its parent as a `LineList` [`MeshData`].
pub fn skeleton_helper(
    joint_positions: &[Vec3],
    parent_indices: &[Option<usize>],
) -> Result<MeshData, MeshError> {
    if joint_positions.len() != parent_indices.len() {
        return Err(MeshError::AttributeLengthMismatch);
    }
    let mut verts = Vec::with_capacity(joint_positions.len() * 2);
    let mut indices = Vec::with_capacity(joint_positions.len() * 2);
    for (idx, &pos) in joint_positions.iter().enumerate() {
        if let Some(parent) = parent_indices[idx]
            && let Some(&p_pos) = joint_positions.get(parent)
        {
            push_segment(&mut verts, &mut indices, p_pos, pos);
        }
    }
    MeshData::from_lines(verts, indices)
}

/// Generates a bone wireframe connecting each joint to its parent as a [`DebugLineBatch`].
#[must_use]
pub fn skeleton_batch(
    joint_positions: &[Vec3],
    parent_indices: &[Option<usize>],
    color: [f32; 4],
) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::new(),
        depth_test: false,
    };
    for (idx, (&pos, &parent)) in joint_positions.iter().zip(parent_indices).enumerate() {
        let _ = idx;
        if let Some(p_idx) = parent
            && let Some(&p_pos) = joint_positions.get(p_idx)
        {
            batch.push_line(p_pos, pos, color);
        }
    }
    batch
}

/// Unprojects a WebGPU `[0, 1]` clip-space camera frustum into a 12-edge `LineList` [`MeshData`].
pub fn camera_frustum_helper(view_projection: Mat4) -> Result<MeshData, MeshError> {
    let inv = view_projection
        .inverse()
        .ok_or(MeshError::InvalidPrimitive)?;
    let ndc = [
        Vec3::new(-1.0, -1.0, 0.0),
        Vec3::new(1.0, -1.0, 0.0),
        Vec3::new(1.0, 1.0, 0.0),
        Vec3::new(-1.0, 1.0, 0.0),
        Vec3::new(-1.0, -1.0, 1.0),
        Vec3::new(1.0, -1.0, 1.0),
        Vec3::new(1.0, 1.0, 1.0),
        Vec3::new(-1.0, 1.0, 1.0),
    ];
    let mut verts = Vec::with_capacity(8);
    for p in ndc {
        let world = inv.transform_point(p).ok_or(MeshError::InvalidPrimitive)?;
        verts.push(line_vert(world));
    }
    let indices = vec![
        0, 1, 1, 2, 2, 3, 3, 0, // near
        4, 5, 5, 6, 6, 7, 7, 4, // far
        0, 4, 1, 5, 2, 6, 3, 7, // connectors
    ];
    MeshData::from_lines(verts, indices)
}

/// Generates a WebGPU `[0, 1]` camera frustum wireframe as a [`DebugLineBatch`].
#[must_use]
pub fn camera_frustum_batch(view_projection: Mat4, color: [f32; 4]) -> DebugLineBatch {
    let mut batch = DebugLineBatch {
        vertices: Vec::with_capacity(24),
        depth_test: true,
    };
    let Some(mesh) = camera_frustum_helper(view_projection).ok() else {
        return batch;
    };
    let verts = mesh.vertices();
    for pair in mesh.indices().as_chunks::<2>().0 {
        batch.push_line(
            verts[pair[0] as usize].position,
            verts[pair[1] as usize].position,
            color,
        );
    }
    batch
}

/// Generates a `Topology::LineList` wireframe gizmo for a point, spot, or directional light.
pub fn light_gizmo(desc: &LightGizmoDesc) -> Result<MeshData, MeshError> {
    let mut verts = Vec::new();
    let mut indices = Vec::new();
    match *desc {
        LightGizmoDesc::Point {
            position,
            radius,
            segments,
        } => {
            if !position.is_finite() || !radius.is_finite() || radius <= 0.0 {
                return Err(MeshError::InvalidPrimitive);
            }
            push_circle(
                &mut verts,
                &mut indices,
                position,
                Vec3::X,
                Vec3::Y,
                radius,
                segments,
            );
            push_circle(
                &mut verts,
                &mut indices,
                position,
                Vec3::X,
                Vec3::Z,
                radius,
                segments,
            );
            push_circle(
                &mut verts,
                &mut indices,
                position,
                Vec3::Y,
                Vec3::Z,
                radius,
                segments,
            );
        }
        LightGizmoDesc::Spot {
            position,
            direction,
            range,
            outer_angle,
            segments,
        } => {
            if !position.is_finite() || !range.is_finite() || range <= 0.0 {
                return Err(MeshError::InvalidPrimitive);
            }
            let fwd = direction
                .try_normalize()
                .ok_or(MeshError::InvalidPrimitive)?;
            let ref_up = if fwd.y.abs() < 0.9 { Vec3::Y } else { Vec3::X };
            let right = fwd.cross(ref_up).try_normalize().unwrap_or(Vec3::X);
            let up = right.cross(fwd).try_normalize().unwrap_or(Vec3::Y);
            let radius = range * outer_angle.clamp(0.01, 1.45).tan();
            let base = position + fwd * range;
            push_circle(&mut verts, &mut indices, base, right, up, radius, segments);
            for dir in [right, -right, up, -up] {
                push_segment(&mut verts, &mut indices, position, base + dir * radius);
            }
        }
        LightGizmoDesc::Directional {
            origin,
            direction,
            length,
        } => {
            if !origin.is_finite() || !length.is_finite() || length <= 0.0 {
                return Err(MeshError::InvalidPrimitive);
            }
            let fwd = direction
                .try_normalize()
                .ok_or(MeshError::InvalidPrimitive)?;
            let tip = origin + fwd * length;
            push_segment(&mut verts, &mut indices, origin, tip);
            let ref_up = if fwd.y.abs() < 0.9 { Vec3::Y } else { Vec3::X };
            let right = fwd.cross(ref_up).try_normalize().unwrap_or(Vec3::X);
            let head = length * 0.2;
            push_segment(
                &mut verts,
                &mut indices,
                tip,
                tip - fwd * head + right * (head * 0.5),
            );
            push_segment(
                &mut verts,
                &mut indices,
                tip,
                tip - fwd * head - right * (head * 0.5),
            );
        }
    }
    MeshData::from_lines(verts, indices)
}

/// Attaches a helper [`MeshData`] to a [`Stage`] as an unlit scene node and returns its [`NodeId`].
pub fn attach_helper(
    stage: &mut Stage,
    name: impl Into<String>,
    mesh: MeshData,
    color: [f32; 4],
) -> Result<NodeId, FrameError> {
    let node = stage
        .scene
        .add_root(Node::new(name))
        .map_err(|_| FrameError::InvalidBatch)?;
    let mesh_handle = stage.meshes.insert(mesh);
    let mat_handle = stage.materials.insert(Material {
        base_color: color,
        unlit: true,
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    });
    stage.attach(node, mesh_handle, mat_handle)?;
    Ok(node)
}

/// Appends a [`DebugLineBatch`] to a [`Stage`].
pub fn push_debug_batch(stage: &mut Stage, batch: DebugLineBatch) {
    stage.debug_lines.push(batch);
}
