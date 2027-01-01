//! Meshes from typed arrays.
use tria::geometry::{MeshData, Topology, Vertex, merge_meshes_compatible};
use tria::math::{Mat4, Vec3};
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

/// Size of the represented immutable static payload, including hidden UV0.
fn static_mesh_payload(mesh: &MeshData) -> Option<usize> {
    use std::mem::size_of_val;
    [
        size_of_val(mesh.vertices()),
        size_of_val(mesh.indices()),
        mesh.tangents().map_or(0, size_of_val),
        mesh.uv1().map_or(0, size_of_val),
        mesh.source_uv0().map_or(0, size_of_val),
        mesh.colors().map_or(0, size_of_val),
    ]
    .into_iter()
    .try_fold(0usize, usize::checked_add)
}

#[wasm_bindgen]
impl TriaEngine {
    /// Builds independent static typography from bounded, caller-owned simple
    /// TrueType glyf outlines. No node or material is created. Numeric options
    /// are size, depth, reserved zero bevel size, reserved zero bevel segments.
    /// The maxBytes cap covers the complete represented static mesh payload.
    pub fn create_text_geometry(
        &mut self,
        font: &[u8],
        text: &str,
        options: &[f64],
        max_bytes: f64,
    ) -> Result<u32> {
        let mesh = tria::text::extrude_web_text(font, text, options, max_bytes)?;
        // Admission and all fallible geometry work are complete before either
        // resource collection is modified.
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses one caller-owned binary or ASCII STL file into an independent
    /// static geometry. Source bytes are limited to 8 MiB; the parser's own
    /// geometry admission remains in force. No node or material is created.
    pub fn import_stl(&mut self, bytes: &[u8]) -> Result<u32> {
        const SOURCE_LIMIT: usize = 8 * 1024 * 1024;
        if bytes.len() > SOURCE_LIMIT {
            return Err(Failure("STL source byte limit exceeded".into()));
        }
        let mesh = tria::geometry::parse_stl(bytes)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses caller-owned ordinary ASCII or binary PLY into a new independent
    /// static geometry with the fixed bounded import profile. This does not
    /// load Gaussian splats or create a node, material or external resource.
    pub fn import_ply(&mut self, bytes: &[u8]) -> Result<u32> {
        let mesh = tria::geometry::parse_ply_with_limits(
            bytes,
            tria::geometry::PlyImportLimits::default(),
        )?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses one bounded ordinary PCD v0.7 file into a new independent static
    /// point geometry. Native ASCII, little-endian binary and field-major LZF
    /// decoding retain the admitted order and attributes. No node, material,
    /// URL or Gaussian-splat resource is created.
    pub fn import_pcd(&mut self, bytes: &[u8]) -> Result<u32> {
        let mesh = tria::geometry::parse_pcd(bytes)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses one bounded ordinary headerless ASCII XYZ or XYZRGB file into
    /// a new independent static point geometry. Finite represented positions,
    /// point order and optional opaque sRGB-byte colors are retained; no
    /// node, material, URL or Gaussian-splat resource is created.
    pub fn import_xyz(&mut self, bytes: &[u8]) -> Result<u32> {
        let mesh = tria::geometry::parse_xyz(bytes)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses one bounded ordinary legacy ASCII or big-endian binary VTK
    /// indexed triangular POLYDATA file into new independent static geometry.
    /// Finite represented positions, ordered triangle indices and supported
    /// authored normals/colors are retained. No node, material or URL is created.
    pub fn import_vtk(&mut self, bytes: &[u8]) -> Result<u32> {
        let mesh = tria::geometry::parse_vtk(bytes)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Parses one bounded single-model MagicaVoxel VOX v150 or v200 file into
    /// independent local geometry containing only exposed unit faces and opaque
    /// palette colors. No node, material, URL or scene graph is created.
    pub fn import_vox(&mut self, bytes: &[u8]) -> Result<u32> {
        let mesh = tria::geometry::parse_vox(bytes)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry::imported(handle)))
    }

    /// Copies one stored ordinary static local mesh as bounded binary little-endian PLY.
    /// The whole file is limited to max_bytes, at most 8 MiB, and the regular
    /// import vertex/index limits. Unsupported topology or streams are rejected.
    /// No scene, transform, material, rendering or geometry allocation changes.
    pub fn export_geometry_ply(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_ply_bounded(mesh, max_bytes as usize)?)
    }

    /// Copies one stored nonempty static local line mesh as owned binary
    /// little-endian edge-only PLY. The complete file fits max_bytes (at most
    /// 8 MiB), 250,000 stored vertices and 750,000 index items. Retains every
    /// ordered pair and all supported vertex attributes without scene mutation.
    pub fn export_geometry_ply_edges(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_ply_edges_bounded(
            mesh,
            max_bytes as usize,
        )?)
    }

    /// Copies one stored nonempty static local triangle mesh as owned binary STL.
    /// The whole file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
    /// Facet normals are geometric; primary UVs and authored normals are not stored.
    /// Extra attribute streams are rejected. No scene, transform or render changes.
    pub fn export_geometry_stl(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_stl_bounded(mesh, max_bytes as usize)?)
    }

    /// Copies one stored nonempty local triangle geometry to owned Magics-style
    /// binary STL with exactly representable facet RGB and common alpha8.
    /// The complete file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
    /// No other streams, scene, transform, material, rendering or ID changes.
    pub fn export_geometry_stl_magics(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_stl_magics_bounded(
            mesh,
            max_bytes as usize,
        )?)
    }

    /// Copies one stored nonempty static local mesh as owned UTF-8 OBJ.
    /// The whole file fits max_bytes, at most 8 MiB, with 250,000 stored vertices
    /// and 750,000 index items. Ordered triangle, line and point topology uses
    /// the existing raw OBJ records; unsupported extra streams or nonopaque
    /// colors are rejected. No scene, transform, render or geometry changes.
    pub fn export_geometry_obj(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_obj_bounded(mesh, max_bytes as usize)?)
    }

    /// Copies one stored static local identity-indexed point cloud as owned ordinary
    /// little-endian binary PCD. Complete file at most max_bytes and 8 MiB, with
    /// 250,000 stored points. Explicit finite position/normal words, optional
    /// exactly representable opaque sRGB8 colors, and bitwise zero UVs only.
    /// No geometry, scene, material, transform, or ID mutation.
    pub fn export_geometry_pcd(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        Ok(tria::geometry::to_pcd_bounded(mesh, max_bytes as usize)?)
    }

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

    /// Replaces a nonempty interval of stored scalar index items, with the
    /// same cardinality and topology. The explicit max_bytes bounds the
    /// complete represented static mesh (including hidden UV0), at most
    /// 64 MiB. Transport and full native rebuild temporaries are additional.
    /// Skin and morph streams are rejected. Exact no-ops retain the shared
    /// allocation and primitive cache; changed connectivity uses the existing
    /// whole-stream rebuild and normal policy without changing the handle.
    pub fn update_geometry_indices_range(
        &mut self,
        id: u32,
        first_index: u32,
        indices: &[u32],
        max_bytes: u32,
    ) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry range maxBytes exceeds 64 MiB".into()));
        }
        if indices.is_empty() {
            return Err(Failure(
                "geometry index range requires nonempty indices".into(),
            ));
        }
        let geometry = self.geometries.get(id)?;
        let source = self
            .stage
            .meshes
            .get(geometry.handle)
            .ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot edit an index range of geometry with skin or morph streams".into(),
            ));
        }
        static_mesh_payload(source)
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry range payload exceeds maxBytes")?;
        let first = first_index as usize;
        let end = first
            .checked_add(indices.len())
            .filter(|&end| end <= source.indices().len())
            .ok_or("geometry index range is outside the stored indices")?;
        if indices
            .iter()
            .any(|&index| index as usize >= source.vertices().len())
        {
            return Err(Failure(
                "geometry index range references a missing vertex".into(),
            ));
        }
        if source.indices().get(first..end) == Some(indices) {
            return Ok(());
        }
        let mut full = Vec::new();
        full.try_reserve_exact(source.indices().len())?;
        full.extend_from_slice(source.indices());
        full[first..end].copy_from_slice(indices);
        self.update_geometry(id, None, Some(full), None, None, None, None, None, None)
    }

    /// Edits a contiguous range of stored local positions, retaining the ID,
    /// handle, topology, other streams and existing normal update policy.
    /// Static mesh payload (including hidden UV0) is bounded by max_bytes,
    /// at most 64 MiB; temporary rebuild and transport memory are additional.
    /// Skin and morph streams are rejected. An exact bitwise no-op does not
    /// replace the shared allocation or evict a cached primitive.
    pub fn update_geometry_positions_range(
        &mut self,
        id: u32,
        first_vertex: u32,
        positions: &[f32],
        max_bytes: u32,
    ) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry range maxBytes exceeds 64 MiB".into()));
        }
        let (triples, remainder) = positions.as_chunks::<3>();
        if triples.is_empty() || !remainder.is_empty() {
            return Err(Failure(
                "geometry range requires nonempty xyz position triples".into(),
            ));
        }
        let geometry = self.geometries.get(id)?;
        let source = self
            .stage
            .meshes
            .get(geometry.handle)
            .ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot edit a position range of geometry with skin or morph streams".into(),
            ));
        }
        static_mesh_payload(source)
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry range payload exceeds maxBytes")?;
        let first = first_vertex as usize;
        let end = first
            .checked_add(triples.len())
            .filter(|&end| end <= source.vertices().len())
            .ok_or("geometry position range is outside the stored vertices")?;
        finite("positions", positions)?;
        // Retain allocation and primitive cache on an exact no-op. Signed
        // zeros are distinct stored values, even though they compare equal.
        if source.vertices()[first..end]
            .iter()
            .zip(triples)
            .all(|(vertex, patch)| {
                vertex.position.to_array().map(f32::to_bits) == patch.map(f32::to_bits)
            })
        {
            return Ok(());
        }
        let count = source
            .vertices()
            .len()
            .checked_mul(3)
            .ok_or("geometry position length overflow")?;
        let mut full = Vec::new();
        full.try_reserve_exact(count)?;
        for vertex in source.vertices() {
            full.extend_from_slice(&vertex.position.to_array());
        }
        full[first * 3..end * 3].copy_from_slice(positions);
        // Reuse the checked same-cardinality rebuild, preserving authored
        // streams and recomputing normals only under the old smooth policy.
        self.update_geometry(id, Some(full), None, None, None, None, None, None, None)
    }

    /// Replaces a contiguous range of an existing stored linear RGBA stream.
    ///
    /// The geometry ID, mesh handle, topology, all other stored streams and
    /// normal update policy are retained. The complete static payload, including
    /// hidden UV0, must fit max_bytes (at most 64 MiB). Transport and rebuild
    /// temporaries are additional. Missing colors, skin/morph streams, empty
    /// or out-of-range edits and nonfinite values are rejected before mutation.
    /// An exact bitwise no-op retains the allocation and primitive cache.
    pub fn update_geometry_colors_range(
        &mut self,
        id: u32,
        first_vertex: u32,
        rgba: &[f32],
        max_bytes: u32,
    ) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry color maxBytes exceeds 64 MiB".into()));
        }
        let (patch, remainder) = rgba.as_chunks::<4>();
        if patch.is_empty() || !remainder.is_empty() {
            return Err(Failure(
                "geometry color range requires nonempty RGBA quads".into(),
            ));
        }
        let handle = self.geometries.get(id)?.handle;
        let source = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot edit a color range of geometry with skin or morph streams".into(),
            ));
        }
        let colors = source.colors().ok_or("geometry has no stored colors")?;
        if colors.len() != source.vertices().len() {
            return Err(Failure("geometry color stream has the wrong length".into()));
        }
        static_mesh_payload(source)
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry color payload exceeds maxBytes")?;
        let first = first_vertex as usize;
        let end = first
            .checked_add(patch.len())
            .filter(|&end| end <= colors.len())
            .ok_or("geometry color range is outside the stored vertices")?;
        finite("colors", rgba)?;
        if colors[first..end]
            .iter()
            .zip(patch)
            .all(|(old, new)| old.map(f32::to_bits) == new.map(f32::to_bits))
        {
            return Ok(());
        }

        // Copy the authored colors only after admission, then retain the
        // exact existing mesh representation instead of reconstructing any
        // stream. The setter refreshes the bitwise constant-alpha cache.
        let mut full = Vec::new();
        full.try_reserve_exact(colors.len())?;
        full.extend_from_slice(colors);
        full[first..end].copy_from_slice(patch);
        let mut mesh = source.as_ref().clone();
        mesh.set_colors(Some(full))?;
        self.stage
            .meshes
            .replace(handle, mesh)
            .ok_or("missing mesh")?;
        self.shapes.retain(|_, shape| *shape != id);
        Ok(())
    }

    /// Edits nonempty contiguous pairs of stored primary sampling UVs.
    ///
    /// The complete represented static mesh, including hidden UV0, must fit
    /// max_bytes (at most 64 MiB). The selected transport and native mesh
    /// copy are additional temporary memory. All other stored attributes
    /// (including normals, UV1, complementary UV0 and tangents), topology,
    /// normal update policy, mesh handle and node bindings are retained.
    /// Skin and morph streams are rejected. Exact bitwise no-ops retain the
    /// shared allocation and primitive cache; an actual edit retires only
    /// that geometry's cached primitive. No rendering or upload is implied.
    pub fn update_geometry_uvs_range(
        &mut self,
        id: u32,
        first_vertex: u32,
        uvs: &[f32],
        max_bytes: u32,
    ) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry UV maxBytes exceeds 64 MiB".into()));
        }
        let (pairs, remainder) = uvs.as_chunks::<2>();
        if pairs.is_empty() || !remainder.is_empty() {
            return Err(Failure("geometry UV range requires nonempty pairs".into()));
        }
        let handle = self.geometries.get(id)?.handle;
        let source = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot edit a UV range of geometry with skin or morph streams".into(),
            ));
        }
        static_mesh_payload(source)
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry UV payload exceeds maxBytes")?;
        let first = first_vertex as usize;
        let end = first
            .checked_add(pairs.len())
            .filter(|&end| end <= source.vertices().len())
            .ok_or("geometry UV range is outside the stored vertices")?;
        finite("uvs", uvs)?;
        if source.vertices()[first..end]
            .iter()
            .zip(pairs)
            .all(|(vertex, uv)| vertex.uv.map(f32::to_bits) == uv.map(f32::to_bits))
        {
            return Ok(());
        }

        // An ordinary whole-stream rebuild may recompute stored smooth
        // normals (for example after a baked transform). Retain the exact
        // existing representation and change only the selected UV pairs.
        let mut mesh = source.as_ref().clone();
        mesh.set_primary_uvs_range(first, pairs)?;
        self.stage
            .meshes
            .replace(handle, mesh)
            .ok_or("missing mesh")?;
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

    /// Creates an independent static geometry ID with the same stored mesh.
    /// Initially shares the immutable allocation; later stream updates replace
    /// only the chosen handle. Skin and morph streams are not cloned.
    pub fn clone_geometry(&mut self, id: u32) -> Result<u32> {
        let geometry = self.geometries.get(id)?;
        let source = self
            .stage
            .meshes
            .get(geometry.handle)
            .ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot clone geometry with skin or morph streams".into(),
            ));
        }
        let smooth = geometry.smooth;
        let allocation = std::sync::Arc::clone(source);
        let handle = self.stage.meshes.share(allocation);
        Ok(self.geometries.insert(Geometry { handle, smooth }))
    }

    /// Merges compatible stored static meshes into a new independent geometry.
    /// The explicit limits count stored vertices and indices, and the 64 MiB
    /// cap covers stored mesh payload (temporary transport memory is additional).
    pub fn merge_compatible_geometries(
        &mut self,
        ids: &[u32],
        max_vertices: u32,
        max_indices: u32,
    ) -> Result<u32> {
        const MAX_BYTES: usize = 64 * 1024 * 1024;
        if ids.len() > MAX_BYTES / std::mem::size_of::<u32>() {
            return Err(Failure("geometry ID list exceeds 64 MiB".into()));
        }
        let first = *ids.first().ok_or("geometry ID list is empty")?;
        let smooth = self.geometries.get(first)?.smooth;
        let mut vertices = 0usize;
        let mut indices = 0usize;
        let mut bytes = 0usize;
        // Admit every source and count the actual stored streams before
        // allocating references, output payload, or an output resource ID.
        for &id in ids {
            let geometry = self.geometries.get(id)?;
            let mesh = self
                .stage
                .meshes
                .get(geometry.handle)
                .ok_or("missing mesh")?;
            if geometry.smooth != smooth {
                return Err(Failure("cannot merge mixed normal update policies".into()));
            }
            if mesh.joints().is_some()
                || mesh.weights().is_some()
                || !mesh.morph_targets().is_empty()
            {
                return Err(Failure(
                    "cannot merge geometry with skin or morph streams".into(),
                ));
            }
            vertices = vertices
                .checked_add(mesh.vertices().len())
                .filter(|&n| n <= max_vertices as usize)
                .ok_or("geometry merge exceeds maxVertices")?;
            indices = indices
                .checked_add(mesh.indices().len())
                .filter(|&n| n <= max_indices as usize)
                .ok_or("geometry merge exceeds maxIndices")?;
            bytes = static_mesh_payload(mesh)
                .and_then(|n| bytes.checked_add(n))
                .filter(|&n| n <= MAX_BYTES)
                .ok_or("geometry merge payload exceeds 64 MiB")?;
        }
        let mut meshes = Vec::new();
        meshes.try_reserve_exact(ids.len())?;
        for &id in ids {
            let geometry = self.geometries.get(id)?;
            let mesh = self
                .stage
                .meshes
                .get(geometry.handle)
                .ok_or("missing mesh")?;
            meshes.push(mesh.as_ref());
        }
        // Native compatible merge validates all represented schemas and topology
        // before its checked allocation/copy. No source mesh or binding changes.
        let mesh = merge_meshes_compatible(&meshes, max_vertices as usize, max_indices as usize)?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry { handle, smooth }))
    }

    /// Bakes a finite, invertible column-major affine matrix into a new static
    /// local geometry. Preserves represented streams and the source's normal
    /// update policy. The stored payload (including hidden UV0) must fit the
    /// caller's byte budget, at most 64 MiB; transport memory is additional.
    pub fn transformed_geometry(&mut self, id: u32, matrix: &[f32], max_bytes: u32) -> Result<u32> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry transform maxBytes exceeds 64 MiB".into()));
        }
        let geometry = self.geometries.get(id)?;
        let source = self
            .stage
            .meshes
            .get(geometry.handle)
            .ok_or("missing mesh")?;
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot transform geometry with skin or morph streams".into(),
            ));
        }
        static_mesh_payload(source)
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry transform payload exceeds maxBytes")?;
        let elements: [f32; 16] = matrix
            .try_into()
            .map_err(|_| Failure("geometry transform requires 16 column-major numbers".into()))?;
        let matrix = Mat4::from_cols(elements);
        let normal = matrix
            .inverse_transpose_affine()
            .ok_or("geometry transform must be finite, affine and invertible")?;
        // The native transform uses this f32 triple product for winding and
        // tangent handedness. Reject lost or contradictory orientation before
        // copying a mesh, even if the higher-precision affine inverse exists.
        let axis = |v| matrix.transform_vector(v);
        let determinant = axis(Vec3::X).cross(axis(Vec3::Y)).dot(axis(Vec3::Z));
        let [x, y, z] =
            [0, 4, 8].map(|i| [elements[i], elements[i + 1], elements[i + 2]].map(f64::from));
        let determinant64 = x[0] * (y[1] * z[2] - y[2] * z[1])
            + x[1] * (y[2] * z[0] - y[0] * z[2])
            + x[2] * (y[0] * z[1] - y[1] * z[0]);
        if !determinant.is_finite()
            || determinant == 0.0
            || determinant64 == 0.0
            || determinant.is_sign_negative() != determinant64.is_sign_negative()
        {
            return Err(Failure(
                "geometry transform orientation is outside f32 range".into(),
            ));
        }
        source.validate()?;
        // Preserve intentional zero directions, but do not silently replace an
        // authored nonzero normal or tangent with zero after numeric overflow.
        let valid_direction = |transform: Mat4, v: Vec3| {
            v == Vec3::ZERO
                || transform
                    .transform_vector(v)
                    .try_normalize()
                    .is_some_and(Vec3::is_finite)
        };
        if source.vertices().iter().any(|v| {
            matrix.transform_point(v.position).is_none() || !valid_direction(normal, v.normal)
        }) || source.tangents().is_some_and(|values| {
            values
                .iter()
                .any(|t| !valid_direction(matrix, Vec3::new(t[0], t[1], t[2])))
        }) {
            return Err(Failure(
                "geometry transform position or direction is outside f32 range".into(),
            ));
        }
        let smooth = geometry.smooth;
        let mesh = source.transformed(matrix)?;
        mesh.validate()?;
        let handle = self.stage.meshes.insert(mesh);
        Ok(self.geometries.insert(Geometry { handle, smooth }))
    }

    /// Recomputes the stored indexed triangle mesh's base normals in place.
    ///
    /// Retains the geometry ID, other vertex streams and normal update policy.
    /// Non-triangles, tangent attributes and nonempty normal/tangent morph
    /// deltas are rejected before replacing the mesh or retiring its cache entry.
    pub fn recompute_geometry_smooth_normals(&mut self, id: u32) -> Result<()> {
        let handle = self.geometries.get(id)?.handle;
        let source = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let rebuilt = source.recomputed_smooth_normals()?;
        self.stage.meshes.replace(handle, rebuilt);
        self.shapes.retain(|_, shape| *shape != id);
        Ok(())
    }

    /// Recomputes the stored indexed static triangle mesh's tangent stream
    /// using its base normals and primary sampling UVs. Retains the same
    /// geometry ID, mesh handle, other stored streams and normal update
    /// policy. The complete destination payload, including hidden UV0 and
    /// the new tangent stream, must fit max_bytes (at most 64 MiB). Temporary
    /// calculation and rebuild memory are additional. Skin/morph streams,
    /// empty/nontriangle meshes and more than 250,000 vertices or 750,000
    /// index occurrences are rejected. A bitwise no-op retains the original
    /// allocation and primitive cache; a changed stream retires that cache
    /// entry. No pose, rendering or node mutation is performed.
    pub fn recompute_geometry_tangents(&mut self, id: u32, max_bytes: u32) -> Result<()> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const MAX_VERTICES: usize = 250_000;
        const MAX_INDICES: usize = 750_000;
        if max_bytes > MAX_BYTES {
            return Err(Failure("geometry tangent maxBytes exceeds 64 MiB".into()));
        }
        let handle = self.geometries.get(id)?.handle;
        let source = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if source.topology() != Topology::TriangleList
            || source.vertices().is_empty()
            || source.indices().is_empty()
        {
            return Err(Failure(
                "geometry tangents require nonempty indexed triangles".into(),
            ));
        }
        if source.joints().is_some()
            || source.weights().is_some()
            || !source.morph_targets().is_empty()
        {
            return Err(Failure(
                "cannot recompute tangents of geometry with skin or morph streams".into(),
            ));
        }
        if source.vertices().len() > MAX_VERTICES || source.indices().len() > MAX_INDICES {
            return Err(Failure(
                "geometry tangent vertex or index limit exceeded".into(),
            ));
        }

        // Admission precedes calculation or copying any mesh stream. An absent
        // tangent stream would grow the represented destination by 16 bytes per
        // stored vertex; an existing stream is replaced with the same length.
        let extra_bytes = if source.tangents().is_none() {
            source
                .vertices()
                .len()
                .checked_mul(std::mem::size_of::<[f32; 4]>())
                .ok_or("geometry tangent payload overflow")?
        } else {
            0
        };
        static_mesh_payload(source)
            .and_then(|bytes| bytes.checked_add(extra_bytes))
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry tangent payload exceeds maxBytes")?;

        let tangents: Vec<_> = tria::geometry::compute_tangents(source)
            .into_iter()
            .map(tria::math::Vec4::to_array)
            .collect();
        if source.tangents().is_some_and(|previous| {
            previous.len() == tangents.len()
                && previous
                    .iter()
                    .zip(&tangents)
                    .all(|(old, new)| old.map(f32::to_bits) == new.map(f32::to_bits))
        }) {
            return Ok(());
        }

        // Clone the validated stored representation rather than rebuilding its
        // positions, normals, UVs, indices or cached authored stream metadata.
        // Only this handle changes; earlier allocations and geometry clones
        // stay independent, and the existing smooth-normal policy is untouched.
        let mut mesh = source.as_ref().clone();
        mesh.set_tangents(Some(tangents))?;
        self.stage
            .meshes
            .replace(handle, mesh)
            .ok_or("missing mesh")?;
        self.shapes.retain(|_, shape| *shape != id);
        Ok(())
    }

    /// Derives independent local-space border and crease lines from a triangle mesh.
    /// Uses its stored base positions, not a posed instance. The angle is in radians.
    pub fn geometry_edges(&mut self, id: u32, angle_radians: f64) -> Result<u32> {
        // Validate the original f64 before narrowing: an angle just above PI
        // or a tiny negative one can round to an otherwise admissible f32.
        if !(0.0..=std::f64::consts::PI).contains(&angle_radians) {
            return Err(Failure(format!(
                "`angleRadians` is {angle_radians}, expected a finite number from 0 to pi"
            )));
        }
        let handle = self.geometries.get(id)?.handle;
        let source = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if source.topology() != Topology::TriangleList {
            return Err(Failure("geometry edges require triangle topology".into()));
        }
        let outline = source.edges(angle_radians as f32)?;
        let handle = self.stage.meshes.insert(outline);
        Ok(self.geometries.insert(Geometry::imported(handle)))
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

    /// Copies a stored mesh's local position and index streams in one native read.
    /// The little-endian packet starts with topology, vertex count and index count (u32),
    /// followed by xyz f32 values and u32 indices. `max_bytes` bounds their combined payload
    /// (excluding the header) to at most 64 MiB before allocation.
    pub fn geometry_mesh_snapshot(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const HEADER: usize = 12;
        if max_bytes > MAX_BYTES {
            return Err(Failure("`maxBytes` must be at most 64 MiB".into()));
        }
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let vertices = mesh.vertices();
        let indices = mesh.indices();
        let payload = vertices
            .len()
            .checked_mul(12)
            .and_then(|positions| {
                indices
                    .len()
                    .checked_mul(4)
                    .and_then(|connectivity| positions.checked_add(connectivity))
            })
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or_else(|| Failure(format!("geometry snapshot exceeds maxBytes ({max_bytes})")))?;
        // Counts fit u32 because their checked combined payload is <= 64 MiB.
        // Reserve only after both streams have been admitted.
        let total = HEADER
            .checked_add(payload)
            .ok_or("geometry snapshot length overflow")?;
        let mut packet = Vec::new();
        packet.try_reserve_exact(total)?;
        let topology: u32 = match mesh.topology() {
            Topology::TriangleList => 0,
            Topology::LineList => 1,
            Topology::PointList => 2,
        };
        for value in [topology, vertices.len() as u32, indices.len() as u32] {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        for vertex in vertices {
            for value in vertex.position.to_array() {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for &value in indices {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        Ok(packet)
    }

    /// Copies all represented static local geometry attributes in independent little-endian bytes.
    /// Header: version 1, topology, vertex count, index count, optional stream flags (u32).
    /// Flags 1/2/4/8 denote stored UV1, complementary source UV0, RGBA colors and tangents.
    /// Streams are positions, normals, primary sampling UVs, flagged streams in that order,
    /// and explicit indices. `max_bytes` caps their combined payload (not the 20-byte header)
    /// to 64 MiB. No pose sampling, rendering or geometry mutation.
    pub fn geometry_attributes_snapshot(&self, id: u32, max_bytes: u32) -> Result<Vec<u8>> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const HEADER: usize = 20;
        if max_bytes > MAX_BYTES {
            return Err(Failure("`maxBytes` must be at most 64 MiB".into()));
        }
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if mesh.joints().is_some() || mesh.weights().is_some() || !mesh.morph_targets().is_empty() {
            return Err(Failure(
                "cannot read static attributes of geometry with skin or morph streams".into(),
            ));
        }
        let vertices = mesh.vertices();
        let indices = mesh.indices();
        let uv1 = mesh.uv1();
        let source_uv0 = mesh.source_uv0();
        let colors = mesh.colors();
        let tangents = mesh.tangents();
        let (flags, stride) = [
            (uv1.is_some(), 1_u32, 8_usize),
            (source_uv0.is_some(), 2, 8),
            (colors.is_some(), 4, 16),
            (tangents.is_some(), 8, 16),
        ]
        .into_iter()
        .fold(
            (0_u32, 32_usize),
            |(flags, stride), (present, bit, bytes)| {
                if present {
                    (flags | bit, stride + bytes)
                } else {
                    (flags, stride)
                }
            },
        );
        let payload = vertices
            .len()
            .checked_mul(stride)
            .and_then(|v| indices.len().checked_mul(4).and_then(|i| v.checked_add(i)))
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry attribute snapshot exceeds maxBytes")?;
        // Validate all stored stream lengths, finite values and ordered indices before allocation.
        mesh.validate()?;
        let total = HEADER
            .checked_add(payload)
            .ok_or("geometry attribute snapshot length overflow")?;
        let mut packet = Vec::new();
        packet.try_reserve_exact(total)?;
        let topology: u32 = match mesh.topology() {
            Topology::TriangleList => 0,
            Topology::LineList => 1,
            Topology::PointList => 2,
        };
        // The checked payload cap bounds both counts to u32, including empty topology.
        for value in [
            1,
            topology,
            vertices.len() as u32,
            indices.len() as u32,
            flags,
        ] {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        for vertex in vertices {
            for value in vertex.position.to_array() {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for vertex in vertices {
            for value in vertex.normal.to_array() {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for vertex in vertices {
            for value in vertex.uv {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for stream in [uv1, source_uv0].into_iter().flatten() {
            for value in stream.iter().flatten() {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for stream in [colors, tangents].into_iter().flatten() {
            for value in stream.iter().flatten() {
                packet.extend_from_slice(&value.to_le_bytes());
            }
        }
        for value in indices {
            packet.extend_from_slice(&value.to_le_bytes());
        }
        debug_assert_eq!(packet.len(), total);
        Ok(packet)
    }

    /// Copies one interval of one represented stored static local vertex stream.
    /// Selectors 0/1/2/3/4/5/6 are positions, normals, primary sampling UVs,
    /// UV1, complementary source UV0, RGBA colors and tangents, respectively.
    /// The explicit cap covers only selected float32 payload bytes, at most 64 MiB.
    /// Absent optional streams fail even for empty intervals. No pose or GPU reads.
    pub fn geometry_attribute_range(
        &self,
        id: u32,
        attribute: u32,
        first_vertex: u32,
        vertex_count: u32,
        max_bytes: u32,
    ) -> Result<Vec<f32>> {
        fn copy_rows<const N: usize>(
            rows: impl Iterator<Item = [f32; N]> + Clone,
            elements: usize,
        ) -> Result<Vec<f32>> {
            if !rows.clone().flatten().all(f32::is_finite) {
                return Err(Failure("non-finite selected geometry attribute".into()));
            }
            let mut values = Vec::new();
            values.try_reserve_exact(elements)?;
            for row in rows {
                values.extend_from_slice(&row);
            }
            Ok(values)
        }

        fn copy_optional<const N: usize>(
            stream: Option<&[[f32; N]]>,
            vertex_len: usize,
            range: std::ops::Range<usize>,
            elements: usize,
        ) -> Result<Vec<f32>> {
            let stream = stream.ok_or("geometry attribute is absent")?;
            if stream.len() != vertex_len {
                return Err(Failure("invalid geometry attribute stream length".into()));
            }
            let selected = stream
                .get(range)
                .ok_or("geometry attribute range out of bounds")?;
            copy_rows(selected.iter().copied(), elements)
        }

        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        if max_bytes > MAX_BYTES {
            return Err(Failure("maxBytes must be at most 64 MiB".into()));
        }
        let width = match attribute {
            0 | 1 => 3,
            2..=4 => 2,
            5 | 6 => 4,
            _ => return Err(Failure("invalid geometry attribute selector".into())),
        };
        let end = first_vertex
            .checked_add(vertex_count)
            .ok_or("geometry attribute range overflow")?;
        let elements = (vertex_count as usize)
            .checked_mul(width)
            .filter(|&n| {
                n.checked_mul(std::mem::size_of::<f32>())
                    .is_some_and(|bytes| bytes <= max_bytes as usize)
            })
            .ok_or("geometry attribute range exceeds maxBytes")?;
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if mesh.joints().is_some() || mesh.weights().is_some() || !mesh.morph_targets().is_empty() {
            return Err(Failure(
                "cannot read static attributes of geometry with skin or morph streams".into(),
            ));
        }
        let vertices = mesh.vertices();
        let range = first_vertex as usize..end as usize;
        let selected = vertices
            .get(range.clone())
            .ok_or("geometry attribute range out of bounds")?;
        match attribute {
            0 => copy_rows(
                selected.iter().map(|vertex| vertex.position.to_array()),
                elements,
            ),
            1 => copy_rows(
                selected.iter().map(|vertex| vertex.normal.to_array()),
                elements,
            ),
            2 => copy_rows(selected.iter().map(|vertex| vertex.uv), elements),
            3 => copy_optional(mesh.uv1(), vertices.len(), range, elements),
            4 => copy_optional(mesh.source_uv0(), vertices.len(), range, elements),
            5 => copy_optional(mesh.colors(), vertices.len(), range, elements),
            6 => copy_optional(mesh.tangents(), vertices.len(), range, elements),
            _ => unreachable!("validated attribute selector"),
        }
    }

    /// Copies an arbitrary interval of authored stored index items as owned u32 words.
    /// Packet: topology, vertex count, total index count, first index, selected count,
    /// followed by the selected stored indices. The explicit cap covers the selected
    /// payload only (not the five-word header), at most 64 MiB. No pose or GPU reads.
    pub fn geometry_index_range(
        &self,
        id: u32,
        first_index: u32,
        index_count: u32,
        max_bytes: u32,
    ) -> Result<Vec<u32>> {
        const MAX_BYTES: u32 = 64 * 1024 * 1024;
        const HEADER_WORDS: usize = 5;
        if max_bytes > MAX_BYTES {
            return Err(Failure("`maxBytes` must be at most 64 MiB".into()));
        }
        let end = first_index
            .checked_add(index_count)
            .ok_or("geometry index range overflow")?;
        let count = index_count as usize;
        count
            .checked_mul(std::mem::size_of::<u32>())
            .filter(|&bytes| bytes <= max_bytes as usize)
            .ok_or("geometry index range exceeds maxBytes")?;

        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        let vertex_count = u32::try_from(mesh.vertices().len())
            .map_err(|_| Failure("geometry vertex count exceeds u32".into()))?;
        let indices = mesh.indices();
        let total_index_count = u32::try_from(indices.len())
            .map_err(|_| Failure("geometry index count exceeds u32".into()))?;
        let (topology, group) = match mesh.topology() {
            Topology::TriangleList => (0, 3),
            Topology::LineList => (1, 2),
            Topology::PointList => (2, 1),
        };
        if !total_index_count.is_multiple_of(group) || (total_index_count != 0 && vertex_count == 0)
        {
            return Err(Failure("invalid stored geometry index count".into()));
        }
        let selected = indices
            .get(first_index as usize..end as usize)
            .ok_or("geometry index range out of bounds")?;
        if selected.iter().any(|&index| index >= vertex_count) {
            return Err(Failure("invalid selected geometry index".into()));
        }
        // Bounds and selected values are admitted before allocating. Deliberately
        // do not validate/copy the whole mesh or reject authored deforming topology.
        let words = HEADER_WORDS
            .checked_add(count)
            .ok_or("geometry index range packet length overflow")?;
        let mut packet = Vec::new();
        packet.try_reserve_exact(words)?;
        packet.extend_from_slice(&[
            topology,
            vertex_count,
            total_index_count,
            first_index,
            index_count,
        ]);
        packet.extend_from_slice(selected);
        Ok(packet)
    }

    /// One bounded closest-point query on the stored static indexed triangle surface.
    ///
    /// Empty `matrix` selects local units; 16 column-major finite affine numbers
    /// select explicit world units, including singular/reflected/sheared transforms.
    /// The triangle-occurrence cap applies before the scan, even to misses. The
    /// result has 11 f64 words (triangle, distance, xyz, original vertex indices,
    /// barycentric weights), or is empty for no representable hit at the inclusive
    /// cutoff. No node placement, visibility, pose, renderer or resource mutation.
    pub fn geometry_closest_surface_point(
        &self,
        id: u32,
        point: &[f32],
        max_distance: f32,
        max_triangles: u32,
        matrix: &[f32],
    ) -> Result<Vec<f64>> {
        if !(1..=250_000).contains(&max_triangles) {
            return Err(Failure(
                "`maxTriangles` must be a whole number in [1, 250000]".into(),
            ));
        }
        let point: [f32; 3] = point
            .try_into()
            .map_err(|_| Failure("closest surface point requires three numbers".into()))?;
        finite("point", &point)?;
        if !max_distance.is_finite() || max_distance < 0.0 {
            return Err(Failure(
                "`maxDistance` must be finite and nonnegative".into(),
            ));
        }
        let model = if matrix.is_empty() {
            None
        } else {
            let elements: [f32; 16] = matrix.try_into().map_err(|_| {
                Failure("closest surface matrix requires 16 column-major numbers".into())
            })?;
            let model = Mat4::from_cols(elements);
            if !model.is_affine() {
                return Err(Failure(
                    "closest surface matrix must be finite and affine".into(),
                ));
            }
            Some(model)
        };
        let handle = self.geometries.get(id)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing mesh")?;
        if mesh.joints().is_some() || mesh.weights().is_some() || !mesh.morph_targets().is_empty() {
            return Err(Failure(
                "cannot query static closest surface of geometry with skin or morph streams".into(),
            ));
        }
        let triangles = mesh.triangle_count();
        if triangles > max_triangles as usize {
            return Err(Failure(
                "closest surface triangle count exceeds maxTriangles".into(),
            ));
        }
        if triangles == 0 {
            return Ok(Vec::new());
        }
        // Stored mesh construction validates index connectivity. The established
        // queries validate referenced (not unused) transformed positions and
        // preserve their original metric, cutoff, degeneracy and tie semantics.
        let point = Vec3::from_array(point);
        let hit = match model {
            None => mesh
                .closest_surface_point(point, max_distance)
                .map(|hit| (hit.triangle, hit.distance, hit.position, hit.barycentric)),
            Some(model) => mesh
                .closest_surface_point_world(point, max_distance, model)
                .map(|hit| (hit.triangle, hit.distance, hit.position, hit.barycentric)),
        };
        let Some((triangle, distance, position, weights)) = hit else {
            return Ok(Vec::new());
        };
        let &[a, b, c] = mesh
            .indices()
            .as_chunks::<3>()
            .0
            .get(triangle)
            .ok_or("invalid closest surface triangle ordinal")?;
        if !distance.is_finite()
            || !(0.0..=max_distance).contains(&distance)
            || !position.is_finite()
            || !weights.iter().all(|w| (0.0..=1.0).contains(w))
            || (weights.into_iter().map(f64::from).sum::<f64>() - 1.0).abs()
                > 2.0 * f64::from(f32::EPSILON)
        {
            return Err(Failure("invalid closest surface result".into()));
        }
        let [x, y, z] = position.to_array().map(f64::from);
        let [u, v, w] = weights.map(f64::from);
        Ok(vec![
            triangle as f64,
            f64::from(distance),
            x,
            y,
            z,
            f64::from(a),
            f64::from(b),
            f64::from(c),
            u,
            v,
            w,
        ])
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

#[cfg(test)]
mod r56_readback_tests;

#[cfg(test)]
mod r59_clone_tests;

#[cfg(test)]
mod r62_normals_tests;

#[cfg(test)]
mod r66_merge_controls;

#[cfg(test)]
mod r66_merge_tests;

#[cfg(test)]
mod r67_affine_controls;

#[cfg(test)]
mod r67_affine_tests;

#[cfg(test)]
mod r69_stl_controls;

#[cfg(test)]
mod r69_stl_import_tests;

#[cfg(test)]
mod r75_ply_controls;

#[cfg(test)]
mod r75_ply_import_tests;

#[cfg(test)]
mod tests {
    use super::*;

    const QUAD: [f32; 12] = [
        -1.0, -1.0, 0.0, 1.0, -1.0, 0.0, 1.0, 1.0, 0.0, -1.0, 1.0, 0.0,
    ];

    fn make_geometry(
        engine: &mut TriaEngine,
        positions: &[f32],
        indices: Option<Vec<u32>>,
        topology: Option<&str>,
    ) -> u32 {
        engine
            .create_geometry(
                positions.to_vec(),
                indices,
                None,
                None,
                None,
                None,
                None,
                topology.map(str::to_owned),
            )
            .unwrap()
    }

    #[test]
    fn r41_edges_are_independent_local_border_and_crease_geometry() {
        let mut engine = TriaEngine::new(64, 64).unwrap();
        let quad = make_geometry(&mut engine, &QUAD, Some(vec![0, 1, 2, 0, 2, 3]), None);
        let material = engine.set_material(None, "unlit", &[1.0]).unwrap();
        let transform = [20.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];
        let source_node = engine
            .add_node("source", None, Some(quad), Some(material), &transform, true)
            .unwrap();
        let outline = engine.geometry_edges(quad, 0.02).unwrap();
        assert_eq!(outline, quad + 1);
        let expected = [8.0, 8.0, -1.0, -1.0, 0.0, 1.0, 1.0, 0.0];
        assert_eq!(engine.geometry_info(outline).unwrap(), expected);
        assert_eq!(
            engine.world_bounds(Some(source_node)).unwrap(),
            [19.0, -1.0, 0.0, 21.0, 1.0, 0.0]
        );
        let source = engine.geometries.get(quad).unwrap().handle;
        let derived = engine.geometries.get(outline).unwrap().handle;
        assert_ne!(source, derived);
        let check_lines = |engine: &TriaEngine| {
            let mesh = engine.stage.meshes.get(derived).unwrap();
            assert_eq!(mesh.topology(), Topology::LineList);
            assert_eq!(mesh.indices(), [0, 1, 2, 3, 4, 5, 6, 7]);
            let positions: Vec<_> = mesh
                .vertices()
                .iter()
                .map(|vertex| vertex.position.to_array())
                .collect();
            assert_eq!(
                positions,
                [
                    [-1.0, -1.0, 0.0],
                    [1.0, -1.0, 0.0],
                    [1.0, -1.0, 0.0],
                    [1.0, 1.0, 0.0],
                    [1.0, 1.0, 0.0],
                    [-1.0, 1.0, 0.0],
                    [-1.0, 1.0, 0.0],
                    [-1.0, -1.0, 0.0],
                ]
            );
            assert!(mesh.joints().is_none() && mesh.morph_targets().is_empty());
        };
        check_lines(&engine);
        engine.remove_node(source_node).unwrap();
        let moved = QUAD
            .iter()
            .enumerate()
            .map(|(i, v)| if i % 3 == 0 { v + 8.0 } else { *v })
            .collect();
        engine
            .update_geometry(quad, Some(moved), None, None, None, None, None, None, None)
            .unwrap();
        assert_eq!(
            engine.geometry_info(quad).unwrap(),
            [4.0, 6.0, 7.0, -1.0, 0.0, 9.0, 1.0, 0.0]
        );
        engine.remove_geometry(quad).unwrap();
        assert!(engine.geometry_info(quad).is_err());
        check_lines(&engine);
        assert_eq!(engine.geometry_info(outline).unwrap(), expected);

        let node = engine
            .add_node(
                "outline",
                None,
                Some(outline),
                Some(material),
                &transform,
                true,
            )
            .unwrap();
        assert!(engine.remove_geometry(outline).is_err());
        engine.remove_node(node).unwrap();
        engine.remove_geometry(outline).unwrap();
        assert!(engine.geometry_info(outline).is_err());

        let fold = make_geometry(
            &mut engine,
            &[0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
            Some(vec![0, 1, 2, 1, 0, 3]),
            None,
        );
        let crease = engine.geometry_edges(fold, 0.5).unwrap();
        let soft = engine.geometry_edges(fold, 2.0).unwrap();
        assert_eq!(
            engine.geometry_info(crease).unwrap(),
            [10.0, 10.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        );
        assert_eq!(
            engine.geometry_info(soft).unwrap(),
            [8.0, 8.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        );
        let cube = engine.primitive_geometry("box").unwrap();
        let box_outline = engine.geometry_edges(cube, 0.02).unwrap();
        let empty = engine.geometry_edges(cube, std::f64::consts::PI).unwrap();
        assert_eq!(
            engine.geometry_info(box_outline).unwrap(),
            [24.0, 24.0, -0.5, -0.5, -0.5, 0.5, 0.5, 0.5]
        );
        assert_eq!(engine.geometry_info(empty).unwrap(), [0.0, 0.0]);
    }

    #[test]
    fn r41_edges_reject_before_geometry_allocation_or_scene_mutation() {
        let mut engine = TriaEngine::new(64, 64).unwrap();
        let quad = make_geometry(&mut engine, &QUAD, Some(vec![0, 1, 2, 0, 2, 3]), None);
        let line = make_geometry(&mut engine, &QUAD[..6], None, Some("lines"));
        let point = make_geometry(&mut engine, &QUAD[..3], None, Some("points"));
        let retired = make_geometry(&mut engine, &QUAD, Some(vec![0, 1, 2, 0, 2, 3]), None);
        engine.remove_geometry(retired).unwrap();
        let material = engine.set_material(None, "unlit", &[1.0]).unwrap();
        engine
            .add_node(
                "quad",
                None,
                Some(quad),
                Some(material),
                &[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0],
                true,
            )
            .unwrap();
        let original = engine.geometry_info(quad).unwrap();
        let scene = engine.export_scene_json().unwrap();
        let telemetry = engine.telemetry_json();
        let counts = (engine.geometries.len(), engine.stage.meshes.len());
        for angle in [
            -0.1,
            -f64::MIN_POSITIVE,
            f64::from_bits(std::f64::consts::PI.to_bits() + 1),
            f64::NAN,
            f64::INFINITY,
            f64::NEG_INFINITY,
        ] {
            let error = engine.geometry_edges(quad, angle).unwrap_err();
            assert!(error.0.contains("angleRadians"));
        }
        for id in [line, point] {
            let error = engine.geometry_edges(id, 0.02).unwrap_err();
            assert!(error.0.contains("triangle topology"));
        }
        for id in [retired, u32::MAX] {
            let error = engine.geometry_edges(id, 0.02).unwrap_err();
            assert!(error.0.contains("geometryId"));
        }
        assert_eq!(engine.geometry_info(quad).unwrap(), original);
        assert_eq!(engine.export_scene_json().unwrap(), scene);
        assert_eq!(engine.telemetry_json(), telemetry);
        assert_eq!((engine.geometries.len(), engine.stage.meshes.len()), counts);
        let valid = engine.geometry_edges(quad, 0.0).unwrap();
        assert_eq!(valid, retired + 1, "rejections did not consume an id");
        assert_eq!(engine.geometry_info(valid).unwrap()[..2], [8.0, 8.0]);
    }
}

#[cfg(test)]
mod r76_position_range_controls;
#[cfg(test)]
mod r76_position_range_tests;

#[cfg(test)]
mod r77_ply_export_controls;
#[cfg(test)]
mod r77_ply_export_tests;

#[cfg(test)]
mod r79_geometry_attributes_controls;
#[cfg(test)]
mod r79_geometry_attributes_tests;

#[cfg(test)]
mod r81_stl_export_controls;
#[cfg(test)]
mod r81_stl_export_tests;

#[cfg(test)]
mod r82_pcd_import_controls;
#[cfg(test)]
mod r82_pcd_import_tests;

#[cfg(test)]
mod r84_obj_export_controls;
#[cfg(test)]
mod r84_obj_export_tests;

#[cfg(test)]
mod r86_closest_surface_controls;

#[cfg(test)]
mod r86_closest_surface_tests;

#[cfg(test)]
mod r88_tangent_regeneration_controls;

#[cfg(test)]
mod r88_tangent_regeneration_tests;

#[cfg(test)]
mod r89_pcd_export_controls;

#[cfg(test)]
mod r89_pcd_export_tests;

#[cfg(test)]
mod r92_stl_magics_export_controls;

#[cfg(test)]
mod r92_stl_magics_export_tests;

#[cfg(test)]
mod r93_color_range_controls;

#[cfg(test)]
mod r93_color_range_tests;

#[cfg(test)]
mod r94_ply_edge_export_controls;

#[cfg(test)]
mod r94_ply_edge_export_tests;

#[cfg(test)]
mod r95_vertex_attribute_range_controls;

#[cfg(test)]
mod r95_vertex_attribute_range_tests;

#[cfg(test)]
mod r101_index_range_tests;

#[cfg(test)]
mod r102_index_range_update_tests;

#[cfg(test)]
mod r104_uv_range_update_tests;

#[cfg(test)]
mod r95_xyz_import_controls;

#[cfg(test)]
mod r95_xyz_import_tests;

#[cfg(test)]
mod r96_vtk_import_controls;

#[cfg(test)]
mod r96_vtk_import_tests;

#[cfg(test)]
mod r97_vox_import_controls;

#[cfg(test)]
mod r97_vox_import_tests;

#[cfg(test)]
mod r104_uv_range_controls;

#[cfg(test)]
mod r109_text_tests;
