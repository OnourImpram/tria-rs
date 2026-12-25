//! Bounded, data-only reader for standalone gzip SPZ version 3.
//! Format reference: nianticlabs/spz commit 467602e5fb483717f1b83a7cc3b63a11d1f1b6ab
//! (MIT; independently implemented). No producer-specific orientation or
//! antialiasing behavior is applied.

use std::io::Read;

use flate2::bufread::GzDecoder;
use tria_math::{Quat, Vec3};

use crate::{GaussianSplat, MAX_3DGS_DECODED_BYTES, SH_C0, SplatCloud, compute_bounds};

/// Hard byte cap for the compressed SPZ input and declared packed stream, separate
/// from the existing decoded resident splat/SH storage cap.
pub const MAX_SPZ_BYTES: usize = 256 * 1024 * 1024;

// Bound optional gzip metadata before handing the input to the decompressor.
// The cap includes the base header, extra field, name, comment and header CRC.
const MAX_GZIP_HEADER_BYTES: usize = 64 * 1024;
const GZIP_HEADER_ERROR: &str = "spz gzip metadata exceeds safety limit or is malformed";
const CHUNK_BYTES: usize = 16 * 1024;

/// Decoded data and original metadata for a supported standalone SPZ v3 cloud.
/// The antialias flag is retained, not interpreted as a renderer mode.
#[derive(Clone, Debug)]
pub struct DecodedSpz {
    cloud: SplatCloud,
    antialiased: bool,
}

impl DecodedSpz {
    /// Standalone SPZ format version; this reader admits only version 3.
    #[must_use]
    pub const fn version(&self) -> u32 {
        3
    }

    /// Original SPZ antialias flag, as authored by the producer.
    #[must_use]
    pub const fn antialiased(&self) -> bool {
        self.antialiased
    }

    /// Decoded Gaussian cloud, in the numeric source coordinates and existing
    /// Tria linear RGB/SH representation.
    #[must_use]
    pub const fn cloud(&self) -> &SplatCloud {
        &self.cloud
    }

    /// Consume this decoded data and retrieve its cloud. The separate source
    /// antialias metadata is no longer carried when only the cloud is retained.
    #[must_use]
    pub fn into_cloud(self) -> SplatCloud {
        self.cloud
    }
}

fn check_gzip_header(bytes: &[u8]) -> Result<(), &'static str> {
    let bounded = &bytes[..bytes.len().min(MAX_GZIP_HEADER_BYTES)];
    let header = bounded.get(..10).ok_or(GZIP_HEADER_ERROR)?;
    if header[..3] != [0x1f, 0x8b, 8] || header[3] & 0xe0 != 0 {
        return Err(GZIP_HEADER_ERROR);
    }
    let flags = header[3];
    let mut cursor = 10;
    if flags & 4 != 0 {
        let size = bounded.get(cursor..cursor + 2).ok_or(GZIP_HEADER_ERROR)?;
        let extra = usize::from(u16::from_le_bytes([size[0], size[1]]));
        cursor += 2 + extra;
        if cursor > bounded.len() {
            return Err(GZIP_HEADER_ERROR);
        }
    }
    // FNAME and FCOMMENT are zero-terminated. Bound the scan, including the
    // terminator; do not allocate an untrusted string in the gzip parser.
    for flag in [8, 16] {
        if flags & flag != 0 {
            let rest = bounded.get(cursor..).ok_or(GZIP_HEADER_ERROR)?;
            cursor += rest
                .iter()
                .position(|&byte| byte == 0)
                .ok_or(GZIP_HEADER_ERROR)?
                + 1;
        }
    }
    if flags & 2 != 0 && bounded.get(cursor..cursor + 2).is_none() {
        return Err(GZIP_HEADER_ERROR);
    }
    // The single-member gzip decoder checks the actual header CRC, compressed
    // data and trailer. This preflight only bounds the header metadata.
    Ok(())
}

fn signed24(row: [u8; 3]) -> f32 {
    let extension = if row[2] & 0x80 == 0 { 0 } else { 0xff };
    i32::from_le_bytes([row[0], row[1], row[2], extension]) as f32 / 4096.
}

fn rotation(word: u32) -> Result<Quat, &'static str> {
    // Two high bits identify the omitted XYZW component. The remaining three
    // fields are signed magnitudes, from most to least significant in XYZW
    // order, skipping the omitted component. Compute the norm in f64 so an
    // impossible encoded sum cannot turn into a silent NaN/fallback rotation.
    let largest = (word >> 30) as usize;
    let mut packed = word;
    let mut components = [0_f64; 4];
    for i in (0..4).rev() {
        if i == largest {
            continue;
        }
        let magnitude = f64::from(packed & 0x1ff) * core::f64::consts::FRAC_1_SQRT_2 / 511.;
        components[i] = if packed & 0x200 == 0 {
            magnitude
        } else {
            -magnitude
        };
        packed >>= 10;
    }
    let sum: f64 = components.iter().map(|x| x * x).sum();
    if sum > 1. {
        return Err("invalid spz rotation");
    }
    components[largest] = (1. - sum).sqrt();
    let [x, y, z, w] = components.map(|x| x as f32);
    Quat::new(w, x, y, z)
        .try_normalize()
        .ok_or("invalid spz rotation")
}

fn push<T>(values: &mut Vec<T>, value: T, total: usize) -> Result<(), &'static str> {
    // Grow only as validated records arrive, not merely because a header
    // declares a large count. Never copy into a second cloud allocation.
    if values.len() == values.capacity() {
        let additional = values.capacity().max(4096).min(total - values.len());
        values
            .try_reserve_exact(additional)
            .map_err(|_| "spz storage allocation failed")?;
    }
    values.push(value);
    Ok(())
}

fn read_records<const N: usize>(
    input: &mut impl Read,
    count: usize,
    mut consume: impl FnMut(usize, &[u8; N]) -> Result<(), &'static str>,
) -> Result<(), &'static str> {
    // Fixed scratch space, no whole inflated payload buffer. Read only the
    // exact number of bytes for this declared group, in bounded chunks.
    debug_assert!(N > 0 && N <= CHUNK_BYTES);
    let mut scratch = [0_u8; CHUNK_BYTES];
    let mut start = 0;
    while start < count {
        let records = (count - start).min(CHUNK_BYTES / N);
        let bytes = &mut scratch[..records * N];
        input
            .read_exact(bytes)
            .map_err(|_| "invalid or truncated spz gzip payload")?;
        let (rows, []) = bytes.as_chunks::<N>() else {
            return Err("incorrect spz payload size");
        };
        for (offset, row) in rows.iter().enumerate() {
            consume(start + offset, row)?;
        }
        start += records;
    }
    Ok(())
}

fn read_sh<const N: usize>(
    input: &mut impl Read,
    count: usize,
    coefficients: &mut Vec<[[f32; 3]; 15]>,
) -> Result<(), &'static str> {
    read_records::<N>(input, count, |_, bytes| {
        let mut rest = [[0.; 3]; 15];
        let (triples, []) = bytes.as_chunks::<3>() else {
            return Err("incorrect spz SH payload size");
        };
        // Wire basis-major RGB is the same order as SplatCloud's internal
        // coefficient array; it is not the Classic 3DGS PLY channel order.
        for (slot, rgb) in rest.iter_mut().zip(triples) {
            *slot = rgb.map(|value| (f32::from(value) - 128.) / 128.);
        }
        push(coefficients, rest, count)
    })
}

pub(crate) fn decode(bytes: &[u8], max_splats: usize) -> Result<DecodedSpz, &'static str> {
    if max_splats > SplatCloud::DEFAULT_MAX_SPLATS {
        return Err("spz caller count limit exceeds hard limit");
    }
    if bytes.len() > MAX_SPZ_BYTES {
        return Err("spz byte size exceeds safety limit");
    }
    check_gzip_header(bytes)?;
    // A bufread decoder consumes just the first gzip member. In contrast, a
    // multi-member decoder could silently accept concatenated/trailing input.
    let mut input = GzDecoder::new(bytes);
    let mut header = [0_u8; 16];
    input
        .read_exact(&mut header)
        .map_err(|_| "invalid or truncated spz gzip header")?;
    if &header[..4] != b"NGSP" {
        return Err("invalid spz magic");
    }
    if u32::from_le_bytes([header[4], header[5], header[6], header[7]]) != 3 {
        return Err("unsupported spz version");
    }
    let count = usize::try_from(u32::from_le_bytes([
        header[8], header[9], header[10], header[11],
    ]))
    .map_err(|_| "spz vertex count exceeds safety limit or is zero")?;
    if count == 0 || count > max_splats {
        return Err("spz vertex count exceeds safety limit or is zero");
    }
    let degree = header[12];
    if degree > 3 {
        return Err("unsupported spz SH degree");
    }
    if header[13] != 12 {
        return Err("unsupported spz fractional bits");
    }
    if header[14] & !1 != 0 {
        return Err("unsupported spz flags");
    }
    if header[15] != 0 {
        return Err("nonzero spz reserved header byte");
    }
    let antialiased = header[14] & 1 != 0;
    let coefficient_count = (usize::from(degree) + 1).pow(2) - 1;
    let packed_record_bytes = 20 + 3 * coefficient_count;
    if count
        .checked_mul(packed_record_bytes)
        .and_then(|n| n.checked_add(header.len()))
        .is_none_or(|n| n > MAX_SPZ_BYTES)
    {
        return Err("spz packed size exceeds safety limit");
    }
    let resident_record_bytes = core::mem::size_of::<GaussianSplat>()
        + if degree > 0 {
            core::mem::size_of::<[[f32; 3]; 15]>()
        } else {
            0
        };
    if count
        .checked_mul(resident_record_bytes)
        .is_none_or(|n| n > MAX_3DGS_DECODED_BYTES)
    {
        return Err("spz decoded size exceeds safety limit");
    }

    // The format groups attribute streams. Build the final cloud in place as
    // each group arrives, rather than buffering the decompressed bytes and then
    // constructing a second copy. Quantized color, scale and SH ranges are
    // inherently finite, with ample headroom for the existing SH evaluation.
    let mut splats = Vec::new();
    read_records::<9>(&mut input, count, |_, row| {
        push(
            &mut splats,
            GaussianSplat {
                position: Vec3::new(
                    signed24([row[0], row[1], row[2]]),
                    signed24([row[3], row[4], row[5]]),
                    signed24([row[6], row[7], row[8]]),
                ),
                scale: Vec3::ONE,
                rotation: Quat::IDENTITY,
                opacity: 0.,
                color: [0.; 3],
            },
            count,
        )
    })?;
    read_records::<1>(&mut input, count, |i, row| {
        splats[i].opacity = f32::from(row[0]) / 255.;
        Ok(())
    })?;
    read_records::<3>(&mut input, count, |i, row| {
        let color = row.map(|value| 0.5 + SH_C0 * ((f32::from(value) / 255. - 0.5) / 0.15));
        splats[i].color = if degree == 0 {
            color.map(|c| c.max(0.))
        } else {
            color
        };
        Ok(())
    })?;
    read_records::<3>(&mut input, count, |i, row| {
        let [x, y, z] = row.map(|value| (f32::from(value) / 16. - 10.).exp());
        splats[i].scale = Vec3::new(x, y, z);
        Ok(())
    })?;
    read_records::<4>(&mut input, count, |i, row| {
        splats[i].rotation = rotation(u32::from_le_bytes(*row))?;
        Ok(())
    })?;

    let sh_rest = if degree > 0 {
        let mut coefficients = Vec::new();
        match degree {
            1 => read_sh::<9>(&mut input, count, &mut coefficients)?,
            2 => read_sh::<24>(&mut input, count, &mut coefficients)?,
            3 => read_sh::<45>(&mut input, count, &mut coefficients)?,
            _ => return Err("unsupported spz SH degree"),
        }
        Some(coefficients)
    } else {
        None
    };
    // Reading once more forces gzip CRC/ISIZE validation at member EOF.
    // At most one extra decompressed byte is accepted into scratch, and any
    // remaining compressed input (including another member) is rejected.
    let mut extra = [0_u8; 1];
    if input
        .read(&mut extra)
        .map_err(|_| "invalid spz gzip trailer")?
        != 0
    {
        return Err("incorrect spz payload size");
    }
    if !input.get_ref().is_empty() {
        return Err("trailing spz gzip bytes");
    }

    let bounds = compute_bounds(&splats);
    Ok(DecodedSpz {
        cloud: SplatCloud {
            splats,
            sh_degree: degree,
            sh_rest,
            bounds,
        },
        antialiased,
    })
}
