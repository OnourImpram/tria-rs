//! Checked, lossless joining of compatible unskinned mesh streams.

use crate::{MeshData, MeshError, MorphTarget};

fn optional_schema(mesh: &MeshData) -> [bool; 4] {
    [
        mesh.tangents().is_some(),
        mesh.uv1().is_some(),
        mesh.source_uv0().is_some(),
        mesh.colors().is_some(),
    ]
}

fn morph_schema(target: &MorphTarget) -> [bool; 3] {
    [
        !target.position_deltas.is_empty(),
        !target.normal_deltas.is_empty(),
        !target.tangent_deltas.is_empty(),
    ]
}

fn reserved<T>(count: usize, error: MeshError) -> Result<Vec<T>, MeshError> {
    let mut out = Vec::new();
    out.try_reserve_exact(count).map_err(|_| error)?;
    Ok(out)
}

// This is called only after matching presence and input validity have been
// established for every mesh. A present, zero-length stream stays present.
fn concatenate_optional<'a, T: Copy + 'a>(
    meshes: &[&'a MeshData],
    total_vertices: usize,
    stream: impl Fn(&'a MeshData) -> Option<&'a [T]>,
) -> Result<Option<Vec<T>>, MeshError> {
    if stream(meshes[0]).is_none() {
        return Ok(None);
    }
    let mut out = reserved(total_vertices, MeshError::TooManyVertices)?;
    for &mesh in meshes {
        out.extend_from_slice(stream(mesh).ok_or(MeshError::InvalidPrimitive)?);
    }
    Ok(Some(out))
}

/// Joins compatible, unskinned meshes without filling or dropping any stream.
///
/// All input meshes must share one topology, the same optional tangent, UV1,
/// authored UV0 and color presence, and matching morph target counts, ordered
/// names and nonempty position/normal/tangent delta stream schemas. A named
/// empty target is retained. Any joint or weight stream, even an unpaired or
/// empty stream, is rejected because this API cannot establish palette identity.
///
/// Every vertex (including unused vertices) and index occurrence is retained
/// in input order, with indices offset to the concatenated vertex buffer. All
/// represented base attributes and morph deltas are copied unchanged. The
/// construction refreshes bounds, morph extents and cached vertex-alpha state.
/// Inputs are in the same coordinate space; no transform, welding, retargeting,
/// material grouping, or skin remapping is performed.
///
/// Returns [`MeshError::InvalidPrimitive`] for an empty input slice or
/// incompatible schemas, [`MeshError::TooManyVertices`] for an exceeded
/// vertex count limit or u32 vertex count range, and
/// [`MeshError::InvalidIndexCount`] for an exceeded index count limit.
/// Count arithmetic and source validity are checked before output copying.
/// Stream reserve failures use the corresponding vertex or index count error.
/// The limits describe counts, not total allocation bytes. Inputs are never
/// modified; a failure returns no partially assembled mesh. In contrast to
/// [`crate::merge_meshes`], no missing attributes are synthesized.
pub fn merge_meshes_compatible(
    meshes: &[&MeshData],
    max_vertices: usize,
    max_indices: usize,
) -> Result<MeshData, MeshError> {
    let first = meshes.first().ok_or(MeshError::InvalidPrimitive)?;
    let topology = first.topology();
    let attributes = optional_schema(first);
    let mut total_vertices = 0usize;
    let mut total_indices = 0usize;

    // Validate the complete admission before allocating or copying any output.
    for &mesh in meshes {
        if mesh.topology() != topology
            || optional_schema(mesh) != attributes
            || mesh.joints().is_some()
            || mesh.weights().is_some()
            || mesh.morph_targets().len() != first.morph_targets().len()
            || mesh
                .morph_targets()
                .iter()
                .zip(first.morph_targets())
                .any(|(a, b)| a.name != b.name || morph_schema(a) != morph_schema(b))
        {
            return Err(MeshError::InvalidPrimitive);
        }
        mesh.validate()?;
        total_vertices = total_vertices
            .checked_add(mesh.vertices().len())
            .ok_or(MeshError::TooManyVertices)?;
        if total_vertices > max_vertices || u32::try_from(total_vertices).is_err() {
            return Err(MeshError::TooManyVertices);
        }
        total_indices = total_indices
            .checked_add(mesh.indices().len())
            .ok_or(MeshError::InvalidIndexCount)?;
        if total_indices > max_indices {
            return Err(MeshError::InvalidIndexCount);
        }
    }

    let mut vertices = reserved(total_vertices, MeshError::TooManyVertices)?;
    let mut indices = reserved(total_indices, MeshError::InvalidIndexCount)?;
    for &mesh in meshes {
        let base = u32::try_from(vertices.len()).map_err(|_| MeshError::TooManyVertices)?;
        vertices.extend_from_slice(mesh.vertices());
        for &index in mesh.indices() {
            indices.push(base.checked_add(index).ok_or(MeshError::TooManyVertices)?);
        }
    }

    let mut out = MeshData::from_vertices_with_topology(vertices, indices, topology)?;
    out.set_tangents(concatenate_optional(
        meshes,
        total_vertices,
        MeshData::tangents,
    )?)?;
    out.set_uv1(concatenate_optional(meshes, total_vertices, MeshData::uv1)?)?;
    out.set_source_uv0(concatenate_optional(
        meshes,
        total_vertices,
        MeshData::source_uv0,
    )?)?;
    out.set_colors(concatenate_optional(
        meshes,
        total_vertices,
        MeshData::colors,
    )?)?;

    let mut targets = reserved(first.morph_targets().len(), MeshError::TooManyVertices)?;
    for (ordinal, target) in first.morph_targets().iter().enumerate() {
        let concatenate =
            |stream: fn(&MorphTarget) -> &[[f32; 3]]| -> Result<Vec<[f32; 3]>, MeshError> {
                if stream(target).is_empty() {
                    return Ok(Vec::new());
                }
                let mut deltas = reserved(total_vertices, MeshError::TooManyVertices)?;
                for &mesh in meshes {
                    deltas.extend_from_slice(stream(&mesh.morph_targets()[ordinal]));
                }
                Ok(deltas)
            };
        targets.push(MorphTarget {
            name: target.name.clone(),
            position_deltas: concatenate(|t| &t.position_deltas)?,
            normal_deltas: concatenate(|t| &t.normal_deltas)?,
            tangent_deltas: concatenate(|t| &t.tangent_deltas)?,
        });
    }
    out.set_morph_targets(targets)?;
    Ok(out)
}
