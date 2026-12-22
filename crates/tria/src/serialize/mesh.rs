//! Geometry in scene files.
use std::{collections::HashMap, fmt::Write as _, sync::Arc};

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::Vec3;

use super::{
    SerializeError,
    fields::{write_key, write_numbers},
};
use crate::json::{JsonValue, write_json_str};

const TOPOLOGIES: [(&str, Topology, usize); 3] = [
    ("triangles", Topology::TriangleList, 3),
    ("lines", Topology::LineList, 2),
    ("points", Topology::PointList, 1),
];

/// The mesh without skin weights and morph targets, which a scene file does not hold.
pub(super) fn rest_pose(mesh: &Arc<MeshData>) -> Arc<MeshData> {
    let posed = mesh.joints().is_some() || mesh.weights().is_some();
    if !posed && mesh.morph_targets().is_empty() {
        return Arc::clone(mesh);
    }
    let mut rest = MeshData::clone(mesh);
    // Clearing a stream cannot fail.
    let _ = rest.set_joints(None);
    let _ = rest.set_weights(None);
    let _ = rest.set_morph_targets(Vec::new());
    Arc::new(rest)
}

/// Appends the `meshes` list to the object that `out` ends in.
pub(super) fn write_meshes(
    out: &mut String,
    meshes: &[Arc<MeshData>],
) -> Result<(), SerializeError> {
    write_key(out, "meshes");
    out.push('[');
    for (i, mesh) in meshes.iter().enumerate() {
        out.push_str(if i > 0 { ",{" } else { "{" });
        write_mesh(out, mesh)?;
        out.push('}');
    }
    out.push(']');
    Ok(())
}

fn write_mesh(out: &mut String, mesh: &MeshData) -> Result<(), SerializeError> {
    let vertices = mesh.vertices();
    let triangles = mesh.topology() == Topology::TriangleList;
    if !triangles {
        write_key(out, "topology");
        let name = TOPOLOGIES.iter().find(|t| t.1 == mesh.topology());
        write_json_str(out, name.map_or("", |t| t.0));
    }
    write_vectors(out, "positions", vertices, |v| &v.position)?;
    write_key(out, "indices");
    out.push('[');
    for (i, index) in mesh.indices().iter().enumerate() {
        let _ = write!(out, "{}{index}", if i > 0 { "," } else { "" });
    }
    out.push(']');
    // The reader computes missing triangle normals, and sets anything else missing to 0.
    if triangles || vertices.iter().any(|v| v.normal != Vec3::ZERO) {
        write_vectors(out, "normals", vertices, |v| &v.normal)?;
    }
    if vertices.iter().any(|v| v.uv != [0.0; 2]) {
        write_key(out, "uvs");
        write_numbers(out, "uvs", vertices.iter().flat_map(|v| &v.uv))?;
    }
    if let Some(uvs) = mesh.uv1() {
        write_key(out, "uvs1");
        write_numbers(out, "uvs1", uvs.as_flattened())?;
    }
    if let Some(colors) = mesh.colors() {
        write_key(out, "colors");
        write_numbers(out, "colors", colors.as_flattened())?;
    }
    if let Some(tangents) = mesh.tangents() {
        write_key(out, "tangents");
        write_numbers(out, "tangents", tangents.as_flattened())?;
    }
    Ok(())
}

fn write_vectors<'a>(
    out: &mut String,
    key: &'static str,
    vertices: &'a [Vertex],
    of: impl Fn(&'a Vertex) -> &'a Vec3,
) -> Result<(), SerializeError> {
    write_key(out, key);
    let numbers = vertices.iter().map(of).flat_map(|v| [&v.x, &v.y, &v.z]);
    write_numbers(out, key, numbers)
}

pub(super) fn read_meshes(
    scene: &HashMap<String, JsonValue>,
) -> Result<Vec<Arc<MeshData>>, SerializeError> {
    let Some(JsonValue::Array(items)) = scene.get("meshes") else {
        return Ok(Vec::new());
    };
    let read = |(i, item)| read_mesh(item, &format!("meshes[{i}]")).map(Arc::new);
    items.iter().enumerate().map(read).collect()
}

/// `schema::complete` has checked types, finite numbers and whole groups per vertex.
fn read_mesh(value: &JsonValue, path: &str) -> Result<MeshData, SerializeError> {
    let map = value.as_object(path)?;
    let wrong = |text: String| SerializeError::Schema(format!("`{path}.{text}"));
    let (name, topology, corners) = match map.get("topology") {
        Some(JsonValue::String(name)) => {
            *TOPOLOGIES.iter().find(|t| t.0 == name).ok_or_else(|| {
                wrong(format!(
                    "topology` is `{name}`, use triangles, lines or points"
                ))
            })?
        }
        _ => TOPOLOGIES[0],
    };
    let positions = groups::<3>(map, "positions").unwrap_or_default();
    let count = positions.len();
    let per_vertex = |key: &str, found: usize| {
        if found == count {
            return Ok(());
        }
        Err(wrong(format!(
            "{key}` has {found} entries, but the mesh has {count} vertices"
        )))
    };

    let indices: Vec<u32> = match map.get("indices") {
        Some(JsonValue::Numbers(all)) => {
            if let Some(i) = all.iter().position(|n| *n >= count as f64) {
                return Err(wrong(format!(
                    "indices[{i}]` is {}, but the mesh has {count} vertices",
                    all[i]
                )));
            }
            all.iter().map(|n| *n as u32).collect()
        }
        Some(JsonValue::Array(_)) => Vec::new(),
        _ => (0..count as u32).collect(),
    };
    if !indices.len().is_multiple_of(corners) {
        return Err(wrong(format!(
            "indices` has {} entries, but {name} need a multiple of {corners}",
            indices.len()
        )));
    }

    let normals = groups::<3>(map, "normals");
    let uvs = groups::<2>(map, "uvs");
    if let Some(normals) = &normals {
        per_vertex("normals", normals.len())?;
    }
    if let Some(uvs) = &uvs {
        per_vertex("uvs", uvs.len())?;
    }
    let invalid = |e: tria_geometry::MeshError| SerializeError::Schema(format!("`{path}`: {e}"));
    let points: Vec<Vec3> = positions.into_iter().map(super::vec3).collect();
    let mut vertices: Vec<Vertex> = match normals {
        None if topology == Topology::TriangleList => {
            let shaded = MeshData::from_positions(points, indices.clone()).map_err(invalid)?;
            shaded.vertices().to_vec()
        }
        normals => {
            let normals = normals.into_iter().flatten().map(super::vec3);
            let pairs = points
                .into_iter()
                .zip(normals.chain(std::iter::repeat(Vec3::ZERO)));
            pairs
                .map(|(position, normal)| Vertex {
                    position,
                    normal,
                    uv: [0.0; 2],
                })
                .collect()
        }
    };
    for (vertex, uv) in vertices.iter_mut().zip(uvs.into_iter().flatten()) {
        vertex.uv = uv;
    }
    let mut mesh =
        MeshData::from_vertices_with_topology(vertices, indices, topology).map_err(invalid)?;
    if let Some(uvs) = groups::<2>(map, "uvs1") {
        per_vertex("uvs1", uvs.len())?;
        mesh.set_uv1(Some(uvs)).map_err(invalid)?;
    }
    if let Some(colors) = groups::<4>(map, "colors") {
        per_vertex("colors", colors.len())?;
        mesh.set_colors(Some(colors)).map_err(invalid)?;
    }
    if let Some(tangents) = groups::<4>(map, "tangents") {
        per_vertex("tangents", tangents.len())?;
        mesh.set_tangents(Some(tangents)).map_err(invalid)?;
    }
    Ok(mesh)
}

/// The numbers of one stream, `N` per vertex, or `None` when the stream is left out.
fn groups<const N: usize>(map: &HashMap<String, JsonValue>, key: &str) -> Option<Vec<[f32; N]>> {
    match map.get(key) {
        Some(JsonValue::Numbers(all)) => {
            let (groups, _) = all.as_chunks::<N>();
            Some(groups.iter().map(|g| g.map(|n| n as f32)).collect())
        }
        Some(JsonValue::Array(_)) => Some(Vec::new()),
        _ => None,
    }
}
