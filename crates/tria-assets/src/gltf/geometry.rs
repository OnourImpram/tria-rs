use super::{Reader, access::Usage, raw, vec3};
use crate::{
    Asset, AssetError, Limits, Mesh, MorphTarget, Primitive, Result, SkinWeights, charge,
    face_normal,
};
use tria_geometry::{MeshData, MorphTarget as GeoMorphTarget, Topology, Vertex};
use tria_math::Vec3;

pub(super) fn load(
    doc: &raw::Document,
    reader: &Reader<'_>,
    asset: &mut Asset,
    limits: &mut Limits,
) -> Result<()> {
    let mut more_joints = false;
    for mesh in &doc.meshes {
        let mut primitives = Vec::new();
        if mesh.primitives.is_empty() {
            return Err(AssetError::Invalid("mesh missing primitives"));
        }
        // A mesh may contain both static and morphed material primitives.
        // Only primitives which actually declare morph targets contribute
        // to the mesh-wide count; do not allocate empty streams for others.
        let targets = mesh
            .primitives
            .iter()
            .find(|primitive| !primitive.targets.is_empty())
            .map_or(0, |primitive| primitive.targets.len());
        let weights = if mesh.weights.is_empty() {
            vec![0.; targets]
        } else if mesh.weights.len() == targets && mesh.weights.iter().all(|w| w.is_finite()) {
            mesh.weights.clone()
        } else {
            return Err(AssetError::Invalid("morph weight count or value"));
        };
        for p in &mesh.primitives {
            if p.material.is_some_and(|m| m >= asset.materials.len()) {
                return Err(AssetError::Invalid("primitive material index"));
            }
            if !p.targets.is_empty() && p.targets.len() != targets {
                return Err(AssetError::Invalid("inconsistent morph target count"));
            }
            more_joints |= p.attributes.contains_key("JOINTS_1");
            let material = p.material.map(|i| &asset.materials[i]);
            let primary_uv = material
                .map(crate::Material::primary_uv)
                .unwrap_or_default();
            let uv_set = primary_uv.set;
            // Only a file that asks for coordinates by number or transform must have them.
            let needs_uv = primary_uv != Default::default();
            #[cfg(feature = "draco")]
            if let Some(draco) = &p.extensions.draco {
                primitives.push(super::draco::decode_primitive(
                    p,
                    &mesh.extras.target_names,
                    draco,
                    reader,
                    limits,
                    uv_set,
                    needs_uv,
                )?);
                continue;
            }
            primitives.push(primitive(
                p,
                &mesh.extras.target_names,
                reader,
                limits,
                uv_set,
                needs_uv,
            )?);
        }
        asset.meshes.push(Mesh {
            name: mesh.name.clone(),
            weights,
            primitives,
        });
    }
    if more_joints {
        asset
            .warnings
            .push("only the first four bone influences are retained".into());
    }
    Ok(())
}

fn assemble_indices(
    mut input: Vec<u32>,
    mode: u32,
    budget: &mut usize,
) -> Result<(Topology, Vec<u32>)> {
    match mode {
        0 => {
            if input.is_empty() {
                return Err(AssetError::Invalid("index count for topology"));
            }
            charge(budget, input.len(), "indices")?;
            Ok((Topology::PointList, input))
        }
        1 => {
            if input.len() < 2 || !input.len().is_multiple_of(2) {
                return Err(AssetError::Invalid("index count for topology"));
            }
            charge(budget, input.len(), "indices")?;
            Ok((Topology::LineList, input))
        }
        2 => {
            if input.len() < 2 {
                return Err(AssetError::Invalid("index count for topology"));
            }
            let n = input
                .len()
                .checked_mul(2)
                .ok_or(AssetError::Limit("line count"))?;
            charge(budget, n, "expanded indices")?;
            let mut out = Vec::with_capacity(n);
            for pair in input.windows(2) {
                out.extend([pair[0], pair[1]]);
            }
            out.extend([input[input.len() - 1], input[0]]);
            Ok((Topology::LineList, out))
        }
        3 => {
            if input.len() < 2 {
                return Err(AssetError::Invalid("index count for topology"));
            }
            let n = (input.len() - 1)
                .checked_mul(2)
                .ok_or(AssetError::Limit("line count"))?;
            charge(budget, n, "expanded indices")?;
            let mut out = Vec::with_capacity(n);
            for pair in input.windows(2) {
                out.extend([pair[0], pair[1]]);
            }
            Ok((Topology::LineList, out))
        }
        4 => {
            if input.len() < 3 || !input.len().is_multiple_of(3) {
                return Err(AssetError::Invalid("index count for topology"));
            }
            charge(budget, input.len(), "indices")?;
            Ok((Topology::TriangleList, input))
        }
        5 => {
            if input.len() < 3 {
                return Err(AssetError::Invalid("index count for topology"));
            }
            let n = (input.len() - 2)
                .checked_mul(3)
                .ok_or(AssetError::Limit("triangle count"))?;
            charge(budget, n, "expanded indices")?;
            let mut out = Vec::with_capacity(n);
            for (i, face) in input.windows(3).enumerate() {
                if i % 2 == 0 {
                    out.extend_from_slice(face);
                } else {
                    out.extend([face[1], face[0], face[2]]);
                }
            }
            Ok((Topology::TriangleList, out))
        }
        6 => {
            if input.len() < 3 {
                return Err(AssetError::Invalid("index count for topology"));
            }
            let n = (input.len() - 2)
                .checked_mul(3)
                .ok_or(AssetError::Limit("triangle count"))?;
            charge(budget, n, "expanded indices")?;
            let mut out = Vec::with_capacity(n);
            let first = input.remove(0);
            for pair in input.windows(2) {
                out.extend([first, pair[0], pair[1]]);
            }
            Ok((Topology::TriangleList, out))
        }
        _ => Err(AssetError::Unsupported(format!("primitive mode {mode}"))),
    }
}

// Expansion of an indexed primitive without normals must duplicate every
// vertex channel, including skin weights and morph offsets, at hard edges.
fn remap<T: Copy>(source: Vec<T>, order: Option<&[u32]>) -> Vec<T> {
    match order {
        None => source,
        Some(ids) => ids.iter().map(|&i| source[i as usize]).collect(),
    }
}

// glTF base tangents are VEC4 with an exact signed handedness, unlike
// the VEC3 morph tangent deltas. Apply this only to retained streams.
pub(super) fn validate_tangent_handedness(tangents: &[[f32; 4]]) -> Result<()> {
    if tangents.iter().any(|t| t[3] != 1.0 && t[3] != -1.0) {
        return Err(AssetError::Invalid("invalid tangent handedness"));
    }
    Ok(())
}

// Morph accessors are always ordinary glTF streams. For compressed base
// geometry their source count and order are the decoded Draco point order,
// exactly like other supplemental attributes. Flat-normal expansion duplicates
// those samples according to the original validated indices, before rewriting
// the base index stream. Both loaders share the same admission and budgets.
pub(super) fn morph_targets(
    p: &raw::Primitive,
    target_names: &[String],
    reader: &Reader<'_>,
    limits: &mut Limits,
    count: usize,
    n: usize,
    order: Option<&[u32]>,
) -> Result<(Vec<MorphTarget>, Vec<GeoMorphTarget>)> {
    let mut morph_targets = Vec::with_capacity(p.targets.len());
    let mut geo_morphs = Vec::with_capacity(p.targets.len());
    for (ti, target) in p.targets.iter().enumerate() {
        charge(&mut limits.max_samples, n.max(count), "morph samples")?;
        let offset = |key: &str, usage: Usage| -> Result<Option<Vec<Vec3>>> {
            target
                .get(key)
                .map(|&id| {
                    let entries = reader.values::<3>(id, usage, count)?;
                    Ok(remap(entries.into_iter().map(vec3).collect(), order))
                })
                .transpose()
        };
        let positions = offset("POSITION", Usage::MorphPosition)?;
        let normals = offset("NORMAL", Usage::Normal)?;
        let tangent_deltas = offset("TANGENT", Usage::Tangent)?;
        if !p.attributes.contains_key("TANGENT") && tangent_deltas.is_some() {
            return Err(AssetError::Invalid("morph tangent without base tangent"));
        }
        // The discarded base tangent cannot become active via a morph.
        // Keep the target slot, its name and all other supported offsets.
        let tangent_deltas = tangent_deltas.filter(|_| order.is_none());
        geo_morphs.push(GeoMorphTarget {
            name: target_names
                .get(ti)
                .filter(|name| !name.is_empty())
                .cloned(),
            position_deltas: positions
                .as_ref()
                .map(|v| v.iter().map(|p| p.to_array()).collect())
                .unwrap_or_default(),
            normal_deltas: normals
                .as_ref()
                .map(|v| v.iter().map(|p| p.to_array()).collect())
                .unwrap_or_default(),
            tangent_deltas: tangent_deltas
                .as_ref()
                .map(|v| v.iter().map(|p| p.to_array()).collect())
                .unwrap_or_default(),
        });
        morph_targets.push(MorphTarget { positions, normals });
    }
    Ok((morph_targets, geo_morphs))
}

fn primitive(
    p: &raw::Primitive,
    target_names: &[String],
    reader: &Reader<'_>,
    limits: &mut Limits,
    uv_set: usize,
    needs_uv: bool,
) -> Result<Primitive> {
    let attr = |key: &str| p.attributes.get(key).copied();
    let position = attr("POSITION").ok_or(AssetError::Invalid("missing POSITION"))?;
    let count = reader.at(position)?.count;
    if count == 0 || count > limits.max_vertices || count > u32::MAX as usize {
        return Err(AssetError::Limit("vertices"));
    }
    for &index in p.attributes.values() {
        if reader.at(index)?.count != count {
            return Err(AssetError::Invalid("inconsistent attribute count"));
        }
    }
    let raw_indices = if let Some(index) = p.indices {
        reader.indices(index, limits.max_indices)?
    } else {
        if count > limits.max_indices {
            return Err(AssetError::Limit("implicit indices"));
        }
        (0..count as u32).collect()
    };
    let (topology, mut indices) =
        assemble_indices(raw_indices, p.mode.unwrap_or(4), &mut limits.max_indices)?;
    if indices.iter().any(|&i| i as usize >= count) {
        return Err(AssetError::Invalid("index outside vertex array"));
    }
    let flat_normals = topology == Topology::TriangleList && attr("NORMAL").is_none();
    let order = flat_normals.then_some(indices.as_slice());
    let n = if flat_normals { indices.len() } else { count };
    if n > u32::MAX as usize {
        return Err(AssetError::Limit("expanded vertices"));
    }
    // Also budget the source count so a small face referencing a huge sparse
    // accessor cannot force unlimited repeated reads and allocations.
    charge(&mut limits.max_vertices, n.max(count), "vertices")?;

    let positions = reader.values::<3>(position, Usage::Position, count)?;
    let normals = attr("NORMAL")
        .map(|i| reader.values::<3>(i, Usage::Normal, count))
        .transpose()?;
    let mut uv_sets = std::collections::BTreeMap::new();
    for (key, &id) in &p.attributes {
        if let Some(suffix) = key.strip_prefix("TEXCOORD_") {
            let set: usize = suffix
                .parse()
                .map_err(|_| AssetError::Invalid("UV set number"))?;
            if set != 0 {
                charge(&mut limits.max_samples, n.max(count), "additional UV sets")?;
            }
            if uv_sets.contains_key(&set) {
                return Err(AssetError::Invalid("duplicate UV set"));
            }
            uv_sets.insert(set, remap(reader.values::<2>(id, Usage::Uv, count)?, order));
        }
    }
    let uv = uv_sets.get(&uv_set);
    if uv.is_none() && needs_uv {
        return Err(AssetError::Invalid(
            "UV transform references missing attribute",
        ));
    }
    let mut vertices: Vec<_> = (0..n)
        .map(|out| {
            let i = order.map_or(out, |ids| ids[out] as usize);
            Vertex {
                position: vec3(positions[i]),
                normal: normals
                    .as_ref()
                    .and_then(|data| vec3(data[i]).try_normalize())
                    .unwrap_or(Vec3::ZERO),
                uv: uv.map_or([0.; 2], |data| data[out]),
            }
        })
        .collect();
    if flat_normals {
        flat(&mut vertices);
    }
    let colors = if let Some(id) = attr("COLOR_0") {
        let values = if reader.at(id)?.shape == "VEC3" {
            reader
                .values::<3>(id, Usage::Color, count)?
                .into_iter()
                .map(|[r, g, b]| [r, g, b, 1.])
                .collect()
        } else {
            reader.values::<4>(id, Usage::Color, count)?
        };
        if values.iter().flatten().any(|c| !(0.0..=1.0).contains(c)) {
            return Err(AssetError::Invalid("vertex color out of range"));
        }
        Some(remap(values, order))
    } else {
        None
    };

    let influences = match (attr("JOINTS_0"), attr("WEIGHTS_0")) {
        (None, None) => None,
        (Some(joints), Some(weights)) => {
            let joints = reader.values::<4>(joints, Usage::Joints, count)?;
            let weights = reader.values::<4>(weights, Usage::Weights, count)?;
            let mut data = Vec::with_capacity(count);
            for (ids, weights) in joints.into_iter().zip(weights) {
                let sum: f32 = weights.iter().sum();
                if weights.iter().any(|&w| w < 0.) || !sum.is_finite() || sum <= 0. {
                    return Err(AssetError::Invalid("skin weights"));
                }
                data.push(SkinWeights {
                    joints: ids.map(|i| i as u16),
                    weights: weights.map(|w| w / sum),
                });
            }
            Some(remap(data, order))
        }
        _ => return Err(AssetError::Invalid("incomplete skin attributes")),
    };

    // glTF triangles without authored normals have implicit flat normals.
    // Validate the accessor even when the tangent stream must be ignored.
    let tangents = attr("TANGENT")
        .map(|id| reader.values::<4>(id, Usage::Tangent, count))
        .transpose()?
        .filter(|_| !flat_normals)
        .map(|data| remap(data, order));
    if let Some(ref tangents) = tangents {
        validate_tangent_handedness(tangents)?;
    }
    let (morph_targets, geo_morphs) =
        morph_targets(p, target_names, reader, limits, count, n, order)?;
    if flat_normals {
        for (i, index) in indices.iter_mut().enumerate() {
            *index = i as u32;
        }
    }
    let mut mesh = MeshData::from_vertices_with_topology(vertices, indices, topology)
        .map_err(|_| AssetError::Invalid("primitive mesh"))?;
    if let Some(t) = tangents {
        mesh.set_tangents(Some(t))
            .map_err(|_| AssetError::Invalid("mesh tangents"))?;
    }
    if let Some(uv1) = uv_sets.get(&1) {
        mesh.set_uv1(Some(uv1.clone()))
            .map_err(|_| AssetError::Invalid("mesh uv1"))?;
    }
    if uv_set == 1 {
        mesh.set_source_uv0(uv_sets.get(&0).cloned())
            .map_err(|_| AssetError::Invalid("source uv0"))?;
    }
    if let Some(ref c) = colors {
        mesh.set_colors(Some(c.clone()))
            .map_err(|_| AssetError::Invalid("mesh colors"))?;
    }
    if let Some(ref inf) = influences {
        mesh.set_joints(Some(inf.iter().map(|sw| sw.joints).collect()))
            .map_err(|_| AssetError::Invalid("mesh joints"))?;
        mesh.set_weights(Some(inf.iter().map(|sw| sw.weights).collect()))
            .map_err(|_| AssetError::Invalid("mesh weights"))?;
    }
    if !geo_morphs.is_empty() {
        mesh.set_morph_targets(geo_morphs)
            .map_err(|_| AssetError::Invalid("mesh morph targets"))?;
    }
    Ok(Primitive {
        mesh,
        material: p.material,
        uv_sets,
        colors,
        influences,
        morph_targets,
        flat_normals,
    })
}

pub(super) fn flat(vertices: &mut [Vertex]) {
    for face in vertices.as_chunks_mut::<3>().0 {
        let normal = face_normal(face[0].position, face[1].position, face[2].position);
        for v in face {
            v.normal = normal;
        }
    }
}

impl Primitive {
    /// Apply finite, unrestricted local-space morph weights, one per target
    /// of this primitive. A targetless primitive has no offsets; use its
    /// mesh directly even when the enclosing mesh defines default weights.
    /// This preserves the original mesh and recomputes bounds and unit normals. Tangent XYZ
    /// receives the weighted local deltas, preserving its handedness. Topology,
    /// colors and the second UV set stay as they are. The output is a baked pose:
    /// it carries no morph targets, so rendering will not apply them again.
    pub fn morphed(&self, weights: &[f32]) -> Result<MeshData> {
        if weights.len() != self.morph_targets.len() || weights.iter().any(|w| !w.is_finite()) {
            return Err(AssetError::Invalid("morph weights"));
        }
        let mut vertices = self.mesh.vertices().to_vec();
        let mut tangents = self.mesh.tangents().map(<[_]>::to_vec);
        for (ti, (&weight, target)) in weights.iter().zip(&self.morph_targets).enumerate() {
            if target
                .positions
                .as_ref()
                .is_some_and(|v| v.len() != vertices.len())
                || target
                    .normals
                    .as_ref()
                    .is_some_and(|v| v.len() != vertices.len())
            {
                return Err(AssetError::Invalid("morph target length"));
            }
            // Position/normal offsets predate the MeshData morph stream and are retained
            // on Primitive for callers. Tangent offsets live on MeshData in the same order
            // and are validated by MeshData::set_morph_targets.
            if let Some(delta) = self.mesh.morph_targets().get(ti).map(|m| &m.tangent_deltas)
                && !delta.is_empty()
            {
                let stream = tangents
                    .as_mut()
                    .ok_or(AssetError::Invalid("morph tangent without base tangent"))?;
                for (t, d) in stream.iter_mut().zip(delta) {
                    for c in 0..3 {
                        t[c] += d[c] * weight;
                    }
                }
            }
            for (i, vertex) in vertices.iter_mut().enumerate() {
                if let Some(offsets) = &target.positions {
                    vertex.position += offsets[i] * weight;
                }
                if let Some(offsets) = &target.normals {
                    vertex.normal += offsets[i] * weight;
                }
            }
        }
        if self.flat_normals {
            flat(&mut vertices);
        } else {
            for v in &mut vertices {
                if !v.normal.is_finite() {
                    return Err(AssetError::Invalid("morph normal overflow"));
                }
                v.normal = v.normal.try_normalize().unwrap_or(Vec3::ZERO);
            }
        }
        if tangents.iter().flatten().flatten().any(|v| !v.is_finite()) {
            return Err(AssetError::Invalid("morph tangent overflow"));
        }
        let indices = self.mesh.indices().to_vec();
        let topology = self.mesh.topology();
        MeshData::from_vertices_with_topology(vertices, indices, topology)
            .and_then(|mut mesh| {
                mesh.set_tangents(tangents)?;
                mesh.set_uv1(self.mesh.uv1().map(<[_]>::to_vec))?;
                mesh.set_source_uv0(self.mesh.source_uv0().map(<[_]>::to_vec))?;
                mesh.set_colors(self.mesh.colors().map(<[_]>::to_vec))?;
                Ok(mesh)
            })
            .map_err(|_| AssetError::Invalid("morphed mesh"))
    }
}
