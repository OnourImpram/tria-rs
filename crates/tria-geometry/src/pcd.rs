//! Bounded ordinary PCD v0.7 point-cloud import; no compression or implicit I/O.
use tria_math::{Color, Vec3};

use crate::{MeshData, MeshFileError, Vertex};

const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
const MAX_HEADER_BYTES: usize = 16 * 1024;
const MAX_POINTS: usize = 250_000;
const MAX_FIELDS: usize = 7;

type Result<T> = std::result::Result<T, MeshFileError>;

fn bad<T>(message: &str) -> Result<T> {
    Err(MeshFileError::Format(format!("PCD {message}")))
}

#[derive(Clone, Copy)]
enum Encoding {
    Ascii,
    Binary,
}

#[derive(Default)]
struct Header<'a> {
    version: Option<&'a str>,
    fields: Option<&'a str>,
    size: Option<&'a str>,
    types: Option<&'a str>,
    count: Option<&'a str>,
    width: Option<&'a str>,
    height: Option<&'a str>,
    points: Option<&'a str>,
    viewpoint: Option<&'a str>,
}

fn header(bytes: &[u8]) -> Result<(Header<'_>, Encoding, &[u8])> {
    let limit = bytes.len().min(MAX_HEADER_BYTES);
    let mut offset = 0;
    let mut h = Header::default();
    while offset < limit {
        // Never scan binary body or a hostile, unterminated header past the cap.
        let rest = &bytes[offset..limit];
        let Some(end) = rest.iter().position(|&b| b == b'\n') else {
            break;
        };
        let line = &rest[..end];
        offset += end + 1;
        let line = line.strip_suffix(b"\r").unwrap_or(line);
        if !line
            .iter()
            .all(|&b| b.is_ascii_graphic() || matches!(b, b' ' | b'\t'))
        {
            return bad("header must be ASCII text");
        }
        let line = std::str::from_utf8(line)
            .map_err(|_| MeshFileError::Format("PCD invalid header text".into()))?
            .trim_ascii();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let key = line.split_ascii_whitespace().next().unwrap_or_default();
        let value = line[key.len()..].trim_ascii();
        if value.is_empty() {
            return bad("empty header declaration");
        }
        let slot = match key {
            "VERSION" => &mut h.version,
            "FIELDS" => &mut h.fields,
            "SIZE" => &mut h.size,
            "TYPE" => &mut h.types,
            "COUNT" => &mut h.count,
            "WIDTH" => &mut h.width,
            "HEIGHT" => &mut h.height,
            "POINTS" => &mut h.points,
            "VIEWPOINT" => &mut h.viewpoint,
            "DATA" => {
                let encoding = match value {
                    "ascii" => Encoding::Ascii,
                    "binary" => Encoding::Binary,
                    _ => return bad("only ascii and uncompressed binary DATA are supported"),
                };
                return Ok((h, encoding, &bytes[offset..]));
            }
            _ => return bad("unsupported header declaration"),
        };
        if slot.replace(value).is_some() {
            return bad("duplicate header declaration");
        }
    }
    bad("missing DATA or header exceeds 16 KiB")
}

fn dimension(value: Option<&str>) -> Result<usize> {
    let Some(value) = value else {
        return bad("WIDTH, HEIGHT and POINTS are required");
    };
    if !value.bytes().all(|b| b.is_ascii_digit()) {
        return bad("invalid dimension");
    }
    value
        .parse::<usize>()
        .map_err(|_| MeshFileError::Format("PCD invalid dimension".into()))
}

// VIEWPOINT is not interpreted. Check literal decimal zero/one, rather than
// accepting a tiny nonidentity value that happens to round to zero or one.
fn decimal_identity(word: &str, one: bool) -> bool {
    if one && word.starts_with('-') {
        return false;
    }
    let unsigned = word
        .strip_prefix('+')
        .or_else(|| word.strip_prefix('-'))
        .unwrap_or(word);
    let mut parts = unsigned.split(['e', 'E']);
    let mantissa = parts.next().unwrap_or_default();
    let exponent = match parts.next() {
        Some(value) => match value.parse::<i64>() {
            Ok(value) => value,
            Err(_) => return false,
        },
        None => 0,
    };
    if parts.next().is_some() {
        return false;
    }
    let (mut point, mut digit, mut seen_one) = (false, false, false);
    let (mut fractional, mut trailing) = (0_i64, 0_i64);
    for b in mantissa.bytes() {
        match b {
            b'.' if !point => point = true,
            b'0' | b'1' => {
                digit = true;
                if point {
                    fractional += 1;
                }
                if b == b'1' {
                    if !one || seen_one {
                        return false;
                    }
                    seen_one = true;
                } else if seen_one {
                    trailing += 1;
                }
            }
            _ => return false,
        }
    }
    digit && (!one || seen_one && exponent.checked_add(trailing) == Some(fractional))
}

fn identity_viewpoint(value: Option<&str>) -> bool {
    let Some(value) = value else {
        return true;
    };
    let mut words = value.split_ascii_whitespace();
    for one in [false, false, false, true, false, false, false] {
        if !words.next().is_some_and(|word| decimal_identity(word, one)) {
            return false;
        }
    }
    words.next().is_none()
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Field {
    X,
    Y,
    Z,
    NormalX,
    NormalY,
    NormalZ,
    Rgb,
}

#[derive(Clone, Copy)]
enum RgbEncoding {
    Unsigned,
    FloatBits,
}

struct Schema {
    fields: [Field; MAX_FIELDS],
    count: usize,
    points: usize,
    rgb: Option<RgbEncoding>,
}

fn exact_values(value: Option<&str>, count: usize, expected: &str) -> bool {
    let Some(value) = value else {
        return false;
    };
    let mut words = value.split_ascii_whitespace();
    (0..count).all(|_| words.next() == Some(expected)) && words.next().is_none()
}

fn schema(h: &Header<'_>) -> Result<Schema> {
    if !matches!(h.version, Some(".7" | "0.7")) {
        return bad("only VERSION 0.7 is supported");
    }
    let width = dimension(h.width)?;
    let height = dimension(h.height)?;
    let points = dimension(h.points)?;
    if height != 1 || width != points || points == 0 || points > MAX_POINTS {
        return bad(
            "requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS",
        );
    }
    if !identity_viewpoint(h.viewpoint) {
        return bad("only omitted or identity VIEWPOINT is supported");
    }
    let Some(names) = h.fields else {
        return bad("FIELDS is required");
    };
    let mut fields = [Field::X; MAX_FIELDS];
    let mut count = 0;
    let mut mask = 0_u8;
    for name in names.split_ascii_whitespace() {
        let field = match name {
            "x" => Field::X,
            "y" => Field::Y,
            "z" => Field::Z,
            "normal_x" => Field::NormalX,
            "normal_y" => Field::NormalY,
            "normal_z" => Field::NormalZ,
            "rgb" => Field::Rgb,
            _ => return bad("unsupported FIELDS entry"),
        };
        let bit = 1_u8 << field as u8;
        if count == MAX_FIELDS || mask & bit != 0 {
            return bad("duplicate or excessive fields");
        }
        fields[count] = field;
        count += 1;
        mask |= bit;
    }
    // The schema has complete position and optional complete normal triples.
    const XYZ: u8 = 0b0000111;
    const NORMAL: u8 = 0b0111000;
    if mask & XYZ != XYZ || !matches!(mask & NORMAL, 0 | NORMAL) {
        return bad("requires complete xyz and optional complete normal triples");
    }
    if !exact_values(h.size, count, "4")
        || (h.count.is_some() && !exact_values(h.count, count, "1"))
    {
        return bad("requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)");
    }
    let Some(types) = h.types else {
        return bad("TYPE is required");
    };
    let mut types = types.split_ascii_whitespace();
    let mut rgb = None;
    for &field in &fields[..count] {
        match (field, types.next()) {
            (Field::Rgb, Some("U")) => rgb = Some(RgbEncoding::Unsigned),
            (Field::Rgb, Some("F")) => rgb = Some(RgbEncoding::FloatBits),
            (Field::Rgb, _) => return bad("rgb requires scalar U or F TYPE"),
            (_, Some("F")) => {}
            _ => return bad("xyz and normals require scalar F TYPE"),
        }
    }
    if types.next().is_some() {
        return bad("TYPE count differs from FIELDS");
    }
    Ok(Schema {
        fields,
        count,
        points,
        rgb,
    })
}

#[derive(Default)]
struct Record {
    position: [f32; 3],
    normal: [f32; 3],
    rgb: u32,
}

impl Record {
    fn set(&mut self, field: Field, bits: u32) -> Result<()> {
        if field == Field::Rgb {
            // rgb is explicitly opaque: never interpret or silently drop a high byte.
            if bits & 0xff00_0000 != 0 {
                return bad("rgb must contain only the low 24 packed RGB bits");
            }
            self.rgb = bits;
            return Ok(());
        }
        let value = f32::from_bits(bits);
        if !value.is_finite() {
            return bad("nonfinite position or normal");
        }
        match field {
            Field::X => self.position[0] = value,
            Field::Y => self.position[1] = value,
            Field::Z => self.position[2] = value,
            Field::NormalX => self.normal[0] = value,
            Field::NormalY => self.normal[1] = value,
            Field::NormalZ => self.normal[2] = value,
            Field::Rgb => unreachable!("packed RGB handled above"),
        }
        Ok(())
    }
}

fn ascii_bits(field: Field, rgb: Option<RgbEncoding>, word: &str) -> Result<u32> {
    if field == Field::Rgb && matches!(rgb, Some(RgbEncoding::Unsigned)) {
        return word
            .parse::<u32>()
            .map_err(|_| MeshFileError::Format("PCD invalid unsigned rgb word".into()));
    }
    let f = word
        .parse::<f32>()
        .map_err(|_| MeshFileError::Format("PCD invalid float field".into()))?;
    if !f.is_finite() {
        return bad("nonfinite float field");
    }
    // PCD TYPE F rgb is a packed float bit pattern, not a numeric color.
    Ok(f.to_bits())
}

fn validate_ascii_shape(text: &str, schema: &Schema) -> Result<()> {
    let mut count = 0;
    for line in text.lines() {
        let fields = line.split_ascii_whitespace().count();
        if fields == 0 {
            continue;
        }
        if fields != schema.count || count == schema.points {
            return bad("ASCII row field or point count mismatch");
        }
        count += 1;
    }
    if count != schema.points {
        return bad("ASCII point count mismatch");
    }
    Ok(())
}

fn reserve<T>(count: usize) -> Result<Vec<T>> {
    let mut values = Vec::new();
    values
        .try_reserve_exact(count)
        .map_err(|_| MeshFileError::Format("PCD output allocation failed".into()))?;
    Ok(values)
}

struct Output {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    colors: Option<Vec<[f32; 4]>>,
}

impl Output {
    fn new(schema: &Schema) -> Result<Self> {
        Ok(Self {
            vertices: reserve(schema.points)?,
            indices: reserve(schema.points)?,
            colors: if schema.rgb.is_some() {
                Some(reserve(schema.points)?)
            } else {
                None
            },
        })
    }

    fn push(&mut self, record: Record) {
        // The validated 250000-point maximum guarantees a representable identity index.
        self.indices.push(self.vertices.len() as u32);
        self.vertices.push(Vertex {
            position: Vec3::from_array(record.position),
            normal: Vec3::from_array(record.normal),
            uv: [0.; 2],
        });
        if let Some(colors) = &mut self.colors {
            let [b, g, r, _] = record.rgb.to_le_bytes();
            let c = Color::from_srgb(
                f32::from(r) / 255.,
                f32::from(g) / 255.,
                f32::from(b) / 255.,
                1.,
            );
            colors.push([c.r, c.g, c.b, c.a]);
        }
    }

    fn finish(self) -> Result<MeshData> {
        let mut mesh = MeshData::from_points(self.vertices, self.indices)?;
        mesh.set_colors(self.colors)?;
        Ok(mesh)
    }
}

/// Parses one bounded ordinary unorganized PCD v0.7 cloud as owned static points.
///
/// Supports ASCII and uncompressed little-endian binary with complete scalar
/// F32 xyz, optional complete F32 normals, and optional scalar U32 or F32
/// bit-packed `rgb` (only the low 24 bits, interpreted as sRGB, with opaque
/// linear alpha). Field order is independent of output order. Missing normals
/// and UVs become zero; input record order, including coincident points, is
/// retained as identity-indexed points without welding. Files are limited to
/// 8 MiB, headers to 16 KiB, and points to 250000. Unsupported fields,
/// nonidentity viewpoint, organized grids, compression, nonfinite values and
/// inconsistent declarations or bodies are errors. No file or network I/O,
/// scene/material creation, automatic format detection, or splat decoding.
pub fn parse_pcd(bytes: &[u8]) -> Result<MeshData> {
    if bytes.len() > MAX_FILE_BYTES {
        return bad("source file exceeds 8 MiB");
    }
    let (h, encoding, body) = header(bytes)?;
    let schema = schema(&h)?;
    let fields = &schema.fields[..schema.count];
    let stride = schema
        .count
        .checked_mul(4)
        .ok_or_else(|| MeshFileError::Format("PCD record stride overflow".into()))?;
    let expected = schema
        .points
        .checked_mul(stride)
        .ok_or_else(|| MeshFileError::Format("PCD body size overflow".into()))?;
    let ascii = match encoding {
        Encoding::Ascii => {
            let text = std::str::from_utf8(body)
                .map_err(|_| MeshFileError::Format("PCD invalid ASCII body".into()))?;
            if !text.is_ascii() {
                return bad("ASCII body contains non-ASCII text");
            }
            validate_ascii_shape(text, &schema)?;
            Some(text)
        }
        Encoding::Binary => {
            if body.len() != expected {
                return bad("binary body size mismatch");
            }
            None
        }
    };
    // No large allocation until file, header, schema, counts and complete body
    // row shape/size are admitted. Parsing failures drop these local streams.
    let mut output = Output::new(&schema)?;
    if let Some(text) = ascii {
        for line in text.lines().filter(|line| !line.trim_ascii().is_empty()) {
            let mut record = Record::default();
            for (&field, word) in fields.iter().zip(line.split_ascii_whitespace()) {
                record.set(field, ascii_bits(field, schema.rgb, word)?)?;
            }
            output.push(record);
        }
    } else {
        for row in body.chunks_exact(stride) {
            let mut record = Record::default();
            for (&field, &word) in fields.iter().zip(row.as_chunks::<4>().0) {
                record.set(field, u32::from_le_bytes(word))?;
            }
            output.push(record);
        }
    }
    debug_assert_eq!(output.vertices.len(), schema.points);
    output.finish()
}
