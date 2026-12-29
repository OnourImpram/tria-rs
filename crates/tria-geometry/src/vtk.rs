//! Bounded ordinary legacy indexed triangular VTK POLYDATA import.
use std::mem::size_of;
use tria_math::{Color, Vec3};

use crate::{MeshData, MeshFileError, Vertex};

const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
const MAX_CONTROL_LINE: usize = 4096;
const MAX_TITLE: usize = 256;
const MAX_TOKEN: usize = 64;
const MAX_VERTICES: u64 = 250_000;
const MAX_TRIANGLES: u64 = 250_000;

const ASCII_ERROR: &str = "VTK invalid ASCII syntax";
const TOKEN_ERROR: &str = "VTK numeric token exceeds 64 bytes";
const HEADER_ERROR: &str = "VTK invalid legacy header";
const POINTS_ERROR: &str = "VTK expected POINTS N float";
const POSITION_ERROR: &str = "VTK invalid or nonfinite position";
const POSITION_BODY: &str = "VTK position payload length mismatch";
const POLYGONS_ERROR: &str = "VTK expected POLYGONS M S";
const WORD_COUNT_ERROR: &str = "VTK polygon word count mismatch";
const ARITY_ERROR: &str = "VTK triangle arity must be 3";
const INDEX_ERROR: &str = "VTK invalid or out-of-range polygon index";
const POLYGON_BODY: &str = "VTK polygon payload length mismatch";
const POINT_DATA_ERROR: &str = "VTK POINT_DATA count mismatch";
const ATTRIBUTE_ERROR: &str = "VTK invalid or duplicate point attribute";
const NORMAL_ERROR: &str = "VTK invalid or nonfinite normal";
const NORMAL_BODY: &str = "VTK normal payload length mismatch";
const COLOR_ERROR: &str = "VTK color must be finite normalized RGB";
const COLOR_BODY: &str = "VTK color payload length mismatch";
const TRAILING_ERROR: &str = "VTK unsupported or trailing content";
const ALLOCATION_ERROR: &str = "VTK output allocation failed";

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

fn digits(bytes: &[u8]) -> (&[u8], bool) {
    let count = bytes.iter().take_while(|b| b.is_ascii_digit()).count();
    (&bytes[count..], count != 0)
}

// Admit the ordinary represented decimal grammar before parsing F32. In
// particular, named NaN/Inf, hexadecimal numbers and malformed exponents
// cannot be silently interpreted as ordinary data.
fn decimal(word: &str, error: &str) -> Result<f32> {
    let (mut rest, mut any_digit) = digits(strip_sign(word.as_bytes()));
    if let Some(fraction) = rest.strip_prefix(b".") {
        let (tail, has_fraction) = digits(fraction);
        rest = tail;
        any_digit |= has_fraction;
    }
    if !any_digit {
        return bad(error);
    }
    if matches!(rest.first(), Some(b'e' | b'E')) {
        let (tail, has_exponent) = digits(strip_sign(&rest[1..]));
        if !has_exponent {
            return bad(error);
        }
        rest = tail;
    }
    if !rest.is_empty() {
        return bad(error);
    }
    let v = word.parse::<f32>().map_err(|_| format_error(error))?;
    if !v.is_finite() {
        return bad(error);
    }
    Ok(v)
}

fn unsigned(word: &str, error: &str) -> Result<u64> {
    if word.len() > MAX_TOKEN {
        return bad(TOKEN_ERROR);
    }
    if word.is_empty() || !word.bytes().all(|b| b.is_ascii_digit()) {
        return bad(error);
    }
    word.parse::<u64>().map_err(|_| format_error(error))
}

fn fields<'a, const N: usize>(line: Option<&'a str>, error: &str) -> Result<[&'a str; N]> {
    let mut words = line
        .ok_or_else(|| format_error(error))?
        .split_ascii_whitespace();
    let mut a = [""; N];
    for item in &mut a {
        *item = words.next().ok_or_else(|| format_error(error))?;
    }
    if words.next().is_some() {
        return bad(error);
    }
    Ok(a)
}

fn section_name(word: &[u8]) -> bool {
    matches!(
        word,
        b"POINTS"
            | b"POLYGONS"
            | b"POINT_DATA"
            | b"NORMALS"
            | b"COLOR_SCALARS"
            | b"CELL_DATA"
            | b"TRIANGLE_STRIPS"
            | b"VERTICES"
            | b"LINES"
            | b"FIELD"
            | b"SCALARS"
            | b"VECTORS"
            | b"TEXTURE_COORDINATES"
            | b"TENSORS"
            | b"LOOKUP_TABLE"
    )
}

fn numeric_start(word: &[u8]) -> bool {
    word.first()
        .is_some_and(|b| b.is_ascii_digit() || matches!(*b, b'+' | b'-' | b'.'))
        || word.eq_ignore_ascii_case(b"nan")
        || word.eq_ignore_ascii_case(b"inf")
        || word.eq_ignore_ascii_case(b"infinity")
}

// Physical line boundaries are tracked only in admitted ASCII syntax. Binary
// payload bytes are never scanned for text delimiters or section names.
struct Cursor<'a> {
    bytes: &'a [u8],
    pos: usize,
    line_origin: usize,
    line_only_space: bool,
}

impl<'a> Cursor<'a> {
    fn new(bytes: &'a [u8]) -> Self {
        Self {
            bytes,
            pos: 0,
            line_origin: 0,
            line_only_space: true,
        }
    }

    fn remaining(&self) -> &'a [u8] {
        &self.bytes[self.pos..]
    }

    fn newline(&mut self, len: usize) {
        self.pos += len;
        self.line_origin = self.pos;
        self.line_only_space = true;
    }

    fn line(&mut self) -> Result<Option<&'a str>> {
        if self.remaining().is_empty() {
            return Ok(None);
        }
        let remaining = self.remaining();
        let lf = remaining.iter().position(|&b| b == b'\n');
        let raw = &remaining[..lf.unwrap_or(remaining.len())];
        let line = if lf.is_some() {
            raw.strip_suffix(b"\r").unwrap_or(raw)
        } else {
            raw
        };
        // Include leading spaces already consumed by a numeric body iterator
        // when checking the complete physical control-line bound.
        if self.pos - self.line_origin + line.len() > MAX_CONTROL_LINE {
            return bad("VTK control line exceeds 4096 bytes");
        }
        if !line
            .iter()
            .all(|&b| b.is_ascii_graphic() || matches!(b, b' ' | b'\t'))
        {
            return bad(ASCII_ERROR);
        }
        let text = std::str::from_utf8(line).map_err(|_| format_error(ASCII_ERROR))?;
        if let Some(lf) = lf {
            self.newline(lf + 1);
        } else {
            self.pos += raw.len();
            self.line_only_space = false;
        }
        Ok(Some(text))
    }

    fn skip_text_space(&mut self) -> Result<()> {
        loop {
            match self.remaining() {
                [b' ' | b'\t', ..] => self.pos += 1,
                [b'\n', ..] => self.newline(1),
                [b'\r', b'\n', ..] => self.newline(2),
                [first, ..] if !first.is_ascii_graphic() => return bad(ASCII_ERROR),
                _ => return Ok(()),
            }
        }
    }

    fn next_word(&self) -> &'a [u8] {
        let rest = self.remaining();
        let end = rest
            .iter()
            .position(|&b| matches!(b, b' ' | b'\t' | b'\n' | b'\r'))
            .unwrap_or(rest.len());
        &rest[..end]
    }

    fn token(&mut self, body: &str) -> Result<&'a str> {
        self.skip_text_space()?;
        let word = self.next_word();
        if word.is_empty() || (self.line_only_space && section_name(word)) {
            return bad(body);
        }
        if !word.iter().all(u8::is_ascii_graphic) {
            return bad(ASCII_ERROR);
        }
        if word.len() > MAX_TOKEN {
            return bad(TOKEN_ERROR);
        }
        self.pos += word.len();
        self.line_only_space = false;
        std::str::from_utf8(word).map_err(|_| format_error(ASCII_ERROR))
    }

    fn finish_text(&mut self, body: &str) -> Result<()> {
        self.skip_text_space()?;
        if self.remaining().is_empty() {
            return Ok(());
        }
        if !self.line_only_space || numeric_start(self.next_word()) {
            return bad(body);
        }
        Ok(())
    }

    fn binary(&mut self, count: usize, stride: usize, body: &str) -> Result<&'a [u8]> {
        let len = count
            .checked_mul(stride)
            .ok_or_else(|| format_error(body))?;
        let data = self
            .remaining()
            .get(..len)
            .ok_or_else(|| format_error(body))?;
        self.pos += len;
        self.line_only_space = false;
        Ok(data)
    }

    fn finish_binary(&mut self) -> Result<()> {
        match self.remaining() {
            [] => Ok(()),
            [b'\n', ..] => {
                self.newline(1);
                Ok(())
            }
            [b'\r', b'\n', ..] => {
                self.newline(2);
                Ok(())
            }
            _ => bad("VTK section separator missing"),
        }
    }
}

#[derive(Clone, Copy)]
enum Encoding {
    Text,
    Binary,
}

fn vectors(
    c: &mut Cursor<'_>,
    encoding: Encoding,
    count: usize,
    error: &str,
    body: &str,
    mut emit: impl FnMut(usize, [f32; 3]),
) -> Result<()> {
    match encoding {
        Encoding::Text => {
            for i in 0..count {
                let v = [
                    decimal(c.token(body)?, error)?,
                    decimal(c.token(body)?, error)?,
                    decimal(c.token(body)?, error)?,
                ];
                emit(i, v);
            }
            c.finish_text(body)
        }
        Encoding::Binary => {
            let (rows, _) = c.binary(count, 12, body)?.as_chunks::<12>();
            for (i, row) in rows.iter().enumerate() {
                let (words, _) = row.as_chunks::<4>();
                let v = [
                    f32::from_be_bytes(words[0]),
                    f32::from_be_bytes(words[1]),
                    f32::from_be_bytes(words[2]),
                ];
                if !v.iter().all(|x| x.is_finite()) {
                    return bad(error);
                }
                emit(i, v);
            }
            c.finish_binary()
        }
    }
}

fn vertex_index(value: u64, vertex_count: usize) -> Result<u32> {
    if value >= vertex_count as u64 {
        return bad(INDEX_ERROR);
    }
    // Count was validated to be at most 250,000.
    Ok(value as u32)
}

fn triangles(
    c: &mut Cursor<'_>,
    encoding: Encoding,
    count: usize,
    vertex_count: usize,
    mut emit: impl FnMut([u32; 3]),
) -> Result<()> {
    match encoding {
        Encoding::Text => {
            for _ in 0..count {
                if unsigned(c.token(POLYGON_BODY)?, ARITY_ERROR)? != 3 {
                    return bad(ARITY_ERROR);
                }
                let mut row = [0; 3];
                for index in &mut row {
                    *index =
                        vertex_index(unsigned(c.token(POLYGON_BODY)?, INDEX_ERROR)?, vertex_count)?;
                }
                emit(row);
            }
            c.finish_text(POLYGON_BODY)
        }
        Encoding::Binary => {
            let (rows, _) = c.binary(count, 16, POLYGON_BODY)?.as_chunks::<16>();
            for row in rows {
                let (words, _) = row.as_chunks::<4>();
                if i32::from_be_bytes(words[0]) != 3 {
                    return bad(ARITY_ERROR);
                }
                let mut indices = [0; 3];
                for (index, word) in indices.iter_mut().zip(&words[1..]) {
                    let v = i32::from_be_bytes(*word);
                    let v = u64::try_from(v).map_err(|_| format_error(INDEX_ERROR))?;
                    *index = vertex_index(v, vertex_count)?;
                }
                emit(indices);
            }
            c.finish_binary()
        }
    }
}

fn normalized_color(word: &str) -> Result<f32> {
    let v = decimal(word, COLOR_ERROR)?;
    if !(0.0..=1.0).contains(&v) {
        return bad(COLOR_ERROR);
    }
    Ok(v)
}

fn colors(
    c: &mut Cursor<'_>,
    encoding: Encoding,
    count: usize,
    mut emit: impl FnMut([f32; 3]),
) -> Result<()> {
    match encoding {
        Encoding::Text => {
            for _ in 0..count {
                emit([
                    normalized_color(c.token(COLOR_BODY)?)?,
                    normalized_color(c.token(COLOR_BODY)?)?,
                    normalized_color(c.token(COLOR_BODY)?)?,
                ]);
            }
            c.finish_text(COLOR_BODY)
        }
        Encoding::Binary => {
            let (rows, _) = c.binary(count, 3, COLOR_BODY)?.as_chunks::<3>();
            for row in rows {
                emit([
                    f32::from(row[0]) / 255.,
                    f32::from(row[1]) / 255.,
                    f32::from(row[2]) / 255.,
                ]);
            }
            c.finish_binary()
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Shape {
    vertices: usize,
    triangles: usize,
    normals: bool,
    colors: bool,
}

struct Output {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    colors: Option<Vec<[f32; 4]>>,
}

// The first scan uses no output sink. It validates the complete immutable
// input including every optional attribute and final byte. The second scan
// uses the same parser directly into the admitted bounded owned streams.
fn scan(bytes: &[u8], mut out: Option<&mut Output>) -> Result<Shape> {
    let mut c = Cursor::new(bytes);
    if !matches!(
        c.line()?,
        Some("# vtk DataFile Version 2.0" | "# vtk DataFile Version 3.0")
    ) {
        return bad(HEADER_ERROR);
    }
    let title = c.line()?.ok_or_else(|| format_error(HEADER_ERROR))?;
    if title.len() > MAX_TITLE {
        return bad("VTK title exceeds 256 bytes");
    }
    let encoding = match c.line()?.map(str::trim_ascii) {
        Some("ASCII") => Encoding::Text,
        Some("BINARY") => Encoding::Binary,
        _ => return bad("VTK expected ASCII or BINARY"),
    };
    if fields::<2>(c.line()?, "VTK expected DATASET POLYDATA")? != ["DATASET", "POLYDATA"] {
        return bad("VTK expected DATASET POLYDATA");
    }

    let [kind, count, data_type] = fields(c.line()?, POINTS_ERROR)?;
    if kind != "POINTS" || data_type != "float" {
        return bad(POINTS_ERROR);
    }
    let count = unsigned(count, "VTK invalid vertex count")?;
    if count == 0 {
        return bad("VTK invalid vertex count");
    }
    if count > MAX_VERTICES {
        return bad("VTK vertex count exceeds 250000");
    }
    let vertex_count = count as usize;
    vectors(
        &mut c,
        encoding,
        vertex_count,
        POSITION_ERROR,
        POSITION_BODY,
        |_, position| {
            if let Some(out) = out.as_deref_mut() {
                out.vertices.push(Vertex {
                    position: Vec3::from_array(position),
                    normal: Vec3::ZERO,
                    uv: [0.; 2],
                });
            }
        },
    )?;

    let [kind, count, words] = fields(c.line()?, POLYGONS_ERROR)?;
    if kind != "POLYGONS" {
        return bad(POLYGONS_ERROR);
    }
    let count = unsigned(count, "VTK invalid triangle count")?;
    if count == 0 {
        return bad("VTK invalid triangle count");
    }
    if count > MAX_TRIANGLES {
        return bad("VTK triangle count exceeds 250000");
    }
    if unsigned(words, WORD_COUNT_ERROR)?
        != count
            .checked_mul(4)
            .ok_or_else(|| format_error(WORD_COUNT_ERROR))?
    {
        return bad(WORD_COUNT_ERROR);
    }
    let triangle_count = count as usize;
    triangles(&mut c, encoding, triangle_count, vertex_count, |row| {
        if let Some(out) = out.as_deref_mut() {
            out.indices.extend_from_slice(&row);
        }
    })?;

    let mut shape = Shape {
        vertices: vertex_count,
        triangles: triangle_count,
        normals: false,
        colors: false,
    };
    if let Some(line) = c.line()? {
        if line.split_ascii_whitespace().next() != Some("POINT_DATA") {
            return bad(TRAILING_ERROR);
        }
        let [_, count] = fields(Some(line), POINT_DATA_ERROR)?;
        if unsigned(count, POINT_DATA_ERROR)? != vertex_count as u64 {
            return bad(POINT_DATA_ERROR);
        }
        loop {
            if matches!(encoding, Encoding::Text) {
                c.skip_text_space()?;
            }
            let Some(line) = c.line()? else {
                break;
            };
            let [kind, _, data_type] = fields(Some(line), ATTRIBUTE_ERROR)?;
            match kind {
                "NORMALS" if !shape.normals && data_type == "float" => {
                    shape.normals = true;
                    vectors(
                        &mut c,
                        encoding,
                        vertex_count,
                        NORMAL_ERROR,
                        NORMAL_BODY,
                        |i, normal| {
                            if let Some(out) = out.as_deref_mut() {
                                out.vertices[i].normal = Vec3::from_array(normal);
                            }
                        },
                    )?;
                }
                "COLOR_SCALARS" if !shape.colors && data_type == "3" => {
                    shape.colors = true;
                    colors(&mut c, encoding, vertex_count, |rgb| {
                        if let Some(colors) = out.as_deref_mut().and_then(|out| out.colors.as_mut())
                        {
                            let c = Color::from_srgb(rgb[0], rgb[1], rgb[2], 1.);
                            colors.push([c.r, c.g, c.b, c.a]);
                        }
                    })?;
                }
                _ => return bad(ATTRIBUTE_ERROR),
            }
        }
        if !shape.normals && !shape.colors {
            return bad(ATTRIBUTE_ERROR);
        }
    }
    Ok(shape)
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

/// Parses a caller-owned ordinary legacy VTK 2.0 or 3.0 POLYDATA file.
///
/// Supports ASCII and big-endian binary F32 positions, indexed triangles,
/// optional complete authored F32 normals and optional RGB point colors
/// (normalized ASCII sRGB or binary sRGB bytes, converted to opaque linear
/// RGBA). The complete file is limited to 8 MiB, structural lines to 4096
/// bytes, title to 256 bytes, numeric tokens to 64 bytes, and vertices and
/// triangles to 250,000 each. All data is validated before allocating owned
/// output. Stored vertex order, finite represented position/normal bits and
/// ordered triangle occurrences are preserved; absent normal and UV values
/// are zero. No welding, triangulation, arbitrary attributes, cell data,
/// implicit transforms, scene/material creation or network/file access.
pub fn parse_vtk(bytes: &[u8]) -> Result<MeshData> {
    if bytes.len() > MAX_FILE_BYTES {
        return bad("VTK source byte limit exceeded");
    }
    let shape = scan(bytes, None)?;
    let index_count = shape
        .triangles
        .checked_mul(3)
        .ok_or_else(|| format_error(ALLOCATION_ERROR))?;
    let mut out = Output {
        vertices: reserve(shape.vertices)?,
        indices: reserve(index_count)?,
        colors: if shape.colors {
            Some(reserve(shape.vertices)?)
        } else {
            None
        },
    };
    let filled = scan(bytes, Some(&mut out))?;
    debug_assert_eq!(filled, shape);
    let mut mesh = MeshData::from_vertices(out.vertices, out.indices)?;
    mesh.set_colors(out.colors)?;
    Ok(mesh)
}
