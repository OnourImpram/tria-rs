//! Pure-Rust, zero-`unsafe` `KHR_draco_mesh_compression` primitive decoder backed by `draco-core`.

use super::{
    Reader,
    access::{U8, U16, U32, Usage},
    raw, vec3,
};
use crate::{AssetError, Limits, Primitive, Result, SkinWeights, charge};
use draco_core::{DataType, DecodeLimits, DecoderBuffer, Mesh, MeshDecoder, PointAttribute};
use std::collections::BTreeMap;
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::Vec3;

fn read_component_f32(bytes: &[u8], data_type: DataType, normalized: bool) -> f32 {
    match data_type {
        DataType::Int8 => {
            let v = bytes[0] as i8 as f32;
            if normalized { (v / 127.0).max(-1.0) } else { v }
        }
        DataType::Uint8 => {
            let v = f32::from(bytes[0]);
            if normalized { v / 255.0 } else { v }
        }
        DataType::Int16 => {
            let v = f32::from(i16::from_le_bytes([bytes[0], bytes[1]]));
            if normalized {
                (v / 32767.0).max(-1.0)
            } else {
                v
            }
        }
        DataType::Uint16 => {
            let v = f32::from(u16::from_le_bytes([bytes[0], bytes[1]]));
            if normalized { v / 65535.0 } else { v }
        }
        DataType::Int32 => i32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as f32,
        DataType::Uint32 => u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as f32,
        DataType::Float32 => f32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]),
        DataType::Float64 => f64::from_le_bytes([
            bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], bytes[6], bytes[7],
        ]) as f32,
        _ => 0.0,
    }
}

fn read_attr_f32<const N: usize>(
    attr: &PointAttribute,
    num_points: usize,
    normalized: bool,
) -> Result<Vec<[f32; N]>> {
    let dt = attr.data_type();
    if dt == DataType::Float32 {
        let flat = attr.read_f32s(num_points, N);
        let mut out = Vec::with_capacity(num_points);
        for &arr in flat.as_chunks::<N>().0 {
            if arr.iter().any(|v| !v.is_finite()) {
                return Err(AssetError::Invalid("non-finite Draco attribute"));
            }
            out.push(arr);
        }
        return Ok(out);
    }
    let width = dt.byte_length();
    let avail = (attr.num_components() as usize).min(N);
    let mut out = Vec::with_capacity(num_points);
    for i in 0..num_points {
        let mut arr = [0.0f32; N];
        if let Some(raw) = attr.value_bytes(draco_core::PointIndex(i as u32)) {
            for (c, slot) in arr.iter_mut().take(avail).enumerate() {
                if let Some(slice) = raw.get(c * width..(c + 1) * width) {
                    *slot = read_component_f32(slice, dt, normalized);
                }
            }
        }
        if arr.iter().any(|v| !v.is_finite()) {
            return Err(AssetError::Invalid("non-finite Draco attribute"));
        }
        out.push(arr);
    }
    Ok(out)
}

fn read_joints(attr: &PointAttribute, num_points: usize) -> Result<Vec<[u16; 4]>> {
    let dt = attr.data_type();
    let width = dt.byte_length();
    let avail = (attr.num_components() as usize).min(4);
    let mut out = Vec::with_capacity(num_points);
    for i in 0..num_points {
        let mut ids = [0u16; 4];
        if let Some(raw) = attr.value_bytes(draco_core::PointIndex(i as u32)) {
            for (c, slot) in ids.iter_mut().take(avail).enumerate() {
                if let Some(slice) = raw.get(c * width..(c + 1) * width) {
                    let v = match dt {
                        DataType::Uint8 => u32::from(slice[0]),
                        DataType::Uint16 => u32::from(u16::from_le_bytes([slice[0], slice[1]])),
                        DataType::Uint32 => {
                            u32::from_le_bytes([slice[0], slice[1], slice[2], slice[3]])
                        }
                        DataType::Int8 => (slice[0] as i8).max(0) as u32,
                        DataType::Int16 => i16::from_le_bytes([slice[0], slice[1]]).max(0) as u32,
                        _ => return Err(AssetError::Invalid("Draco JOINTS_0 component type")),
                    };
                    *slot = u16::try_from(v)
                        .map_err(|_| AssetError::Invalid("Draco joint index exceeds u16"))?;
                }
            }
        }
        out.push(ids);
    }
    Ok(out)
}

/// Each decoded Draco point has the same index in the additional core
/// accessors. Read only the source named by the extension map; a compressed
/// attribute's optional fallback bufferView must not override decoded data.
struct Attributes<'a, 'b> {
    primitive: &'a raw::Primitive,
    extension: &'a raw::DracoExt,
    reader: &'a Reader<'b>,
    mesh: &'a Mesh,
    count: usize,
}

impl Attributes<'_, '_> {
    fn compressed(&self, key: &str) -> Result<Option<&PointAttribute>> {
        let Some(&uid) = self.extension.attributes.get(key) else {
            return Ok(None);
        };
        self.mesh
            .attribute_by_unique_id(uid)
            .map(Some)
            .ok_or(AssetError::Invalid("missing Draco attribute unique id"))
    }

    fn values<const N: usize>(&self, key: &str, usage: Usage) -> Result<Option<Vec<[f32; N]>>>
    where
        [f32; N]: Default,
    {
        let Some(&index) = self.primitive.attributes.get(key) else {
            return Ok(None);
        };
        let declaration = self.reader.checked_values::<N>(index, usage, self.count)?;
        if let Some(attr) = self.compressed(key)? {
            if attr.num_components() as usize != N {
                return Err(AssetError::Invalid("Draco attribute shape"));
            }
            // The decoder may expose reconstructed floats, in which case
            // read_attr_f32 leaves them as-is rather than renormalizing.
            let normalized = declaration.normalized
                || (matches!(usage, Usage::Color | Usage::Weights)
                    && matches!(attr.data_type(), DataType::Uint8 | DataType::Uint16));
            read_attr_f32::<N>(attr, self.count, normalized).map(Some)
        } else {
            self.reader.values::<N>(index, usage, self.count).map(Some)
        }
    }

    fn joints(&self) -> Result<Option<Vec<[u16; 4]>>> {
        let Some(&index) = self.primitive.attributes.get("JOINTS_0") else {
            return Ok(None);
        };
        self.reader
            .checked_values::<4>(index, Usage::Joints, self.count)?;
        if let Some(attr) = self.compressed("JOINTS_0")? {
            if attr.num_components() != 4 {
                return Err(AssetError::Invalid("Draco joint attribute shape"));
            }
            read_joints(attr, self.count).map(Some)
        } else {
            Ok(Some(
                self.reader
                    .values::<4>(index, Usage::Joints, self.count)?
                    .into_iter()
                    .map(|ids| ids.map(|i| i as u16))
                    .collect(),
            ))
        }
    }
}

pub(super) fn decode_primitive(
    p: &raw::Primitive,
    target_names: &[String],
    ext: &raw::DracoExt,
    reader: &Reader<'_>,
    limits: &mut Limits,
    uv_set: usize,
    needs_uv: bool,
) -> Result<Primitive> {
    let mode = p.mode.unwrap_or(4);
    if mode != 4 {
        return Err(AssetError::Unsupported(format!(
            "Draco primitive mode {mode} (expected TRIANGLES)"
        )));
    }
    let compressed = reader.raw_view(ext.buffer_view)?;
    if compressed.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("Draco compressed bytes"));
    }

    let mut decode_limits = DecodeLimits::default();
    decode_limits.max_points = limits.max_vertices as u64;
    decode_limits.max_faces = (limits.max_indices / 3) as u64;
    decode_limits.max_decoded_bytes = limits.max_buffer_bytes as u64;

    let mut buf = DecoderBuffer::new(compressed).with_limits(decode_limits);
    let mut mesh = Mesh::new();
    MeshDecoder::new()
        .decode(&mut buf, &mut mesh)
        .map_err(|e| AssetError::Decode(format!("Draco decode failed: {e}")))?;

    let num_points = mesh.num_points();
    let num_faces = mesh.num_faces();
    if num_points == 0 || num_faces == 0 || num_points > u32::MAX as usize {
        return Err(AssetError::Invalid("empty or oversized Draco mesh"));
    }
    let idx_count = num_faces
        .checked_mul(3)
        .ok_or(AssetError::Limit("Draco index count overflow"))?;
    for key in ext.attributes.keys() {
        if !p.attributes.contains_key(key) {
            return Err(AssetError::Invalid(
                "Draco attribute missing primitive declaration",
            ));
        }
    }
    for &index in p.attributes.values() {
        if reader.at(index)?.count != num_points {
            return Err(AssetError::Invalid("Draco attribute count"));
        }
    }
    let restart = if let Some(index) = p.indices {
        let a = reader.at(index)?;
        if a.shape != "SCALAR" || a.normalized || a.count != idx_count {
            return Err(AssetError::Invalid("Draco index accessor"));
        }
        match a.component_type {
            U8 => u32::from(u8::MAX),
            U16 => u32::from(u16::MAX),
            U32 => u32::MAX,
            _ => return Err(AssetError::Invalid("Draco index component type")),
        }
    } else {
        u32::MAX
    };
    charge(&mut limits.max_indices, idx_count, "indices")?;

    let mut indices = Vec::with_capacity(idx_count);
    for face in mesh.faces() {
        for p in face {
            if p.0 as usize >= num_points || p.0 >= restart {
                return Err(AssetError::Invalid("Draco face index out of bounds"));
            }
            indices.push(p.0);
        }
    }

    let attributes = Attributes {
        primitive: p,
        extension: ext,
        reader,
        mesh: &mesh,
        count: num_points,
    };
    let flat_normals = !p.attributes.contains_key("NORMAL");
    let order = flat_normals.then_some(indices.as_slice());
    let out_count = if flat_normals { idx_count } else { num_points };
    if out_count > u32::MAX as usize {
        return Err(AssetError::Limit("expanded Draco vertices"));
    }
    charge(
        &mut limits.max_vertices,
        out_count.max(num_points),
        "vertices",
    )?;

    let positions = attributes
        .values::<3>("POSITION", Usage::Position)?
        .ok_or(AssetError::Invalid("Draco missing POSITION"))?;
    let normals = attributes.values::<3>("NORMAL", Usage::Normal)?;

    let mut uv_sets = BTreeMap::new();
    for key in p.attributes.keys() {
        if let Some(suffix) = key.strip_prefix("TEXCOORD_") {
            let set: usize = suffix
                .parse()
                .map_err(|_| AssetError::Invalid("UV set number"))?;
            if set != 0 {
                charge(
                    &mut limits.max_samples,
                    out_count.max(num_points),
                    "additional UV sets",
                )?;
            }
            if uv_sets.contains_key(&set) {
                return Err(AssetError::Invalid("duplicate UV set"));
            }
            let vals = attributes
                .values::<2>(key, Usage::Uv)?
                .expect("key present");
            uv_sets.insert(set, remap(vals, order));
        }
    }
    let uv = uv_sets.get(&uv_set);
    if uv.is_none() && needs_uv {
        return Err(AssetError::Invalid(
            "UV transform references missing attribute",
        ));
    }

    let mut vertices = Vec::with_capacity(out_count);
    for out in 0..out_count {
        let i = order.map_or(out, |ids| ids[out] as usize);
        vertices.push(Vertex {
            position: vec3(positions[i]),
            normal: normals
                .as_ref()
                .and_then(|data| vec3(data[i]).try_normalize())
                .unwrap_or(Vec3::ZERO),
            uv: uv.map_or([0.0; 2], |data| data[out]),
        });
    }
    if flat_normals {
        super::geometry::flat(&mut vertices);
    }

    // Validate both compressed and core tangent declarations/values,
    // but implicit flat normals require ignoring the authored tangent.
    let tangents = attributes
        .values::<4>("TANGENT", Usage::Tangent)?
        .filter(|_| !flat_normals)
        .map(|v| remap(v, order));
    if let Some(ref tangents) = tangents {
        super::geometry::validate_tangent_handedness(tangents)?;
    }

    let colors = if let Some(&index) = p.attributes.get("COLOR_0") {
        let mut vals = if reader.at(index)?.shape == "VEC3" {
            attributes
                .values::<3>("COLOR_0", Usage::Color)?
                .expect("key present")
                .into_iter()
                .map(|[r, g, b]| [r, g, b, 1.0])
                .collect()
        } else {
            attributes
                .values::<4>("COLOR_0", Usage::Color)?
                .expect("key present")
        };
        // Draco float dequantization can overshoot [0, 1] by a few ULPs (e.g. 1.0000001).
        // Clamp tiny rounding drift while still rejecting genuinely out-of-range colors.
        let epsilon = if ext.attributes.contains_key("COLOR_0") {
            1e-5
        } else {
            0.0
        };
        for c in vals.iter_mut().flatten() {
            if !(-epsilon..=1.0 + epsilon).contains(c) {
                return Err(AssetError::Invalid("Draco vertex color out of range"));
            }
            *c = c.clamp(0.0, 1.0);
        }
        Some(remap(vals, order))
    } else {
        None
    };

    let influences = match (
        attributes.joints()?,
        attributes.values::<4>("WEIGHTS_0", Usage::Weights)?,
    ) {
        (None, None) => None,
        (Some(joints), Some(weights)) => {
            let mut data = Vec::with_capacity(num_points);
            for (ids, w) in joints.into_iter().zip(weights) {
                let sum: f32 = w.iter().sum();
                if w.iter().any(|&v| v < 0.0) || !sum.is_finite() || sum <= 0.0 {
                    return Err(AssetError::Invalid("Draco skin weights"));
                }
                data.push(SkinWeights {
                    joints: ids,
                    weights: w.map(|v| v / sum),
                });
            }
            Some(remap(data, order))
        }
        _ => return Err(AssetError::Invalid("incomplete Draco skin attributes")),
    };

    let (morph_targets, geo_morphs) = super::geometry::morph_targets(
        p,
        target_names,
        reader,
        limits,
        num_points,
        out_count,
        order,
    )?;
    if flat_normals {
        for (i, idx) in indices.iter_mut().enumerate() {
            *idx = i as u32;
        }
    }
    let mut mesh_data =
        MeshData::from_vertices_with_topology(vertices, indices, Topology::TriangleList)
            .map_err(|_| AssetError::Invalid("Draco mesh"))?;
    if let Some(t) = tangents {
        mesh_data
            .set_tangents(Some(t))
            .map_err(|_| AssetError::Invalid("Draco tangents"))?;
    }
    if let Some(uv1) = uv_sets.get(&1) {
        mesh_data
            .set_uv1(Some(uv1.clone()))
            .map_err(|_| AssetError::Invalid("Draco uv1"))?;
    }
    if uv_set == 1 {
        mesh_data
            .set_source_uv0(uv_sets.get(&0).cloned())
            .map_err(|_| AssetError::Invalid("Draco source uv0"))?;
    }
    if let Some(ref c) = colors {
        mesh_data
            .set_colors(Some(c.clone()))
            .map_err(|_| AssetError::Invalid("Draco colors"))?;
    }
    if let Some(ref inf) = influences {
        mesh_data
            .set_joints(Some(inf.iter().map(|sw| sw.joints).collect()))
            .map_err(|_| AssetError::Invalid("Draco joints"))?;
        mesh_data
            .set_weights(Some(inf.iter().map(|sw| sw.weights).collect()))
            .map_err(|_| AssetError::Invalid("Draco weights"))?;
    }

    if !geo_morphs.is_empty() {
        mesh_data
            .set_morph_targets(geo_morphs)
            .map_err(|_| AssetError::Invalid("mesh morph targets"))?;
    }
    Ok(Primitive {
        mesh: mesh_data,
        material: p.material,
        uv_sets,
        colors,
        influences,
        morph_targets,
        flat_normals,
    })
}

fn remap<T: Copy>(source: Vec<T>, order: Option<&[u32]>) -> Vec<T> {
    match order {
        None => source,
        Some(ids) => ids.iter().map(|&i| source[i as usize]).collect(),
    }
}
