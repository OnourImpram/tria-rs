//! Bounded auto-detecting ASCII and binary little-endian 3D Gaussian Splatting `.ply` parser.

use tria_math::{Quat, Vec3};

use crate::{GaussianSplat, SplatCloud};

mod strict;
pub use strict::MAX_3DGS_DECODED_BYTES;
pub(crate) use strict::parse_3dgs_ply_bytes;

/// Hard safety cap on header bytes parsed from untrusted input.
pub const MAX_HEADER_BYTES: usize = 64 * 1024;
/// Hard safety cap on vertex properties declared in a `.ply` header.
pub const MAX_PROPERTIES: usize = 256;
/// Hard safety cap on total `.ply` payload size (256 MiB).
pub const MAX_PLY_BYTES: usize = 256 * 1024 * 1024;

/// Zeroth-order spherical harmonic basis constant $Y_0^0 = \frac{1}{2\sqrt{\pi}}$.
pub const SH_C0: f32 = 0.282_094_8;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum PlyFormat {
    Ascii,
    BinaryLittleEndian,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum PropType {
    I8,
    U8,
    I16,
    U16,
    I32,
    U32,
    F32,
    F64,
}

impl PropType {
    fn from_name(name: &str) -> Option<Self> {
        match name {
            "char" | "int8" => Some(Self::I8),
            "uchar" | "uint8" => Some(Self::U8),
            "short" | "int16" => Some(Self::I16),
            "ushort" | "uint16" => Some(Self::U16),
            "int" | "int32" => Some(Self::I32),
            "uint" | "uint32" => Some(Self::U32),
            "float" | "float32" => Some(Self::F32),
            "double" | "float64" => Some(Self::F64),
            _ => None,
        }
    }

    const fn byte_size(self) -> usize {
        match self {
            Self::I8 | Self::U8 => 1,
            Self::I16 | Self::U16 => 2,
            Self::I32 | Self::U32 | Self::F32 => 4,
            Self::F64 => 8,
        }
    }

    fn read_le_f32(self, bytes: &[u8]) -> f32 {
        match self {
            Self::I8 => (bytes[0] as i8) as f32,
            Self::U8 => bytes[0] as f32,
            Self::I16 => i16::from_le_bytes([bytes[0], bytes[1]]) as f32,
            Self::U16 => u16::from_le_bytes([bytes[0], bytes[1]]) as f32,
            Self::I32 => i32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as f32,
            Self::U32 => u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as f32,
            Self::F32 => f32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]),
            Self::F64 => f64::from_le_bytes([
                bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], bytes[6], bytes[7],
            ]) as f32,
        }
    }
}

#[derive(Clone, Debug)]
struct Property {
    name: String,
    ty: PropType,
    offset: usize,
}

#[derive(Default)]
struct VertexSchema {
    idx_x: Option<usize>,
    idx_y: Option<usize>,
    idx_z: Option<usize>,
    idx_r: Option<usize>,
    idx_g: Option<usize>,
    idx_b: Option<usize>,
    idx_dc: [Option<usize>; 3],
    idx_rest: Vec<(usize, usize)>, // (rest_index, property_index)
    idx_opacity: Option<usize>,
    idx_scale: [Option<usize>; 3],
    idx_rot: [Option<usize>; 4],
}

impl VertexSchema {
    fn from_properties(props: &[Property]) -> Self {
        let mut s = Self::default();
        for (i, p) in props.iter().enumerate() {
            match p.name.as_str() {
                "x" => s.idx_x = Some(i),
                "y" => s.idx_y = Some(i),
                "z" => s.idx_z = Some(i),
                "red" | "r" => s.idx_r = Some(i),
                "green" | "g" => s.idx_g = Some(i),
                "blue" | "b" => s.idx_b = Some(i),
                "f_dc_0" => s.idx_dc[0] = Some(i),
                "f_dc_1" => s.idx_dc[1] = Some(i),
                "f_dc_2" => s.idx_dc[2] = Some(i),
                "opacity" => s.idx_opacity = Some(i),
                "scale_0" => s.idx_scale[0] = Some(i),
                "scale_1" => s.idx_scale[1] = Some(i),
                "scale_2" => s.idx_scale[2] = Some(i),
                "rot_0" => s.idx_rot[0] = Some(i),
                "rot_1" => s.idx_rot[1] = Some(i),
                "rot_2" => s.idx_rot[2] = Some(i),
                "rot_3" => s.idx_rot[3] = Some(i),
                name => {
                    if let Some(rest) = name.strip_prefix("f_rest_")
                        && let Ok(ri) = rest.parse::<usize>()
                        && ri < 45
                    {
                        s.idx_rest.push((ri, i));
                    }
                }
            }
        }
        s.idx_rest.sort_by_key(|&(ri, _)| ri);
        s
    }

    fn is_3dgs(&self) -> bool {
        self.idx_dc.iter().all(Option::is_some)
            || self.idx_scale.iter().all(Option::is_some)
            || self.idx_rot.iter().all(Option::is_some)
    }

    fn sh_degree(&self) -> u8 {
        match self.idx_rest.len() {
            45.. => 3,
            24..=44 => 2,
            9..=23 => 1,
            _ => 0,
        }
    }
}

fn sigmoid(x: f32) -> f32 {
    if x >= 0.0 {
        let z = (-x).exp();
        1.0 / (1.0 + z)
    } else {
        let z = x.exp();
        z / (1.0 + z)
    }
}

fn find_header_end(bytes: &[u8]) -> Result<(usize, usize), &'static str> {
    let limit = bytes.len().min(MAX_HEADER_BYTES);
    let slice = &bytes[..limit];
    let marker = b"end_header";
    let mut pos = 0;
    while pos + marker.len() <= slice.len() {
        if let Some(rel) = slice[pos..].windows(marker.len()).position(|w| w == marker) {
            let start = pos + rel;
            let at_line_start = start == 0 || slice[start - 1] == b'\n';
            let after = start + marker.len();
            if at_line_start {
                if after < slice.len() && slice[after] == b'\n' {
                    return Ok((start, after + 1));
                }
                if after + 1 < slice.len() && slice[after] == b'\r' && slice[after + 1] == b'\n' {
                    return Ok((start, after + 2));
                }
                if after == slice.len() {
                    return Ok((start, after));
                }
            }
            pos = start + 1;
        } else {
            break;
        }
    }
    Err("unterminated ply header")
}

/// Parses an ASCII or binary little-endian 3DGS `.ply` byte slice with strict bounds.
pub(crate) fn parse_ply_bytes(bytes: &[u8], max_splats: usize) -> Result<SplatCloud, &'static str> {
    if bytes.len() > MAX_PLY_BYTES {
        return Err("ply byte size exceeds safety limit");
    }
    let (header_end, body_start) = find_header_end(bytes)?;
    let header_str =
        core::str::from_utf8(&bytes[..header_end]).map_err(|_| "ply header is not valid utf-8")?;
    let mut lines = header_str.lines();
    if lines.next().map(str::trim) != Some("ply") {
        return Err("missing ply header");
    }

    let mut format: Option<PlyFormat> = None;
    let mut vertex_count = 0usize;
    let mut in_vertex_element = false;
    let mut vertex_props: Vec<Property> = Vec::new();
    let mut stride = 0usize;

    for raw in lines {
        let line = raw.trim();
        if line.is_empty() || line.starts_with("comment ") || line.starts_with("obj_info ") {
            continue;
        }
        if let Some(rest) = line.strip_prefix("format ") {
            let mut parts = rest.split_whitespace();
            format = match parts.next() {
                Some("ascii") => Some(PlyFormat::Ascii),
                Some("binary_little_endian") => Some(PlyFormat::BinaryLittleEndian),
                Some(_) => return Err("unsupported ply format"),
                None => return Err("malformed ply format line"),
            };
        } else if let Some(rest) = line.strip_prefix("element ") {
            let mut parts = rest.split_whitespace();
            let elem_name = parts.next().ok_or("malformed element declaration")?;
            let count_str = parts.next().ok_or("missing element count")?;
            if elem_name == "vertex" {
                vertex_count = count_str.parse().map_err(|_| "invalid vertex count")?;
                in_vertex_element = true;
            } else {
                in_vertex_element = false;
            }
        } else if let Some(rest) = line.strip_prefix("property ") {
            if !in_vertex_element {
                continue;
            }
            if vertex_props.len() >= MAX_PROPERTIES {
                return Err("ply property count exceeds safety limit");
            }
            let mut parts = rest.split_whitespace();
            let ty_name = parts.next().ok_or("missing property type")?;
            if ty_name == "list" {
                return Err("list properties are not supported on vertex element");
            }
            let prop_name = parts.next().ok_or("missing property name")?;
            let ty = PropType::from_name(ty_name).ok_or("unsupported ply property type")?;
            let offset = stride;
            stride = stride
                .checked_add(ty.byte_size())
                .ok_or("ply stride overflow")?;
            vertex_props.push(Property {
                name: prop_name.to_string(),
                ty,
                offset,
            });
        }
    }

    let format = format.unwrap_or(PlyFormat::Ascii);
    if vertex_count > max_splats {
        return Err("ply vertex count exceeds safety limit");
    }

    match format {
        PlyFormat::BinaryLittleEndian => {
            parse_binary_body(&bytes[body_start..], vertex_count, &vertex_props, stride)
        }
        PlyFormat::Ascii => {
            let body = core::str::from_utf8(&bytes[body_start..])
                .map_err(|_| "ascii ply body is not valid utf-8")?;
            parse_ascii_body(body, vertex_count, &vertex_props)
        }
    }
}

fn parse_binary_body(
    body: &[u8],
    vertex_count: usize,
    props: &[Property],
    stride: usize,
) -> Result<SplatCloud, &'static str> {
    if stride == 0 && vertex_count > 0 {
        return Err("binary ply vertex element has no properties");
    }
    let expected = vertex_count
        .checked_mul(stride)
        .ok_or("binary ply payload size overflow")?;
    if body.len() < expected {
        return Err("truncated binary ply payload");
    }
    let schema = VertexSchema::from_properties(props);
    let ix = schema.idx_x.ok_or("missing x property")?;
    let iy = schema.idx_y.ok_or("missing y property")?;
    let iz = schema.idx_z.ok_or("missing z property")?;
    let is_3dgs = schema.is_3dgs();
    let sh_degree = schema.sh_degree();
    let per_ch = match sh_degree {
        3 => 15,
        2 => 8,
        1 => 3,
        _ => 0,
    };

    let read = |row: &[u8], idx: usize| -> f32 {
        let p = &props[idx];
        p.ty.read_le_f32(&row[p.offset..p.offset + p.ty.byte_size()])
    };

    let mut splats = Vec::with_capacity(vertex_count.min(4096));
    let mut sh_rest: Option<Vec<[[f32; 3]; 15]>> = if per_ch > 0 {
        Some(Vec::with_capacity(vertex_count.min(4096)))
    } else {
        None
    };

    for i in 0..vertex_count {
        let row = &body[i * stride..(i + 1) * stride];
        let pos = Vec3::new(read(row, ix), read(row, iy), read(row, iz));
        if !pos.is_finite() {
            continue;
        }
        let color = if let (Some(d0), Some(d1), Some(d2)) =
            (schema.idx_dc[0], schema.idx_dc[1], schema.idx_dc[2])
        {
            [
                (0.5 + SH_C0 * read(row, d0)).max(0.0),
                (0.5 + SH_C0 * read(row, d1)).max(0.0),
                (0.5 + SH_C0 * read(row, d2)).max(0.0),
            ]
        } else if let (Some(ir), Some(ig), Some(ib)) = (schema.idx_r, schema.idx_g, schema.idx_b) {
            let r = read(row, ir);
            let g = read(row, ig);
            let b = read(row, ib);
            let s = if r > 1.0 || g > 1.0 || b > 1.0 {
                1.0 / 255.0
            } else {
                1.0
            };
            [r * s, g * s, b * s]
        } else {
            [0.85, 0.55, 0.22]
        };

        let opacity = if let Some(io) = schema.idx_opacity {
            let raw = read(row, io);
            if is_3dgs {
                sigmoid(raw)
            } else {
                raw.clamp(0.0, 1.0)
            }
        } else {
            0.9
        };

        let scale = if let (Some(s0), Some(s1), Some(s2)) = (
            schema.idx_scale[0],
            schema.idx_scale[1],
            schema.idx_scale[2],
        ) {
            Vec3::new(
                read(row, s0).exp().clamp(1e-5, 1e3),
                read(row, s1).exp().clamp(1e-5, 1e3),
                read(row, s2).exp().clamp(1e-5, 1e3),
            )
        } else {
            Vec3::new(0.04, 0.04, 0.04)
        };

        let rotation = if let (Some(r0), Some(r1), Some(r2), Some(r3)) = (
            schema.idx_rot[0],
            schema.idx_rot[1],
            schema.idx_rot[2],
            schema.idx_rot[3],
        ) {
            // Standard 3DGS PLY stores quaternions scalar-first: (w, x, y, z).
            Quat::new(read(row, r0), read(row, r1), read(row, r2), read(row, r3))
                .try_normalize()
                .unwrap_or(Quat::IDENTITY)
        } else {
            Quat::IDENTITY
        };

        if !(scale.is_finite() && opacity.is_finite() && color.iter().all(|c| c.is_finite())) {
            continue;
        }

        if let Some(rest_buf) = &mut sh_rest {
            let mut coeffs = [[0.0_f32; 3]; 15];
            for &(ri, pi) in &schema.idx_rest {
                let ch = ri / per_ch;
                let k = ri % per_ch;
                if ch < 3 && k < 15 {
                    let v = read(row, pi);
                    if v.is_finite() {
                        coeffs[k][ch] = v;
                    }
                }
            }
            rest_buf.push(coeffs);
        }

        splats.push(GaussianSplat {
            position: pos,
            scale,
            rotation,
            opacity,
            color,
        });
    }

    if let Some(rest) = sh_rest {
        Ok(SplatCloud::from_splats_with_sh(splats, sh_degree, rest))
    } else {
        Ok(SplatCloud::from_splats(splats))
    }
}

fn parse_ascii_body(
    body: &str,
    vertex_count: usize,
    props: &[Property],
) -> Result<SplatCloud, &'static str> {
    let schema = VertexSchema::from_properties(props);
    let has_named = props.len() >= 3
        && schema.idx_x.is_some()
        && schema.idx_y.is_some()
        && schema.idx_z.is_some();
    let is_3dgs = has_named && schema.is_3dgs();
    let sh_degree = if has_named { schema.sh_degree() } else { 0 };
    let per_ch = match sh_degree {
        3 => 15,
        2 => 8,
        1 => 3,
        _ => 0,
    };

    let mut splats = Vec::with_capacity(vertex_count.min(4096));
    let mut sh_rest: Option<Vec<[[f32; 3]; 15]>> = if per_ch > 0 {
        Some(Vec::with_capacity(vertex_count.min(4096)))
    } else {
        None
    };

    for line in body.lines().take(vertex_count) {
        let cols: Vec<f32> = line
            .split_whitespace()
            .filter_map(|t| t.parse::<f32>().ok())
            .collect();
        if has_named {
            let (Some(ix), Some(iy), Some(iz)) = (schema.idx_x, schema.idx_y, schema.idx_z) else {
                continue;
            };
            if cols.len() <= ix.max(iy).max(iz) {
                continue;
            }
            let pos = Vec3::new(cols[ix], cols[iy], cols[iz]);
            if !pos.is_finite() {
                continue;
            }
            let color = if let (Some(d0), Some(d1), Some(d2)) =
                (schema.idx_dc[0], schema.idx_dc[1], schema.idx_dc[2])
            {
                if cols.len() > d0.max(d1).max(d2) {
                    [
                        (0.5 + SH_C0 * cols[d0]).max(0.0),
                        (0.5 + SH_C0 * cols[d1]).max(0.0),
                        (0.5 + SH_C0 * cols[d2]).max(0.0),
                    ]
                } else {
                    [0.85, 0.55, 0.22]
                }
            } else if let (Some(ir), Some(ig), Some(ib)) =
                (schema.idx_r, schema.idx_g, schema.idx_b)
            {
                if cols.len() > ir.max(ig).max(ib) {
                    let s = if cols[ir] > 1.0 || cols[ig] > 1.0 || cols[ib] > 1.0 {
                        1.0 / 255.0
                    } else {
                        1.0
                    };
                    [cols[ir] * s, cols[ig] * s, cols[ib] * s]
                } else {
                    [0.85, 0.55, 0.22]
                }
            } else {
                [0.85, 0.55, 0.22]
            };
            let opacity = schema
                .idx_opacity
                .and_then(|io| cols.get(io).copied())
                .map_or(0.9, |raw| {
                    if is_3dgs {
                        sigmoid(raw)
                    } else {
                        raw.clamp(0.0, 1.0)
                    }
                });
            let scale = if let (Some(s0), Some(s1), Some(s2)) = (
                schema.idx_scale[0],
                schema.idx_scale[1],
                schema.idx_scale[2],
            ) {
                if cols.len() > s0.max(s1).max(s2) {
                    Vec3::new(
                        cols[s0].exp().clamp(1e-5, 1e3),
                        cols[s1].exp().clamp(1e-5, 1e3),
                        cols[s2].exp().clamp(1e-5, 1e3),
                    )
                } else {
                    Vec3::new(0.04, 0.04, 0.04)
                }
            } else {
                Vec3::new(0.04, 0.04, 0.04)
            };
            let rotation = if let (Some(r0), Some(r1), Some(r2), Some(r3)) = (
                schema.idx_rot[0],
                schema.idx_rot[1],
                schema.idx_rot[2],
                schema.idx_rot[3],
            ) {
                if cols.len() > r0.max(r1).max(r2).max(r3) {
                    Quat::new(cols[r0], cols[r1], cols[r2], cols[r3])
                        .try_normalize()
                        .unwrap_or(Quat::IDENTITY)
                } else {
                    Quat::IDENTITY
                }
            } else {
                Quat::IDENTITY
            };

            if !(scale.is_finite() && opacity.is_finite() && color.iter().all(|c| c.is_finite())) {
                continue;
            }
            if let Some(rest_buf) = &mut sh_rest {
                let mut coeffs = [[0.0_f32; 3]; 15];
                for &(ri, pi) in &schema.idx_rest {
                    if let Some(&v) = cols.get(pi)
                        && v.is_finite()
                    {
                        let ch = ri / per_ch;
                        let k = ri % per_ch;
                        if ch < 3 && k < 15 {
                            coeffs[k][ch] = v;
                        }
                    }
                }
                rest_buf.push(coeffs);
            }
            splats.push(GaussianSplat {
                position: pos,
                scale,
                rotation,
                opacity,
                color,
            });
        } else {
            // Simple positional fallback: `x y z [r g b] [opacity] [scale]`
            if cols.len() < 3 {
                continue;
            }
            let color = if cols.len() >= 6 {
                let s = if cols[3] > 1.0 || cols[4] > 1.0 || cols[5] > 1.0 {
                    1.0 / 255.0
                } else {
                    1.0
                };
                [cols[3] * s, cols[4] * s, cols[5] * s]
            } else {
                [0.85, 0.55, 0.22]
            };
            let opacity = cols.get(6).copied().unwrap_or(0.9).clamp(0.0, 1.0);
            let sc = cols.get(7).copied().unwrap_or(0.04).max(1e-4);
            splats.push(GaussianSplat {
                position: Vec3::new(cols[0], cols[1], cols[2]),
                scale: Vec3::new(sc, sc, sc),
                rotation: Quat::IDENTITY,
                opacity,
                color,
            });
        }
    }

    if let Some(rest) = sh_rest {
        Ok(SplatCloud::from_splats_with_sh(splats, sh_degree, rest))
    } else {
        Ok(SplatCloud::from_splats(splats))
    }
}
