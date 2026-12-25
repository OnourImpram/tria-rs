//! Meshes from typed arrays.
use tria::geometry::{MeshData, Topology, Vertex};
use tria::math::Vec3;
use tria::render::{FieldIssue, FrameError, Handle};
use tria::serialize::{PRIMITIVES, primitive_mesh};
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, finite};

/// A mesh of the stage with what an update has to know.
pub(crate) struct Geometry {
    pub handle: Handle<MeshData>,
    /// The normals come from the triangles, so new positions need new ones.
    smooth: bool,
}

impl Geometry {
    pub(crate) const fn imported(handle: Handle<MeshData>) -> Self {
        Self {
            handle,
            smooth: false,
        }
    }
}

/// Attributes of one mesh. `None` leaves a stream out, or as it was in an update.
#[derive(Default)]
struct Streams {
    positions: Option<Vec<f32>>,
    indices: Option<Vec<u32>>,
    normals: Option<Vec<f32>>,
    uvs: Option<Vec<f32>>,
    uvs1: Option<Vec<f32>>,
    colors: Option<Vec<f32>>,
    tangents: Option<Vec<f32>>,
    topology: Option<Topology>,
}

fn topology(name: &str) -> Result<Topology> {
    Ok(match name {
        "triangles" => Topology::TriangleList,
        "lines" => Topology::LineList,
        "points" => Topology::PointList,
        _ => {
            let message = format!("`topology` is \"{name}\", use triangles, lines or points");
            return Err(Failure(message));
        }
    })
}

/// Cuts a flat list into one group of `N` numbers per vertex.
fn groups<const N: usize>(name: &str, flat: &[f32], vertices: usize) -> Result<Vec<[f32; N]>> {
    if flat.len() != vertices * N {
        return Err(Failure(format!(
            "`{name}` has {} numbers, expected {}, which is {N} for each of {vertices} vertices",
            flat.len(),
            vertices * N
        )));
    }
    finite(name, flat)?;
    Ok(flat.as_chunks::<N>().0.to_vec())
}

fn vec3(v: [f32; 3]) -> Vec3 {
    Vec3::from_array(v)
}

/// Builds the mesh and tells whether its normals were computed. What `streams` leaves out
/// comes from `old`.
fn build(streams: Streams, old: Option<(&MeshData, bool)>) -> Result<(MeshData, bool)> {
    let previous = old.map(|(mesh, _)| mesh);
    let topology = streams
        .topology
        .or(previous.map(MeshData::topology))
        .unwrap_or_default();
    let positions: Vec<Vec3> = match (&streams.positions, previous) {
        (Some(flat), _) => {
            if flat.is_empty() || flat.len() % 3 != 0 {
                return Err(Failure(format!(
                    "`positions` has {} numbers, expected x, y and z for each vertex",
                    flat.len()
                )));
            }
            groups::<3>("positions", flat, flat.len() / 3)?
                .into_iter()
                .map(vec3)
                .collect()
        }
        (None, Some(mesh)) => mesh.vertices().iter().map(|v| v.position).collect(),
        (None, None) => return Err(Failure("`positions` is missing".into())),
    };
    let count = positions.len();
    // Streams of the old mesh only fit the same vertices.
    let previous = match previous {
        Some(mesh) if mesh.vertices().len() != count => {
            // These authored streams are not exposed by GeometryOptions, so
            // changing cardinality cannot replace them with compatible data.
            // Reject instead of silently turning an animated mesh static.
            if mesh.joints().is_some()
                || mesh.weights().is_some()
                || !mesh.morph_targets().is_empty()
            {
                return Err(Failure(format!(
                    "cannot change the vertex count of geometry with skin or morph streams ({} to {count}); create a new geometry and use setMesh instead",
                    mesh.vertices().len()
                )));
            }
            let kept = [
                ("indices", streams.indices.is_none()),
                (
                    "normals",
                    streams.normals.is_none() && old.is_some_and(|(_, smooth)| !smooth),
                ),
                (
                    "uvs",
                    streams.uvs.is_none() && mesh.vertices().iter().any(|v| v.uv != [0.0; 2]),
                ),
                ("uvs1", streams.uvs1.is_none() && mesh.uv1().is_some()),
                (
                    "colors",
                    streams.colors.is_none() && mesh.colors().is_some(),
                ),
                (
                    "tangents",
                    streams.tangents.is_none() && mesh.tangents().is_some(),
                ),
            ];
            if let Some((name, _)) = kept.iter().find(|(_, missing)| *missing) {
                return Err(Failure(format!(
                    "the geometry goes from {} to {count} vertices, so pass `{name}` as well",
                    mesh.vertices().len()
                )));
            }
            None
        }
        other => other,
    };
    let indices = match (streams.indices, previous) {
        (Some(indices), _) => indices,
        (None, Some(mesh)) => mesh.indices().to_vec(),
        (None, None) => (0..count as u32).collect(),
    };
    let (group, shape) = match topology {
        Topology::TriangleList => (3, "triangle"),
        Topology::LineList => (2, "line"),
        Topology::PointList => (1, "point"),
    };
    if indices.len() % group != 0 {
        return Err(Failure(format!(
            "`indices` has {} entries, expected {group} for each {shape}",
            indices.len()
        )));
    }
    if let Some(index) = indices.iter().find(|i| **i as usize >= count) {
        return Err(Failure(format!(
            "`indices` has {index}, but the geometry has {count} vertices, counted from 0"
        )));
    }

    let kept = previous.filter(|_| old.is_some_and(|(_, smooth)| !smooth));
    let smooth = streams.normals.is_none() && kept.is_none();
    let normals: Vec<Vec3> = match (&streams.normals, kept) {
        (Some(flat), _) => groups::<3>("normals", flat, count)?
            .into_iter()
            .map(vec3)
            .collect(),
        (None, Some(mesh)) => mesh.vertices().iter().map(|v| v.normal).collect(),
        (None, None) if topology == Topology::TriangleList => {
            MeshData::from_positions(positions.clone(), indices.clone())?
                .vertices()
                .iter()
                .map(|v| v.normal)
                .collect()
        }
        (None, None) => vec![Vec3::ZERO; count],
    };
    let uvs = match (&streams.uvs, previous) {
        (Some(flat), _) => groups::<2>("uvs", flat, count)?,
        (None, Some(mesh)) => mesh.vertices().iter().map(|v| v.uv).collect(),
        (None, None) => vec![[0.0; 2]; count],
    };
    let vertices = positions
        .into_iter()
        .zip(normals)
        .zip(uvs)
        .map(|((position, normal), uv)| Vertex {
            position,
            normal,
            uv,
        })
        .collect();
    let mut mesh = MeshData::from_vertices_with_topology(vertices, indices, topology)?;
    mesh.set_uv1(match streams.uvs1 {
        Some(flat) => Some(groups::<2>("uvs1", &flat, count)?),
        None => previous.and_then(|m| m.uv1().map(<[_]>::to_vec)),
    })?;
    mesh.set_colors(match streams.colors {
        Some(flat) if flat.len() == count * 3 => Some(
            groups::<3>("colors", &flat, count)?
                .into_iter()
                .map(|[r, g, b]| [r, g, b, 1.0])
                .collect(),
        ),
        Some(flat) if flat.len() == count * 4 => Some(groups::<4>("colors", &flat, count)?),
        Some(flat) => {
            return Err(Failure(format!(
                "`colors` has {} numbers, expected {} for RGB or {} for RGBA",
                flat.len(),
                count * 3,
                count * 4
            )));
        }
        None => previous.and_then(|m| m.colors().map(<[_]>::to_vec)),
    })?;
    mesh.set_tangents(match streams.tangents {
        Some(flat) => Some(groups::<4>("tangents", &flat, count)?),
        None => previous.and_then(|m| m.tangents().map(<[_]>::to_vec)),
    })?;
    // An imported mesh that only changes its shape stays bound to its skeleton.
    if let Some(old) = previous {
        // The complementary authored UV0 is not a public GeometryOptions
        // stream. Keep its alignment on the same vertices, as for skin data.
        mesh.set_source_uv0(old.source_uv0().map(<[_]>::to_vec))?;
        mesh.set_joints(old.joints().map(<[_]>::to_vec))?;
        mesh.set_weights(old.weights().map(<[_]>::to_vec))?;
        mesh.set_morph_targets(old.morph_targets().to_vec())?;
    }
    Ok((mesh, smooth))
}

#[wasm_bindgen]
impl TriaEngine {
    /// Adds a mesh from flat lists and returns its id. Missing normals of triangles are
    /// computed, missing indices count up from 0.
    #[allow(clippy::too_many_arguments)]
    pub fn create_geometry(
        &mut self,
        positions: Vec<f32>,
        indices: Option<Vec<u32>>,
        normals: Option<Vec<f32>>,
        uvs: Option<Vec<f32>>,
        uvs1: Option<Vec<f32>>,
        colors: Option<Vec<f32>>,
        tangents: Option<Vec<f32>>,
        topology_name: Option<String>,
    ) -> Result<u32> {
        let streams = Streams {
            positions: Some(positions),
            indices,
            normals,
            uvs,
            uvs1,
            colors,
            tangents,
            topology: topology_name.as_deref().map(topology).transpose()?,
        };
        let (mesh, smooth) = build(streams, None)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry { handle, smooth }))
    }

    /// Replaces the given streams of a mesh. All nodes that show it change.
    #[allow(clippy::too_many_arguments)]
    pub fn update_geometry(
        &mut self,
        id: u32,
        positions: Option<Vec<f32>>,
        indices: Option<Vec<u32>>,
        normals: Option<Vec<f32>>,
        uvs: Option<Vec<f32>>,
        uvs1: Option<Vec<f32>>,
        colors: Option<Vec<f32>>,
        tangents: Option<Vec<f32>>,
        topology_name: Option<String>,
    ) -> Result<()> {
        let streams = Streams {
            positions,
            indices,
            normals,
            uvs,
            uvs1,
            colors,
            tangents,
            topology: topology_name.as_deref().map(topology).transpose()?,
        };
        let geometry = self.geometries.get(id)?;
        let handle = geometry.handle;
        let old = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let (mesh, smooth) = build(streams, Some((old, geometry.smooth)))?;
        // Losing the authored UV0 would reinterpret primary UV1 as the
        // complementary stream. An unbound mesh retains the previous
        // cardinality policy. A live secondary sampling view cannot do so.
        let lost_source_uv0 = old.source_uv0().is_some() && mesh.source_uv0().is_none();
        let lost_secondary = old.secondary_sampling_uv().is_some()
            && (mesh.topology() != Topology::TriangleList
                || mesh.secondary_sampling_uv().is_none());
        if (lost_source_uv0 || lost_secondary)
            && self.nodes_where(|binding| {
                binding.mesh == handle
                    && self
                        .stage
                        .materials
                        .get(binding.material)
                        .is_some_and(|m| m.uses_secondary_pbr_uv())
            }) > 0
        {
            return Err(FrameError::InvalidMaterial(FieldIssue {
                field: "secondary_uv",
                value: 0.0,
                expected: "a retained complementary UV stream; create a new geometry and rebind its material",
            })
            .into());
        }
        self.stage.meshes.replace(handle, mesh);
        self.geometries.get_mut(id)?.smooth = smooth;
        // A changed ball is no longer what the next `add_primitive` asks for.
        self.shapes.retain(|_, shape| *shape != id);
        Ok(())
    }

    /// Id of a built-in shape. All nodes with the same shape share it.
    pub fn primitive_geometry(&mut self, kind: &str) -> Result<u32> {
        if let Some(&id) = self.shapes.get(kind) {
            return Ok(id);
        }
        let mesh = primitive_mesh(kind).ok_or_else(|| {
            format!(
                "unknown primitive `{kind}`, use one of {}",
                PRIMITIVES.join(", ")
            )
        })?;
        let handle = self.stage.meshes.insert(mesh);
        let id = self.geometries.insert(Geometry::imported(handle));
        self.shapes.insert(kind.to_string(), id);
        Ok(id)
    }

    /// Frees a mesh. It must not be in use.
    pub fn remove_geometry(&mut self, id: u32) -> Result<()> {
        let handle = self.geometries.get(id)?.handle;
        let users = self.nodes_where(|binding| binding.mesh == handle);
        if users > 0 {
            return Err(in_use("geometry", id, users, "node"));
        }
        self.free_geometry(id);
        Ok(())
    }

    /// `[vertices, indices, min x, y, z, max x, y, z]` of a mesh. The box is missing when it
    /// has no vertices.
    pub fn geometry_info(&self, id: u32) -> Result<Vec<f64>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let mut info = vec![mesh.vertices().len() as f64, mesh.indices().len() as f64];
        if let Some(bounds) = mesh.bounds() {
            info.extend(bounds.min().to_array().map(f64::from));
            info.extend(bounds.max().to_array().map(f64::from));
        }
        Ok(info)
    }

    pub(crate) fn free_geometry(&mut self, id: u32) {
        if let Some(geometry) = self.geometries.remove(id) {
            self.stage.meshes.remove(geometry.handle);
            self.shapes.retain(|_, shape| *shape != id);
        }
    }
}

/// The error for removing what is still needed.
pub(crate) fn in_use(what: &str, id: u32, users: usize, user: &str) -> Failure {
    let plural = if users == 1 { "" } else { "s" };
    Failure(format!(
        "{what} {id} is still used by {users} {user}{plural}, so remove or change those first"
    ))
}
