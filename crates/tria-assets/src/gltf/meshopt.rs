//! Pure-Rust, zero-`unsafe` decoder for `EXT_meshopt_compression` (`meshoptimizer` wire format).
//!
//! Supports:
//! - Modes: `ATTRIBUTES` (vertex codec v0/v1), `TRIANGLES` (index codec v0/v1),
//!   and `INDICES` (index sequence codec v0/v1).
//! - Filters: `NONE`, `OCTAHEDRAL` (4/8-byte stride), `QUATERNION` (8-byte stride),
//!   `EXPONENTIAL` (stride multiple of 4), and `COLOR` (4/8-byte stride).
//!
//! Every slice access is bounds-checked and rejects malformed, truncated, or
//! trailing-garbage inputs deterministically.

use crate::{AssetError, Result};

const K_VERTEX_HEADER: u8 = 0xa0;
const K_INDEX_HEADER: u8 = 0xe0;
const K_SEQUENCE_HEADER: u8 = 0xd0;
const K_DECODE_VERTEX_VERSION: u8 = 1;
const K_DECODE_INDEX_VERSION: u8 = 1;

const K_VERTEX_BLOCK_SIZE_BYTES: usize = 8192;
const K_VERTEX_BLOCK_MAX_SIZE: usize = 256;
const K_BYTE_GROUP_SIZE: usize = 16;
const K_BYTE_GROUP_DECODE_LIMIT: usize = 24;
const K_TAIL_MIN_SIZE_V0: usize = 32;
const K_TAIL_MIN_SIZE_V1: usize = 24;

const K_BITS_V0: [u8; 4] = [0, 2, 4, 8];
const K_BITS_V1: [u8; 5] = [0, 1, 2, 4, 8];

/// `EXT_meshopt_compression` buffer decoding mode.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Mode {
    Attributes,
    Triangles,
    Indices,
}

impl Mode {
    pub fn parse(value: &str) -> Result<Self> {
        match value {
            "ATTRIBUTES" => Ok(Self::Attributes),
            "TRIANGLES" => Ok(Self::Triangles),
            "INDICES" => Ok(Self::Indices),
            _ => Err(AssetError::Invalid("meshopt mode")),
        }
    }
}

/// Optional post-decode attribute filter for `EXT_meshopt_compression`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) enum Filter {
    #[default]
    None,
    Octahedral,
    Quaternion,
    Exponential,
    Color,
}

impl Filter {
    pub fn parse(value: Option<&str>) -> Result<Self> {
        match value.unwrap_or("NONE") {
            "NONE" => Ok(Self::None),
            "OCTAHEDRAL" => Ok(Self::Octahedral),
            "QUATERNION" => Ok(Self::Quaternion),
            "EXPONENTIAL" => Ok(Self::Exponential),
            "COLOR" => Ok(Self::Color),
            _ => Err(AssetError::Invalid("meshopt filter")),
        }
    }
}

/// Decodes one `EXT_meshopt_compression` stream into a newly allocated buffer
/// of length `count * stride` bytes.
pub(super) fn decode_buffer(
    src: &[u8],
    count: usize,
    stride: usize,
    mode: Mode,
    filter: Filter,
) -> Result<Vec<u8>> {
    let total = count
        .checked_mul(stride)
        .ok_or(AssetError::Limit("meshopt output size overflow"))?;
    let mut dst = Vec::new();
    dst.try_reserve_exact(total)
        .map_err(|_| AssetError::Limit("meshopt output allocation"))?;
    dst.resize(total, 0);

    match mode {
        Mode::Attributes => {
            decode_vertex_buffer(&mut dst, count, stride, src)?;
            apply_filter(&mut dst, count, stride, filter)?;
        }
        Mode::Triangles => {
            if filter != Filter::None {
                return Err(AssetError::Invalid("meshopt filter on TRIANGLES buffer"));
            }
            decode_index_buffer(&mut dst, count, stride, src)?;
        }
        Mode::Indices => {
            if filter != Filter::None {
                return Err(AssetError::Invalid("meshopt filter on INDICES buffer"));
            }
            decode_index_sequence(&mut dst, count, stride, src)?;
        }
    }
    Ok(dst)
}

fn vertex_block_size(vertex_size: usize) -> usize {
    let result = (K_VERTEX_BLOCK_SIZE_BYTES / vertex_size) & !(K_BYTE_GROUP_SIZE - 1);
    result.min(K_VERTEX_BLOCK_MAX_SIZE)
}

#[inline]
fn unzigzag8(v: u8) -> u8 {
    (0u8.wrapping_sub(v & 1)) ^ (v >> 1)
}

#[inline]
fn unzigzag16(v: u16) -> u16 {
    (0u16.wrapping_sub(v & 1)) ^ (v >> 1)
}

fn reverse_bits8(byte: u8) -> u8 {
    byte.reverse_bits()
}

fn decode_bytes_group(src: &[u8], mut pos: usize, dst: &mut [u8], bits: u8) -> Result<usize> {
    match bits {
        0 => {
            dst[..K_BYTE_GROUP_SIZE].fill(0);
            Ok(pos)
        }
        1 => {
            let mut var_pos = pos + 2;
            let mut out = 0;
            for _ in 0..2 {
                let mut byte = reverse_bits8(
                    *src.get(pos)
                        .ok_or(AssetError::Decode("truncated meshopt 1-bit group".into()))?,
                );
                pos += 1;
                for _ in 0..8 {
                    let enc = byte >> 7;
                    byte <<= 1;
                    let val = if enc == 1 {
                        let v = *src.get(var_pos).ok_or_else(|| {
                            AssetError::Decode("truncated meshopt 1-bit escape".into())
                        })?;
                        var_pos += 1;
                        v
                    } else {
                        enc
                    };
                    dst[out] = val;
                    out += 1;
                }
            }
            Ok(var_pos)
        }
        2 => {
            let mut var_pos = pos + 4;
            let mut out = 0;
            for _ in 0..4 {
                let mut byte = *src
                    .get(pos)
                    .ok_or_else(|| AssetError::Decode("truncated meshopt 2-bit group".into()))?;
                pos += 1;
                for _ in 0..4 {
                    let enc = byte >> 6;
                    byte <<= 2;
                    let val = if enc == 3 {
                        let v = *src.get(var_pos).ok_or_else(|| {
                            AssetError::Decode("truncated meshopt 2-bit escape".into())
                        })?;
                        var_pos += 1;
                        v
                    } else {
                        enc
                    };
                    dst[out] = val;
                    out += 1;
                }
            }
            Ok(var_pos)
        }
        4 => {
            let mut var_pos = pos + 8;
            let mut out = 0;
            for _ in 0..8 {
                let mut byte = *src
                    .get(pos)
                    .ok_or_else(|| AssetError::Decode("truncated meshopt 4-bit group".into()))?;
                pos += 1;
                for _ in 0..2 {
                    let enc = byte >> 4;
                    byte <<= 4;
                    let val = if enc == 15 {
                        let v = *src.get(var_pos).ok_or_else(|| {
                            AssetError::Decode("truncated meshopt 4-bit escape".into())
                        })?;
                        var_pos += 1;
                        v
                    } else {
                        enc
                    };
                    dst[out] = val;
                    out += 1;
                }
            }
            Ok(var_pos)
        }
        8 => {
            let end = pos + K_BYTE_GROUP_SIZE;
            let slice = src
                .get(pos..end)
                .ok_or_else(|| AssetError::Decode("truncated meshopt 8-bit group".into()))?;
            dst[..K_BYTE_GROUP_SIZE].copy_from_slice(slice);
            Ok(end)
        }
        _ => Err(AssetError::Decode("invalid meshopt bit width".into())),
    }
}

fn decode_bytes(
    src: &[u8],
    mut pos: usize,
    dst: &mut [u8],
    aligned_count: usize,
    bits: &[u8],
) -> Result<usize> {
    let header_size = (aligned_count / K_BYTE_GROUP_SIZE).div_ceil(4);
    let header_end = pos
        .checked_add(header_size)
        .filter(|&e| e <= src.len())
        .ok_or_else(|| AssetError::Decode("truncated meshopt byte header".into()))?;
    let header = &src[pos..header_end];
    pos = header_end;

    for i in (0..aligned_count).step_by(K_BYTE_GROUP_SIZE) {
        if src.len() - pos < K_BYTE_GROUP_DECODE_LIMIT {
            return Err(AssetError::Decode(
                "truncated meshopt vertex byte group".into(),
            ));
        }
        let header_offset = i / K_BYTE_GROUP_SIZE;
        let bitsk = ((header[header_offset / 4] >> ((header_offset % 4) * 2)) & 3) as usize;
        let bit_width = *bits
            .get(bitsk)
            .ok_or_else(|| AssetError::Decode("invalid meshopt bits table index".into()))?;
        pos = decode_bytes_group(src, pos, &mut dst[i..i + K_BYTE_GROUP_SIZE], bit_width)?;
    }
    Ok(pos)
}

fn decode_deltas_u8(
    buffer: &[u8],
    dst: &mut [u8],
    vertex_count: usize,
    vertex_size: usize,
    last: &[u8],
    k: usize,
) {
    for sub in 0..4 {
        let mut p = last[k + sub];
        let src = &buffer[sub * vertex_count..];
        let mut out = k + sub;
        for &raw in src.iter().take(vertex_count) {
            let v = unzigzag8(raw).wrapping_add(p);
            dst[out] = v;
            p = v;
            out += vertex_size;
        }
    }
}

fn decode_deltas_u16(
    buffer: &[u8],
    dst: &mut [u8],
    vertex_count: usize,
    vertex_size: usize,
    last: &[u8],
    k: usize,
) {
    for sub in (0..4).step_by(2) {
        let mut p = u16::from_le_bytes([last[k + sub], last[k + sub + 1]]);
        let lo_src = &buffer[sub * vertex_count..];
        let hi_src = &buffer[(sub + 1) * vertex_count..];
        let mut out = k + sub;
        for i in 0..vertex_count {
            let d = u16::from_le_bytes([lo_src[i], hi_src[i]]);
            let v = unzigzag16(d).wrapping_add(p);
            let bytes = v.to_le_bytes();
            dst[out] = bytes[0];
            dst[out + 1] = bytes[1];
            p = v;
            out += vertex_size;
        }
    }
}

fn decode_deltas_xor_u32(
    buffer: &[u8],
    dst: &mut [u8],
    vertex_count: usize,
    vertex_size: usize,
    last: &[u8],
    k: usize,
    rot: u32,
) {
    let mut p = u32::from_le_bytes([last[k], last[k + 1], last[k + 2], last[k + 3]]);
    let mut out = k;
    for i in 0..vertex_count {
        let d = u32::from_le_bytes([
            buffer[i],
            buffer[i + vertex_count],
            buffer[i + vertex_count * 2],
            buffer[i + vertex_count * 3],
        ]);
        let v = d.rotate_left(rot) ^ p;
        dst[out..out + 4].copy_from_slice(&v.to_le_bytes());
        p = v;
        out += vertex_size;
    }
}

fn decode_vertex_buffer(
    dst: &mut [u8],
    vertex_count: usize,
    vertex_size: usize,
    src: &[u8],
) -> Result<()> {
    if vertex_size == 0 || vertex_size > 256 || !vertex_size.is_multiple_of(4) {
        return Err(AssetError::Invalid("meshopt vertex stride"));
    }
    let header = *src
        .first()
        .ok_or_else(|| AssetError::Decode("empty meshopt vertex stream".into()))?;
    if (header & 0xf0) != K_VERTEX_HEADER {
        return Err(AssetError::Decode("invalid meshopt vertex header".into()));
    }
    let version = header & 0x0f;
    if version > K_DECODE_VERTEX_VERSION {
        return Err(AssetError::Unsupported(format!(
            "meshopt vertex codec version {version}"
        )));
    }

    let mut pos = 1usize;
    let tail_size = vertex_size + if version == 0 { 0 } else { vertex_size / 4 };
    let tail_min = if version == 0 {
        K_TAIL_MIN_SIZE_V0
    } else {
        K_TAIL_MIN_SIZE_V1
    };
    let tail_pad = tail_size.max(tail_min);
    if src.len() - pos < tail_pad {
        return Err(AssetError::Decode("truncated meshopt vertex tail".into()));
    }

    let tail_start = src.len() - tail_size;
    let mut last_vertex = [0u8; 256];
    last_vertex[..vertex_size].copy_from_slice(&src[tail_start..tail_start + vertex_size]);
    let channels = if version == 0 {
        &[][..]
    } else {
        &src[tail_start + vertex_size..]
    };

    let block_cap = vertex_block_size(vertex_size);
    let mut scratch = [0u8; K_VERTEX_BLOCK_MAX_SIZE * 4];
    let mut offset = 0usize;

    while offset < vertex_count {
        let block_count = (vertex_count - offset).min(block_cap);
        let aligned = (block_count + K_BYTE_GROUP_SIZE - 1) & !(K_BYTE_GROUP_SIZE - 1);
        let out_slice = &mut dst[offset * vertex_size..(offset + block_count) * vertex_size];

        let control_size = if version == 0 { 0 } else { vertex_size / 4 };
        let ctrl_end = pos
            .checked_add(control_size)
            .filter(|&e| e <= src.len())
            .ok_or_else(|| AssetError::Decode("truncated meshopt control bytes".into()))?;
        let control = &src[pos..ctrl_end];
        pos = ctrl_end;

        for k in (0..vertex_size).step_by(4) {
            let ctrl_byte = if version == 0 { 0 } else { control[k / 4] };
            for j in 0..4 {
                let ctrl = ((ctrl_byte >> (j * 2)) & 3) as usize;
                let dst_start = j * block_count;
                match ctrl {
                    3 => {
                        let end = pos
                            .checked_add(block_count)
                            .filter(|&e| e <= src.len())
                            .ok_or_else(|| {
                                AssetError::Decode("truncated meshopt literal channel".into())
                            })?;
                        scratch[dst_start..dst_start + block_count].copy_from_slice(&src[pos..end]);
                        pos = end;
                    }
                    2 => {
                        scratch[dst_start..dst_start + block_count].fill(0);
                    }
                    _ => {
                        let bits = if version == 0 {
                            &K_BITS_V0[..]
                        } else {
                            &K_BITS_V1[ctrl..]
                        };
                        pos = decode_bytes(src, pos, &mut scratch[dst_start..], aligned, bits)?;
                    }
                }
            }

            let channel = if version == 0 { 0 } else { channels[k / 4] };
            match channel & 3 {
                0 => decode_deltas_u8(
                    &scratch,
                    out_slice,
                    block_count,
                    vertex_size,
                    &last_vertex,
                    k,
                ),
                1 => decode_deltas_u16(
                    &scratch,
                    out_slice,
                    block_count,
                    vertex_size,
                    &last_vertex,
                    k,
                ),
                2 => {
                    let rot = (32u32.wrapping_sub(u32::from(channel >> 4))) & 31;
                    decode_deltas_xor_u32(
                        &scratch,
                        out_slice,
                        block_count,
                        vertex_size,
                        &last_vertex,
                        k,
                        rot,
                    );
                }
                _ => {
                    return Err(AssetError::Decode(
                        "invalid meshopt channel encoding".into(),
                    ));
                }
            }
        }

        let last_src = (block_count - 1) * vertex_size;
        last_vertex[..vertex_size].copy_from_slice(&out_slice[last_src..last_src + vertex_size]);
        offset += block_count;
    }

    if src.len() - pos != tail_pad {
        return Err(AssetError::Decode(
            "meshopt vertex stream trailing or short bytes".into(),
        ));
    }
    Ok(())
}

fn decode_vbyte(src: &[u8], pos: &mut usize) -> Result<u32> {
    let lead = *src
        .get(*pos)
        .ok_or_else(|| AssetError::Decode("truncated meshopt vbyte".into()))?;
    *pos += 1;
    if lead < 128 {
        return Ok(u32::from(lead));
    }
    let mut result = u32::from(lead & 127);
    let mut shift = 7u32;
    for _ in 0..4 {
        let group = *src
            .get(*pos)
            .ok_or_else(|| AssetError::Decode("truncated meshopt vbyte tail".into()))?;
        *pos += 1;
        result |= u32::from(group & 127) << shift;
        shift += 7;
        if group < 128 {
            break;
        }
    }
    Ok(result)
}

fn decode_index(src: &[u8], pos: &mut usize, last: u32) -> Result<u32> {
    let v = decode_vbyte(src, pos)?;
    let d = (v >> 1) ^ 0u32.wrapping_sub(v & 1);
    Ok(last.wrapping_add(d))
}

fn write_index(dst: &mut [u8], stride: usize, idx: usize, value: u32) {
    if stride == 2 {
        let off = idx * 2;
        dst[off..off + 2].copy_from_slice(&(value as u16).to_le_bytes());
    } else {
        let off = idx * 4;
        dst[off..off + 4].copy_from_slice(&value.to_le_bytes());
    }
}

fn push_edge_fifo(fifo: &mut [[u32; 2]; 16], a: u32, b: u32, offset: &mut usize) {
    fifo[*offset] = [a, b];
    *offset = (*offset + 1) & 15;
}

fn push_vertex_fifo(fifo: &mut [u32; 16], v: u32, offset: &mut usize, cond: bool) {
    fifo[*offset] = v;
    if cond {
        *offset = (*offset + 1) & 15;
    }
}

fn decode_index_buffer(
    dst: &mut [u8],
    index_count: usize,
    index_size: usize,
    src: &[u8],
) -> Result<()> {
    if !index_count.is_multiple_of(3) || !matches!(index_size, 2 | 4) {
        return Err(AssetError::Invalid("meshopt index count or stride"));
    }
    let tri_count = index_count / 3;
    let min_len = 1usize
        .checked_add(tri_count)
        .and_then(|n| n.checked_add(16))
        .ok_or(AssetError::Limit("meshopt index length overflow"))?;
    if src.len() < min_len {
        return Err(AssetError::Decode("truncated meshopt index buffer".into()));
    }
    let header = src[0];
    if (header & 0xf0) != K_INDEX_HEADER {
        return Err(AssetError::Decode("invalid meshopt index header".into()));
    }
    let version = header & 0x0f;
    if version > K_DECODE_INDEX_VERSION {
        return Err(AssetError::Unsupported(format!(
            "meshopt index codec version {version}"
        )));
    }

    let mut edge_fifo = [[u32::MAX; 2]; 16];
    let mut vertex_fifo = [u32::MAX; 16];
    let mut edge_off = 0usize;
    let mut vert_off = 0usize;
    let mut next = 0u32;
    let mut last = 0u32;
    let fec_max = if version >= 1 { 13u8 } else { 15u8 };

    let code_end = 1 + tri_count;
    let mut data_pos = code_end;
    let data_safe_end = src.len() - 16;
    let codeaux_table = &src[data_safe_end..];

    for tri in 0..tri_count {
        let codetri = src[1 + tri];
        let out_base = tri * 3;
        if codetri < 0xf0 {
            let fe = (codetri >> 4) as usize;
            let [a, b] = edge_fifo[edge_off.wrapping_sub(1 + fe) & 15];
            let fec = codetri & 15;
            let c = if fec < fec_max {
                let cf = vertex_fifo[vert_off.wrapping_sub(1 + usize::from(fec)) & 15];
                let is_next = fec == 0;
                let c_val = if is_next { next } else { cf };
                if is_next {
                    next = next.wrapping_add(1);
                }
                push_vertex_fifo(&mut vertex_fifo, c_val, &mut vert_off, is_next);
                c_val
            } else {
                if data_pos > data_safe_end {
                    return Err(AssetError::Decode("truncated meshopt index data".into()));
                }
                let c_val = if fec != 15 {
                    let delta = i32::from(fec) * 2 - 27;
                    last.wrapping_add(delta as u32)
                } else {
                    decode_index(src, &mut data_pos, last)?
                };
                last = c_val;
                push_vertex_fifo(&mut vertex_fifo, c_val, &mut vert_off, true);
                c_val
            };
            push_edge_fifo(&mut edge_fifo, c, b, &mut edge_off);
            push_edge_fifo(&mut edge_fifo, a, c, &mut edge_off);
            write_index(dst, index_size, out_base, a);
            write_index(dst, index_size, out_base + 1, b);
            write_index(dst, index_size, out_base + 2, c);
        } else if codetri < 0xfe {
            let codeaux = codeaux_table[(codetri & 15) as usize];
            let feb = codeaux >> 4;
            let fec = codeaux & 15;
            let a = next;
            next = next.wrapping_add(1);
            let bf = vertex_fifo[vert_off.wrapping_sub(usize::from(feb)) & 15];
            let feb0 = feb == 0;
            let b = if feb0 { next } else { bf };
            if feb0 {
                next = next.wrapping_add(1);
            }
            let cf = vertex_fifo[vert_off.wrapping_sub(usize::from(fec)) & 15];
            let fec0 = fec == 0;
            let c = if fec0 { next } else { cf };
            if fec0 {
                next = next.wrapping_add(1);
            }
            write_index(dst, index_size, out_base, a);
            write_index(dst, index_size, out_base + 1, b);
            write_index(dst, index_size, out_base + 2, c);
            push_vertex_fifo(&mut vertex_fifo, a, &mut vert_off, true);
            push_vertex_fifo(&mut vertex_fifo, b, &mut vert_off, feb0);
            push_vertex_fifo(&mut vertex_fifo, c, &mut vert_off, fec0);
            push_edge_fifo(&mut edge_fifo, b, a, &mut edge_off);
            push_edge_fifo(&mut edge_fifo, c, b, &mut edge_off);
            push_edge_fifo(&mut edge_fifo, a, c, &mut edge_off);
        } else {
            if data_pos > data_safe_end {
                return Err(AssetError::Decode("truncated meshopt slow codeaux".into()));
            }
            let codeaux = src[data_pos];
            data_pos += 1;
            let fea = if codetri == 0xfe { 0 } else { 15 };
            let feb = codeaux >> 4;
            let fec = codeaux & 15;
            if codeaux == 0 {
                next = 0;
            }
            let mut a = if fea == 0 {
                let v = next;
                next = next.wrapping_add(1);
                v
            } else {
                0
            };
            let mut b = if feb == 0 {
                let v = next;
                next = next.wrapping_add(1);
                v
            } else {
                vertex_fifo[vert_off.wrapping_sub(usize::from(feb)) & 15]
            };
            let mut c = if fec == 0 {
                let v = next;
                next = next.wrapping_add(1);
                v
            } else {
                vertex_fifo[vert_off.wrapping_sub(usize::from(fec)) & 15]
            };
            if fea == 15 {
                a = decode_index(src, &mut data_pos, last)?;
                last = a;
            }
            if feb == 15 {
                b = decode_index(src, &mut data_pos, last)?;
                last = b;
            }
            if fec == 15 {
                c = decode_index(src, &mut data_pos, last)?;
                last = c;
            }
            write_index(dst, index_size, out_base, a);
            write_index(dst, index_size, out_base + 1, b);
            write_index(dst, index_size, out_base + 2, c);
            push_vertex_fifo(&mut vertex_fifo, a, &mut vert_off, true);
            push_vertex_fifo(&mut vertex_fifo, b, &mut vert_off, feb == 0 || feb == 15);
            push_vertex_fifo(&mut vertex_fifo, c, &mut vert_off, fec == 0 || fec == 15);
            push_edge_fifo(&mut edge_fifo, b, a, &mut edge_off);
            push_edge_fifo(&mut edge_fifo, c, b, &mut edge_off);
            push_edge_fifo(&mut edge_fifo, a, c, &mut edge_off);
        }
    }

    if data_pos != data_safe_end {
        return Err(AssetError::Decode(
            "meshopt index stream trailing or short bytes".into(),
        ));
    }
    Ok(())
}

fn decode_index_sequence(
    dst: &mut [u8],
    index_count: usize,
    index_size: usize,
    src: &[u8],
) -> Result<()> {
    if !matches!(index_size, 2 | 4) {
        return Err(AssetError::Invalid("meshopt sequence stride"));
    }
    let min_len = 1usize
        .checked_add(index_count)
        .and_then(|n| n.checked_add(4))
        .ok_or(AssetError::Limit("meshopt sequence length overflow"))?;
    if src.len() < min_len {
        return Err(AssetError::Decode(
            "truncated meshopt index sequence".into(),
        ));
    }
    let header = src[0];
    if (header & 0xf0) != K_SEQUENCE_HEADER {
        return Err(AssetError::Decode("invalid meshopt sequence header".into()));
    }
    let version = header & 0x0f;
    if version > K_DECODE_INDEX_VERSION {
        return Err(AssetError::Unsupported(format!(
            "meshopt sequence codec version {version}"
        )));
    }
    let mut data_pos = 1usize;
    let data_safe_end = src.len() - 4;
    let mut last = [0u32; 2];
    for i in 0..index_count {
        if data_pos >= data_safe_end {
            return Err(AssetError::Decode(
                "truncated meshopt sequence payload".into(),
            ));
        }
        let mut v = decode_vbyte(src, &mut data_pos)?;
        let current = (v & 1) as usize;
        v >>= 1;
        let d = (v >> 1) ^ 0u32.wrapping_sub(v & 1);
        let index = last[current].wrapping_add(d);
        last[current] = index;
        write_index(dst, index_size, i, index);
    }
    if data_pos != data_safe_end {
        return Err(AssetError::Decode(
            "meshopt sequence trailing or short bytes".into(),
        ));
    }
    Ok(())
}

fn apply_filter(data: &mut [u8], count: usize, stride: usize, filter: Filter) -> Result<()> {
    match filter {
        Filter::None => Ok(()),
        Filter::Octahedral => match stride {
            4 => {
                decode_filter_oct_i8(data, count);
                Ok(())
            }
            8 => {
                decode_filter_oct_i16(data, count);
                Ok(())
            }
            _ => Err(AssetError::Invalid("meshopt OCTAHEDRAL stride")),
        },
        Filter::Quaternion => {
            if stride != 8 {
                return Err(AssetError::Invalid("meshopt QUATERNION stride"));
            }
            decode_filter_quat(data, count);
            Ok(())
        }
        Filter::Exponential => {
            if !stride.is_multiple_of(4) {
                return Err(AssetError::Invalid("meshopt EXPONENTIAL stride"));
            }
            decode_filter_exp(data);
            Ok(())
        }
        Filter::Color => match stride {
            4 => {
                decode_filter_color_u8(data, count);
                Ok(())
            }
            8 => {
                decode_filter_color_u16(data, count);
                Ok(())
            }
            _ => Err(AssetError::Invalid("meshopt COLOR stride")),
        },
    }
}

fn round_signed_to_i32(v: f32) -> i32 {
    (v + if v >= 0.0 { 0.5 } else { -0.5 }) as i32
}

fn decode_filter_oct_i8(data: &mut [u8], count: usize) {
    let max = 127.0_f32;
    for i in 0..count {
        let base = i * 4;
        let mut x = f32::from(data[base] as i8);
        let mut y = f32::from(data[base + 1] as i8);
        let z = f32::from(data[base + 2] as i8) - x.abs() - y.abs();
        let t = if z >= 0.0 { 0.0 } else { z };
        x += if x >= 0.0 { t } else { -t };
        y += if y >= 0.0 { t } else { -t };
        let l = (x * x + y * y + z * z).sqrt();
        let s = if l > 0.0 { max / l } else { 0.0 };
        data[base] = round_signed_to_i32(x * s) as i8 as u8;
        data[base + 1] = round_signed_to_i32(y * s) as i8 as u8;
        data[base + 2] = round_signed_to_i32(z * s) as i8 as u8;
    }
}

fn decode_filter_oct_i16(data: &mut [u8], count: usize) {
    let max = 32767.0_f32;
    for i in 0..count {
        let base = i * 8;
        let mut x = f32::from(i16::from_le_bytes([data[base], data[base + 1]]));
        let mut y = f32::from(i16::from_le_bytes([data[base + 2], data[base + 3]]));
        let z = f32::from(i16::from_le_bytes([data[base + 4], data[base + 5]])) - x.abs() - y.abs();
        let t = if z >= 0.0 { 0.0 } else { z };
        x += if x >= 0.0 { t } else { -t };
        y += if y >= 0.0 { t } else { -t };
        let l = (x * x + y * y + z * z).sqrt();
        let s = if l > 0.0 { max / l } else { 0.0 };
        let xf = round_signed_to_i32(x * s) as i16;
        let yf = round_signed_to_i32(y * s) as i16;
        let zf = round_signed_to_i32(z * s) as i16;
        data[base..base + 2].copy_from_slice(&xf.to_le_bytes());
        data[base + 2..base + 4].copy_from_slice(&yf.to_le_bytes());
        data[base + 4..base + 6].copy_from_slice(&zf.to_le_bytes());
    }
}

fn decode_filter_quat(data: &mut [u8], count: usize) {
    let scale = 32767.0_f32 / std::f32::consts::SQRT_2;
    for i in 0..count {
        let base = i * 8;
        let d0 = i16::from_le_bytes([data[base], data[base + 1]]);
        let d1 = i16::from_le_bytes([data[base + 2], data[base + 3]]);
        let d2 = i16::from_le_bytes([data[base + 4], data[base + 5]]);
        let d3 = i16::from_le_bytes([data[base + 6], data[base + 7]]);
        let sf = i32::from(d3 | 3);
        let s = sf as f32;
        let x = f32::from(d0);
        let y = f32::from(d1);
        let z = f32::from(d2);
        let ww = s * s * 2.0 - x * x - y * y - z * z;
        let w = ww.max(0.0).sqrt();
        let ss = if s != 0.0 { scale / s } else { 0.0 };
        let xf = round_signed_to_i32(x * ss) as i16;
        let yf = round_signed_to_i32(y * ss) as i16;
        let zf = round_signed_to_i32(z * ss) as i16;
        let wf = (w * ss + 0.5) as i32 as i16;
        let qc = (d3 & 3) as usize;
        let mut out = [0i16; 4];
        out[(qc + 1) & 3] = xf;
        out[(qc + 2) & 3] = yf;
        out[(qc + 3) & 3] = zf;
        out[qc] = wf;
        for (slot, val) in out.into_iter().enumerate() {
            data[base + slot * 2..base + slot * 2 + 2].copy_from_slice(&val.to_le_bytes());
        }
    }
}

fn decode_filter_exp(data: &mut [u8]) {
    for chunk in data.as_chunks_mut::<4>().0 {
        let v = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
        let m = ((v << 8) as i32) >> 8;
        let e = (v as i32) >> 24;
        let exp_bits = (e.wrapping_add(127) as u32) << 23;
        let f = f32::from_bits(exp_bits) * (m as f32);
        chunk.copy_from_slice(&f.to_bits().to_le_bytes());
    }
}

fn decode_filter_color_u8(data: &mut [u8], count: usize) {
    let max = 255.0_f32;
    for i in 0..count {
        let base = i * 4;
        let mut as_ = i32::from(data[base + 3]);
        as_ |= as_ >> 1;
        as_ |= as_ >> 2;
        as_ |= as_ >> 4;
        let y = i32::from(data[base]);
        let co = i32::from(data[base + 1] as i8);
        let cg = i32::from(data[base + 2] as i8);
        let r = y + co - cg;
        let g = y + cg;
        let b = y - co - cg;
        let raw_a = i32::from(data[base + 3]);
        let a = ((raw_a << 1) & as_) | (raw_a & 1);
        let ss = if as_ > 0 { max / as_ as f32 } else { 0.0 };
        data[base] = (r as f32 * ss + 0.5) as i32 as u8;
        data[base + 1] = (g as f32 * ss + 0.5) as i32 as u8;
        data[base + 2] = (b as f32 * ss + 0.5) as i32 as u8;
        data[base + 3] = (a as f32 * ss + 0.5) as i32 as u8;
    }
}

fn decode_filter_color_u16(data: &mut [u8], count: usize) {
    let max = 65535.0_f32;
    for i in 0..count {
        let base = i * 8;
        let d0 = u16::from_le_bytes([data[base], data[base + 1]]);
        let d1 = u16::from_le_bytes([data[base + 2], data[base + 3]]);
        let d2 = u16::from_le_bytes([data[base + 4], data[base + 5]]);
        let d3 = u16::from_le_bytes([data[base + 6], data[base + 7]]);
        let mut as_ = i32::from(d3);
        as_ |= as_ >> 1;
        as_ |= as_ >> 2;
        as_ |= as_ >> 4;
        as_ |= as_ >> 8;
        let y = i32::from(d0);
        let co = i32::from(d1 as i16);
        let cg = i32::from(d2 as i16);
        let r = y + co - cg;
        let g = y + cg;
        let b = y - co - cg;
        let raw_a = i32::from(d3);
        let a = ((raw_a << 1) & as_) | (raw_a & 1);
        let ss = if as_ > 0 { max / as_ as f32 } else { 0.0 };
        let rf = (r as f32 * ss + 0.5) as i32 as u16;
        let gf = (g as f32 * ss + 0.5) as i32 as u16;
        let bf = (b as f32 * ss + 0.5) as i32 as u16;
        let af = (a as f32 * ss + 0.5) as i32 as u16;
        data[base..base + 2].copy_from_slice(&rf.to_le_bytes());
        data[base + 2..base + 4].copy_from_slice(&gf.to_le_bytes());
        data[base + 4..base + 6].copy_from_slice(&bf.to_le_bytes());
        data[base + 6..base + 8].copy_from_slice(&af.to_le_bytes());
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sha256_hex(data: &[u8]) -> String {
        const K: [u32; 64] = [
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4,
            0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
            0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f,
            0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
            0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
            0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
            0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
            0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
            0xc67178f2,
        ];
        let mut h: [u32; 8] = [
            0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
            0x5be0cd19,
        ];
        let mut msg = data.to_vec();
        let bit_len = (data.len() as u64) * 8;
        msg.push(0x80);
        while (msg.len() % 64) != 56 {
            msg.push(0);
        }
        msg.extend_from_slice(&bit_len.to_be_bytes());
        for chunk in msg.as_chunks::<64>().0 {
            let mut w = [0u32; 64];
            for i in 0..16 {
                w[i] = u32::from_be_bytes([
                    chunk[i * 4],
                    chunk[i * 4 + 1],
                    chunk[i * 4 + 2],
                    chunk[i * 4 + 3],
                ]);
            }
            for i in 16..64 {
                let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
                let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
                w[i] = w[i - 16]
                    .wrapping_add(s0)
                    .wrapping_add(w[i - 7])
                    .wrapping_add(s1);
            }
            let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
            for i in 0..64 {
                let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
                let ch = (e & f) ^ ((!e) & g);
                let t1 = hh
                    .wrapping_add(s1)
                    .wrapping_add(ch)
                    .wrapping_add(K[i])
                    .wrapping_add(w[i]);
                let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
                let maj = (a & b) ^ (a & c) ^ (b & c);
                let t2 = s0.wrapping_add(maj);
                hh = g;
                g = f;
                f = e;
                e = d.wrapping_add(t1);
                d = c;
                c = b;
                b = a;
                a = t1.wrapping_add(t2);
            }
            for (slot, val) in h.iter_mut().zip([a, b, c, d, e, f, g, hh]) {
                *slot = slot.wrapping_add(val);
            }
        }
        h.iter().map(|v| format!("{v:08x}")).collect()
    }

    #[test]
    fn rejects_malformed_headers_strides_and_overflows() {
        assert!(decode_buffer(&[], 1, 4, Mode::Attributes, Filter::None).is_err());
        assert!(decode_buffer(&[0x90; 40], 1, 4, Mode::Attributes, Filter::None).is_err());
        assert!(decode_buffer(&[0xa2; 40], 1, 4, Mode::Attributes, Filter::None).is_err());
        assert!(decode_buffer(&[0xa0; 40], 1, 3, Mode::Attributes, Filter::None).is_err());
        assert!(decode_buffer(&[0xe1; 20], 3, 2, Mode::Triangles, Filter::Octahedral).is_err());
        assert!(decode_buffer(&[0xd1; 8], 2, 2, Mode::Indices, Filter::Quaternion).is_err());
        assert!(decode_buffer(&[0xa0; 40], usize::MAX, 4, Mode::Attributes, Filter::None).is_err());
    }

    #[test]
    fn decodes_index_sequence_and_color_filter() {
        // Sequence v1: header 0xd1, 3 indices (0, 2, 1), 4-byte zero tail.
        // Encoded deltas with last=[0,0], current=0:
        //  i=0: d=0 -> v=0 -> (0<<1)|0 = 0
        //  i=2: d=2 -> v=4 -> (4<<1)|0 = 8
        //  i=1: d=-1 -> v=1 -> (1<<1)|0 = 2
        let src = [0xd1u8, 0, 8, 2, 0, 0, 0, 0];
        let out = decode_buffer(&src, 3, 2, Mode::Indices, Filter::None).unwrap();
        let ids: Vec<u16> = out
            .as_chunks::<2>()
            .0
            .iter()
            .map(|c| u16::from_le_bytes([c[0], c[1]]))
            .collect();
        assert_eq!(ids, vec![0, 2, 1]);
        // Trailing byte rejected.
        let bad = [0xd1u8, 0, 8, 2, 0, 0, 0, 0, 0];
        assert!(decode_buffer(&bad, 3, 2, Mode::Indices, Filter::None).is_err());
    }

    #[test]
    fn matches_reference_meshopt_decoder_on_coffeemat_and_facecap() {
        let Ok(dir) = std::env::var("TRIA_MESHOPT_CORPUS_DIR") else {
            return;
        };
        let base = std::path::PathBuf::from(dir);
        if !base.join("coffeemat.glb").exists() {
            return;
        }
        let expected: &[(&str, usize, &str)] = &[
            (
                "coffeemat.glb",
                5,
                "2c4010aa954162c8938f76585d1fc88280a49b5741949c9fe782346d5deabfde",
            ),
            (
                "coffeemat.glb",
                6,
                "17023af1f150ba761e840cbde4f6d732c77846fb7f4d77b5fbcdd5eb3ace9862",
            ),
            (
                "coffeemat.glb",
                7,
                "a9f803740bd958fdd560dd17755ddc4c3091c3189a663c18cb047a05645bb389",
            ),
            (
                "coffeemat.glb",
                8,
                "9450ea0c2c5c442263a95d204d68931d83ff2643c29d73612e4a3344debedd1b",
            ),
            (
                "coffeemat.glb",
                9,
                "a493b2f3f2ae502531bee010c5808d199eda39b6c9eb0424aac20e63db21a6b0",
            ),
            (
                "coffeemat.glb",
                10,
                "ae62d51a6bd5186eb94ec602a82c77c5b940bd5c41df9a585ac7567f02022966",
            ),
            (
                "facecap.glb",
                1,
                "53ca59280e8347b3769ba3a9766d19524c43fac3211c25ec2dc38e873cee404a",
            ),
            (
                "facecap.glb",
                2,
                "c033d8fca48d506e62ded4f934247eba2cdcd2b102363b420073585642663ae5",
            ),
            (
                "facecap.glb",
                3,
                "ed711fb981228c23d6d1f5017aabf39a3f4bf76c7f7a6bbca7f8c532580d7024",
            ),
            (
                "facecap.glb",
                4,
                "6c14b9151ad4d2a3673ea83133c9670b74b7a5772d105f185699f10f0c9d6092",
            ),
            (
                "facecap.glb",
                5,
                "3d43e7153e0f10ef659bdb13bc5526718c1569124a54ad26c17a847d6f3424c0",
            ),
            (
                "facecap.glb",
                6,
                "391d893cb30b0ca392da44aa73e22e24ce7e6220b3f5ad3767e75270dcbd8b47",
            ),
            (
                "facecap.glb",
                7,
                "bd55061a1070bfc6ae1e7e9c54dcde3844d069ec2932afe61106159733a33ac7",
            ),
            // Matches zeux/meshoptimizer scalar `decodeFilterQuat` exactly (differs from WASM by 1 i16 LSB on 1/1005 samples: #348 w=32667 vs 32666).
            (
                "facecap.glb",
                9,
                "43cee7a5f6309068bf173e84613185954e25d44151f3010ad1f699da6e144af2",
            ),
            (
                "facecap.glb",
                10,
                "9c78651015e64085b6df9c1c7995defb1a085f7ab30639018919cbf7d5adeafb",
            ),
        ];
        for (file, bv_idx, want_sha) in expected {
            let glb = std::fs::read(base.join(file)).unwrap();
            let jlen = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
            let doc: serde_json::Value = serde_json::from_slice(&glb[20..20 + jlen]).unwrap();
            let bin = &glb[28 + jlen..];
            let ext = &doc["bufferViews"][*bv_idx]["extensions"]["EXT_meshopt_compression"];
            let off = ext["byteOffset"].as_u64().unwrap_or(0) as usize;
            let len = ext["byteLength"].as_u64().unwrap() as usize;
            let stride = ext["byteStride"].as_u64().unwrap() as usize;
            let count = ext["count"].as_u64().unwrap() as usize;
            let mode = Mode::parse(ext["mode"].as_str().unwrap()).unwrap();
            let filter = Filter::parse(ext["filter"].as_str()).unwrap();
            let decoded = decode_buffer(&bin[off..off + len], count, stride, mode, filter).unwrap();
            let got_sha = sha256_hex(&decoded);
            assert_eq!(
                got_sha, *want_sha,
                "SHA-256 mismatch for {file} bv[{bv_idx}]"
            );
        }
    }
}
