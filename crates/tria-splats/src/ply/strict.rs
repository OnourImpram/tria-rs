//! Strict, vertex-only, float32 3DGS PLY interchange. The historical point-cloud
//! parser remains permissive; this opt-in route rejects incomplete records.

use tria_math::{Quat, Vec3};

use crate::{GaussianSplat, SplatCloud, compute_bounds};

use super::{MAX_PLY_BYTES, MAX_PROPERTIES, PlyFormat, SH_C0, find_header_end, sigmoid};

/// Cap on declared resident splat and SH storage, excluding input and projection buffers.
pub const MAX_3DGS_DECODED_BYTES: usize = 256 * 1024 * 1024;

struct Schema {
    position: [usize; 3],
    dc: [usize; 3],
    rest: Vec<usize>,
    opacity: usize,
    scale: [usize; 3],
    rotation: [usize; 4],
    degree: u8,
}

impl Schema {
    fn new(names: &[&str]) -> Result<Self, &'static str> {
        let find = |name| {
            names
                .iter()
                .position(|&property| property == name)
                .ok_or("missing required 3dgs property")
        };
        let position = [find("x")?, find("y")?, find("z")?];
        let dc = [find("f_dc_0")?, find("f_dc_1")?, find("f_dc_2")?];
        let opacity = find("opacity")?;
        let scale = [find("scale_0")?, find("scale_1")?, find("scale_2")?];
        let rotation = [
            find("rot_0")?,
            find("rot_1")?,
            find("rot_2")?,
            find("rot_3")?,
        ];
        let mut rest = Vec::new();
        for (index, &name) in names.iter().enumerate() {
            if let Some(suffix) = name.strip_prefix("f_rest_") {
                let number = suffix
                    .parse::<usize>()
                    .map_err(|_| "invalid 3dgs SH property")?;
                if number >= 45
                    || (suffix.len() > 1 && suffix.starts_with('0'))
                    || !suffix.bytes().all(|b| b.is_ascii_digit())
                {
                    return Err("unsupported 3dgs SH property");
                }
                rest.push((number, index));
            } else if (name.starts_with("f_dc_") && !dc.contains(&index))
                || (name.starts_with("scale_") && !scale.contains(&index))
                || (name.starts_with("rot_") && !rotation.contains(&index))
            {
                return Err("unsupported 3dgs property");
            }
        }
        rest.sort_unstable_by_key(|&(number, _)| number);
        let degree = match rest.len() {
            0 => 0,
            9 => 1,
            24 => 2,
            45 => 3,
            _ => return Err("incomplete 3dgs SH properties"),
        };
        if rest.iter().enumerate().any(|(i, &(number, _))| number != i) {
            return Err("noncontiguous 3dgs SH properties");
        }
        Ok(Self {
            position,
            dc,
            rest: rest.into_iter().map(|(_, index)| index).collect(),
            opacity,
            scale,
            rotation,
            degree,
        })
    }

    fn record(&self, row: &[f32]) -> Result<(GaussianSplat, [[f32; 3]; 15]), &'static str> {
        // Saturated opacity logits legitimately represent exactly zero or one.
        // No other consumed field may be infinite, and NaN is never meaningful.
        if row.iter().enumerate().any(|(i, x)| {
            if i == self.opacity {
                x.is_nan()
            } else {
                !x.is_finite()
            }
        }) {
            return Err("nonfinite 3dgs property");
        }
        let [x, y, z] = self.position.map(|i| row[i]);
        let [sx, sy, sz] = self.scale.map(|i| row[i].exp());
        if [sx, sy, sz].iter().any(|&s| !s.is_finite() || s <= 0.) {
            return Err("invalid 3dgs scale");
        }
        let [w, qx, qy, qz] = self.rotation.map(|i| row[i]);
        let rotation = Quat::new(w, qx, qy, qz)
            .try_normalize()
            .ok_or("invalid 3dgs rotation")?;
        let mut color = self.dc.map(|i| 0.5 + SH_C0 * row[i]);
        let mut coeffs = [[0.; 3]; 15];
        if self.degree == 0 {
            color = color.map(|c| c.max(0.));
        } else {
            // 3DGS PLY stores the complete coefficient set by channel, not by basis.
            // Keep the signed DC offset for higher-order SH: clamping before
            // adding a positive lobe changes otherwise valid view-dependent color.
            let per_channel = self.rest.len() / 3;
            for (slot, &index) in self.rest.iter().enumerate() {
                coeffs[slot % per_channel][slot / per_channel] = row[index];
            }
            // Finite individual coefficients can still overflow when evaluated
            // together. For a unit direction each supported basis has magnitude
            // below four; bound the sum conservatively without clipping it.
            for (channel, &base) in color.iter().enumerate() {
                let bound = f64::from(base).abs()
                    + 4. * coeffs
                        .iter()
                        .map(|c| f64::from(c[channel]).abs())
                        .sum::<f64>();
                if bound > f64::from(f32::MAX) {
                    return Err("3dgs SH magnitude exceeds finite evaluation");
                }
            }
        }
        Ok((
            GaussianSplat {
                position: Vec3::new(x, y, z),
                scale: Vec3::new(
                    sx.clamp(1e-5, 1e3),
                    sy.clamp(1e-5, 1e3),
                    sz.clamp(1e-5, 1e3),
                ),
                rotation,
                opacity: sigmoid(row[self.opacity]),
                color,
            },
            coeffs,
        ))
    }
}

fn push<T>(values: &mut Vec<T>, value: T, total: usize) -> Result<(), &'static str> {
    // Grow only in response to valid records, at most to the preflight count;
    // a short ASCII payload must not reserve its entire declared count.
    if values.len() == values.capacity() {
        let additional = values.capacity().max(4096).min(total - values.len());
        values
            .try_reserve_exact(additional)
            .map_err(|_| "3dgs storage allocation failed")?;
    }
    values.push(value);
    Ok(())
}

pub(crate) fn parse_3dgs_ply_bytes(
    bytes: &[u8],
    max_splats: usize,
) -> Result<SplatCloud, &'static str> {
    if max_splats > SplatCloud::DEFAULT_MAX_SPLATS {
        return Err("3dgs caller count limit exceeds hard limit");
    }
    if bytes.len() > MAX_PLY_BYTES {
        return Err("ply byte size exceeds safety limit");
    }
    let (header_end, body_start) = find_header_end(bytes)?;
    let header =
        core::str::from_utf8(&bytes[..header_end]).map_err(|_| "invalid ply header utf-8")?;
    let mut lines = header.lines();
    if lines.next().map(str::trim) != Some("ply") {
        return Err("missing ply header");
    }
    let mut format = None;
    let mut count = None;
    let mut names = Vec::new();
    for line in lines {
        let mut parts = line.split_whitespace();
        match parts.next() {
            None | Some("comment" | "obj_info") => {}
            Some("format") if format.is_none() && count.is_none() => {
                format = Some(match parts.next() {
                    Some("ascii") => PlyFormat::Ascii,
                    Some("binary_little_endian") => PlyFormat::BinaryLittleEndian,
                    _ => return Err("unsupported ply format"),
                });
                if parts.next() != Some("1.0") || parts.next().is_some() {
                    return Err("unsupported ply version");
                }
            }
            Some("element") if format.is_some() && count.is_none() => {
                if parts.next() != Some("vertex") {
                    return Err("3dgs ply requires one vertex element");
                }
                let n = parts
                    .next()
                    .ok_or("missing 3dgs vertex count")?
                    .parse::<usize>()
                    .map_err(|_| "invalid 3dgs vertex count")?;
                if n > max_splats || parts.next().is_some() {
                    return Err("3dgs vertex count exceeds safety limit or is malformed");
                }
                count = Some(n);
            }
            Some("property") if count.is_some() => {
                if names.len() >= MAX_PROPERTIES {
                    return Err("ply property count exceeds safety limit");
                }
                if !matches!(parts.next(), Some("float" | "float32")) {
                    return Err("3dgs ply requires float32 scalar properties");
                }
                let name = parts.next().ok_or("missing 3dgs property name")?;
                if parts.next().is_some() || names.contains(&name) {
                    return Err("duplicate or malformed 3dgs property");
                }
                names.push(name);
            }
            _ => return Err("unexpected 3dgs header declaration"),
        }
    }
    let format = format.ok_or("missing ply format")?;
    let count = count.ok_or("missing vertex element")?;
    let schema = Schema::new(&names)?;
    let record_bytes = core::mem::size_of::<GaussianSplat>()
        + if schema.degree > 0 {
            core::mem::size_of::<[[f32; 3]; 15]>()
        } else {
            0
        };
    if count
        .checked_mul(record_bytes)
        .is_none_or(|size| size > MAX_3DGS_DECODED_BYTES)
    {
        return Err("3dgs decoded size exceeds safety limit");
    }

    let body = &bytes[body_start..];
    let mut splats = Vec::new();
    let mut sh_rest = (schema.degree > 0).then(Vec::new);
    let mut append = |row: &[f32]| {
        let (splat, coeffs) = schema.record(row)?;
        if let Some(rest) = &mut sh_rest {
            push(rest, coeffs, count)?;
        }
        push(&mut splats, splat, count)
    };
    let mut row = vec![0.; names.len()];
    match format {
        PlyFormat::BinaryLittleEndian => {
            let stride = names.len() * core::mem::size_of::<f32>();
            if count.checked_mul(stride) != Some(body.len()) {
                return Err("incorrect 3dgs binary payload size");
            }
            for record in body.chunks_exact(stride) {
                let (words, []) = record.as_chunks::<4>() else {
                    return Err("incorrect 3dgs binary record size");
                };
                for (dst, src) in row.iter_mut().zip(words) {
                    *dst = f32::from_le_bytes(*src);
                }
                append(&row)?;
            }
        }
        PlyFormat::Ascii => {
            let text = core::str::from_utf8(body).map_err(|_| "invalid ply body utf-8")?;
            if text.lines().count() != count {
                return Err("incorrect 3dgs ascii record count");
            }
            for line in text.lines() {
                let mut values = line.split_whitespace();
                for dst in &mut row {
                    *dst = values
                        .next()
                        .ok_or("truncated 3dgs ascii record")?
                        .parse::<f32>()
                        .map_err(|_| "invalid 3dgs ascii property")?;
                }
                if values.next().is_some() {
                    return Err("extra 3dgs ascii properties");
                }
                append(&row)?;
            }
        }
    }
    // Already fully validated. Do not allocate and copy a second cloud.
    let bounds = compute_bounds(&splats);
    Ok(SplatCloud {
        splats,
        sh_degree: schema.degree,
        sh_rest,
        bounds,
    })
}
