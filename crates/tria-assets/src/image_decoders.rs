//! Pure-Rust, zero-`unsafe` bounded decoders for Radiance RGBE (`.hdr`), OpenEXR (`.exr`),
//! Truevision TGA (`.tga`), ordinary Windows BMP24/BMP32, legacy DDS DXT1/BC1, DXT3/BC2, DXT5/BC3,
//! tightly packed legacy DDS BGR24 and BGRA32, and optional KTX2 GPU-compressed textures.

use crate::{AssetError, Limits, Result, RgbaImage};

/// Decoded linear RGB floating-point HDR image (ready for `IblData::from_equirectangular_hdr`).
#[derive(Clone, Debug, PartialEq)]
pub struct HdrImage {
    /// Image width in texels.
    pub width: u32,
    /// Image height in texels.
    pub height: u32,
    /// Tightly packed row-major linear RGB `f32` texels (`width * height * 3`).
    pub data: Vec<f32>,
}

/// Decodes a Radiance RGBE (`.hdr`) image into linear RGB `f32` pixels under `limits`.
///
/// Supports flat RGBE, legacy whole-pixel repeats and adaptive run-length-encoded
/// scanlines (`2, 2, w_hi, w_lo`) and respects sign orientation (`-Y/+Y`, `+X/-X`).
/// Legacy repeat counts belong to one scanline and cannot extend past its width.
pub fn decode_hdr(bytes: &[u8], limits: Limits) -> Result<HdrImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded HDR bytes"));
    }
    if !(bytes.starts_with(b"#?RADIANCE") || bytes.starts_with(b"#?RGBE")) {
        return Err(AssetError::Decode("missing Radiance HDR magic".into()));
    }

    let mut pos = 0usize;
    let mut format_ok = false;
    // Parse key=value header lines until blank line.
    loop {
        let line_end = bytes[pos..]
            .iter()
            .position(|&b| b == b'\n')
            .map(|rel| pos + rel)
            .ok_or_else(|| AssetError::Decode("unterminated HDR header".into()))?;
        let line = std::str::from_utf8(&bytes[pos..line_end])
            .map_err(|_| AssetError::Decode("non-UTF-8 HDR header line".into()))?
            .trim_end_matches('\r');
        pos = line_end + 1;
        if line.is_empty() {
            break;
        }
        if let Some(fmt) = line.strip_prefix("FORMAT=") {
            if fmt.trim() == "32-bit_rle_rgbe" {
                format_ok = true;
            } else {
                return Err(AssetError::Unsupported(format!(
                    "HDR format {fmt} (expected 32-bit_rle_rgbe)"
                )));
            }
        }
    }
    if !format_ok {
        return Err(AssetError::Decode(
            "HDR header missing FORMAT=32-bit_rle_rgbe".into(),
        ));
    }

    // Parse resolution line: e.g. "-Y 512 +X 1024".
    let res_end = bytes[pos..]
        .iter()
        .position(|&b| b == b'\n')
        .map(|rel| pos + rel)
        .ok_or_else(|| AssetError::Decode("missing HDR resolution line".into()))?;
    let res_line = std::str::from_utf8(&bytes[pos..res_end])
        .map_err(|_| AssetError::Decode("non-UTF-8 HDR resolution line".into()))?
        .trim();
    pos = res_end + 1;

    let parts: Vec<&str> = res_line.split_whitespace().collect();
    if parts.len() != 4 {
        return Err(AssetError::Decode("invalid HDR resolution line".into()));
    }
    let flip_y = match parts[0] {
        "-Y" => false,
        "+Y" => true,
        _ => return Err(AssetError::Decode("invalid HDR Y orientation".into())),
    };
    let height: u32 = parts[1]
        .parse()
        .map_err(|_| AssetError::Decode("invalid HDR height".into()))?;
    let flip_x = match parts[2] {
        "+X" => false,
        "-X" => true,
        _ => return Err(AssetError::Decode("invalid HDR X orientation".into())),
    };
    let width: u32 = parts[3]
        .parse()
        .map_err(|_| AssetError::Decode("invalid HDR width".into()))?;

    if width == 0 || height == 0 {
        return Err(AssetError::Decode("zero-sized HDR image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("HDR image dimensions"));
    }
    let pixels = (width as usize)
        .checked_mul(height as usize)
        .filter(|&n| n <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("HDR image pixels"))?;
    let out_len = pixels
        .checked_mul(3)
        .ok_or(AssetError::Limit("HDR output allocation"))?;

    let w = width as usize;
    let h = height as usize;
    let scanline_len = w
        .checked_mul(4)
        .ok_or(AssetError::Limit("HDR scanline allocation"))?;
    let mut scanline = Vec::new();
    scanline
        .try_reserve_exact(scanline_len)
        .map_err(|_| AssetError::Limit("HDR scanline allocation"))?;
    scanline.resize(scanline_len, 0);
    let mut data = Vec::new();
    data.try_reserve_exact(out_len)
        .map_err(|_| AssetError::Limit("HDR output allocation"))?;
    data.resize(out_len, 0.0);

    for row in 0..h {
        let hdr = bytes
            .get(pos..pos + 4)
            .ok_or_else(|| AssetError::Decode("truncated HDR scanline header".into()))?;
        let is_new_rle =
            (8..=0x7fff).contains(&w) && hdr[0] == 2 && hdr[1] == 2 && (hdr[2] & 0x80) == 0;
        if is_new_rle {
            let line_width = (usize::from(hdr[2]) << 8) | usize::from(hdr[3]);
            if line_width != w {
                return Err(AssetError::Decode("HDR scanline width mismatch".into()));
            }
            pos += 4;
            for chan in 0..4 {
                let mut x = 0usize;
                while x < w {
                    let count_byte = *bytes
                        .get(pos)
                        .ok_or_else(|| AssetError::Decode("truncated HDR RLE count".into()))?;
                    pos += 1;
                    if count_byte > 128 {
                        let run = usize::from(count_byte - 128);
                        if x + run > w {
                            return Err(AssetError::Decode("HDR RLE run exceeds scanline".into()));
                        }
                        let val = *bytes
                            .get(pos)
                            .ok_or_else(|| AssetError::Decode("truncated HDR RLE value".into()))?;
                        pos += 1;
                        for k in 0..run {
                            scanline[(x + k) * 4 + chan] = val;
                        }
                        x += run;
                    } else {
                        let run = usize::from(count_byte);
                        if run == 0 || x + run > w {
                            return Err(AssetError::Decode("invalid HDR RLE literal count".into()));
                        }
                        let lit = bytes.get(pos..pos + run).ok_or_else(|| {
                            AssetError::Decode("truncated HDR RLE literal bytes".into())
                        })?;
                        pos += run;
                        for (k, &val) in lit.iter().enumerate() {
                            scanline[(x + k) * 4 + chan] = val;
                        }
                        x += run;
                    }
                }
            }
        } else {
            decode_flat_or_legacy_rgbe(bytes, &mut pos, &mut scanline)?;
        }

        let dst_y = if flip_y { h - 1 - row } else { row };
        for x in 0..w {
            let dst_x = if flip_x { w - 1 - x } else { x };
            let r = scanline[x * 4];
            let g = scanline[x * 4 + 1];
            let b = scanline[x * 4 + 2];
            let e = scanline[x * 4 + 3];
            let rgb = rgbe_to_linear(r, g, b, e);
            let off = (dst_y * w + dst_x) * 3;
            data[off] = rgb[0];
            data[off + 1] = rgb[1];
            data[off + 2] = rgb[2];
        }
    }

    Ok(HdrImage {
        width,
        height,
        data,
    })
}

// Radiance's older scanline encoding uses a reserved (1,1,1,n) pixel to
// repeat the previous pixel. Consecutive repeat tokens encode the count
// least-significant byte first; an ordinary pixel starts a new count.
// See Radiance File Formats, "Scanline Records".
fn decode_flat_or_legacy_rgbe(bytes: &[u8], pos: &mut usize, scanline: &mut [u8]) -> Result<()> {
    let truncated = || AssetError::Decode("truncated flat HDR scanline".into());
    let w = scanline.len() / 4;
    let input = bytes.get(*pos..).ok_or_else(truncated)?;

    // Preserve the contiguous copy for an ordinary flat row. For a legacy
    // row, copy only the literal prefix preceding its first reserved token.
    let mut x = input
        .as_chunks::<4>()
        .0
        .iter()
        .take(w)
        .take_while(|px| px[..3] != [1, 1, 1])
        .count();
    let prefix = x * 4;
    scanline[..prefix].copy_from_slice(&input[..prefix]);
    *pos += prefix;

    let mut shift = 0;
    while x < w {
        let pixel = bytes
            .get(*pos..)
            .and_then(|tail| tail.get(..4))
            .ok_or_else(truncated)?;
        *pos += 4;
        if pixel[..3] != [1, 1, 1] {
            scanline[x * 4..(x + 1) * 4].copy_from_slice(pixel);
            x += 1;
            shift = 0;
            continue;
        }
        if x == 0 {
            return Err(AssetError::Decode(
                "invalid HDR legacy repeat without preceding pixel".into(),
            ));
        }

        // Width is a u32, so no repeat can need more than four count bytes.
        // Use that fixed width on both native and WASM; even a zero digit
        // beyond it is malformed. A zero low digit *within* it is legal
        // (followed by a nonzero high digit, e.g. a repeat of 256).
        let count = u32::from(pixel[3])
            .checked_shl(shift)
            .and_then(|n| usize::try_from(n).ok())
            .ok_or_else(|| AssetError::Decode("HDR legacy repeat count overflow".into()))?;
        if count > w - x {
            return Err(AssetError::Decode(
                "HDR legacy repeat exceeds scanline".into(),
            ));
        }
        let mut previous = [0; 4];
        previous.copy_from_slice(&scanline[(x - 1) * 4..x * 4]);
        let end = x + count;
        for dst in scanline[x * 4..end * 4].as_chunks_mut::<4>().0 {
            dst.copy_from_slice(&previous);
        }
        x = end;
        shift += 8;
    }
    Ok(())
}

/// Decodes the first flat OpenEXR (`.exr`) part containing RGB channels
/// into linear RGB `f32` pixels under `limits`. Alpha is ignored.
///
/// Reads metadata and selects the same part as the pixel reader before
/// validating its dimensions and allocating pixel storage. Other parts may
/// use different dimensions; they are not decoded or included in the output.
pub fn decode_exr(bytes: &[u8], limits: Limits) -> Result<HdrImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded EXR bytes"));
    }
    if bytes.len() < 4 || &bytes[..4] != b"\x76\x2f\x31\x01" {
        return Err(AssetError::Decode("missing OpenEXR magic".into()));
    }
    let meta = exr::meta::MetaData::read_from_buffered(std::io::Cursor::new(bytes), false)
        .map_err(|e| AssetError::Decode(format!("EXR header parse failed: {e}")))?;

    // The library reads chunk offset tables for all parts, including those it
    // skips during pixel decoding. Their eight-byte entries must fit the input
    // even when non-color parts have large declared dimensions.
    let offset_bytes = meta.headers.iter().try_fold(0_usize, |sum, header| {
        sum.checked_add(header.chunk_count.checked_mul(8)?)
    });
    if offset_bytes.is_none_or(|n| n > bytes.len()) {
        return Err(AssetError::Invalid("EXR chunk offset table exceeds input"));
    }

    use exr::prelude::{ReadChannels, ReadLayers};
    // Reuse the library's own part-selection predicate with zero-sized pixel
    // storage. This avoids checking metadata for a different part than the
    // one first_valid_layer() actually decodes (e.g. Z before beauty RGB).
    let selector = exr::prelude::read()
        .no_deep_data()
        .largest_resolution_level()
        .rgba_channels(|_, _| (), |_, _, _: (f32, f32, f32, f32)| {});
    let header = meta
        .headers
        .iter()
        .find(|header| selector.create_channels_reader(header).is_ok())
        .ok_or_else(|| AssetError::Decode("EXR contains no flat RGB layer".into()))?;
    let layer_size = header.layer_size;
    let width =
        u32::try_from(layer_size.width()).map_err(|_| AssetError::Limit("EXR image dimensions"))?;
    let height = u32::try_from(layer_size.height())
        .map_err(|_| AssetError::Limit("EXR image dimensions"))?;
    if width == 0 || height == 0 {
        return Err(AssetError::Decode("zero-sized EXR image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("EXR image dimensions"));
    }
    let pixels = (width as usize)
        .checked_mul(height as usize)
        .filter(|&n| n <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("EXR image pixels"))?;
    let out_len = pixels
        .checked_mul(3)
        .ok_or(AssetError::Limit("EXR output allocation"))?;

    let w = width as usize;
    let h = height as usize;
    let image = exr::prelude::read()
        .no_deep_data()
        .largest_resolution_level()
        .rgba_channels(
            move |resolution, _| {
                // Defensive check against inconsistent metadata before any pixel
                // storage is allocated; never clamp or crop a mismatched part.
                if resolution != layer_size {
                    return None;
                }
                let mut buf = Vec::new();
                buf.try_reserve_exact(out_len).ok()?;
                buf.resize(out_len, 0.0_f32);
                Some(buf)
            },
            move |buf, pos, (r, g, b, _a): (f32, f32, f32, f32)| {
                let x = pos.x();
                let y = pos.y();
                if let Some(buf) = buf
                    && x < w
                    && y < h
                {
                    let off = (y * w + x) * 3;
                    buf[off] = if r.is_finite() { r.max(0.0) } else { 0.0 };
                    buf[off + 1] = if g.is_finite() { g.max(0.0) } else { 0.0 };
                    buf[off + 2] = if b.is_finite() { b.max(0.0) } else { 0.0 };
                }
            },
        )
        .first_valid_layer()
        .all_attributes()
        .from_buffered(std::io::Cursor::new(bytes))
        .map_err(|e| AssetError::Decode(format!("EXR decode failed: {e}")))?;

    if image.layer_data.size != layer_size {
        return Err(AssetError::Invalid(
            "EXR selected layer resolution mismatch",
        ));
    }
    let data = image
        .layer_data
        .channel_data
        .pixels
        .ok_or(AssetError::Limit("EXR output allocation"))?;
    if data.len() != out_len {
        return Err(AssetError::Decode(
            "EXR decoded pixel count mismatch".into(),
        ));
    }
    Ok(HdrImage {
        width,
        height,
        data,
    })
}

#[inline]
fn rgbe_to_linear(r: u8, g: u8, b: u8, e: u8) -> [f32; 3] {
    if e == 0 {
        return [0.0, 0.0, 0.0];
    }
    // Radiance RGBE: value = (c / 256) * 2^(e - 128) = c * 2^(e - 136).
    let scale = (2.0_f32).powi(i32::from(e) - 136);
    [
        f32::from(r) * scale,
        f32::from(g) * scale,
        f32::from(b) * scale,
    ]
}

// The selected indexed subset uses 8-bit indices into an explicit 24-bit BGR
// palette. The declared first index and length must both fit that index domain.
fn valid_tga_palette(
    color_map_type: u8,
    first: usize,
    length: usize,
    entry_bits: usize,
    descriptor: u8,
) -> bool {
    color_map_type == 1
        && entry_bits == 24
        && descriptor & 0x0f == 0
        && length != 0
        && first.checked_add(length).is_some_and(|end| end <= 256)
}

// Borrow the validated BGR palette entry for each selected index. Ordinary
// RGB/gray record bytes pass through unchanged. No decoded-index buffer or
// palette allocation is needed; RLE repeats can reuse the borrowed entry.
fn tga_pixel<'a>(pixel: &'a [u8], palette: Option<(&'a [u8], usize)>) -> Result<&'a [u8]> {
    let Some((colors, first)) = palette else {
        return Ok(pixel);
    };
    let outside = || AssetError::Decode("TGA palette index outside color map".into());
    let index = usize::from(*pixel.first().ok_or_else(outside)?);
    let offset = index.checked_sub(first).ok_or_else(outside)? * 3;
    // The source index is one byte, so this offset cannot exceed 765.
    colors.get(offset..offset + 3).ok_or_else(outside)
}

// Explicit stored luminance plus alpha only: 16-bit grayscale (L, A),
// no color map (including unused metadata), eight attribute bits, and
// either origin bit.
fn valid_tga_gray_alpha_header(bytes: &[u8]) -> bool {
    bytes.len() >= 18
        && bytes[1] == 0
        && matches!(bytes[2], 3 | 11)
        && bytes[3..8] == [0; 5]
        && bytes[16] == 16
        && bytes[17] & 0xcf == 8
}

// Opaque packed RGB555 truecolor has no color map or authored attribute
// channel. Other 16-bit truecolor layouts (including one-bit attributes)
// remain outside this profile, rather than inferring alpha from bit 15.
fn valid_tga_rgb555_header(bytes: &[u8]) -> bool {
    bytes.len() >= 18
        && bytes[1] == 0
        && matches!(bytes[2], 2 | 10)
        && bytes[3..8] == [0; 5]
        && bytes[16] == 16
        && bytes[17] & 0xcf == 0
}

enum TgaTwoByteLayout {
    GrayAlpha,
    Rgb555,
}

// Preflight the two strict two-byte profiles before reserving their RGBA
// buffers. A recognized TGA 2.0 footer is not pixel data. Only a footer with
// no extension/developer area is supported; never infer other alpha modes.
// The internal layout label selects the existing or RGB555 diagnostics.
fn strict_tga_two_byte_payload(
    raw: &[u8],
    width: usize,
    pixel_count: usize,
    is_rle: bool,
    layout: TgaTwoByteLayout,
) -> Result<&[u8]> {
    let layout = match layout {
        TgaTwoByteLayout::GrayAlpha => "grayscale-alpha",
        TgaTwoByteLayout::Rgb555 => "RGB555",
    };
    let payload_error = || AssetError::Decode(format!("TGA {layout} payload length mismatch"));
    let raw = if raw.len() >= 26 && raw.ends_with(b"TRUEVISION-XFILE.\0") {
        let footer = raw.len() - 26;
        if raw[footer..footer + 8] != [0; 8] {
            return Err(AssetError::Unsupported(format!(
                "TGA {layout} extension or developer data"
            )));
        }
        &raw[..footer]
    } else {
        raw
    };

    if !is_rle {
        let expected = pixel_count
            .checked_mul(2)
            .ok_or(AssetError::Limit("TGA payload overflow"))?;
        if raw.len() != expected {
            return Err(payload_error());
        }
        return Ok(raw);
    }

    let mut pos = 0usize;
    let mut written = 0usize;
    while written < pixel_count {
        let packet = *raw
            .get(pos)
            .ok_or_else(|| AssetError::Decode("truncated TGA RLE packet header".into()))?;
        pos += 1;
        let count = usize::from(packet & 0x7f) + 1;
        if count > pixel_count - written {
            return Err(AssetError::Decode(
                "TGA RLE packet exceeds image size".into(),
            ));
        }
        let repeat = (packet & 0x80) != 0;
        if repeat && count > width - written % width {
            return Err(AssetError::Decode(format!(
                "TGA {layout} RLE repeat exceeds scanline"
            )));
        }
        // At most 128 two-byte records; check the source extent before
        // advancing. Literal packets may span rows.
        let needed = if repeat { 2 } else { count * 2 };
        pos = pos
            .checked_add(needed)
            .filter(|&end| end <= raw.len())
            .ok_or_else(|| {
                AssetError::Decode(
                    (if repeat {
                        "truncated TGA RLE pixel"
                    } else {
                        "truncated TGA RLE literal run"
                    })
                    .into(),
                )
            })?;
        written += count;
    }
    if pos != raw.len() {
        return Err(payload_error());
    }
    Ok(raw)
}

/// Checks whether `bytes` starts with a structurally plausible TGA header for supported types
/// (`1/9` indexed RGB, `2/10` RGB, `3/11` grey; raw/RLE).
pub(crate) fn looks_like_tga(bytes: &[u8]) -> bool {
    if bytes.len() < 18 {
        return false;
    }
    let color_map_type = bytes[1];
    let image_type = bytes[2];
    let width = u16::from_le_bytes([bytes[12], bytes[13]]);
    let height = u16::from_le_bytes([bytes[14], bytes[15]]);
    let bpp = bytes[16];
    let descriptor = bytes[17];
    let alpha_bits = descriptor & 0x0f;
    let valid_indexed = matches!((image_type, bpp), (1 | 9, 8))
        && valid_tga_palette(
            color_map_type,
            usize::from(u16::from_le_bytes([bytes[3], bytes[4]])),
            usize::from(u16::from_le_bytes([bytes[5], bytes[6]])),
            usize::from(bytes[7]),
            descriptor,
        );
    let valid_type_bpp = matches!((image_type, bpp), (2 | 10, 24 | 32) | (3 | 11, 8))
        || valid_indexed
        || valid_tga_gray_alpha_header(bytes)
        || valid_tga_rgb555_header(bytes);
    color_map_type <= 1
        && width > 0
        && height > 0
        && valid_type_bpp
        && (descriptor & 0xc0) == 0
        && alpha_bits <= 8
}

/// Decodes an uncompressed or RLE Truevision TGA image into top-left origin
/// RGBA8 pixels under `limits`. Supports 24/32-bit truecolor, selected opaque
/// 16-bit RGB555 truecolor, 8-bit greyscale, explicit 16-bit greyscale plus
/// alpha, and 8-bit indexed images (types 1/9)
/// with an explicit 24-bit BGR palette. Indexed colors are opaque; the declared
/// first index and palette length must fit the 8-bit index domain. Out-of-range
/// indices are rejected. All four image origins are supported.
/// For 32-bit truecolor, zero declared attribute bits mean opaque RGB: the
/// stored fourth byte is unused. Other attribute counts retain their prior
/// behavior; extension/developer metadata is not interpreted.
///
/// The greyscale-alpha subset (types 3/11) requires eight attribute bits and
/// retains straight luminance and alpha. The opaque RGB555 subset (types
/// 2/10) requires zero attribute bits, expands each five-bit channel to the
/// nearest 8-bit value (0–255), ignores the unused high bit and emits alpha
/// 255. Both subsets require no color map, a complete raw/RLE payload and
/// either no footer or an exact TGA 2.0 footer with no extension/developer
/// data. Their repeated RLE packets may not cross a scanline.
/// Legacy raw truncation reports the exact byte shortfall. Truncated or
/// overrunning RLE packets fail; missing pixel data is never fabricated.
pub fn decode_tga(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded TGA bytes"));
    }
    if bytes.len() < 18 {
        return Err(AssetError::Decode("truncated TGA header".into()));
    }
    let id_len = usize::from(bytes[0]);
    let color_map_type = bytes[1];
    let image_type = bytes[2];
    let cmap_first = usize::from(u16::from_le_bytes([bytes[3], bytes[4]]));
    let cmap_length = usize::from(u16::from_le_bytes([bytes[5], bytes[6]]));
    let cmap_entry_bits = usize::from(bytes[7]);
    let width = u32::from(u16::from_le_bytes([bytes[12], bytes[13]]));
    let height = u32::from(u16::from_le_bytes([bytes[14], bytes[15]]));
    let bpp = bytes[16];
    let descriptor = bytes[17];

    if color_map_type > 1 || (descriptor & 0xc0) != 0 {
        return Err(AssetError::Decode("invalid TGA header flags".into()));
    }
    let gray_alpha = valid_tga_gray_alpha_header(bytes);
    let rgb555 = valid_tga_rgb555_header(bytes);
    let bytes_per_pixel = match (image_type, bpp) {
        (2 | 10, 16) if rgb555 => 2usize,
        (2 | 10, 24) => 3usize,
        (2 | 10, 32) => 4usize,
        (3 | 11, 8) => 1usize,
        (3 | 11, 16) if gray_alpha => 2usize,
        (1 | 9, 8) if cmap_entry_bits == 24 => {
            if !valid_tga_palette(
                color_map_type,
                cmap_first,
                cmap_length,
                cmap_entry_bits,
                descriptor,
            ) {
                return Err(AssetError::Invalid("TGA indexed color map"));
            }
            1usize
        }
        _ => {
            return Err(AssetError::Unsupported(format!(
                "TGA image type {image_type} with {bpp} bpp"
            )));
        }
    };
    if width == 0 || height == 0 {
        return Err(AssetError::Decode("zero-sized TGA image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("TGA image dimensions"));
    }
    let pixel_count = (width as usize)
        .checked_mul(height as usize)
        .filter(|&n| n <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("TGA image pixels"))?;
    let cmap_bytes = if color_map_type == 1 {
        cmap_length
            .checked_mul(cmap_entry_bits.div_ceil(8))
            .ok_or(AssetError::Decode("TGA color map overflow".into()))?
    } else {
        0
    };
    let data_offset = 18usize
        .checked_add(id_len)
        .and_then(|n| n.checked_add(cmap_bytes))
        .ok_or(AssetError::Decode("TGA data offset overflow".into()))?;
    if data_offset > bytes.len() {
        return Err(AssetError::Decode(format!(
            "truncated TGA header/metadata: need {data_offset} bytes, got {}",
            bytes.len()
        )));
    }

    let raw = &bytes[data_offset..];
    // The palette begins after the image ID and is included in the already
    // checked metadata extent. Only the selected indexed types inspect it.
    let palette = matches!(image_type, 1 | 9)
        .then(|| (&bytes[data_offset - cmap_bytes..data_offset], cmap_first));
    let is_rle = matches!(image_type, 9..=11);
    let top_to_bottom = (descriptor & 0x20) != 0;
    let right_to_left = (descriptor & 0x10) != 0;
    let w = width as usize;
    let h = height as usize;
    let raw = if gray_alpha {
        strict_tga_two_byte_payload(raw, w, pixel_count, is_rle, TgaTwoByteLayout::GrayAlpha)?
    } else if rgb555 {
        strict_tga_two_byte_payload(raw, w, pixel_count, is_rle, TgaTwoByteLayout::Rgb555)?
    } else {
        raw
    };

    let mut out = Vec::new();
    let rgba_len = pixel_count
        .checked_mul(4)
        .ok_or(AssetError::Limit("TGA output allocation"))?;
    out.try_reserve_exact(rgba_len)
        .map_err(|_| AssetError::Limit("TGA output allocation"))?;
    out.resize(rgba_len, 0);

    let write_pixel = |out: &mut [u8], idx: usize, px: &[u8]| {
        let row = idx / w;
        let col = idx % w;
        let dst_y = if top_to_bottom { row } else { h - 1 - row };
        let dst_x = if right_to_left { w - 1 - col } else { col };
        let off = (dst_y * w + dst_x) * 4;
        match px {
            [g] => {
                out[off] = *g;
                out[off + 1] = *g;
                out[off + 2] = *g;
                out[off + 3] = 255;
            }
            [lo, hi] if rgb555 => {
                let word = u16::from_le_bytes([*lo, *hi]);
                // All values are at most 31: the integer numerator fits u16.
                let expand = |v: u16| ((v * 255 + 15) / 31) as u8;
                out[off..off + 4].copy_from_slice(&[
                    expand((word >> 10) & 31),
                    expand((word >> 5) & 31),
                    expand(word & 31),
                    255,
                ]);
            }
            [g, a] => {
                out[off] = *g;
                out[off + 1] = *g;
                out[off + 2] = *g;
                out[off + 3] = *a;
            }
            [b, g, r] => {
                out[off] = *r;
                out[off + 1] = *g;
                out[off + 2] = *b;
                out[off + 3] = 255;
            }
            [b, g, r, a] => {
                out[off] = *r;
                out[off + 1] = *g;
                out[off + 2] = *b;
                // Only 32-bit truecolor supplies four-byte pixels. With no
                // declared attribute bits, the high byte is not alpha.
                out[off + 3] = if descriptor & 0x0f == 0 { 255 } else { *a };
            }
            _ => {}
        }
    };

    if !is_rle {
        let expected_payload = pixel_count
            .checked_mul(bytes_per_pixel)
            .ok_or(AssetError::Limit("TGA payload overflow"))?;
        if raw.len() < expected_payload {
            let expected_total = data_offset + expected_payload;
            let short_by = expected_payload - raw.len();
            return Err(AssetError::Decode(format!(
                "truncated TGA image data: expected {expected_total} bytes ({width}x{height} {bpp}bpp), got {} (short by {short_by} bytes)",
                bytes.len()
            )));
        }
        for i in 0..pixel_count {
            let start = i * bytes_per_pixel;
            let px = tga_pixel(&raw[start..start + bytes_per_pixel], palette)?;
            write_pixel(&mut out, i, px);
        }
    } else {
        let mut pos = 0usize;
        let mut written = 0usize;
        while written < pixel_count {
            let packet = *raw
                .get(pos)
                .ok_or_else(|| AssetError::Decode("truncated TGA RLE packet header".into()))?;
            pos += 1;
            let count = usize::from(packet & 0x7f) + 1;
            if written + count > pixel_count {
                return Err(AssetError::Decode(
                    "TGA RLE packet exceeds image size".into(),
                ));
            }
            if (packet & 0x80) != 0 {
                let px = raw
                    .get(pos..pos + bytes_per_pixel)
                    .ok_or_else(|| AssetError::Decode("truncated TGA RLE pixel".into()))?;
                pos += bytes_per_pixel;
                let px = tga_pixel(px, palette)?;
                for k in 0..count {
                    write_pixel(&mut out, written + k, px);
                }
            } else {
                let needed = count * bytes_per_pixel;
                let span = raw
                    .get(pos..pos + needed)
                    .ok_or_else(|| AssetError::Decode("truncated TGA RLE literal run".into()))?;
                pos += needed;
                for k in 0..count {
                    let start = k * bytes_per_pixel;
                    let px = tga_pixel(&span[start..start + bytes_per_pixel], palette)?;
                    write_pixel(&mut out, written + k, px);
                }
            }
            written += count;
        }
    }

    Ok(RgbaImage {
        width,
        height,
        pixels: out,
    })
}

/// Decode an ordinary Windows 24-bit or 32-bit BI_RGB bitmap into owned, top-left
/// row-major opaque RGBA8. Only the 14-byte file header and 40-byte
/// BITMAPINFOHEADER with an immediate, complete padded pixel array are
/// supported. The high byte of a 32-bit BGRX pixel is unused, not alpha.
/// Check the whole extent and image limits before allocation.
pub(crate) fn decode_bmp(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded image bytes"));
    }
    const HEADER_BYTES: usize = 54;
    if bytes.len() < HEADER_BYTES {
        return Err(AssetError::Decode("truncated BMP header".into()));
    }
    if !bytes.starts_with(b"BM") {
        return Err(AssetError::Decode("invalid BMP magic".into()));
    }
    // The complete fixed-size header is present before reading any field.
    let half = |offset: usize| u16::from_le_bytes([bytes[offset], bytes[offset + 1]]);
    let word = |offset: usize| {
        u32::from_le_bytes([
            bytes[offset],
            bytes[offset + 1],
            bytes[offset + 2],
            bytes[offset + 3],
        ])
    };
    if word(14) != 40 {
        return Err(AssetError::Unsupported(
            "BMP DIB header (expected 40-byte BITMAPINFOHEADER)".into(),
        ));
    }
    if usize::try_from(word(2)).ok() != Some(bytes.len()) {
        return Err(AssetError::Decode("BMP file size mismatch".into()));
    }
    if half(6) != 0 || half(8) != 0 {
        return Err(AssetError::Decode("invalid BMP reserved fields".into()));
    }
    if word(10) != HEADER_BYTES as u32 {
        return Err(AssetError::Unsupported(
            "BMP pixel offset (expected 54)".into(),
        ));
    }
    let signed_width = i32::from_le_bytes(word(18).to_le_bytes());
    let signed_height = i32::from_le_bytes(word(22).to_le_bytes());
    if signed_width <= 0 || signed_height == 0 || signed_height == i32::MIN {
        return Err(AssetError::Decode("invalid BMP dimensions".into()));
    }
    if half(26) != 1 {
        return Err(AssetError::Decode("invalid BMP plane count".into()));
    }
    let bytes_per_pixel = match (half(28), word(30)) {
        (24, 0) => 3,
        (32, 0) => 4,
        // Keep the existing diagnostic for layouts outside the admitted scope.
        _ => {
            return Err(AssetError::Unsupported(
                "BMP image layout (expected 24-bit BI_RGB)".into(),
            ));
        }
    };
    if word(46) != 0 || word(50) != 0 {
        return Err(AssetError::Unsupported("BMP palette metadata".into()));
    }
    // Pixels-per-meter fields do not affect stored pixel values or row order.
    let width = signed_width as u32;
    let height = signed_height.unsigned_abs();
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("BMP image dimensions"));
    }
    let w = width as usize;
    let h = height as usize;
    let pixel_count = w
        .checked_mul(h)
        .filter(|&count| count <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("BMP image pixels"))?;
    let rgba_len = pixel_count
        .checked_mul(4)
        .ok_or(AssetError::Limit("BMP output allocation"))?;
    let row_bytes = w
        .checked_mul(bytes_per_pixel)
        .ok_or(AssetError::Limit("BMP row bytes"))?;
    let stride = row_bytes
        .checked_add(3)
        .map(|n| n & !3)
        .ok_or(AssetError::Limit("BMP row bytes"))?;
    let payload_len = stride
        .checked_mul(h)
        .ok_or(AssetError::Limit("BMP pixel payload"))?;
    let declared_image_size = word(34);
    if declared_image_size != 0 && usize::try_from(declared_image_size).ok() != Some(payload_len) {
        return Err(AssetError::Decode("BMP image size mismatch".into()));
    }
    let payload = &bytes[HEADER_BYTES..];
    if payload.len() != payload_len {
        return Err(AssetError::Decode(
            "BMP pixel payload length mismatch".into(),
        ));
    }

    let mut pixels = Vec::new();
    pixels
        .try_reserve_exact(rgba_len)
        .map_err(|_| AssetError::Limit("BMP output allocation"))?;
    pixels.resize(rgba_len, 0);
    // Nonzero dimensions and checked output size bound every destination row.
    // Scanline padding, including nonzero padding bytes, is never a texel.
    let out_stride = w * 4;
    for (y, row) in payload.chunks_exact(stride).enumerate() {
        let dst_y = if signed_height < 0 { y } else { h - 1 - y };
        let dst = &mut pixels[dst_y * out_stride..(dst_y + 1) * out_stride];
        let row = &row[..row_bytes];
        let dst = dst.as_chunks_mut::<4>().0;
        if bytes_per_pixel == 3 {
            for (&[blue, green, red], rgba) in row.as_chunks::<3>().0.iter().zip(dst) {
                *rgba = [red, green, blue, 255];
            }
        } else {
            // BI_RGB 32bpp is BGRX; the unused high byte is not coverage alpha.
            for (&[blue, green, red, _], rgba) in row.as_chunks::<4>().0.iter().zip(dst) {
                *rgba = [red, green, blue, 255];
            }
        }
    }
    Ok(RgbaImage {
        width,
        height,
        pixels,
    })
}

// Legacy DDS BC1, BC2 and BC3 use the same RGB565 endpoint expansion.
fn dds_rgb565(value: u16) -> [u8; 3] {
    let r = (value >> 11) as u8;
    let g = ((value >> 5) & 63) as u8;
    let b = (value & 31) as u8;
    [
        (r << 3) | (r >> 2),
        (g << 2) | (g >> 4),
        (b << 3) | (b >> 2),
    ]
}

fn dds_mix(first: u8, second: u8, weight: u16, total: u16) -> u8 {
    ((u16::from(first) * weight + u16::from(second) * (total - weight)) / total) as u8
}

// This helper receives a complete checked BC1 block grid and preallocated
// RGBA8 output. The legacy DXT1 convention treats selector 3 as transparent
// black when the first packed endpoint is not greater than the second.
fn decode_dds_bc1_blocks(payload: &[u8], pixels: &mut [u8], w: usize, h: usize, blocks_x: usize) {
    for (i, block) in payload.as_chunks::<8>().0.iter().enumerate() {
        let value0 = u16::from_le_bytes([block[0], block[1]]);
        let value1 = u16::from_le_bytes([block[2], block[3]]);
        let c0 = dds_rgb565(value0);
        let c1 = dds_rgb565(value1);
        let opaque = |rgb: [u8; 3]| [rgb[0], rgb[1], rgb[2], 255];
        let colors = if value0 > value1 {
            [
                opaque(c0),
                opaque(c1),
                opaque(std::array::from_fn(|j| dds_mix(c0[j], c1[j], 2, 3))),
                opaque(std::array::from_fn(|j| dds_mix(c0[j], c1[j], 1, 3))),
            ]
        } else {
            [
                opaque(c0),
                opaque(c1),
                opaque(std::array::from_fn(|j| dds_mix(c0[j], c1[j], 1, 2))),
                [0; 4],
            ]
        };
        let selectors = u32::from_le_bytes([block[4], block[5], block[6], block[7]]);
        let x0 = (i % blocks_x) * 4;
        let y0 = (i / blocks_x) * 4;
        for y in 0..(h - y0).min(4) {
            for x in 0..(w - x0).min(4) {
                let selector = y * 4 + x;
                let rgba = colors[((selectors >> (2 * selector)) & 3) as usize];
                let offset = ((y0 + y) * w + x0 + x) * 4;
                pixels[offset..offset + 4].copy_from_slice(&rgba);
            }
        }
    }
}

// A checked BC2 block has sixteen independent explicit four-bit alpha
// values in its first eight bytes, least-significant nibble first. Its
// trailing RGB565 block always uses four colors, including when the packed
// endpoints are equal or reversed; alpha never premultiplies RGB.
fn decode_dds_bc2_blocks(payload: &[u8], pixels: &mut [u8], w: usize, h: usize, blocks_x: usize) {
    for (i, block) in payload.as_chunks::<16>().0.iter().enumerate() {
        let alpha = u64::from_le_bytes([
            block[0], block[1], block[2], block[3], block[4], block[5], block[6], block[7],
        ]);
        let c0 = dds_rgb565(u16::from_le_bytes([block[8], block[9]]));
        let c1 = dds_rgb565(u16::from_le_bytes([block[10], block[11]]));
        let colors = [
            c0,
            c1,
            std::array::from_fn(|j| dds_mix(c0[j], c1[j], 2, 3)),
            std::array::from_fn(|j| dds_mix(c0[j], c1[j], 1, 3)),
        ];
        let color_indices = u32::from_le_bytes([block[12], block[13], block[14], block[15]]);
        let x0 = (i % blocks_x) * 4;
        let y0 = (i / blocks_x) * 4;
        for y in 0..(h - y0).min(4) {
            for x in 0..(w - x0).min(4) {
                let selector = y * 4 + x;
                let rgb = colors[((color_indices >> (2 * selector)) & 3) as usize];
                let a = (((alpha >> (4 * selector)) & 15) as u8) * 17;
                let offset = ((y0 + y) * w + x0 + x) * 4;
                pixels[offset..offset + 3].copy_from_slice(&rgb);
                pixels[offset + 3] = a;
            }
        }
    }
}

/// Decode one ordinary legacy two-dimensional DXT1/BC1, DXT3/BC2, DXT5/BC3,
/// BGR24 or BGRA32 surface into owned, top-left row-major straight RGBA8 under existing
/// image limits. Only a single level is admitted, not a cube, volume, DX10
/// layout, extra mip data, padded raw rows, or another pixel format. Validate
/// the entire encoded payload before allocating the output; edge blocks
/// contribute only in-bounds texels.
pub(crate) fn decode_dds(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded DDS bytes"));
    }
    if bytes.len() < 128 || !bytes.starts_with(b"DDS ") {
        return Err(AssetError::Decode("invalid or truncated DDS header".into()));
    }
    // Every fixed word below is within the already validated legacy header.
    let word = |offset: usize| {
        u32::from_le_bytes([
            bytes[offset],
            bytes[offset + 1],
            bytes[offset + 2],
            bytes[offset + 3],
        ])
    };
    const REQUIRED_FLAGS: u32 = 0x0008_1007; // caps, height, width, pixel format, linear size
    const RAW_FLAGS: u32 = 0x0000_100f; // caps, height, width, pixel format, pitch
    const MIP_COUNT_FLAG: u32 = 0x0002_0000;
    const DDSCAPS_TEXTURE: u32 = 0x0000_1000;
    if word(4) != 124 || word(76) != 32 {
        return Err(AssetError::Decode("invalid DDS header sizes".into()));
    }
    let flags = word(8);
    let raw = flags == RAW_FLAGS;
    if !raw
        && (flags & REQUIRED_FLAGS != REQUIRED_FLAGS
            || flags & !(REQUIRED_FLAGS | MIP_COUNT_FLAG) != 0)
    {
        return Err(AssetError::Decode(
            "invalid ordinary DDS header flags".into(),
        ));
    }
    let mip_count = word(28);
    if word(24) > 1
        || mip_count > 1
        || (flags & MIP_COUNT_FLAG != 0 && mip_count != 1)
        || word(108) != DDSCAPS_TEXTURE
        || word(112) != 0
        || word(116) != 0
        || word(120) != 0
    {
        return Err(AssetError::Unsupported(
            "DDS supports only ordinary single-level 2D textures".into(),
        ));
    }
    let bc1 = &bytes[84..88] == b"DXT1";
    let bc2 = &bytes[84..88] == b"DXT3";
    let raw_stride = if raw {
        if word(84) != 0
            || word(92) != 0x00ff_0000
            || word(96) != 0x0000_ff00
            || word(100) != 0x0000_00ff
        {
            return Err(AssetError::Unsupported(
                "DDS supports only tightly packed legacy BGR24 or BGRA32".into(),
            ));
        }
        match (word(80), word(88), word(104)) {
            (0x40, 24, 0) => Some(3),
            (0x41, 32, 0xff00_0000) => Some(4),
            _ => {
                return Err(AssetError::Unsupported(
                    "DDS supports only tightly packed legacy BGR24 or BGRA32".into(),
                ));
            }
        }
    } else {
        if word(80) != 4 || (!bc1 && !bc2 && &bytes[84..88] != b"DXT5") {
            // Retain the existing typed diagnostic for other formats/flags.
            return Err(AssetError::Unsupported(
                "DDS supports only the legacy DXT5/BC3 FourCC".into(),
            ));
        }
        None
    };
    let width = word(16);
    let height = word(12);
    if width == 0 || height == 0 {
        return Err(AssetError::Decode("zero-sized DDS image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("DDS image dimensions"));
    }
    let w = width as usize;
    let h = height as usize;
    let pixel_count = w
        .checked_mul(h)
        .filter(|&count| count <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("DDS image pixels"))?;
    let rgba_len = pixel_count
        .checked_mul(4)
        .ok_or(AssetError::Limit("DDS output allocation"))?;
    let blocks_x = w.div_ceil(4);
    let payload = &bytes[128..];
    if let Some(stride) = raw_stride {
        let pitch = w
            .checked_mul(stride)
            .ok_or(AssetError::Limit("DDS output allocation"))?;
        if usize::try_from(word(20)).ok() != Some(pitch) {
            return Err(AssetError::Decode("DDS row pitch mismatch".into()));
        }
        let payload_len = pitch
            .checked_mul(h)
            .ok_or(AssetError::Limit("DDS output allocation"))?;
        if payload.len() != payload_len {
            return Err(AssetError::Decode(
                "DDS raw pixel payload length mismatch".into(),
            ));
        }
    } else {
        let blocks_y = h.div_ceil(4);
        let payload_len = blocks_x
            .checked_mul(blocks_y)
            .and_then(|count| count.checked_mul(if bc1 { 8 } else { 16 }))
            .ok_or(AssetError::Limit("DDS block payload"))?;
        if payload.len() != payload_len || usize::try_from(word(20)).ok() != Some(payload_len) {
            if bc1 {
                // Reject malformed DXT1 (including a relabeled BC3-sized payload)
                // as Unsupported, retaining the prior type for that invalid layout.
                return Err(AssetError::Unsupported(
                    "DDS DXT1/BC1 block payload length mismatch".into(),
                ));
            }
            return Err(AssetError::Decode(
                "DDS block payload length mismatch".into(),
            ));
        }
    }

    let mut pixels = Vec::new();
    pixels
        .try_reserve_exact(rgba_len)
        .map_err(|_| AssetError::Limit("DDS output allocation"))?;
    pixels.resize(rgba_len, 0);
    if let Some(stride) = raw_stride {
        let output = pixels.as_chunks_mut::<4>().0;
        if stride == 3 {
            for (dst, src) in output.iter_mut().zip(payload.as_chunks::<3>().0) {
                *dst = [src[2], src[1], src[0], 255];
            }
        } else {
            for (dst, src) in output.iter_mut().zip(payload.as_chunks::<4>().0) {
                *dst = [src[2], src[1], src[0], src[3]];
            }
        }
        return Ok(RgbaImage {
            width,
            height,
            pixels,
        });
    }
    if bc1 {
        decode_dds_bc1_blocks(payload, &mut pixels, w, h, blocks_x);
        return Ok(RgbaImage {
            width,
            height,
            pixels,
        });
    }
    if bc2 {
        decode_dds_bc2_blocks(payload, &mut pixels, w, h, blocks_x);
        return Ok(RgbaImage {
            width,
            height,
            pixels,
        });
    }
    // BC3 always uses four RGB565 colors, regardless of endpoint ordering.
    for (i, block) in payload.as_chunks::<16>().0.iter().enumerate() {
        let a0 = block[0];
        let a1 = block[1];
        let alpha: [u8; 8] = std::array::from_fn(|j| match j {
            0 => a0,
            1 => a1,
            _ if a0 > a1 => dds_mix(a0, a1, 8 - j as u16, 7),
            2..=5 => dds_mix(a0, a1, 6 - j as u16, 5),
            6 => 0,
            _ => 255,
        });
        let alpha_indices = u64::from_le_bytes([
            block[2], block[3], block[4], block[5], block[6], block[7], 0, 0,
        ]);
        let c0 = dds_rgb565(u16::from_le_bytes([block[8], block[9]]));
        let c1 = dds_rgb565(u16::from_le_bytes([block[10], block[11]]));
        let colors = [
            c0,
            c1,
            std::array::from_fn(|j| dds_mix(c0[j], c1[j], 2, 3)),
            std::array::from_fn(|j| dds_mix(c0[j], c1[j], 1, 3)),
        ];
        let color_indices = u32::from_le_bytes([block[12], block[13], block[14], block[15]]);
        let x0 = (i % blocks_x) * 4;
        let y0 = (i / blocks_x) * 4;
        for y in 0..(h - y0).min(4) {
            for x in 0..(w - x0).min(4) {
                let selector = y * 4 + x;
                let rgb = colors[((color_indices >> (2 * selector)) & 3) as usize];
                let a = alpha[((alpha_indices >> (3 * selector)) & 7) as usize];
                let offset = ((y0 + y) * w + x0 + x) * 4;
                pixels[offset..offset + 3].copy_from_slice(&rgb);
                pixels[offset + 3] = a;
            }
        }
    }
    Ok(RgbaImage {
        width,
        height,
        pixels,
    })
}

#[cfg(feature = "ktx2")]
pub(crate) const KTX2_MAGIC: &[u8; 12] = b"\xabKTX 20\xbb\r\n\x1a\n";

#[cfg(feature = "ktx2")]
#[derive(Clone, Copy)]
enum Ktx2Orientation {
    RightDown,
    RightUp,
    LeftDown,
    LeftUp,
}

// Locate only the explicit orientation within already bounded key/value data.
// Unknown well-framed metadata is left to the existing library parser.
#[cfg(feature = "ktx2")]
fn ktx2_raw_orientation(mut kvd: &[u8]) -> Result<Ktx2Orientation> {
    let malformed = AssetError::Invalid("KTX2 key/value entry framing");
    let mut orientation = None;
    while !kvd.is_empty() {
        let entry_len = u32::from_le_bytes(*kvd.first_chunk::<4>().ok_or(malformed.clone())?);
        let entry_len = usize::try_from(entry_len).map_err(|_| malformed.clone())?;
        let body = &kvd[4..];
        let padded_len = entry_len
            .checked_add((4 - entry_len % 4) % 4)
            .ok_or(malformed.clone())?;
        let entry = body.get(..entry_len).ok_or(malformed.clone())?;
        kvd = body.get(padded_len..).ok_or(malformed.clone())?;
        let key_end = entry
            .iter()
            .position(|&byte| byte == 0)
            .filter(|&end| end != 0)
            .ok_or(malformed.clone())?;
        if &entry[..key_end] != b"KTXorientation" {
            continue;
        }
        if orientation.is_some() {
            return Err(AssetError::Invalid("duplicate KTX2 orientation"));
        }
        orientation = Some(match &entry[key_end + 1..] {
            b"rd\0" => Ktx2Orientation::RightDown,
            b"ru\0" => Ktx2Orientation::RightUp,
            b"ld\0" => Ktx2Orientation::LeftDown,
            b"lu\0" => Ktx2Orientation::LeftUp,
            _ => return Err(AssetError::Invalid("KTX2 2D orientation")),
        });
    }
    Ok(orientation.unwrap_or(Ktx2Orientation::RightDown))
}

// Work on the existing exact level-zero RGBA8 copy, preserving whole pixels
// (including RGB under zero alpha). The checked dimensions make every row
// positive and exactly four bytes per texel.
#[cfg(feature = "ktx2")]
fn normalize_ktx2_raw_orientation(pixels: &mut [u8], height: u32, orientation: Ktx2Orientation) {
    match orientation {
        Ktx2Orientation::RightDown => {}
        Ktx2Orientation::RightUp => {
            let height = height as usize;
            let row_bytes = pixels.len() / height;
            for y in 0..height / 2 {
                let (top, bottom) = pixels.split_at_mut((height - 1 - y) * row_bytes);
                top[y * row_bytes..(y + 1) * row_bytes].swap_with_slice(&mut bottom[..row_bytes]);
            }
        }
        Ktx2Orientation::LeftDown => {
            let row_bytes = pixels.len() / height as usize;
            for row in pixels.chunks_exact_mut(row_bytes) {
                row.as_chunks_mut::<4>().0.reverse();
            }
        }
        Ktx2Orientation::LeftUp => pixels.as_chunks_mut::<4>().0.reverse(),
    }
}

// Check sizes before ktx-rs loads or inflates any image data. In particular,
// ZLIB/ZSTD loading otherwise reserves the declared uncompressedByteLength
// before comparing it to the actual decompressed length.
#[cfg(feature = "ktx2")]
fn bounded_ktx2(
    bytes: &[u8],
    limits: Limits,
    raw_orientation: Option<&mut Ktx2Orientation>,
) -> Result<ktx::Texture2> {
    use ktx::dfd::khr_df::{KHR_DF_MODEL_ETC1S, KHR_DF_MODEL_RGBSDA, KHR_DF_MODEL_UASTC};
    use ktx::ktxint::{KtxHeader2, LEVEL_INDEX_ENTRY_SIZE, LevelIndexEntry, ktx_check_header2};
    use ktx::{KTX2_HEADER_SIZE, SupercmpScheme, VkFormat};

    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded KTX2 bytes"));
    }
    if !bytes.starts_with(KTX2_MAGIC) {
        return Err(AssetError::Decode("invalid KTX2 magic".into()));
    }
    let mut header = KtxHeader2::from_bytes(
        bytes
            .first_chunk::<KTX2_HEADER_SIZE>()
            .ok_or(AssetError::Invalid("truncated KTX2 header"))?,
    );
    let width = header.pixel_width;
    let height = header.pixel_height.max(1);
    if width == 0 {
        return Err(AssetError::Decode("zero-sized KTX2 image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("KTX2 image dimensions"));
    }
    (width as usize)
        .checked_mul(height as usize)
        .filter(|&n| n <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("KTX2 image pixels"))?;
    // The APIs return a single 2D RGBA image or 2D GPU mip chain; loading
    // additional faces, slices or layers is unnecessary and not budgeted.
    if header.pixel_depth > 1 || header.layer_count > 1 || header.face_count != 1 {
        return Err(AssetError::Unsupported("KTX2 multiple image planes".into()));
    }
    let declared_levels = header.level_count;
    let declared_2d =
        header.pixel_height != 0 && header.pixel_depth == 0 && header.layer_count == 0;
    ktx_check_header2(&mut header)
        .map_err(|e| AssetError::Decode(format!("KTX2 header: {e:?}")))?;
    // check_header2 normalizes levelCount=0 to one stored level and validates
    // the maximum possible mip count for these dimensions.
    let levels = header.level_count;
    let table_end = (levels as usize)
        .checked_mul(LEVEL_INDEX_ENTRY_SIZE)
        .and_then(|n| KTX2_HEADER_SIZE.checked_add(n))
        .filter(|&end| end <= bytes.len())
        .ok_or(AssetError::Invalid("KTX2 level index outside input"))?;

    // All metadata buffers must be backed by encoded input. Check offsets
    // and lengths, including on wasm32, before calling the library.
    let span = |offset: u64, len: u64, after: usize| {
        let start = usize::try_from(offset).ok()?;
        let len = usize::try_from(len).ok()?;
        if len == 0 || start < after {
            return None;
        }
        let end = start.checked_add(len)?;
        bytes.get(start..end).map(|data| (data, end))
    };
    let dfd_index = header.data_format_descriptor;
    let (dfd, mut metadata_end) = span(
        dfd_index.byte_offset.into(),
        dfd_index.byte_length.into(),
        table_end,
    )
    .ok_or(AssetError::Invalid("KTX2 DFD outside input"))?;
    let mut kvd = &[][..];
    for (index, (offset, len)) in [
        (
            u64::from(header.key_value_data.byte_offset),
            u64::from(header.key_value_data.byte_length),
        ),
        (
            header.supercompression_global_data.byte_offset,
            header.supercompression_global_data.byte_length,
        ),
    ]
    .into_iter()
    .enumerate()
    {
        if len == 0 {
            if offset != 0 {
                return Err(AssetError::Invalid("KTX2 zero-length metadata offset"));
            }
        } else {
            let (metadata, end) = span(offset, len, metadata_end)
                .ok_or(AssetError::Invalid("KTX2 metadata outside input"))?;
            if index == 0 {
                kvd = metadata;
            }
            metadata_end = end;
        }
    }
    // Only the known color formats of these APIs have a defined size bound.
    // Read the basic DFD header from a checked byte range. The full library
    // parser still verifies descriptors and compressed bitstreams.
    let descriptor = dfd
        .first_chunk::<28>()
        .ok_or(AssetError::Invalid("KTX2 basic DFD"))?;
    let model = u32::from(descriptor[12]);
    let scheme = header.supercompression_scheme;
    let rgba = matches!(
        header.vk_format,
        VkFormat::R8G8B8A8_UNORM | VkFormat::R8G8B8A8_SRGB
    ) && model == KHR_DF_MODEL_RGBSDA;
    let etc1s = header.vk_format == VkFormat::UNDEFINED
        && model == KHR_DF_MODEL_ETC1S
        && scheme == SupercmpScheme::BASIS_LZ;
    let uastc = header.vk_format == VkFormat::UNDEFINED && model == KHR_DF_MODEL_UASTC;
    let ordinary_scheme = matches!(
        scheme,
        SupercmpScheme::NONE | SupercmpScheme::ZSTD | SupercmpScheme::ZLIB
    );
    if !(etc1s || ((rgba || uastc) && ordinary_scheme)) || header.type_size != 1 {
        return Err(AssetError::Unsupported(
            "KTX2 unsupported color format or supercompression".into(),
        ));
    }
    if (etc1s || uastc) && declared_levels == 0 {
        return Err(AssetError::Invalid("KTX2 block texture mip count"));
    }

    // Validate the bounded basic descriptor's actual block byte size, as
    // the library uses it for post-inflation alignment. Using its own format
    // parser preserves older supercompressed DFDs with zeroed bytesPlane.
    let block_size = usize::from(u16::from_le_bytes([descriptor[10], descriptor[11]]));
    let basic_end = 4 + block_size;
    let sample_count = block_size
        .checked_sub(24)
        .filter(|n| n % 16 == 0)
        .map(|n| n / 16);
    if (rgba && sample_count != Some(4))
        || (uastc && sample_count != Some(1))
        || (etc1s && !matches!(sample_count, Some(1 | 2)))
        || u32::from_le_bytes(descriptor[..4].try_into().expect("four bytes")) as usize != dfd.len()
    {
        return Err(AssetError::Invalid("KTX2 basic DFD layout"));
    }
    let basic = dfd
        .get(..basic_end)
        .ok_or(AssetError::Invalid("KTX2 basic DFD size"))?;
    let mut words = basic
        .as_chunks::<4>()
        .0
        .iter()
        .map(|word| u32::from_le_bytes(*word))
        .collect::<Vec<_>>();
    words[0] = basic_end as u32;
    let format = ktx::formatsize::FormatSize::init_from_dfd(&mut words)
        .map_err(|e| AssetError::Decode(format!("KTX2 DFD: {e:?}")))?;
    let block_width = if rgba { 1 } else { 4 };
    if format.block_width != block_width
        || format.block_height != block_width
        || format.block_depth != 1
        || (rgba && format.block_size_in_bits != 32)
        || (uastc && format.block_size_in_bits != 128)
    {
        return Err(AssetError::Invalid("KTX2 color block layout"));
    }

    // Compute the exact size of all ordinary levels, including the small
    // mip tail of block-compressed images. BasisLZ has no declared inflated
    // size: its transcode targets have dimensions/block sizes bounded here.
    let mut rgba_total = 0_usize;
    let mut block_total = 0_usize;
    let mut previous_start = bytes.len();
    for (level, entry) in bytes[KTX2_HEADER_SIZE..table_end]
        .as_chunks::<LEVEL_INDEX_ENTRY_SIZE>()
        .0
        .iter()
        .enumerate()
    {
        let info = LevelIndexEntry::from_bytes(entry).expect("complete level entry");
        let (data, end) = span(info.byte_offset, info.byte_length, metadata_end)
            .filter(|(_, end)| *end <= previous_start)
            .ok_or(AssetError::Invalid(
                "KTX2 level outside input or overlapping",
            ))?;
        previous_start = end - data.len();
        let w = (width >> level).max(1) as usize;
        let h = (height >> level).max(1) as usize;
        let rgba_bytes = w
            .checked_mul(h)
            .and_then(|n| n.checked_mul(4))
            .ok_or(AssetError::Limit("KTX2 mip allocation"))?;
        let block_bytes = w
            .div_ceil(4)
            .checked_mul(h.div_ceil(4))
            .and_then(|n| n.checked_mul(16))
            .ok_or(AssetError::Limit("KTX2 mip allocation"))?;
        rgba_total = rgba_total
            .checked_add(rgba_bytes)
            .filter(|&n| n <= isize::MAX as usize)
            .ok_or(AssetError::Limit("KTX2 mip allocation"))?;
        block_total = block_total
            .checked_add(block_bytes)
            .filter(|&n| n <= isize::MAX as usize)
            .ok_or(AssetError::Limit("KTX2 mip allocation"))?;

        if etc1s {
            if info.uncompressed_byte_length != 0 {
                return Err(AssetError::Invalid("KTX2 BasisLZ uncompressed byte length"));
            }
        } else {
            let expected = if rgba { rgba_bytes } else { block_bytes } as u64;
            if info.uncompressed_byte_length > expected {
                return Err(AssetError::Limit("KTX2 decoded level bytes"));
            }
            if info.uncompressed_byte_length != expected
                || (scheme == SupercmpScheme::NONE && info.byte_length != expected)
            {
                return Err(AssetError::Invalid("KTX2 level byte length"));
            }
        }
    }

    // Normalize only ordinary, non-supercompressed, non-array 2D RGBA8
    // decoded by the CPU image API. Leave Basis, supercompression, GPU block
    // transcode and other accepted dimensional layouts unchanged.
    if declared_2d
        && rgba
        && scheme == SupercmpScheme::NONE
        && let Some(orientation) = raw_orientation
    {
        *orientation = ktx2_raw_orientation(kvd)?;
    }

    let tex = ktx::Texture2::create_from_memory(bytes, ktx::KTX_TEXTURE_CREATE_LOAD_IMAGE_DATA_BIT)
        .map_err(|e| AssetError::Decode(format!("KTX2 parse failed: {e:?}")))?;
    if tex.base_width != width
        || tex.base_height != height
        || tex.num_levels != levels
        || tex.num_layers != 1
        || tex.num_faces != 1
        || tex.base_depth != 1
    {
        return Err(AssetError::Invalid("KTX2 decoded layout mismatch"));
    }
    Ok(tex)
}

/// Decodes a KTX2 container (including BasisLZ/ETC1S and UASTC supercompression)
/// into RGBA8 pixels (mip level 0) under `limits`.
/// Ordinary non-supercompressed, non-array 2D RGBA8 normalizes explicit
/// `KTXorientation` (rd, ru, ld, lu) to top-left order; an omitted key retains
/// the default order. Other admitted layouts retain their existing byte order.
/// Only a single image plane with a known RGBA8 or LDR Basis layout is supported;
/// container sizes are checked before loading or inflating any image data.
#[cfg(feature = "ktx2")]
pub fn decode_ktx2(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    use ktx::KtxTexture;
    let mut orientation = Ktx2Orientation::RightDown;
    let mut tex = bounded_ktx2(bytes, limits, Some(&mut orientation))?;

    let width = tex.base_width;
    let height = tex.base_height;
    // checked by bounded_ktx2 before loading, and confirmed against the
    // library's resulting dimensions.
    let expected_rgba = (width as usize)
        .checked_mul(height as usize)
        .and_then(|n| n.checked_mul(4))
        .ok_or(AssetError::Limit("KTX2 output allocation"))?;

    if tex.needs_transcoding() {
        tex.transcode_basis(ktx::defs::TranscodeFmt::RGBA32, 0)
            .map_err(|e| AssetError::Decode(format!("KTX2 Basis transcode failed: {e:?}")))?;
    } else if tex.vk_format != ktx::VkFormat::R8G8B8A8_UNORM
        && tex.vk_format != ktx::VkFormat::R8G8B8A8_SRGB
    {
        return Err(AssetError::Unsupported(format!(
            "non-transcoded KTX2 VkFormat {:?}",
            tex.vk_format
        )));
    }

    let offset = tex
        .get_image_offset(0, 0, 0)
        .map_err(|e| AssetError::Decode(format!("KTX2 mip 0 offset failed: {e:?}")))?;
    let data = tex
        .p_data
        .as_deref()
        .ok_or_else(|| AssetError::Decode("KTX2 missing decoded pixel data".into()))?;
    let slice = data
        .get(offset..offset.saturating_add(expected_rgba))
        .ok_or_else(|| AssetError::Decode("KTX2 mip 0 truncated".into()))?;

    let mut pixels = slice.to_vec();
    if !matches!(orientation, Ktx2Orientation::RightDown) {
        normalize_ktx2_raw_orientation(&mut pixels, height, orientation);
    }
    Ok(RgbaImage {
        width,
        height,
        pixels,
    })
}

/// Target GPU block-compressed format for [`decode_ktx2_compressed`].
#[cfg(feature = "ktx2")]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ktx2CompressedTarget {
    /// 4x4 block-compressed BC7 RGBA (`16` bytes/block; desktop Vulkan/DX12/Metal/WebGPU).
    Bc7Rgba,
    /// 4x4 block-compressed ETC2 RGBA8 (`16` bytes/block; mobile/GLES/WebGPU).
    Etc2Rgba,
    /// 4x4 block-compressed ASTC RGBA (`16` bytes/block; Apple/Android/WebGPU).
    Astc4x4Rgba,
}

/// GPU-ready block-compressed KTX2 mipmap pyramid transcoded without RGBA8 CPU expansion.
#[cfg(feature = "ktx2")]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CompressedKtx2Image {
    /// Base width in texels.
    pub width: u32,
    /// Base height in texels.
    pub height: u32,
    /// Block-compressed format of every mip level.
    pub target: Ktx2CompressedTarget,
    /// Mip chain `(width, height, compressed_bytes)` ordered from level 0 downward.
    pub mips: Vec<(u32, u32, Vec<u8>)>,
}

/// Transcodes a KTX2 BasisLZ/ETC1S or UASTC container directly into GPU block-compressed
/// mipmap bytes (`BC7`, `ETC2`, or `ASTC 4x4`) without RGBA8 CPU expansion.
/// Only a single image plane with a known LDR Basis layout is supported;
/// container sizes are checked before loading or inflating any image data.
#[cfg(feature = "ktx2")]
pub fn decode_ktx2_compressed(
    bytes: &[u8],
    target: Ktx2CompressedTarget,
    limits: Limits,
) -> Result<CompressedKtx2Image> {
    use ktx::KtxTexture;
    let mut tex = bounded_ktx2(bytes, limits, None)?;

    let width = tex.base_width;
    let height = tex.base_height;
    // bounded_ktx2 has already validated the base dimensions and all
    // declared mip sizes before the decoder constructs any image storage.

    let fmt = match target {
        Ktx2CompressedTarget::Bc7Rgba => ktx::defs::TranscodeFmt::BC7_RGBA,
        Ktx2CompressedTarget::Etc2Rgba => ktx::defs::TranscodeFmt::ETC2_RGBA,
        Ktx2CompressedTarget::Astc4x4Rgba => ktx::defs::TranscodeFmt::ASTC_4x4_RGBA,
    };
    if tex.needs_transcoding() {
        tex.transcode_basis(fmt, 0)
            .map_err(|e| AssetError::Decode(format!("KTX2 Basis GPU transcode failed: {e:?}")))?;
    } else {
        return Err(AssetError::Unsupported(
            "KTX2 texture does not require Basis transcoding; use decode_ktx2 for RGBA8".into(),
        ));
    }

    let levels = tex.num_levels.max(1);
    let data = tex
        .p_data
        .as_deref()
        .ok_or_else(|| AssetError::Decode("KTX2 missing transcoded block data".into()))?;
    let mut mips = Vec::with_capacity(levels as usize);
    let mut mw = width;
    let mut mh = height;
    for level in 0..levels {
        let offset = tex
            .get_image_offset(level, 0, 0)
            .map_err(|e| AssetError::Decode(format!("KTX2 mip {level} offset failed: {e:?}")))?;
        let blocks = (mw.div_ceil(4) as usize)
            .checked_mul(mh.div_ceil(4) as usize)
            .and_then(|b| b.checked_mul(16))
            .ok_or(AssetError::Limit("KTX2 mip byte overflow"))?;
        let slice = data
            .get(offset..offset.saturating_add(blocks))
            .ok_or_else(|| AssetError::Decode(format!("KTX2 mip {level} truncated")))?;
        mips.push((mw, mh, slice.to_vec()));
        mw = (mw / 2).max(1);
        mh = (mh / 2).max(1);
    }

    Ok(CompressedKtx2Image {
        width,
        height,
        target,
        mips,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decode_exr_roundtrips_linear_hdr_and_enforces_limits_before_allocation() {
        use exr::prelude::*;
        let mut cursor = std::io::Cursor::new(Vec::<u8>::new());
        let layer = Layer::new(
            (4, 2),
            LayerAttributes::named("rgba"),
            Encoding::FAST_LOSSLESS,
            SpecificChannels::rgb(|pos: Vec2<usize>| {
                let v = (pos.y() * 4 + pos.x()) as f32 * 0.5 + 0.25;
                (v, v * 2.0, v * 4.0)
            }),
        );
        Image::from_layer(layer)
            .write()
            .to_buffered(&mut cursor)
            .expect("write EXR");
        let bytes = cursor.into_inner();

        let decoded = decode_exr(&bytes, Limits::default()).expect("decode EXR");
        assert_eq!((decoded.width, decoded.height), (4, 2));
        assert_eq!(decoded.data.len(), 4 * 2 * 3);
        // Pixel (3, 1): index 7 -> v = 3.75, g = 7.5, b = 15.0 (linear HDR > 1.0 preserved!)
        let off = 7 * 3;
        assert!((decoded.data[off] - 3.75).abs() < 1e-2);
        assert!((decoded.data[off + 1] - 7.5).abs() < 1e-2);
        assert!((decoded.data[off + 2] - 15.0).abs() < 1e-2);

        // Negative control: tight dimension budget rejects before allocating pixels
        let tight = Limits {
            max_image_dimension: 2,
            ..Limits::default()
        };
        assert!(matches!(
            decode_exr(&bytes, tight),
            Err(AssetError::Limit("EXR image dimensions"))
        ));
    }
}
