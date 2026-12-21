//! Pure-Rust, zero-`unsafe` bounded decoders for Radiance RGBE (`.hdr`) and Truevision TGA (`.tga`).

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
/// Supports both flat RGBE scanlines and adaptive run-length-encoded scanlines
/// (`2, 2, w_hi, w_lo`) and respects sign orientation (`-Y/+Y`, `+X/-X`).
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
    let mut scanline = vec![0u8; w * 4];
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
            let needed = w * 4;
            let raw = bytes
                .get(pos..pos + needed)
                .ok_or_else(|| AssetError::Decode("truncated flat HDR scanline".into()))?;
            scanline.copy_from_slice(raw);
            pos += needed;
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

/// Checks whether `bytes` starts with a structurally plausible TGA header for supported types
/// (`2` uncompressed RGB, `3` uncompressed grey, `10` RLE RGB, `11` RLE grey).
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
    let valid_type_bpp = matches!((image_type, bpp), (2 | 10, 24 | 32) | (3 | 11, 8));
    color_map_type <= 1
        && width > 0
        && height > 0
        && valid_type_bpp
        && (descriptor & 0xc0) == 0
        && alpha_bits <= 8
}

/// Decodes an uncompressed or RLE Truevision TGA image (24/32 bpp RGB or 8 bpp greyscale)
/// into top-left origin RGBA8 pixels under `limits`.
///
/// Truncated payloads return an exact `AssetError::Decode` reporting expected vs actual bytes
/// and never fabricate missing pixel data.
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
    let cmap_length = usize::from(u16::from_le_bytes([bytes[5], bytes[6]]));
    let cmap_entry_bits = usize::from(bytes[7]);
    let width = u32::from(u16::from_le_bytes([bytes[12], bytes[13]]));
    let height = u32::from(u16::from_le_bytes([bytes[14], bytes[15]]));
    let bpp = bytes[16];
    let descriptor = bytes[17];

    if color_map_type > 1 || (descriptor & 0xc0) != 0 {
        return Err(AssetError::Decode("invalid TGA header flags".into()));
    }
    let bytes_per_pixel = match (image_type, bpp) {
        (2 | 10, 24) => 3usize,
        (2 | 10, 32) => 4usize,
        (3 | 11, 8) => 1usize,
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
    let is_rle = matches!(image_type, 10 | 11);
    let top_to_bottom = (descriptor & 0x20) != 0;
    let right_to_left = (descriptor & 0x10) != 0;
    let w = width as usize;
    let h = height as usize;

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
                out[off + 3] = *a;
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
            write_pixel(&mut out, i, &raw[start..start + bytes_per_pixel]);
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
                    write_pixel(&mut out, written + k, &span[start..start + bytes_per_pixel]);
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

#[cfg(feature = "ktx2")]
pub(crate) const KTX2_MAGIC: &[u8; 12] = b"\xabKTX 20\xbb\r\n\x1a\n";

/// Decodes a KTX2 container (including BasisLZ/ETC1S and UASTC supercompression) into
/// top-left origin RGBA8 pixels (mip level 0) under `limits`.
#[cfg(feature = "ktx2")]
pub fn decode_ktx2(bytes: &[u8], limits: Limits) -> Result<RgbaImage> {
    use ktx::KtxTexture;
    if bytes.len() > limits.max_buffer_bytes {
        return Err(AssetError::Limit("encoded KTX2 bytes"));
    }
    if !bytes.starts_with(KTX2_MAGIC) {
        return Err(AssetError::Decode("invalid KTX2 magic".into()));
    }
    let mut tex =
        ktx::Texture2::create_from_memory(bytes, ktx::KTX_TEXTURE_CREATE_LOAD_IMAGE_DATA_BIT)
            .map_err(|e| AssetError::Decode(format!("KTX2 parse failed: {e:?}")))?;

    let width = tex.base_width;
    let height = tex.base_height;
    if width == 0 || height == 0 {
        return Err(AssetError::Decode("zero-sized KTX2 image".into()));
    }
    if width > limits.max_image_dimension || height > limits.max_image_dimension {
        return Err(AssetError::Limit("KTX2 image dimensions"));
    }
    let pixel_count = (width as usize)
        .checked_mul(height as usize)
        .filter(|&n| n <= limits.max_image_pixels)
        .ok_or(AssetError::Limit("KTX2 image pixels"))?;
    let expected_rgba = pixel_count
        .checked_mul(4)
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

    Ok(RgbaImage {
        width,
        height,
        pixels: slice.to_vec(),
    })
}
