//! Bounded ordinary PCD v0.7 point-cloud import and owned local binary export.
use tria_math::{Color, Vec3};

use crate::{MeshData, MeshFileError, Topology, Vertex};

const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
const MAX_HEADER_BYTES: usize = 16 * 1024;
const MAX_POINTS: usize = 250_000;
const MAX_FIELDS: usize = 7;
const MAX_DECODED_BYTES: usize = MAX_POINTS * MAX_FIELDS * 4;

type Result<T> = std::result::Result<T, MeshFileError>;

fn bad<T>(message: &str) -> Result<T> {
    Err(MeshFileError::Format(format!("PCD {message}")))
}

#[derive(Clone, Copy)]
enum Encoding {
    Ascii,
    Binary,
    BinaryCompressed,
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
                    "binary_compressed" => Encoding::BinaryCompressed,
                    _ => return bad("only ascii, binary and binary_compressed DATA are supported"),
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
    Rgba,
}

#[derive(Clone, Copy)]
enum ColorEncoding {
    RgbUnsigned,
    RgbFloatBits,
    RgbaUnsigned,
}

struct Schema {
    fields: [Field; MAX_FIELDS],
    count: usize,
    points: usize,
    color: Option<ColorEncoding>,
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
    // A valid organized cloud has the same number of records as an ordinary
    // flat cloud. Check the complete positive shape before admitting any body
    // or allocating streams; its grid coordinates are not retained.
    if width == 0
        || height == 0
        || points == 0
        || points > MAX_POINTS
        || width.checked_mul(height) != Some(points)
    {
        // Retain the historical format error for invalid shape declarations.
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
            "rgba" => Field::Rgba,
            _ => return bad("unsupported FIELDS entry"),
        };
        let bit = 1_u8 << field as u8;
        // Exactly one packed-color field may be present. Check before the
        // field-count admission, even when the other six fields are occupied.
        if (field == Field::Rgb && mask & (1_u8 << Field::Rgba as u8) != 0)
            || (field == Field::Rgba && mask & (1_u8 << Field::Rgb as u8) != 0)
        {
            return bad("rgb and rgba fields are mutually exclusive");
        }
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
    let mut color = None;
    for &field in &fields[..count] {
        match (field, types.next()) {
            (Field::Rgb, Some("U")) => color = Some(ColorEncoding::RgbUnsigned),
            (Field::Rgb, Some("F")) => color = Some(ColorEncoding::RgbFloatBits),
            (Field::Rgb, _) => return bad("rgb requires scalar U or F TYPE"),
            (Field::Rgba, Some("U")) => color = Some(ColorEncoding::RgbaUnsigned),
            (Field::Rgba, _) => return bad("rgba requires scalar U TYPE"),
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
        color,
    })
}

#[derive(Default)]
struct Record {
    position: [f32; 3],
    normal: [f32; 3],
    color: u32,
}

impl Record {
    fn set(&mut self, field: Field, bits: u32) -> Result<()> {
        if matches!(field, Field::Rgb | Field::Rgba) {
            // Only rgb is explicitly opaque. rgba is a U32 packed word,
            // including high-bit patterns that are not finite F32 values.
            if field == Field::Rgb && bits & 0xff00_0000 != 0 {
                return bad("rgb must contain only the low 24 packed RGB bits");
            }
            self.color = bits;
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
            Field::Rgb | Field::Rgba => unreachable!("packed color handled above"),
        }
        Ok(())
    }
}

fn ascii_bits(field: Field, color: Option<ColorEncoding>, word: &str) -> Result<u32> {
    if field == Field::Rgba {
        return word
            .parse::<u32>()
            .map_err(|_| MeshFileError::Format("PCD invalid unsigned rgba word".into()));
    }
    if field == Field::Rgb && matches!(color, Some(ColorEncoding::RgbUnsigned)) {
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

enum LzfToken<'a> {
    Literal(&'a [u8]),
    Reference { length: usize, distance: usize },
}

// Parse the complete token grammar against the admitted output extent. The
// first walk uses a no-op emitter (no decoding allocation); the second uses
// the exact same parser to reconstruct the bounded byte stream.
fn walk_lzf<'a>(
    mut input: &'a [u8],
    expected: usize,
    mut emit: impl FnMut(LzfToken<'a>),
) -> Result<()> {
    let mut written = 0;
    while let Some((&control, rest)) = input.split_first() {
        input = rest;
        if control < 32 {
            let length = usize::from(control) + 1;
            let Some((literal, rest)) = input.split_at_checked(length) else {
                return bad("compressed literal is truncated");
            };
            if length > expected - written {
                return bad("compressed literal exceeds declared output");
            }
            emit(LzfToken::Literal(literal));
            written += length;
            input = rest;
        } else {
            let mut length = usize::from(control >> 5);
            if length == 7 {
                let Some((&extra, rest)) = input.split_first() else {
                    return bad("compressed backreference length is truncated");
                };
                length += usize::from(extra);
                input = rest;
            }
            length += 2;
            let Some((&low, rest)) = input.split_first() else {
                return bad("compressed backreference offset is truncated");
            };
            input = rest;
            let distance = (usize::from(control & 31) << 8) + usize::from(low) + 1;
            if distance > written {
                return bad("compressed backreference exceeds available history");
            }
            if length > expected - written {
                return bad("compressed backreference exceeds declared output");
            }
            emit(LzfToken::Reference { length, distance });
            written += length;
        }
    }
    if written != expected {
        return bad("compressed payload does not fill declared output");
    }
    Ok(())
}

fn decoded_lzf_body(body: &[u8], expected: usize) -> Result<Vec<u8>> {
    if expected == 0 || expected > MAX_DECODED_BYTES {
        return bad("compressed output exceeds ordinary PCD bounds");
    }
    let Some((sizes, payload)) = body.split_at_checked(8) else {
        return bad("compressed size prefix is truncated");
    };
    let encoded = usize::try_from(u32::from_le_bytes([sizes[0], sizes[1], sizes[2], sizes[3]]))
        .map_err(|_| MeshFileError::Format("PCD invalid compressed payload size".into()))?;
    let decoded = usize::try_from(u32::from_le_bytes([sizes[4], sizes[5], sizes[6], sizes[7]]))
        .map_err(|_| MeshFileError::Format("PCD invalid compressed output size".into()))?;
    if encoded == 0 || encoded != payload.len() {
        return bad("compressed payload size mismatch");
    }
    if decoded != expected {
        return bad("compressed decoded size mismatch");
    }
    walk_lzf(payload, expected, |_| {})?;
    let mut decoded = reserve(expected)?;
    walk_lzf(payload, expected, |token| match token {
        LzfToken::Literal(literal) => decoded.extend_from_slice(literal),
        LzfToken::Reference { length, distance } => {
            // A match may overlap its own output. The checked distance refers
            // to the already produced prefix at each byte, not a fixed slice.
            for _ in 0..length {
                let byte = decoded[decoded.len() - distance];
                decoded.push(byte);
            }
        }
    })?;
    debug_assert_eq!(decoded.len(), expected);
    Ok(decoded)
}

struct Output {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    colors: Option<Vec<[f32; 4]>>,
    rgba: bool,
}

impl Output {
    fn new(schema: &Schema) -> Result<Self> {
        Ok(Self {
            vertices: reserve(schema.points)?,
            indices: reserve(schema.points)?,
            colors: if schema.color.is_some() {
                Some(reserve(schema.points)?)
            } else {
                None
            },
            rgba: matches!(schema.color, Some(ColorEncoding::RgbaUnsigned)),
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
            let [b, g, r, a] = record.color.to_le_bytes();
            let alpha = if self.rgba { f32::from(a) / 255. } else { 1. };
            let c = Color::from_srgb(
                f32::from(r) / 255.,
                f32::from(g) / 255.,
                f32::from(b) / 255.,
                alpha,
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

/// Parses one bounded ordinary PCD v0.7 cloud as owned static points.
///
/// Supports ASCII, uncompressed little-endian binary, and LZF field-major
/// `binary_compressed` with complete scalar F32 xyz, optional complete F32
/// normals, and one optional packed color field: scalar U32 or F32
/// `rgb` (only the low 24 sRGB bits, with opaque linear alpha), or scalar
/// U32 `rgba` (0xAARRGGBB, sRGB channels and unassociated linear A/255).
/// The color fields are mutually exclusive; rgba is import-only (the
/// bounded exporter still requires exactly representable opaque colors).
/// Positive WIDTH and HEIGHT must multiply exactly to POINTS.
/// Organized grids are flattened in original row-major record order without
/// retaining grid metadata. Field order is independent of output order.
/// Missing normals and UVs become zero; coincident points are retained as
/// distinct identity-indexed points without welding. Files are limited to
/// 8 MiB, headers to 16 KiB, and points to 250000. Compressed input must
/// declare exact encoded and schema-derived decoded lengths (up to 7000000
/// bytes) and a complete valid LZF stream. Unsupported fields, nonidentity
/// viewpoint, nonfinite values and inconsistent declarations or bodies are
/// errors. No file or network I/O,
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
    let (ascii, compressed) = match encoding {
        Encoding::Ascii => {
            let text = std::str::from_utf8(body)
                .map_err(|_| MeshFileError::Format("PCD invalid ASCII body".into()))?;
            if !text.is_ascii() {
                return bad("ASCII body contains non-ASCII text");
            }
            validate_ascii_shape(text, &schema)?;
            (Some(text), None)
        }
        Encoding::Binary => {
            if body.len() != expected {
                return bad("binary body size mismatch");
            }
            (None, None)
        }
        Encoding::BinaryCompressed => (None, Some(decoded_lzf_body(body, expected)?)),
    };
    // No large allocation until file, header, schema, counts and complete body
    // row shape/size (and compressed grammar, when present) are admitted.
    // Parsing failures drop these local streams.
    let mut output = Output::new(&schema)?;
    if let Some(text) = ascii {
        for line in text.lines().filter(|line| !line.trim_ascii().is_empty()) {
            let mut record = Record::default();
            for (&field, word) in fields.iter().zip(line.split_ascii_whitespace()) {
                record.set(field, ascii_bits(field, schema.color, word)?)?;
            }
            output.push(record);
        }
    } else if let Some(decoded) = compressed {
        // PCD compressed data stores one contiguous column per declared
        // scalar field. The checked schema-derived extent implies that every
        // column contains exactly schema.points complete little-endian words.
        let columns = decoded.chunks_exact(schema.points * 4);
        for point in 0..schema.points {
            let mut record = Record::default();
            for (&field, column) in fields.iter().zip(columns.clone()) {
                let word = column.as_chunks::<4>().0[point];
                record.set(field, u32::from_le_bytes(word))?;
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

// Each exported dimension is a positive decimal point count no greater than
// MAX_POINTS. These fixed pieces and six stack digits avoid allocating an
// intermediate header or formatting any vertex before the exact file cap.
const EXPORT_PLAIN_PREFIX: &[u8] = concat!(
    "# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z\n",
    "SIZE 4 4 4 4 4 4\nTYPE F F F F F F\nCOUNT 1 1 1 1 1 1\nWIDTH ",
)
.as_bytes();
const EXPORT_RGB_PREFIX: &[u8] = concat!(
    "# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z rgb\n",
    "SIZE 4 4 4 4 4 4 4\nTYPE F F F F F F U\nCOUNT 1 1 1 1 1 1 1\nWIDTH ",
)
.as_bytes();
const EXPORT_POINTS: &[u8] = b"\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS ";
const EXPORT_DATA: &[u8] = b"\nDATA binary\n";

// Use the parser's own represented linear values, not a lossy inverse
// transfer curve or a requantization tolerance. total_cmp distinguishes
// signed zero. The 256 levels are strictly ordered.
fn srgb8_lattice() -> [f32; 256] {
    std::array::from_fn(|i| Color::from_srgb(i as f32 / 255.0, 0.0, 0.0, 1.0).r)
}

fn exact_rgb8(color: [f32; 4], lattice: &[f32; 256]) -> Option<[u8; 4]> {
    let [r, g, b, a] = color;
    if a.to_bits() != 1.0_f32.to_bits() {
        return None;
    }
    let byte = |value: f32| {
        lattice
            .binary_search_by(|level| level.total_cmp(&value))
            .ok()
            .map(|index| index as u8)
    };
    Some([byte(b)?, byte(g)?, byte(r)?, 0])
}

/// Copies one bounded stored local nonempty point cloud to an owned ordinary
/// PCD v0.7 little-endian binary file.
///
/// The complete file, including its canonical ASCII header, must fit
/// `max_bytes` (at most 8 MiB). At most 250,000 stored points, in explicit
/// identity-index order, are admitted. All represented finite F32 positions
/// and authored normals (including signed zero) are preserved. Optional
/// linear RGBA must represent exactly the parser's opaque sRGB8 lattice;
/// no approximate quantization is performed. Primary UVs must be bitwise
/// positive zero. Extra UV/tangent/skin/morph streams, non-point topology,
/// reordered or repeated index occurrences and empty clouds are rejected.
///
/// The output uses scalar xyz, explicit normal triples and optional U32 RGB
/// (low 24 bits), HEIGHT 1 and identity VIEWPOINT. No organized metadata,
/// sensor/world transform, material, scene, network or compressed export.
/// Size and all representability checks precede the fallible output reserve;
/// this is a file-byte bound, not a total process-memory guarantee.
pub fn to_pcd_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    if max_bytes > MAX_FILE_BYTES {
        return bad("export maxBytes exceeds 8 MiB");
    }
    let vertices = mesh.vertices();
    let points = vertices.len();
    if mesh.topology() != Topology::PointList {
        return bad("export requires identity-indexed nonempty points");
    }
    if !(1..=MAX_POINTS).contains(&points) {
        return bad("export requires 1 to 250000 stored points");
    }
    let indices = mesh.indices();
    if indices.len() != points || !indices.iter().enumerate().all(|(i, &v)| v as usize == i) {
        return bad("export requires identity-indexed nonempty points");
    }
    if mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.tangents().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("export would omit an extra vertex stream");
    }
    if vertices.iter().any(|v| v.uv.map(f32::to_bits) != [0; 2]) {
        return bad("export requires bitwise zero primary UVs");
    }
    mesh.validate()?;

    let colors = mesh.colors();
    let prefix = if colors.is_some() {
        EXPORT_RGB_PREFIX
    } else {
        EXPORT_PLAIN_PREFIX
    };
    let stride = if colors.is_some() { 28 } else { 24 };
    let mut digits = [0_u8; 6];
    let mut start = digits.len();
    let mut count = points;
    while count != 0 {
        start -= 1;
        digits[start] = b'0' + (count % 10) as u8;
        count /= 10;
    }
    let decimal = &digits[start..];
    let header_len = prefix.len() + 2 * decimal.len() + EXPORT_POINTS.len() + EXPORT_DATA.len();
    let total = points
        .checked_mul(stride)
        .and_then(|body| header_len.checked_add(body))
        .ok_or_else(|| MeshFileError::Format("PCD export length overflow".into()))?;
    if total > max_bytes {
        return bad(&format!("export exceeds maxBytes ({max_bytes})"));
    }

    let lattice = colors.map(|_| srgb8_lattice());
    let color_data = colors.zip(lattice.as_ref());
    if let Some((colors, lattice)) = color_data
        && colors
            .iter()
            .any(|&color| exact_rgb8(color, lattice).is_none())
    {
        return bad("export requires opaque exactly representable sRGB8 colors");
    }

    let mut out: Vec<u8> = reserve(total)?;
    out.extend_from_slice(prefix);
    out.extend_from_slice(decimal);
    out.extend_from_slice(EXPORT_POINTS);
    out.extend_from_slice(decimal);
    out.extend_from_slice(EXPORT_DATA);
    for (i, vertex) in vertices.iter().enumerate() {
        for value in vertex
            .position
            .to_array()
            .into_iter()
            .chain(vertex.normal.to_array())
        {
            out.extend_from_slice(&value.to_le_bytes());
        }
        if let Some((colors, lattice)) = color_data {
            let Some(rgb) = exact_rgb8(colors[i], lattice) else {
                return bad("export requires opaque exactly representable sRGB8 colors");
            };
            out.extend_from_slice(&rgb);
        }
    }
    debug_assert_eq!(out.len(), total);
    Ok(out)
}
