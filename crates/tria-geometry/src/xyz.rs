//! Bounded, headerless ordinary XYZ/XYZRGB point-cloud import.
use std::mem::size_of;
use tria_math::{Color, Vec3};

use crate::{MeshData, MeshFileError, Vertex};

const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
const MAX_LINE_BYTES: usize = 4096;
const MAX_POINTS: usize = 250_000;
const ASCII_ERROR: &str = "XYZ input must be ASCII text with LF or CRLF";
const POINT_ERROR: &str = "XYZ requires 1 to 250000 points";
const SHAPE_ERROR: &str = "XYZ requires uniform rows of 3 or 6 fields";
const POSITION_ERROR: &str = "XYZ position must be a finite decimal f32";
const RGB_ERROR: &str = "XYZ RGB must be unsigned decimal bytes";
const ALLOCATION_ERROR: &str = "XYZ output allocation failed";

type Result<T> = std::result::Result<T, MeshFileError>;

fn format_error(message: &str) -> MeshFileError {
    MeshFileError::Format(message.into())
}

fn bad<T>(message: &str) -> Result<T> {
    Err(format_error(message))
}

fn strip_sign(bytes: &[u8]) -> &[u8] {
    if matches!(bytes.first(), Some(b'+' | b'-')) {
        &bytes[1..]
    } else {
        bytes
    }
}

// Return the remaining byte slice and whether there was at least one digit.
fn digits(bytes: &[u8]) -> (&[u8], bool) {
    let count = bytes.iter().take_while(|b| b.is_ascii_digit()).count();
    (&bytes[count..], count != 0)
}

fn position(word: &str) -> Result<f32> {
    // Rust's floating parser supplies the represented f32 value; independently
    // admit only the ordinary decimal grammar, including an optional exponent.
    let (mut rest, mut any_digit) = digits(strip_sign(word.as_bytes()));
    if let Some(fraction) = rest.strip_prefix(b".") {
        let (tail, has_fraction) = digits(fraction);
        rest = tail;
        any_digit |= has_fraction;
    }
    if !any_digit {
        return bad(POSITION_ERROR);
    }
    if matches!(rest.first(), Some(b'e' | b'E')) {
        let (tail, has_exponent) = digits(strip_sign(&rest[1..]));
        if !has_exponent {
            return bad(POSITION_ERROR);
        }
        rest = tail;
    }
    if !rest.is_empty() {
        return bad(POSITION_ERROR);
    }
    let value = word
        .parse::<f32>()
        .map_err(|_| format_error(POSITION_ERROR))?;
    if !value.is_finite() {
        return bad(POSITION_ERROR);
    }
    Ok(value)
}

fn channel(word: &str) -> Result<u8> {
    if word.is_empty() || !word.bytes().all(|b| b.is_ascii_digit()) {
        return bad(RGB_ERROR);
    }
    word.parse::<u8>().map_err(|_| format_error(RGB_ERROR))
}

// The first walk validates all fields, including those in the final row,
// without allocating an output stream. The second uses exactly this parser
// to fill the admitted extents in the original record order.
fn walk(
    bytes: &[u8],
    mut emit: impl FnMut([f32; 3], Option<[u8; 3]>),
) -> Result<(usize, bool)> {
    let mut count = 0;
    let mut mode = None;
    for physical in bytes.split_inclusive(|&b| b == b'\n') {
        // Only a CR immediately followed by LF is part of a line delimiter.
        // An unterminated final line is valid, but a final bare CR is not.
        let line = match physical.strip_suffix(b"\n") {
            Some(line) => line.strip_suffix(b"\r").unwrap_or(line),
            None => physical,
        };
        if line.len() > MAX_LINE_BYTES {
            return bad("XYZ physical line exceeds 4096 bytes");
        }
        if !line
            .iter()
            .all(|&b| b.is_ascii_graphic() || matches!(b, b' ' | b'\t'))
        {
            return bad(ASCII_ERROR);
        }
        let text = std::str::from_utf8(line)
            .map_err(|_| format_error(ASCII_ERROR))?
            .trim_ascii();
        // Validate the complete physical line before ignoring comments.
        if text.is_empty() || text.starts_with('#') {
            continue;
        }
        let mut words = text.split_ascii_whitespace();
        let colored = match words.clone().count() {
            3 => false,
            6 => true,
            _ => return bad(SHAPE_ERROR),
        };
        if mode.is_some_and(|previous| previous != colored) {
            return bad(SHAPE_ERROR);
        }
        mode = Some(colored);
        if count == MAX_POINTS {
            return bad(POINT_ERROR);
        }
        let xyz = [
            position(words.next().unwrap_or_default())?,
            position(words.next().unwrap_or_default())?,
            position(words.next().unwrap_or_default())?,
        ];
        let rgb = if colored {
            Some([
                channel(words.next().unwrap_or_default())?,
                channel(words.next().unwrap_or_default())?,
                channel(words.next().unwrap_or_default())?,
            ])
        } else {
            None
        };
        emit(xyz, rgb);
        count += 1;
    }
    match mode {
        Some(colored) => Ok((count, colored)),
        None => bad(POINT_ERROR),
    }
}

fn reserve<T>(count: usize) -> Result<Vec<T>> {
    if count.checked_mul(size_of::<T>()).is_none() {
        return bad(ALLOCATION_ERROR);
    }
    let mut out = Vec::new();
    out.try_reserve_exact(count)
        .map_err(|_| format_error(ALLOCATION_ERROR))?;
    Ok(out)
}

/// Parses one caller-owned ordinary headerless ASCII XYZ or XYZRGB file.
///
/// Every data row has three finite represented decimal F32 coordinates, or
/// three coordinates followed by three unsigned decimal sRGB bytes (0–255).
/// Row widths cannot be mixed. Space, horizontal tab, blank lines and full
/// line `#` comments are admitted, with LF, CRLF or an unterminated final line.
/// The complete file is bounded to 8 MiB, each physical line to 4096 bytes
/// excluding its line terminator, and the point count to 1–250,000. Other
/// controls, non-ASCII text, extra fields and malformed values are rejected.
///
/// The result is independent owned PointList geometry with identity indices,
/// original finite position bits (including signed zero), no point welding,
/// zero normals and UVs, and optional opaque linear RGBA using the existing
/// PCD sRGB-byte conversion. No file or network I/O, implicit format or splat
/// inference, material, pose, or scene creation is performed.
pub fn parse_xyz(bytes: &[u8]) -> Result<MeshData> {
    if bytes.len() > MAX_FILE_BYTES {
        return bad("XYZ source byte limit exceeded");
    }
    let (count, colored) = walk(bytes, |_, _| {})?;
    let mut vertices = reserve(count)?;
    let mut indices = reserve(count)?;
    let mut colors = if colored {
        Some(reserve(count)?)
    } else {
        None
    };
    let emitted = walk(bytes, |xyz, rgb| {
        // The validated point count is below the u32 identity-index extent.
        indices.push(vertices.len() as u32);
        vertices.push(Vertex {
            position: Vec3::from_array(xyz),
            normal: Vec3::ZERO,
            uv: [0.; 2],
        });
        if let (Some(colors), Some([r, g, b])) = (&mut colors, rgb) {
            let c = Color::from_srgb(
                f32::from(r) / 255.,
                f32::from(g) / 255.,
                f32::from(b) / 255.,
                1.,
            );
            colors.push([c.r, c.g, c.b, c.a]);
        }
    })?;
    debug_assert_eq!(emitted, (count, colored));
    let mut mesh = MeshData::from_points(vertices, indices)?;
    mesh.set_colors(colors)?;
    Ok(mesh)
}
