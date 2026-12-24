//! Pure-Rust, zero-`unsafe` `KHR_draco_mesh_compression` primitive decoder backed by `draco-core`.

use super::{Reader, raw, vec3};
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

pub(super) fn decode_primitive(
    p: &raw::Primitive,
    ext: &raw::DracoExt,
    reader: &Reader<'_>,
    limits: &mut Limits,
    uv_set: usize,
    needs_uv: bool,
) -> Result<Primitive> {
    if !p.targets.is_empty() {
        return Err(AssetError::Unsupported(
            "morph targets on Draco-compressed primitive".into(),
        ));
    }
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
    charge(&mut limits.max_indices, idx_count, "indices")?;

    let mut indices = Vec::with_capacity(idx_count);
    for face in mesh.faces() {
        for p in face {
            if p.0 as usize >= num_points {
                return Err(AssetError::Invalid("Draco face index out of bounds"));
            }
            indices.push(p.0);
        }
    }

    let is_normalized = |key: &str| -> bool {
        p.attributes
            .get(key)
            .and_then(|&id| reader.at(id).ok())
            .is_some_and(|a| a.normalized)
    };
    let get_attr = |key: &str| -> Result<Option<&PointAttribute>> {
        let Some(&uid) = ext.attributes.get(key) else {
            return Ok(None);
        };
        mesh.attribute_by_unique_id(uid)
            .map(Some)
            .ok_or(AssetError::Invalid("missing Draco attribute unique id"))
    };

    let pos_attr = get_attr("POSITION")?.ok_or(AssetError::Invalid("Draco missing POSITION"))?;
    let nrm_attr = get_attr("NORMAL")?;
    let flat_normals = nrm_attr.is_none();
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

    let positions = read_attr_f32::<3>(pos_attr, num_points, is_normalized("POSITION"))?;
    let normals = nrm_attr
        .map(|a| read_attr_f32::<3>(a, num_points, is_normalized("NORMAL")))
        .transpose()?;

    let mut uv_sets = BTreeMap::new();
    for key in ext.attributes.keys() {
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
            let attr = get_attr(key)?.expect("key present");
            let vals = read_attr_f32::<2>(attr, num_points, is_normalized(key))?;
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

    let tangents = get_attr("TANGENT")?
        .map(|a| read_attr_f32::<4>(a, num_points, is_normalized("TANGENT")))
        .transpose()?
        .map(|v| remap(v, order));

    let colors = if let Some(attr) = get_attr("COLOR_0")? {
        let norm = is_normalized("COLOR_0")
            || matches!(attr.data_type(), DataType::Uint8 | DataType::Uint16);
        let mut vals = if attr.num_components() == 3 {
            read_attr_f32::<3>(attr, num_points, norm)?
                .into_iter()
                .map(|[r, g, b]| [r, g, b, 1.0])
                .collect()
        } else {
            read_attr_f32::<4>(attr, num_points, norm)?
        };
        // Draco float dequantization can overshoot [0, 1] by a few ULPs (e.g. 1.0000001).
        // Clamp tiny rounding drift while still rejecting genuinely out-of-range colors.
        const DRACO_COLOR_EPS: f32 = 1e-5;
        for c in vals.iter_mut().flatten() {
            if !(-DRACO_COLOR_EPS..=1.0 + DRACO_COLOR_EPS).contains(c) {
                return Err(AssetError::Invalid("Draco vertex color out of range"));
            }
            *c = c.clamp(0.0, 1.0);
        }
        Some(remap(vals, order))
    } else {
        None
    };

    let influences = match (get_attr("JOINTS_0")?, get_attr("WEIGHTS_0")?) {
        (None, None) => None,
        (Some(j_attr), Some(w_attr)) => {
            let joints = read_joints(j_attr, num_points)?;
            let norm = is_normalized("WEIGHTS_0")
                || matches!(w_attr.data_type(), DataType::Uint8 | DataType::Uint16);
            let weights = read_attr_f32::<4>(w_attr, num_points, norm)?;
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

    Ok(Primitive {
        mesh: mesh_data,
        material: p.material,
        uv_sets,
        colors,
        influences,
        morph_targets: Vec::new(),
        flat_normals,
    })
}

fn remap<T: Copy>(source: Vec<T>, order: Option<&[u32]>) -> Vec<T> {
    match order {
        None => source,
        Some(ids) => ids.iter().map(|&i| source[i as usize]).collect(),
    }
}
