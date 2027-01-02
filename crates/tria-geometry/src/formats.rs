//! STL and PLY import and export, and OBJ export, for raw meshes.
//!
//! OBJ import with materials lives in `tria-assets`, and GLB export in `tria`.
use std::{
    collections::HashMap,
    fmt::{self, Write as _},
    str::SplitWhitespace,
};

use tria_math::{Color, Vec3};

use crate::{MeshData, MeshError, Topology, Vertex, polygon::triangulate_within};

/// Most triangles or vertices a file may announce.
const MAX_ITEMS: usize = 1 << 25;

/// Steps for cutting all polygons of a file into triangles, and more for each corner, so
/// that only outlines made to be slow run out.
const CUT_STEPS: u64 = 1 << 26;
const CUT_STEPS_PER_CORNER: u64 = 64;

/// Why a mesh file could not be read.
#[derive(Clone, Debug, PartialEq)]
pub enum MeshFileError {
    /// The content breaks the format. The text says where and what was expected.
    Format(String),
    /// The numbers do not form a valid mesh.
    Mesh(MeshError),
}

impl fmt::Display for MeshFileError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Format(text) => f.write_str(text),
            Self::Mesh(error) => write!(f, "invalid mesh data: {error}"),
        }
    }
}

impl std::error::Error for MeshFileError {}

impl From<MeshError> for MeshFileError {
    fn from(error: MeshError) -> Self {
        Self::Mesh(error)
    }
}

type Result<T> = std::result::Result<T, MeshFileError>;

fn bad<T>(text: impl Into<String>) -> Result<T> {
    Err(MeshFileError::Format(text.into()))
}

fn corners(mesh: &MeshData) -> std::result::Result<&[[u32; 3]], MeshError> {
    if mesh.topology() == Topology::TriangleList {
        Ok(mesh.indices().as_chunks::<3>().0)
    } else {
        Err(MeshError::InvalidIndexCount)
    }
}

/// Triangles with flat normals. A zero or missing file normal is computed.
fn facets(triangles: Vec<([Vec3; 3], Vec3)>, colors: Option<Vec<[f32; 4]>>) -> Result<MeshData> {
    let vertices = triangles.into_iter().flat_map(|(p, given)| {
        let normal = (p[1] - p[0])
            .cross(p[2] - p[0])
            .try_normalize()
            .or(given.try_normalize())
            .unwrap_or(Vec3::ZERO);
        p.map(|position| Vertex {
            position,
            normal,
            uv: [0.0; 2],
        })
    });
    let vertices: Vec<Vertex> = vertices.collect();
    let indices = (0..vertices.len() as u32).collect();
    let mut mesh = MeshData::from_vertices(vertices, indices)?;
    // Attach the facet colors before welding: color is part of vertex identity,
    // just like the flat normal. Equal complete attributes can still share.
    if let Some(colors) = colors {
        mesh.set_colors(Some(colors))?;
    }
    Ok(mesh.welded(0.0)?)
}

/// The explicit Magics-style convention uses a complete COLOR=RGBA marker
/// inside the 80-byte binary header. Never guess colors from attribute words
/// on an unmarked file, since other STL color conventions are incompatible.
fn binary_stl_colors(header: &[u8], records: &[[u8; 50]]) -> Result<Option<Vec<[f32; 4]>>> {
    let Some(marker) = header.windows(10).rfind(|p| p.starts_with(b"COLOR=")) else {
        return Ok(None);
    };
    if records.is_empty() {
        return Ok(None);
    }
    let default = [marker[6], marker[7], marker[8]].map(|v| f32::from(v) / 255.0);
    let alpha = f32::from(marker[9]) / 255.0;
    // This function only receives admitted, whole facet records. Bound and
    // reserve the new per-corner stream before decoding any colors.
    let corners = records
        .len()
        .checked_mul(3)
        .ok_or_else(|| MeshFileError::Format("STL facet color item limit".into()))?;
    let mut colors = Vec::new();
    colors
        .try_reserve_exact(corners)
        .map_err(|_| MeshFileError::Format("STL facet color allocation failed".into()))?;
    for record in records {
        let word = u16::from_le_bytes([record[48], record[49]]);
        let [r, g, b] = if word & 0x8000 != 0 {
            default
        } else {
            [word & 31, (word >> 5) & 31, (word >> 10) & 31].map(|v| f32::from(v) / 31.0)
        };
        let c = Color::from_srgb(r, g, b, alpha);
        colors.extend([[c.r, c.g, c.b, c.a]; 3]);
    }
    Ok(Some(colors))
}

/// Reads a binary or text STL file. Facets keep hard edges.
///
/// Bytes after the facets of a binary file are ignored, and keywords of a text file may be
/// in upper case. ASCII vertices must belong to one explicit facet terminated by
/// `endfacet`; a nested or unfinished facet is rejected. A complete binary-header
/// `COLOR=RGBA` marker admits the Magics-style
/// facet color convention. The last complete marker supplies the default sRGB color and
/// global alpha; facet overrides become linear RGBA vertex colors. Unmarked files and
/// incomplete markers remain colorless. No material blend mode or other color convention
/// is inferred.
///
/// ```
/// use tria_geometry::{MeshData, parse_stl, to_stl};
/// let cube = MeshData::cuboid(1.0, 2.0, 3.0).unwrap();
/// let again = parse_stl(&to_stl(&cube).unwrap()).unwrap();
/// assert_eq!((again.triangle_count(), again.bounds()), (12, cube.bounds()));
/// ```
pub fn parse_stl(bytes: &[u8]) -> Result<MeshData> {
    let start = bytes.trim_ascii_start().get(..5);
    let named_solid = start.is_some_and(|word| word.eq_ignore_ascii_case(b"solid"));
    // A binary file may also begin with "solid", so trust the announced length first. With
    // more bytes than announced, a zero in the head tells it from text.
    if let Some(count) = bytes
        .get(80..84)
        .map(|count| u32::from_le_bytes([count[0], count[1], count[2], count[3]]) as usize)
        .filter(|&count| count <= MAX_ITEMS)
    {
        // The existing cap also keeps the announced byte count representable
        // on 32-bit targets. Do not multiply an unadmitted count.
        let size = 84 + count * 50;
        let longer = bytes.len() > size && count > 0;
        let is_binary = !named_solid || bytes[..84].contains(&0);
        if bytes.len() == size || longer && is_binary {
            let records = bytes[84..size].as_chunks::<50>().0;
            let colors = binary_stl_colors(&bytes[..80], records)?;
            let triangles = records.iter().map(|record| {
                let v = |at: usize| {
                    let n = |k: usize| {
                        let i = at + k * 4;
                        f32::from_le_bytes([record[i], record[i + 1], record[i + 2], record[i + 3]])
                    };
                    Vec3::new(n(0), n(1), n(2))
                };
                ([v(12), v(24), v(36)], v(0))
            });
            return facets(triangles.collect(), colors);
        }
    }
    if !named_solid {
        return bad(format!(
            "not an STL file: {} bytes match neither the binary size nor text that starts \
             with `solid`",
            bytes.len()
        ));
    }
    // Only the name of the solid can hold other characters, and nothing reads it.
    let text = String::from_utf8_lossy(bytes);
    let mut triangles = Vec::new();
    let mut normal = Vec3::ZERO;
    let mut points = Vec::new();
    let mut facet_open = false;
    for (i, line) in text.lines().enumerate() {
        let mut words = line.split_whitespace();
        let word = words.next().unwrap_or_default().to_ascii_lowercase();
        match word.as_str() {
            "facet" => {
                if facet_open {
                    return bad(format!("line {}: previous facet has no `endfacet`", i + 1));
                }
                facet_open = true;
                normal = vector(words.by_ref().skip(1), i + 1).unwrap_or(Vec3::ZERO);
            }
            "vertex" => {
                if !facet_open {
                    return bad(format!("line {}: vertex outside facet", i + 1));
                }
                points.push(vector(words, i + 1)?);
            }
            "endfacet" => {
                let [a, b, c] = points[..] else {
                    return bad(format!(
                        "line {}: a facet has {} corners, expected 3",
                        i + 1,
                        points.len()
                    ));
                };
                triangles.push(([a, b, c], normal));
                points.clear();
                facet_open = false;
            }
            _ => {}
        }
    }
    if facet_open || !points.is_empty() {
        return bad("the last facet has no `endfacet`");
    }
    if triangles.is_empty() {
        return bad("the STL file has no facets");
    }
    facets(triangles, None)
}

fn vector<'a>(mut words: impl Iterator<Item = &'a str>, line: usize) -> Result<Vec3> {
    let mut next = || words.next().and_then(|w| w.parse::<f32>().ok());
    match (next(), next(), next()) {
        (Some(x), Some(y), Some(z)) => Ok(Vec3::new(x, y, z)),
        _ => bad(format!("line {line}: expected three numbers")),
    }
}

/// Writes a binary STL file. STL keeps positions only.
pub fn to_stl(mesh: &MeshData) -> std::result::Result<Vec<u8>, MeshError> {
    let faces = corners(mesh)?;
    let mut out = vec![0; 80];
    out[..14].copy_from_slice(b"Tria.rs binary");
    out.reserve(4 + faces.len() * 50);
    stl_payload(mesh, faces, &mut out);
    Ok(out)
}

/// Writes an owned binary STL file for one nonempty static local triangle mesh.
/// The complete file must fit `max_bytes` (at most 8 MiB). Stored vertices are
/// limited to 250,000, including unreferenced vertices. The 84-byte header and
/// 50-byte facet records are checked before any output storage is reserved.
///
/// STL stores the ordered facet positions and geometric normals, not authored
/// per-vertex normals or primary UVs. Color, tangent, additional UV, skin and
/// morph streams are rejected rather than silently discarded. Point/line and
/// empty triangle meshes are rejected. The historical `to_stl` writer is
/// unchanged, including its permissive behavior and geometric-normal fallback.
/// This exports neither scene transforms nor poses, materials or downloads.
pub fn to_stl_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    if max_bytes > 8 * 1024 * 1024 {
        return bad("STL export maxBytes exceeds 8 MiB");
    }
    let count = mesh.vertices().len();
    if count == 0 || count > 250_000 {
        return bad("STL export requires 1 to 250000 stored vertices");
    }
    let faces = corners(mesh)?;
    if faces.is_empty() {
        return bad("STL export requires nonempty triangles");
    }
    let total = faces
        .len()
        .checked_mul(50)
        .and_then(|n| n.checked_add(84))
        .filter(|&n| n <= max_bytes)
        .ok_or_else(|| {
            MeshFileError::Format(format!("STL export exceeds maxBytes ({max_bytes})"))
        })?;
    if mesh.colors().is_some()
        || mesh.tangents().is_some()
        || mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("STL export would omit an extra vertex stream");
    }
    mesh.validate()?;
    let mut out = Vec::new();
    out.try_reserve_exact(total)
        .map_err(|_| MeshFileError::Format("STL export output allocation failed".into()))?;
    out.extend([0; 80]);
    out[..14].copy_from_slice(b"Tria.rs binary");
    stl_payload(mesh, faces, &mut out);
    debug_assert_eq!(out.len(), total);
    Ok(out)
}

// Match the reader's represented levels exactly. The monotone tables use
// its sRGB transfer, and total_cmp preserves the distinction between zeros.
fn stl_magics_level(value: f32, levels: &[f32]) -> Option<u8> {
    levels
        .binary_search_by(|level| level.total_cmp(&value))
        .ok()
        .map(|index| index as u8)
}

fn stl_magics_rgb(rgb: [f32; 3], levels: &[f32]) -> Option<[u8; 3]> {
    let [r, g, b] = rgb;
    Some([
        stl_magics_level(r, levels)?,
        stl_magics_level(g, levels)?,
        stl_magics_level(b, levels)?,
    ])
}

/// Writes one owned, bounded local binary STL using the explicit Magics-style
/// `COLOR=RGBA` convention. This is distinct from the colorless STL writers.
///
/// The complete file must fit `max_bytes` (at most 8 MiB), with 1–250,000
/// stored vertices and nonempty indexed triangles. Each referenced facet
/// must have bit-identical vertex RGBA, a common exactly representable
/// linear alpha8, and RGB exactly on the reader's linear sRGB555 lattice
/// or one shared sRGB8 default RGB. No approximate quantization occurs.
/// Indexed positions and geometric normals are written in occurrence order;
/// zero components of the computed normals use positive zero. Primary UVs,
/// authored normals and unreferenced vertices are not STL fields. Extra
/// UV/tangent/skin/morph streams, gradients and other colors are rejected.
/// Size and representability are checked before the fallible output reserve.
/// No world/pose bake, material, scene, other color convention or network.
pub fn to_stl_magics_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    if max_bytes > 8 * 1024 * 1024 {
        return bad("STL Magics export maxBytes exceeds 8 MiB");
    }
    if !(1..=250_000).contains(&mesh.vertices().len()) {
        return bad("STL Magics export requires 1 to 250000 stored vertices");
    }
    if mesh.topology() != Topology::TriangleList || mesh.indices().is_empty() {
        return bad("STL Magics export requires nonempty triangles");
    }
    let faces = corners(mesh)?;
    let total = faces
        .len()
        .checked_mul(50)
        .and_then(|n| n.checked_add(84))
        .filter(|&n| n <= max_bytes)
        .ok_or_else(|| {
            MeshFileError::Format(format!("STL Magics export exceeds maxBytes ({max_bytes})"))
        })?;
    if mesh.tangents().is_some()
        || mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("STL Magics export would omit an extra vertex stream");
    }
    let colors = mesh
        .colors()
        .ok_or_else(|| MeshFileError::Format("STL Magics export requires a color stream".into()))?;
    mesh.validate()?;

    let rgb5: [f32; 32] =
        std::array::from_fn(|i| Color::from_srgb(i as f32 / 31.0, 0.0, 0.0, 1.0).r);
    let rgb8: [f32; 256] =
        std::array::from_fn(|i| Color::from_srgb(i as f32 / 255.0, 0.0, 0.0, 1.0).r);
    let alpha8: [f32; 256] = std::array::from_fn(|i| i as f32 / 255.0);
    let mut alpha = None;
    let mut default = None;
    // Preflight every indexed facet without storing additional per-face data.
    for face in faces {
        let color = colors[face[0] as usize];
        let bits = color.map(f32::to_bits);
        if face[1..]
            .iter()
            .any(|&i| colors[i as usize].map(f32::to_bits) != bits)
        {
            return bad("STL Magics export requires bit-identical facet colors");
        }
        let [r, g, b, a] = color;
        let Some(a) = stl_magics_level(a, &alpha8) else {
            return bad("STL Magics export requires common exactly representable alpha8");
        };
        if alpha.is_some_and(|previous| previous != a) {
            return bad("STL Magics export requires common exactly representable alpha8");
        }
        alpha = Some(a);
        if stl_magics_rgb([r, g, b], &rgb5).is_none() {
            let Some(rgb) = stl_magics_rgb([r, g, b], &rgb8) else {
                return bad(
                    "STL Magics export requires exactly representable sRGB555 or one sRGB8 default",
                );
            };
            if default.is_some_and(|previous| previous != rgb) {
                return bad(
                    "STL Magics export requires exactly representable sRGB555 or one sRGB8 default",
                );
            }
            default = Some(rgb);
        }
    }

    let Some(alpha) = alpha else {
        return bad("STL Magics export requires nonempty triangles");
    };
    let mut out = Vec::new();
    out.try_reserve_exact(total)
        .map_err(|_| MeshFileError::Format("STL Magics export output allocation failed".into()))?;
    out.extend([0; 80]);
    out[..14].copy_from_slice(b"Tria.rs binary");
    out[14..20].copy_from_slice(b"COLOR=");
    out[20..23].copy_from_slice(&default.unwrap_or([0; 3]));
    out[23] = alpha;
    out.extend((faces.len() as u32).to_le_bytes());
    // Read only the same immutable, preflighted mesh. Prefer an exact RGB555
    // override whenever possible, otherwise the single admitted default.
    for face in faces {
        let p = face.map(|i| mesh.vertices()[i as usize].position);
        let normal = (p[1] - p[0]).cross(p[2] - p[0]);
        let normal = normal.try_normalize().unwrap_or(Vec3::ZERO);
        // Canonicalize computed zero normal components only. The historical
        // colorless writer and all represented position words remain literal.
        out.extend(
            normal
                .to_array()
                .map(|v| if v == 0.0 { 0.0 } else { v })
                .into_iter()
                .flat_map(f32::to_le_bytes),
        );
        for v in p {
            out.extend(v.to_array().into_iter().flat_map(f32::to_le_bytes));
        }
        let [r, g, b, _] = colors[face[0] as usize];
        let word = stl_magics_rgb([r, g, b], &rgb5).map_or(0x8000_u16, |[r, g, b]| {
            u16::from(r) | (u16::from(g) << 5) | (u16::from(b) << 10)
        });
        out.extend(word.to_le_bytes());
    }
    debug_assert_eq!(out.len(), total);
    Ok(out)
}

// Share exactly the legacy facet encoding; the bounded caller checks the
// complete file size and reserves it before this function emits any records.
fn stl_payload(mesh: &MeshData, faces: &[[u32; 3]], out: &mut Vec<u8>) {
    out.extend((faces.len() as u32).to_le_bytes());
    for face in faces {
        let p = face.map(|i| mesh.vertices()[i as usize].position);
        let normal = (p[1] - p[0]).cross(p[2] - p[0]);
        let normal = normal.try_normalize().unwrap_or(Vec3::ZERO);
        for v in [normal, p[0], p[1], p[2]] {
            out.extend(v.to_array().into_iter().flat_map(f32::to_le_bytes));
        }
        out.extend([0; 2]);
    }
}

/// Files store display colors.
fn srgb([r, g, b, a]: [f32; 4]) -> [f32; 4] {
    Color::new(r, g, b, a).to_srgb()
}

/// Writes a raw Wavefront OBJ mesh with its authored index topology.
/// Triangles use `f` with positions, texture coordinates and normals; each line-list
/// pair uses its own `l` with positions and texture coordinates; each indexed point
/// occurrence uses `p` with a position only. Non-triangle meshes with no indices
/// are rejected rather than implicitly exporting every vertex as a primitive.
/// OBJ counts V upward, so the value is flipped, and holds vertex colors as sRGB from 0
/// to 1 without alpha.
pub fn to_obj(mesh: &MeshData) -> std::result::Result<String, MeshError> {
    if mesh.topology() != Topology::TriangleList && mesh.indices().is_empty() {
        return Err(MeshError::InvalidIndexCount);
    }
    let mut out = String::new();
    // Writing to a String cannot fail.
    obj_payload(mesh, &mut out).expect("writing OBJ to String cannot fail");
    Ok(out)
}

/// Writes one owned UTF-8 Wavefront OBJ file for nonempty static local
/// triangles, lines or indexed point occurrences. The complete file must fit
/// `max_bytes` (at most 8 MiB), with at most 250,000 stored vertices and
/// 750,000 index items. All legacy text records are counted using the same
/// formatter before reserving output storage; other allocations, including
/// transport, are not included in this file-byte budget.
///
/// Position, applicable primary UV and normal records, ordered topology and
/// optional opaque sRGB vertex colors use the existing `to_obj` encoding.
/// Lines omit normals; points omit normals and UVs. Extra streams (tangents,
/// additional UVs, skin and morph), nonopaque or out-of-range linear colors,
/// and empty geometry are rejected instead of silently losing them. The
/// historical `to_obj` writer is unchanged in its admitted records and
/// permissive loss policy. No scene, pose, material, filesystem or download action.
pub fn to_obj_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    if max_bytes > 8 * 1024 * 1024 {
        return bad("OBJ export maxBytes exceeds 8 MiB");
    }
    let count = mesh.vertices().len();
    if count == 0 || count > 250_000 {
        return bad("OBJ export requires 1 to 250000 stored vertices");
    }
    if mesh.indices().is_empty() || mesh.indices().len() > 750_000 {
        return bad("OBJ export requires 1 to 750000 index items");
    }
    if mesh.tangents().is_some()
        || mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("OBJ export would omit an extra vertex stream");
    }
    if mesh.colors().is_some_and(|colors| {
        colors
            .iter()
            .any(|&[r, g, b, a]| a != 1.0 || [r, g, b].iter().any(|c| !(0.0..=1.0).contains(c)))
    }) {
        return bad("OBJ export requires opaque linear RGB in [0, 1]");
    }
    mesh.validate()?;
    let mut size = ObjSize { len: 0, max_bytes };
    obj_payload(mesh, &mut size)
        .map_err(|_| MeshFileError::Format(format!("OBJ export exceeds maxBytes ({max_bytes})")))?;
    let mut out = String::new();
    out.try_reserve_exact(size.len)
        .map_err(|_| MeshFileError::Format("OBJ export output allocation failed".into()))?;
    obj_payload(mesh, &mut out).expect("writing OBJ to String cannot fail");
    debug_assert_eq!(out.len(), size.len);
    Ok(out.into_bytes())
}

// Count the exact UTF-8 bytes emitted by the shared formatter, without
// retaining a per-record buffer or allocating output before complete admission.
struct ObjSize {
    len: usize,
    max_bytes: usize,
}

impl fmt::Write for ObjSize {
    fn write_str(&mut self, text: &str) -> fmt::Result {
        self.len = self
            .len
            .checked_add(text.len())
            .filter(|&n| n <= self.max_bytes)
            .ok_or(fmt::Error)?;
        Ok(())
    }
}

fn obj_payload(mesh: &MeshData, out: &mut impl fmt::Write) -> fmt::Result {
    let topology = mesh.topology();
    out.write_str("# Tria.rs\n")?;
    for (i, v) in mesh.vertices().iter().enumerate() {
        let p = v.position;
        write!(out, "v {} {} {}", p.x, p.y, p.z)?;
        if let Some([r, g, b, _]) = mesh.colors().map(|c| srgb(c[i])) {
            write!(out, " {r} {g} {b}")?;
        }
        out.write_char('\n')?;
    }
    if topology != Topology::PointList {
        for v in mesh.vertices() {
            writeln!(out, "vt {} {}", v.uv[0], 1.0 - v.uv[1])?;
        }
    }
    match topology {
        Topology::TriangleList => {
            for v in mesh.vertices() {
                writeln!(out, "vn {} {} {}", v.normal.x, v.normal.y, v.normal.z)?;
            }
            for face in mesh.indices().as_chunks::<3>().0 {
                let [a, b, c] = face.map(|i| i + 1);
                writeln!(out, "f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")?;
            }
        }
        Topology::LineList => {
            // MeshData already validates paired, in-bounds indices. Distinct
            // pairs are separate OBJ statements, even when they share an end.
            for pair in mesh.indices().as_chunks::<2>().0 {
                let [a, b] = pair.map(|i| u64::from(i) + 1);
                writeln!(out, "l {a}/{a} {b}/{b}")?;
            }
        }
        Topology::PointList => {
            for &index in mesh.indices() {
                let index = u64::from(index) + 1;
                writeln!(out, "p {index}")?;
            }
        }
    }
    Ok(())
}

#[derive(Clone, Copy, PartialEq)]
enum Encoding {
    Text,
    Little,
    Big,
}

#[derive(Clone, Copy)]
enum Scalar {
    I8,
    U8,
    I16,
    U16,
    I32,
    U32,
    F32,
    F64,
}

impl Scalar {
    fn named(name: &str) -> Option<Self> {
        Some(match name {
            "char" | "int8" => Self::I8,
            "uchar" | "uint8" => Self::U8,
            "short" | "int16" => Self::I16,
            "ushort" | "uint16" => Self::U16,
            "int" | "int32" => Self::I32,
            "uint" | "uint32" => Self::U32,
            "float" | "float32" => Self::F32,
            "double" | "float64" => Self::F64,
            _ => return None,
        })
    }

    fn integer_bounds(self) -> Option<(f64, f64)> {
        Some(match self {
            Self::I8 => (f64::from(i8::MIN), f64::from(i8::MAX)),
            Self::U8 => (0., f64::from(u8::MAX)),
            Self::I16 => (f64::from(i16::MIN), f64::from(i16::MAX)),
            Self::U16 => (0., f64::from(u16::MAX)),
            Self::I32 => (f64::from(i32::MIN), f64::from(i32::MAX)),
            Self::U32 => (0., f64::from(u32::MAX)),
            Self::F32 | Self::F64 => return None,
        })
    }

    fn contains_integer(self, value: f64) -> bool {
        value.fract() == 0.
            && self
                .integer_bounds()
                .is_some_and(|(lo, hi)| (lo..=hi).contains(&value))
    }

    /// Full intensity of a color channel stored in this type.
    fn full(self) -> f64 {
        match self {
            Self::I8 => 127.0,
            Self::U8 => 255.0,
            Self::I16 => 32_767.0,
            Self::U16 => 65_535.0,
            Self::I32 => f64::from(i32::MAX),
            Self::U32 => f64::from(u32::MAX),
            Self::F32 | Self::F64 => 1.0,
        }
    }
}

struct Property {
    name: String,
    kind: Scalar,
    /// Type of the length in front of a list.
    count: Option<Scalar>,
}

struct Element {
    name: String,
    count: usize,
    properties: Vec<Property>,
    corner_uv: bool,
    face_color: Option<FaceColorDepth>,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum FaceColorDepth {
    Byte,
    Short,
}

impl FaceColorDepth {
    const fn full(self) -> u16 {
        match self {
            Self::Byte => 255,
            Self::Short => 65_535,
        }
    }

    const fn scalar_error(self) -> &'static str {
        match self {
            Self::Byte => "PLY face color must be an integer of its declared unsigned-byte type",
            Self::Short => "PLY face color must be an integer of its declared unsigned-short type",
        }
    }
}

// These optional vertex naming conventions are recognized only as complete,
// unique scalar groups. Existing property names retain their exact behavior;
// partial optional custom groups are still ignored.
#[derive(Default)]
struct VertexAliases {
    position: bool,
    normal: bool,
    uv: bool,
    color: bool,
}

fn complete_vertex_alias_group(
    element: &Element,
    names: &[&str],
    valid_kind: fn(Scalar) -> bool,
) -> bool {
    names.iter().all(|&name| {
        let mut fields = element.properties.iter().filter(|p| p.name == name);
        fields
            .next()
            .is_some_and(|p| p.count.is_none() && valid_kind(p.kind))
            && fields.next().is_none()
    })
}

fn vertex_aliases(element: &Element) -> Result<VertexAliases> {
    let has = |name: &str| element.properties.iter().any(|p| p.name == name);
    let any = |names: &[&str]| names.iter().copied().any(has);
    let float = |kind| matches!(kind, Scalar::F32 | Scalar::F64);
    let complete = |names: &[&str]| complete_vertex_alias_group(element, names, float);
    let canonical_position = ["x", "y", "z"];
    let short_position = ["px", "py", "pz"];
    let long_position = ["posx", "posy", "posz"];
    let position = if canonical_position.into_iter().all(has) {
        false
    } else if !any(&canonical_position)
        && ((complete(&short_position) && !any(&long_position))
            || (complete(&long_position) && !any(&short_position)))
    {
        true
    } else {
        return bad("PLY element `vertex` needs the properties x, y and z");
    };
    let legacy_rgb = [
        "red",
        "green",
        "blue",
        "r",
        "g",
        "b",
        "diffuse_red",
        "diffuse_green",
        "diffuse_blue",
    ];
    Ok(VertexAliases {
        position,
        normal: !any(&["nx", "ny", "nz"]) && complete(&["normalx", "normaly", "normalz"]),
        uv: !any(&["u", "s", "texture_u", "v", "t", "texture_v"]) && complete(&["tx", "ty"]),
        color: !any(&legacy_rgb)
            && complete_vertex_alias_group(
                element,
                &["diffuse_r", "diffuse_g", "diffuse_b"],
                |kind| matches!(kind, Scalar::U8),
            ),
    })
}

// The optional Stanford/Open3D edge convention uses two named scalar
// vertex indices. Do not adopt edges in a mixed face/strip document: the
// single-topology mesh reader retains its existing triangle result there.
fn edge_endpoint(name: &str) -> Option<usize> {
    match name {
        "vertex1" => Some(0),
        "vertex2" => Some(1),
        _ => None,
    }
}

fn selected_edge_element(element: &Element) -> bool {
    element.name == "edge"
        && element.count != 0
        && element
            .properties
            .iter()
            .any(|property| edge_endpoint(&property.name).is_some())
}

fn checked_edge_total(current: usize, additional: usize, limit: &'static str) -> Result<usize> {
    current
        .checked_add(additional)
        .filter(|&n| n <= MAX_ITEMS)
        .ok_or_else(|| MeshFileError::Format(limit.into()))
}

// The profile is selected only by a nonempty edge element with explicit
// endpoint property names. Check declarations and aggregate item bounds
// before any body read or allocation; never reserve the declared totals.
fn edge_vertex_count(elements: &[Element]) -> Result<Option<usize>> {
    if elements
        .iter()
        .any(|element| element.count != 0 && matches!(element.name.as_str(), "face" | "tristrips"))
    {
        return Ok(None);
    }
    let mut index_count = 0;
    for element in elements.iter().filter(|e| selected_edge_element(e)) {
        let mut seen = [false; 2];
        for property in &element.properties {
            if let Some(slot) = edge_endpoint(&property.name) {
                if seen[slot]
                    || property.count.is_some()
                    || property.kind.integer_bounds().is_none()
                {
                    return bad("PLY edge needs one scalar integer vertex1 and vertex2");
                }
                seen[slot] = true;
            }
        }
        if seen != [true; 2] {
            return bad("PLY edge needs one scalar integer vertex1 and vertex2");
        }
        let additional = element
            .count
            .checked_mul(2)
            .ok_or_else(|| MeshFileError::Format("PLY edge index item limit".into()))?;
        index_count = checked_edge_total(index_count, additional, "PLY edge index item limit")?;
    }
    if index_count == 0 {
        return Ok(None);
    }
    let mut vertex_count = 0;
    for element in elements.iter().filter(|e| e.name == "vertex") {
        vertex_count =
            checked_edge_total(vertex_count, element.count, "PLY edge vertex item limit")?;
    }
    Ok(Some(vertex_count))
}

fn reserve_edge_items<T>(out: &mut Vec<T>, additional: usize, limit: &'static str) -> Result<()> {
    let needed = checked_edge_total(out.len(), additional, limit)?;
    if needed > out.capacity() {
        let target = needed
            .max(out.capacity().saturating_mul(2).max(8))
            .min(MAX_ITEMS);
        out.try_reserve_exact(target - out.len())
            .map_err(|_| MeshFileError::Format("PLY edge allocation failed".into()))?;
    }
    Ok(())
}

// The commonly exchanged face-corner UV convention uses a floating list
// named texcoord and the ordinary face index list. Other unknown properties
// (including a scalar named texcoord) retain the legacy handling.
fn face_corner_schema(element: &Element) -> Result<bool> {
    if element.name != "face"
        || !element
            .properties
            .iter()
            .any(|p| p.name == "texcoord" && p.count.is_some())
    {
        return Ok(false);
    }
    let mut uv = element.properties.iter().filter(|p| p.name == "texcoord");
    let tex = uv.next().expect("selected texcoord list");
    if uv.next().is_some()
        || !matches!(tex.kind, Scalar::F32 | Scalar::F64)
        || !tex
            .count
            .is_some_and(|kind| kind.integer_bounds().is_some())
    {
        return bad("PLY face texcoord must be one floating list with an integer count");
    }
    let mut indices = element
        .properties
        .iter()
        .filter(|p| p.name.starts_with("vertex_ind"));
    let Some(ids) = indices.next() else {
        return bad("PLY face texcoord needs a vertex index list");
    };
    if indices.next().is_some()
        || !matches!(ids.name.as_str(), "vertex_indices" | "vertex_index")
        || ids.kind.integer_bounds().is_none()
        || !ids
            .count
            .is_some_and(|kind| kind.integer_bounds().is_some())
    {
        return bad("PLY face texcoord needs one integer vertex index list");
    }
    Ok(true)
}

// Select only a conventional complete scalar unsigned-byte or unsigned-short
// face RGB(A) group of one depth. Partial or mixed-type groups remain unknown.
fn face_color_channel(name: &str) -> Option<usize> {
    match name {
        "red" => Some(0),
        "green" => Some(1),
        "blue" => Some(2),
        "alpha" => Some(3),
        _ => None,
    }
}

fn face_color_schema(element: &Element) -> Result<Option<FaceColorDepth>> {
    if element.name != "face" {
        return Ok(None);
    }
    let mut byte_rgb = [false; 3];
    let mut short_rgb = [false; 3];
    let mut counts = [0usize; 4];
    let mut byte_alpha = true;
    let mut short_alpha = true;
    for property in &element.properties {
        if let Some(channel) = face_color_channel(&property.name) {
            counts[channel] += 1;
            let byte = matches!(property.kind, Scalar::U8) && property.count.is_none();
            let short = matches!(property.kind, Scalar::U16) && property.count.is_none();
            if channel < 3 {
                byte_rgb[channel] |= byte;
                short_rgb[channel] |= short;
            } else {
                byte_alpha &= byte;
                short_alpha &= short;
            }
        }
    }
    // Preserve the exact legacy byte selection and duplicate/alpha precedence.
    let (depth, supported_alpha, rgb_error, alpha_error) = if byte_rgb.into_iter().all(|v| v) {
        (
            FaceColorDepth::Byte,
            byte_alpha,
            "PLY face color needs one scalar uchar red, green and blue",
            "PLY face color needs at most one scalar uchar alpha",
        )
    } else if short_rgb.into_iter().all(|v| v) {
        (
            FaceColorDepth::Short,
            short_alpha,
            "PLY face color needs one scalar ushort red, green and blue",
            "PLY face color needs at most one scalar ushort alpha",
        )
    } else {
        return Ok(None);
    };
    if counts[..3].iter().any(|&n| n != 1) {
        return bad(rgb_error);
    }
    if counts[3] > 1 {
        return bad(alpha_error);
    }
    if !supported_alpha {
        return Ok(None);
    }
    let mut indices = element
        .properties
        .iter()
        .filter(|p| p.name.starts_with("vertex_ind"));
    let Some(ids) = indices.next() else {
        return bad("PLY face color needs one integer vertex index list");
    };
    if indices.next().is_some()
        || !matches!(ids.name.as_str(), "vertex_indices" | "vertex_index")
        || ids.kind.integer_bounds().is_none()
        || !ids
            .count
            .is_some_and(|kind| kind.integer_bounds().is_some())
    {
        return bad("PLY face color needs one integer vertex index list");
    }
    Ok(Some(depth))
}

fn checked_face_color_total(current: usize, additional: usize) -> Result<usize> {
    current
        .checked_add(additional)
        .filter(|&n| n <= MAX_ITEMS)
        .ok_or_else(|| MeshFileError::Format("PLY face-color item limit".into()))
}

fn reserve_face_color_items<T>(out: &mut Vec<T>, additional: usize) -> Result<()> {
    let needed = checked_face_color_total(out.len(), additional)?;
    if needed > out.capacity() {
        let target = needed
            .max(out.capacity().saturating_mul(2).max(8))
            .min(MAX_ITEMS);
        out.try_reserve_exact(target - out.len())
            .map_err(|_| MeshFileError::Format("PLY face-color allocation failed".into()))?;
    }
    Ok(())
}

// Retain compact byte storage for documents using only the historical color
// schema. A document with any selected short group retains full precision.
// Promoting byte n to short n * 257 represents exactly the same fraction,
// so equivalent colors from separate face elements do not split a seam.
enum FaceColorCorners {
    Byte(Vec<Option<[u8; 4]>>),
    Wide(Vec<Option<[u16; 4]>>),
}

impl FaceColorCorners {
    fn new(depth: FaceColorDepth) -> Self {
        match depth {
            FaceColorDepth::Byte => Self::Byte(Vec::new()),
            FaceColorDepth::Short => Self::Wide(Vec::new()),
        }
    }

    fn len(&self) -> usize {
        match self {
            Self::Byte(colors) => colors.len(),
            Self::Wide(colors) => colors.len(),
        }
    }

    fn reserve_items(&mut self, additional: usize) -> Result<()> {
        match self {
            Self::Byte(colors) => reserve_face_color_items(colors, additional),
            Self::Wide(colors) => reserve_face_color_items(colors, additional),
        }
    }

    fn reserve_bounded(&mut self, additional: usize, limit: usize) -> Result<()> {
        match self {
            Self::Byte(colors) => reserve_ply_bounded(colors, additional, limit, "index item"),
            Self::Wide(colors) => reserve_ply_bounded(colors, additional, limit, "index item"),
        }
    }

    fn resize(&mut self, len: usize, row: Option<(FaceColorDepth, [u16; 4])>) {
        match self {
            Self::Byte(colors) => colors.resize(
                len,
                row.map(|(depth, rgba)| {
                    debug_assert!(depth == FaceColorDepth::Byte);
                    rgba.map(|v| v as u8)
                }),
            ),
            Self::Wide(colors) => colors.resize(
                len,
                row.map(|(depth, rgba)| match depth {
                    FaceColorDepth::Byte => rgba.map(|v| v * 257),
                    FaceColorDepth::Short => rgba,
                }),
            ),
        }
    }

    fn any_colored(&self) -> bool {
        match self {
            Self::Byte(colors) => colors.iter().any(Option::is_some),
            Self::Wide(colors) => colors.iter().any(Option::is_some),
        }
    }

    fn split(
        self,
        vertices: &mut Vec<Vertex>,
        colors: &mut Vec<[f32; 4]>,
        indices: &mut [u32],
        output_limit: Option<usize>,
    ) -> Result<()> {
        match self {
            Self::Byte(corners) => {
                split_face_colors(vertices, colors, indices, corners, 255., output_limit)
            }
            Self::Wide(corners) => {
                split_face_colors(vertices, colors, indices, corners, 65_535., output_limit)
            }
        }
    }
}

// Reserve a conservative upper bound before emitting any polygon/strip
// corners. A selected document also bounds its fallback (uncolored) corners.
fn reserve_face_color_corners(
    indices: &mut Vec<u32>,
    colors: &mut FaceColorCorners,
    count: usize,
) -> Result<()> {
    let upper = count
        .saturating_sub(2)
        .checked_mul(3)
        .ok_or_else(|| MeshFileError::Format("PLY face-color item limit".into()))?;
    // More than one unselected index list may occur in a legacy face, so
    // capacity must account for all already emitted corners in this record.
    reserve_face_color_items(indices, upper)?;
    let pending = indices.len() - colors.len();
    let additional = checked_face_color_total(pending, upper)?;
    colors.reserve_items(additional)
}

// Color seams are resolved after UV seams. Thus the source index already
// denotes the complete position/normal/UV tuple and unrelated source IDs
// never merge. Keep its first effective color and reuse equal later colors.
fn split_face_colors<C: Into<f32>>(
    vertices: &mut Vec<Vertex>,
    colors: &mut Vec<[f32; 4]>,
    indices: &mut [u32],
    corner_colors: Vec<Option<[C; 4]>>,
    full: f32,
    output_limit: Option<usize>,
) -> Result<()> {
    debug_assert_eq!(vertices.len(), colors.len());
    debug_assert_eq!(indices.len(), corner_colors.len());
    // A face override must not hide nonfinite authored vertex colors.
    if colors.iter().flatten().any(|v| !v.is_finite()) {
        return Err(MeshError::NonFiniteVertex.into());
    }
    let mut assigned = Vec::new();
    if let Some(limit) = output_limit {
        reserve_ply_bounded(&mut assigned, vertices.len(), limit, "output vertex")?;
    }
    reserve_face_color_items(&mut assigned, vertices.len())?;
    assigned.resize(vertices.len(), false);
    let mut original = Vec::new();
    if corner_colors.iter().any(Option::is_none) {
        if let Some(limit) = output_limit {
            reserve_ply_bounded(&mut original, colors.len(), limit, "output vertex")?;
        }
        reserve_face_color_items(&mut original, colors.len())?;
        original.extend_from_slice(colors);
    }
    let mut copies = HashMap::<(u32, [u32; 4]), u32>::new();
    for (id, override_color) in indices.iter_mut().zip(corner_colors) {
        let source = *id as usize;
        let color = if let Some(rgba) = override_color {
            let [r, g, b, a] = rgba.map(|v| v.into() / full);
            let c = Color::from_srgb(r, g, b, a);
            [c.r, c.g, c.b, c.a]
        } else {
            original[source]
        };
        if !assigned[source] {
            assigned[source] = true;
            colors[source] = color;
            continue;
        }
        if colors[source] == color {
            continue;
        }
        let key = (*id, color.map(|v| if v == 0. { 0 } else { v.to_bits() }));
        if let Some(&copy) = copies.get(&key) {
            *id = copy;
            continue;
        }
        if let Some(limit) = output_limit {
            reserve_ply_bounded(vertices, 1, limit, "output vertex")?;
            reserve_ply_bounded(colors, 1, limit, "output vertex")?;
        }
        reserve_face_color_items(vertices, 1)?;
        reserve_face_color_items(colors, 1)?;
        copies
            .try_reserve(1)
            .map_err(|_| MeshFileError::Format("PLY face-color allocation failed".into()))?;
        let copy = vertices.len() as u32;
        vertices.push(vertices[source]);
        colors.push(color);
        copies.insert(key, copy);
        *id = copy;
    }
    Ok(())
}

// New face-corner storage is bounded by the existing logical item limit.
// Geometric reservation avoids growing one face at a time while keeping
// the requested capacity at most the limit. Never reserve declared totals.
fn checked_corner_total(current: usize, additional: usize) -> Result<usize> {
    current
        .checked_add(additional)
        .filter(|&n| n <= MAX_ITEMS)
        .ok_or_else(|| MeshFileError::Format("PLY face-corner UV item limit".into()))
}

fn reserve_corner_items<T>(out: &mut Vec<T>, additional: usize) -> Result<()> {
    let needed = checked_corner_total(out.len(), additional)?;
    if needed > out.capacity() {
        let target = needed
            .max(out.capacity().saturating_mul(2).max(8))
            .min(MAX_ITEMS);
        out.try_reserve_exact(target - out.len())
            .map_err(|_| MeshFileError::Format("PLY face-corner UV allocation failed".into()))?;
    }
    Ok(())
}

fn reserve_polygon_corners(
    indices: &mut Vec<u32>,
    uvs: &mut Vec<Option<[f32; 2]>>,
    count: usize,
) -> Result<()> {
    let upper = count
        .saturating_sub(2)
        .checked_mul(3)
        .ok_or_else(|| MeshFileError::Format("PLY face-corner UV item limit".into()))?;
    debug_assert_eq!(indices.len(), uvs.len());
    reserve_corner_items(indices, upper)?;
    reserve_corner_items(uvs, upper)
}

fn top_uv(pair: [f64; 2]) -> Result<[f32; 2]> {
    let [u, v] = pair.map(|n| n as f32);
    let uv = [u, 1. - v];
    if !v.is_finite() || !uv.iter().all(|n| n.is_finite()) {
        return bad("PLY face texcoord must be finite and representable");
    }
    Ok(uv)
}

fn add_face_corner_uvs(
    ids: &[f64],
    values: &[f64],
    vertices: &[Vertex],
    work: &mut u64,
    indices: &mut Vec<u32>,
    uvs: &mut Vec<Option<[f32; 2]>>,
) -> Result<()> {
    if ids.len() < 3 || values.len() != ids.len() * 2 {
        return bad("PLY face texcoord needs exactly two values per polygon corner");
    }
    for &pair in values.as_chunks::<2>().0 {
        top_uv(pair)?;
    }
    let ids = vertex_ids(ids, vertices.len())?;
    reserve_polygon_corners(indices, uvs, ids.len())?;
    *work += ids.len() as u64 * CUT_STEPS_PER_CORNER;
    polygon_corners(&ids, vertices, work, |corner| {
        indices.push(ids[corner]);
        // Pairs were checked before any output was appended. Corner ordinals,
        // not global vertex IDs, remain aligned through triangulation.
        uvs.push(Some(
            top_uv(values.as_chunks::<2>().0[corner]).expect("checked UV"),
        ));
    })
}

// Preserve the source vertex/normal/color identity. A source's first used
// UV keeps its original index; only later different UVs need new vertices.
// The original per-vertex UV is retained for plain faces in a mixed file.
fn split_corner_uvs(
    vertices: &mut Vec<Vertex>,
    colors: Option<&mut Vec<[f32; 4]>>,
    indices: &mut [u32],
    uvs: Vec<Option<[f32; 2]>>,
    output_limit: Option<usize>,
) -> Result<()> {
    debug_assert_eq!(indices.len(), uvs.len());
    // Do not let face UV overrides hide a malformed original vertex stream
    // that the ordinary MeshData constructor would have rejected.
    if vertices.iter().any(|v| !v.uv.iter().all(|v| v.is_finite())) {
        return Err(MeshError::NonFiniteVertex.into());
    }
    let mut colors = colors;
    let mut assigned = Vec::new();
    if let Some(limit) = output_limit {
        reserve_ply_bounded(&mut assigned, vertices.len(), limit, "output vertex")?;
    }
    reserve_corner_items(&mut assigned, vertices.len())?;
    assigned.resize(vertices.len(), false);
    let mut original = Vec::new();
    if uvs.iter().any(Option::is_none) {
        if let Some(limit) = output_limit {
            reserve_ply_bounded(&mut original, vertices.len(), limit, "output vertex")?;
        }
        reserve_corner_items(&mut original, vertices.len())?;
        original.extend(vertices.iter().map(|v| v.uv));
    }
    let mut copies = HashMap::<(u32, [u32; 2]), u32>::new();
    for (id, override_uv) in indices.iter_mut().zip(uvs) {
        let source = *id as usize;
        let uv = override_uv.unwrap_or_else(|| original[source]);
        if !assigned[source] {
            assigned[source] = true;
            vertices[source].uv = uv;
            continue;
        }
        if vertices[source].uv == uv {
            continue;
        }
        let key = (*id, uv.map(|v| if v == 0. { 0 } else { v.to_bits() }));
        if let Some(&copy) = copies.get(&key) {
            *id = copy;
            continue;
        }
        if let Some(limit) = output_limit {
            reserve_ply_bounded(vertices, 1, limit, "output vertex")?;
            if let Some(colors) = &mut colors {
                reserve_ply_bounded(colors, 1, limit, "output vertex")?;
            }
        }
        reserve_corner_items(vertices, 1)?;
        if let Some(colors) = &mut colors {
            reserve_corner_items(colors, 1)?;
        }
        copies
            .try_reserve(1)
            .map_err(|_| MeshFileError::Format("PLY face-corner UV allocation failed".into()))?;
        // MAX_ITEMS is below u32::MAX; all new indices are representable.
        let copy = vertices.len() as u32;
        let mut vertex = vertices[source];
        vertex.uv = uv;
        vertices.push(vertex);
        if let Some(colors) = &mut colors {
            colors.push(colors[source]);
        }
        copies.insert(key, copy);
        *id = copy;
    }
    Ok(())
}

enum Body<'a> {
    Text(SplitWhitespace<'a>),
    Binary(&'a [u8], bool),
}

impl Body<'_> {
    fn next(&mut self, kind: Scalar) -> Result<f64> {
        let ended = || MeshFileError::Format("the PLY file ends too early".into());
        match self {
            Self::Text(words) => {
                let word = words.next().ok_or_else(ended)?;
                word.parse()
                    .or_else(|_| bad(format!("`{word}` in the PLY data is not a number")))
            }
            Self::Binary(bytes, big) => {
                macro_rules! read {
                    ($t:ty) => {{
                        let (head, tail) = bytes.split_first_chunk().ok_or_else(ended)?;
                        *bytes = tail;
                        f64::from(if *big {
                            <$t>::from_be_bytes(*head)
                        } else {
                            <$t>::from_le_bytes(*head)
                        })
                    }};
                }
                Ok(match kind {
                    Scalar::I8 => read!(i8),
                    Scalar::U8 => read!(u8),
                    Scalar::I16 => read!(i16),
                    Scalar::U16 => read!(u16),
                    Scalar::I32 => read!(i32),
                    Scalar::U32 => read!(u32),
                    Scalar::F32 => read!(f32),
                    Scalar::F64 => read!(f64),
                })
            }
        }
    }
}

/// Logical admission limits for the opt-in ordinary PLY mesh reader.
///
/// The default is the fixed Web geometry import profile. Native callers may
/// choose a different profile explicitly; the historical reader and its own
/// format/triangulation limits are unchanged. These are logical work and
/// storage limits, not a bound on total process memory.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PlyImportLimits {
    /// Entire supplied file, including any unused trailing bytes.
    pub max_file_bytes: usize,
    /// Header bytes up to and including the `end_header` line terminator.
    pub max_header_bytes: usize,
    /// Element declarations, including those without retained properties.
    pub max_elements: usize,
    /// Aggregate property declarations in the header.
    pub max_properties: usize,
    /// Aggregate records of retained (nonempty property) elements.
    pub max_records: usize,
    /// Aggregate admitted source vertex records.
    pub max_source_vertices: usize,
    /// Scalar reads, including each list count, list item and ignored field.
    pub max_scalar_items: usize,
    /// Conservative emitted face/strip, edge or point index item bound.
    pub max_indices: usize,
    /// Output vertex count, including both UV and color seam expansions.
    pub max_output_vertices: usize,
    /// Entries of each selected face/strip vertex-index list.
    pub max_polygon_corners: usize,
}

impl Default for PlyImportLimits {
    fn default() -> Self {
        Self {
            max_file_bytes: 8 * 1024 * 1024,
            max_header_bytes: 64 * 1024,
            max_elements: 64,
            max_properties: 512,
            max_records: 1_000_000,
            max_source_vertices: 250_000,
            max_scalar_items: 4_000_000,
            max_indices: 750_000,
            max_output_vertices: 500_000,
            max_polygon_corners: 1024,
        }
    }
}

fn ply_limited_total(current: usize, additional: usize, limit: usize, kind: &str) -> Result<usize> {
    current
        .checked_add(additional)
        .filter(|&n| n <= limit)
        .ok_or_else(|| MeshFileError::Format(format!("PLY {kind} limit exceeded")))
}

// Only the bounded route requests this additional capped, fallible growth.
// Do not reserve an entire declared schema before reading its actual rows.
fn reserve_ply_bounded<T>(
    out: &mut Vec<T>,
    additional: usize,
    limit: usize,
    kind: &str,
) -> Result<()> {
    let needed = ply_limited_total(out.len(), additional, limit, kind)?;
    if needed > out.capacity() {
        let target = needed
            .max(out.capacity().saturating_mul(2).max(8))
            .min(limit);
        out.try_reserve_exact(target - out.len())
            .map_err(|_| MeshFileError::Format(format!("PLY {kind} allocation failed")))?;
    }
    Ok(())
}

fn preflight_ply_records(elements: &[Element], limits: PlyImportLimits) -> Result<()> {
    let mut records = 0;
    let mut vertices = 0;
    let mut minimum_items = 0;
    for element in elements {
        records = ply_limited_total(records, element.count, limits.max_records, "record")?;
        if element.name == "vertex" {
            vertices = ply_limited_total(
                vertices,
                element.count,
                limits.max_source_vertices,
                "source vertex",
            )?;
        }
        // Each property consumes at least one scalar per record (a list count
        // if it is a list). The actual item reads are charged separately.
        let items = element
            .count
            .checked_mul(element.properties.len())
            .ok_or_else(|| MeshFileError::Format("PLY scalar item limit exceeded".into()))?;
        minimum_items =
            ply_limited_total(minimum_items, items, limits.max_scalar_items, "scalar item")?;
    }
    ply_limited_total(0, vertices, limits.max_output_vertices, "output vertex")?;
    Ok(())
}

fn preflight_ply_edges(elements: &[Element], limits: PlyImportLimits) -> Result<()> {
    let mut indices = 0;
    for element in elements.iter().filter(|e| selected_edge_element(e)) {
        let items = element
            .count
            .checked_mul(2)
            .ok_or_else(|| MeshFileError::Format("PLY index item limit exceeded".into()))?;
        indices = ply_limited_total(indices, items, limits.max_indices, "index item")?;
    }
    Ok(())
}

/// Reads a text or binary PLY file with polygons, normals, UVs and colors.
///
/// Colors are taken as sRGB, as other tools do, and become linear. A file without faces
/// gives a point cloud unless it uses explicit edge-only scalar integer `vertex1` and
/// `vertex2` properties, which preserve ordered line pairs and per-vertex attributes.
/// Edges in mixed face/strip files and per-edge attributes remain ignored.
/// Complete scalar floating vertex aliases `px/py/pz` or `posx/posy/posz`,
/// `normalx/normaly/normalz` and `tx/ty`, and scalar unsigned-byte
/// `diffuse_r/diffuse_g/diffuse_b` are recognized only in the absence of the
/// corresponding existing names. Partial optional custom groups stay ignored.
/// The existing position, normal, UV and color conventions take precedence.
/// Missing triangle normals are computed. An ordinary face
/// can supply a floating texcoord list of two values per corner, overriding
/// per-vertex UVs; distinct mappings split vertices after normal generation.
/// Like vertex UVs, V is converted from bottom-up to top-down texture space.
/// A complete scalar unsigned-byte or unsigned-short face RGB(A) group of
/// one depth overrides its own corners in ordinary faces. Other faces keep
/// their vertex colors (or white); distinct colors split vertices after UV
/// seams and normal generation.
/// Texture images and face texture indices are not loaded.
///
/// ```
/// use tria_geometry::{MeshData, parse_ply, to_ply};
/// let mut ball = MeshData::uv_sphere(1.0, 12, 6).unwrap();
/// ball.set_colors(Some(vec![[1.0, 0.5, 0.0, 1.0]; ball.vertices().len()])).unwrap();
/// let again = parse_ply(&to_ply(&ball).unwrap()).unwrap();
/// assert!(again.indices() == ball.indices() && again.colors().is_some());
/// ```
pub fn parse_ply(bytes: &[u8]) -> Result<MeshData> {
    parse_ply_inner(bytes, None)
}

/// Reads ordinary ASCII or binary PLY using the existing mesh semantics,
/// with additional explicit logical input, work and output admission limits.
/// Reuses the native decoder, including its topology and corner attributes.
/// Ordinary selected face/strip connectivity requires parsed integral counts
/// and items in their declared integer domains; the legacy unbounded reader
/// keeps its prior interpretation. This is not the Gaussian-splat reader.
pub fn parse_ply_with_limits(bytes: &[u8], limits: PlyImportLimits) -> Result<MeshData> {
    parse_ply_inner(bytes, Some(limits))
}

fn parse_ply_inner(bytes: &[u8], limits: Option<PlyImportLimits>) -> Result<MeshData> {
    let marker = b"end_header";
    let search = if let Some(limits) = limits {
        ply_limited_total(0, bytes.len(), limits.max_file_bytes, "source byte")?;
        &bytes[..bytes.len().min(limits.max_header_bytes)]
    } else {
        bytes
    };
    // A marker in comment/obj_info text is not the terminator. Keep the
    // existing leading-whitespace tolerance and scan each bounded line once.
    let mut line_start = 0;
    let Some(at) = search
        .split_inclusive(|&byte| byte == b'\n')
        .find_map(|line| {
            let start = line_start;
            line_start += line.len();
            let at = line.windows(marker.len()).position(|w| w == marker)?;
            let prefix = std::str::from_utf8(&line[..at]).ok()?;
            prefix.trim().is_empty().then_some(start + at)
        })
        .filter(|_| bytes.starts_with(b"ply"))
    else {
        if let Some(limits) = limits
            && bytes.starts_with(b"ply")
            && bytes.len() > limits.max_header_bytes
        {
            return bad("PLY header byte limit exceeded");
        }
        return bad("not a PLY file: expected `ply` at the start and an `end_header` line");
    };
    let rest = &bytes[at + marker.len()..];
    let body = match rest {
        [b'\r', b'\n', tail @ ..] | [b'\n' | b'\r', tail @ ..] => tail,
        _ => return bad("`end_header` must end its line"),
    };
    if let Some(limits) = limits {
        ply_limited_total(
            0,
            bytes.len() - body.len(),
            limits.max_header_bytes,
            "header byte",
        )?;
    }
    let Ok(header) = std::str::from_utf8(&bytes[..at]) else {
        return bad("the PLY header is not text");
    };
    let (encoding, mut elements) = ply_header(header, limits)?;
    if let Some(limits) = limits {
        preflight_ply_records(&elements, limits)?;
    }
    let mut has_corner_uv = false;
    let mut face_color_depth = None;
    for element in &mut elements {
        element.corner_uv = face_corner_schema(element)?;
        element.face_color = face_color_schema(element)?;
        has_corner_uv |= element.corner_uv;
        if let Some(depth) = element.face_color
            && (face_color_depth.is_none() || depth == FaceColorDepth::Short)
        {
            face_color_depth = Some(depth);
        }
    }
    let has_face_colors = face_color_depth.is_some();
    if has_corner_uv {
        let mut count = 0;
        for element in elements.iter().filter(|e| e.name == "vertex") {
            count = checked_corner_total(count, element.count)?;
        }
    }
    if has_face_colors {
        let mut count = 0;
        for element in elements.iter().filter(|e| e.name == "vertex") {
            count = checked_face_color_total(count, element.count)?;
        }
    }
    let edge_vertices = edge_vertex_count(&elements)?;
    if let Some(limits) = limits
        && edge_vertices.is_some()
    {
        preflight_ply_edges(&elements, limits)?;
    }
    let mut body = if encoding == Encoding::Text {
        let Ok(text) = std::str::from_utf8(body) else {
            return bad("the PLY data is not text although the header says `ascii`");
        };
        Body::Text(text.split_whitespace())
    } else {
        Body::Binary(body, encoding == Encoding::Big)
    };

    let mut vertices: Vec<Vertex> = Vec::new();
    let mut colors: Vec<[f32; 4]> = Vec::new();
    let mut indices: Vec<u32> = Vec::new();
    let mut edge_indices: Vec<u32> = Vec::new();
    let mut polygon = Vec::new();
    let mut face_indices = Vec::new();
    let mut face_texcoords = Vec::new();
    let mut corner_uvs = has_corner_uv.then(Vec::new);
    let mut face_colors = face_color_depth.map(FaceColorCorners::new);
    let mut work = CUT_STEPS;
    let mut scalar_items = 0;
    let (mut has_normals, mut has_colors) = (false, false);
    for element in &elements {
        let is_vertex = element.name == "vertex";
        let is_face = matches!(element.name.as_str(), "face" | "tristrips");
        let is_strip = element.name == "tristrips";
        let edge_vertex_limit = edge_vertices.filter(|_| selected_edge_element(element));
        let aliases = if is_vertex {
            let aliases = vertex_aliases(element)?;
            let has = |name: &str| element.properties.iter().any(|p| p.name == name);
            has_normals = aliases.normal || ["nx", "ny", "nz"].into_iter().all(has);
            has_colors = aliases.color || has("red") || has("r") || has("diffuse_red");
            aliases
        } else {
            VertexAliases::default()
        };
        for _ in 0..element.count {
            if element.corner_uv {
                face_indices.clear();
                face_texcoords.clear();
            }
            let mut vertex = Vertex {
                position: Vec3::ZERO,
                normal: Vec3::ZERO,
                uv: [0.0; 2],
            };
            let mut color = [1.0; 4];
            let mut face_color = [element.face_color.map_or(255, FaceColorDepth::full); 4];
            let mut endpoints = [0; 2];
            for property in &element.properties {
                if let Some(limits) = limits {
                    scalar_items =
                        ply_limited_total(scalar_items, 1, limits.max_scalar_items, "scalar item")?;
                }
                if let Some(count_kind) = property.count {
                    let count = body.next(count_kind)?;
                    if !(0.0..=65_536.0).contains(&count) {
                        return bad(format!("a PLY list has {count} entries"));
                    }
                    let face_index = is_face && property.name.starts_with("vertex_ind");
                    // The existing corner-UV and face-color profiles already
                    // validate their selected connectivity with specific errors.
                    // Only the ordinary bounded route adds this admission check.
                    let strict_connectivity = limits.is_some()
                        && face_index
                        && !element.corner_uv
                        && element.face_color.is_none();
                    if strict_connectivity && !count_kind.contains_integer(count) {
                        return bad(
                            "PLY connectivity list count must be an integer of its declared type",
                        );
                    }
                    let items = count as usize;
                    if let Some(limits) = limits {
                        // Charge actual list entries before reading or reserving them,
                        // including lists whose fields the mesh representation ignores.
                        scalar_items = ply_limited_total(
                            scalar_items,
                            items,
                            limits.max_scalar_items,
                            "scalar item",
                        )?;
                        if face_index {
                            ply_limited_total(
                                0,
                                items,
                                limits.max_polygon_corners,
                                "polygon corner",
                            )?;
                            let upper =
                                items.saturating_sub(2).checked_mul(3).ok_or_else(|| {
                                    MeshFileError::Format("PLY index item limit exceeded".into())
                                })?;
                            reserve_ply_bounded(
                                &mut indices,
                                upper,
                                limits.max_indices,
                                "index item",
                            )?;
                            // Existing parallel corner streams can lag the current
                            // record's emitted indices. Reserve their same upper bound.
                            if let Some(uvs) = &mut corner_uvs {
                                let pending = indices.len() - uvs.len();
                                let additional = ply_limited_total(
                                    pending,
                                    upper,
                                    limits.max_indices,
                                    "index item",
                                )?;
                                reserve_ply_bounded(
                                    uvs,
                                    additional,
                                    limits.max_indices,
                                    "index item",
                                )?;
                            }
                            if let Some(colors) = &mut face_colors {
                                let pending = indices.len() - colors.len();
                                let additional = ply_limited_total(
                                    pending,
                                    upper,
                                    limits.max_indices,
                                    "index item",
                                )?;
                                colors.reserve_bounded(additional, limits.max_indices)?;
                            }
                        }
                    }
                    if element.corner_uv
                        && (property.name == "texcoord" || property.name.starts_with("vertex_ind"))
                    {
                        if !count_kind.contains_integer(count) {
                            return bad(
                                "PLY face-corner list count must be an integer of its declared type",
                            );
                        }
                        let is_index = property.name != "texcoord";
                        let list = if is_index {
                            &mut face_indices
                        } else {
                            &mut face_texcoords
                        };
                        if let Some(limits) = limits {
                            reserve_ply_bounded(
                                list,
                                items,
                                limits.max_scalar_items,
                                "scalar item",
                            )?;
                        }
                        reserve_corner_items(list, items)?;
                        for _ in 0..items {
                            let value = body.next(property.kind)?;
                            if is_index && !property.kind.contains_integer(value) {
                                return bad(
                                    "PLY face texcoord vertex index must be an integer of its declared type",
                                );
                            }
                            list.push(value);
                        }
                        continue;
                    }
                    if element.face_color.is_some()
                        && face_index
                        && !count_kind.contains_integer(count)
                    {
                        return bad(
                            "PLY face-color list count must be an integer of its declared type",
                        );
                    }
                    polygon.clear();
                    if let Some(limits) = limits {
                        reserve_ply_bounded(
                            &mut polygon,
                            items,
                            limits.max_scalar_items,
                            "scalar item",
                        )?;
                    }
                    for _ in 0..items {
                        let value = body.next(property.kind)?;
                        if element.face_color.is_some()
                            && face_index
                            && !property.kind.contains_integer(value)
                        {
                            return bad(
                                "PLY face-color vertex index must be an integer of its declared type",
                            );
                        }
                        if strict_connectivity && !property.kind.contains_integer(value) {
                            return bad(
                                "PLY connectivity vertex index must be an integer of its declared type",
                            );
                        }
                        polygon.push(value);
                    }
                    if face_index {
                        if let Some(colors) = &mut face_colors {
                            reserve_face_color_corners(&mut indices, colors, polygon.len())?;
                        }
                        if let Some(uvs) = &mut corner_uvs {
                            reserve_polygon_corners(&mut indices, uvs, polygon.len())?;
                        }
                        if is_strip {
                            add_strips(&polygon, vertices.len(), &mut indices)?;
                        } else {
                            work += polygon.len() as u64 * CUT_STEPS_PER_CORNER;
                            add_polygon(&polygon, &vertices, &mut work, &mut indices)?;
                        }
                        if let Some(uvs) = &mut corner_uvs {
                            uvs.resize(indices.len(), None);
                        }
                    }
                    continue;
                }
                let value = body.next(property.kind)?;
                if let Some(count) = edge_vertex_limit
                    && let Some(slot) = edge_endpoint(&property.name)
                {
                    if !property.kind.contains_integer(value) || value < 0.0 {
                        return bad(
                            "PLY edge endpoint must be a nonnegative integer of its declared type",
                        );
                    }
                    if value >= count as f64 {
                        return bad("PLY edge endpoint outside vertex array");
                    }
                    endpoints[slot] = value as u32;
                }
                if let Some(depth) = element.face_color
                    && let Some(channel) = face_color_channel(&property.name)
                {
                    if !property.kind.contains_integer(value) {
                        return bad(depth.scalar_error());
                    }
                    face_color[channel] = value as u16;
                }
                let share = (value / property.kind.full()) as f32;
                let plain = value as f32;
                if !is_vertex {
                    continue;
                }
                match property.name.as_str() {
                    "x" => vertex.position.x = plain,
                    "y" => vertex.position.y = plain,
                    "z" => vertex.position.z = plain,
                    "px" | "posx" if aliases.position => vertex.position.x = plain,
                    "py" | "posy" if aliases.position => vertex.position.y = plain,
                    "pz" | "posz" if aliases.position => vertex.position.z = plain,
                    "nx" => vertex.normal.x = plain,
                    "ny" => vertex.normal.y = plain,
                    "nz" => vertex.normal.z = plain,
                    "normalx" if aliases.normal => vertex.normal.x = plain,
                    "normaly" if aliases.normal => vertex.normal.y = plain,
                    "normalz" if aliases.normal => vertex.normal.z = plain,
                    "u" | "s" | "texture_u" => vertex.uv[0] = plain,
                    "v" | "t" | "texture_v" => vertex.uv[1] = 1.0 - plain,
                    "tx" if aliases.uv => vertex.uv[0] = plain,
                    "ty" if aliases.uv => vertex.uv[1] = 1.0 - plain,
                    "red" | "r" | "diffuse_red" => color[0] = share,
                    "green" | "g" | "diffuse_green" => color[1] = share,
                    "blue" | "b" | "diffuse_blue" => color[2] = share,
                    name @ ("diffuse_r" | "diffuse_g" | "diffuse_b") if aliases.color => {
                        if !property.kind.contains_integer(value) {
                            return bad(
                                "PLY aliased vertex color must be an integer of its declared unsigned-byte type",
                            );
                        }
                        let channel = match name {
                            "diffuse_r" => 0,
                            "diffuse_g" => 1,
                            _ => 2,
                        };
                        color[channel] = share;
                    }
                    "alpha" | "a" => color[3] = share,
                    _ => {}
                }
            }
            if edge_vertex_limit.is_some() {
                if let Some(limits) = limits {
                    reserve_ply_bounded(&mut edge_indices, 2, limits.max_indices, "index item")?;
                }
                reserve_edge_items(&mut edge_indices, 2, "PLY edge index item limit")?;
                edge_indices.extend(endpoints);
            }
            if element.corner_uv {
                if let Some(colors) = &mut face_colors {
                    reserve_face_color_corners(&mut indices, colors, face_indices.len())?;
                }
                add_face_corner_uvs(
                    &face_indices,
                    &face_texcoords,
                    &vertices,
                    &mut work,
                    &mut indices,
                    corner_uvs.as_mut().expect("selected corner UV file"),
                )?;
            }
            if let Some(colors) = &mut face_colors {
                colors.resize(
                    indices.len(),
                    element.face_color.map(|depth| (depth, face_color)),
                );
            }
            if is_vertex {
                if let Some(limits) = limits {
                    let cap = limits.max_source_vertices.min(limits.max_output_vertices);
                    reserve_ply_bounded(&mut vertices, 1, cap, "output vertex")?;
                    reserve_ply_bounded(&mut colors, 1, cap, "output vertex")?;
                }
                if edge_vertices.is_some() {
                    reserve_edge_items(&mut vertices, 1, "PLY edge vertex item limit")?;
                    reserve_edge_items(&mut colors, 1, "PLY edge vertex item limit")?;
                }
                if has_corner_uv {
                    reserve_corner_items(&mut vertices, 1)?;
                    reserve_corner_items(&mut colors, 1)?;
                }
                if has_face_colors {
                    reserve_face_color_items(&mut vertices, 1)?;
                    reserve_face_color_items(&mut colors, 1)?;
                }
                vertices.push(vertex);
                let [r, g, b, a] = color;
                let c = Color::from_srgb(r, g, b, a);
                colors.push([c.r, c.g, c.b, c.a]);
            }
        }
    }
    // Normals are generated on the original topology, before any UV seam
    // duplicates. Shared source vertices retain the old smooth normal.
    if !indices.is_empty() && !has_normals {
        let smooth = MeshData::from_positions(
            vertices.iter().map(|v| v.position).collect(),
            indices.clone(),
        )?;
        for (v, s) in vertices.iter_mut().zip(smooth.vertices()) {
            v.normal = s.normal;
        }
    }
    let mut mesh = if edge_vertices.is_some() {
        if !indices.is_empty() || edge_indices.is_empty() {
            return bad("PLY edge-only topology conflict");
        }
        MeshData::from_lines(vertices, edge_indices)?
    } else if indices.is_empty() {
        let points = if let Some(limits) = limits {
            let mut points = Vec::new();
            reserve_ply_bounded(
                &mut points,
                vertices.len(),
                limits.max_indices,
                "index item",
            )?;
            points.extend(0..vertices.len() as u32);
            points
        } else {
            (0..vertices.len() as u32).collect()
        };
        MeshData::from_points(vertices, points)?
    } else {
        // A selected schema with no emitted colored corners must not add
        // a color stream to an otherwise uncolored mesh.
        let face_colors = face_colors.filter(FaceColorCorners::any_colored);
        if face_colors.is_some() && !has_colors {
            // Match the effective color of the legacy uncolored source.
            colors.fill([1.; 4]);
        }
        if let Some(uvs) = corner_uvs {
            split_corner_uvs(
                &mut vertices,
                (has_colors || face_colors.is_some()).then_some(&mut colors),
                &mut indices,
                uvs,
                limits.map(|l| l.max_output_vertices),
            )?;
        }
        if let Some(face_colors) = face_colors {
            face_colors.split(
                &mut vertices,
                &mut colors,
                &mut indices,
                limits.map(|l| l.max_output_vertices),
            )?;
            has_colors = true;
        }
        MeshData::from_vertices(vertices, indices)?
    };
    if has_colors {
        mesh.set_colors(Some(colors))?;
    }
    Ok(mesh)
}

fn ply_header(header: &str, limits: Option<PlyImportLimits>) -> Result<(Encoding, Vec<Element>)> {
    let mut encoding = None;
    let mut elements: Vec<Element> = Vec::new();
    let mut properties = 0;
    for (i, line) in header.lines().enumerate().skip(1) {
        let words: Vec<&str> = line.split_whitespace().collect();
        let wrong = || MeshFileError::Format(format!("PLY header line {}: `{line}`", i + 1));
        match words[..] {
            ["format", name, _] => {
                encoding = Some(match name {
                    "ascii" => Encoding::Text,
                    "binary_little_endian" => Encoding::Little,
                    "binary_big_endian" => Encoding::Big,
                    _ => return Err(wrong()),
                });
            }
            ["element", name, count] => {
                if let Some(limits) = limits {
                    ply_limited_total(elements.len(), 1, limits.max_elements, "element")?;
                }
                let count = count.parse().ok().filter(|n| *n <= MAX_ITEMS);
                elements.push(Element {
                    name: name.into(),
                    count: count.ok_or_else(wrong)?,
                    properties: Vec::new(),
                    corner_uv: false,
                    face_color: None,
                });
            }
            ["property", "list", count, kind, name] => {
                if let Some(limits) = limits {
                    properties =
                        ply_limited_total(properties, 1, limits.max_properties, "property")?;
                }
                let property = Property {
                    name: name.into(),
                    kind: Scalar::named(kind).ok_or_else(wrong)?,
                    count: Some(Scalar::named(count).ok_or_else(wrong)?),
                };
                let element = elements.last_mut().ok_or_else(wrong)?;
                element.properties.push(property);
            }
            ["property", kind, name] => {
                if let Some(limits) = limits {
                    properties =
                        ply_limited_total(properties, 1, limits.max_properties, "property")?;
                }
                let property = Property {
                    name: name.into(),
                    kind: Scalar::named(kind).ok_or_else(wrong)?,
                    count: None,
                };
                let element = elements.last_mut().ok_or_else(wrong)?;
                element.properties.push(property);
            }
            [] | ["comment" | "obj_info", ..] => {}
            _ => return Err(wrong()),
        }
    }
    // Elements without data would loop without reading anything.
    elements.retain(|e| !e.properties.is_empty());
    match encoding {
        Some(encoding) => Ok((encoding, elements)),
        None => bad("the PLY header has no `format` line"),
    }
}

fn vertex_ids(list: &[f64], count: usize) -> Result<Vec<u32>> {
    if let Some(at) = list.iter().find(|v| !(0.0..count as f64).contains(*v)) {
        return bad(format!(
            "a PLY face uses vertex {at}, but the file has {count} before its faces"
        ));
    }
    Ok(list.iter().map(|v| *v as u32).collect())
}

/// Triangle strips, with -1 between two of them. Every second triangle turns the other way.
fn add_strips(list: &[f64], count: usize, out: &mut Vec<u32>) -> Result<()> {
    for strip in list.split(|v| *v == -1.0) {
        for (k, t) in vertex_ids(strip, count)?.windows(3).enumerate() {
            let [a, b, c] = [t[0], t[1 + k % 2], t[2 - k % 2]];
            // Repeated corners only move the strip to another place.
            if a != b && b != c && c != a {
                out.extend([a, b, c]);
            }
        }
    }
    Ok(())
}

/// Splits one polygon. Concave ones are cut in the plane they face most.
fn add_polygon(
    polygon: &[f64],
    vertices: &[Vertex],
    work: &mut u64,
    out: &mut Vec<u32>,
) -> Result<()> {
    let ids = vertex_ids(polygon, vertices.len())?;
    polygon_corners(&ids, vertices, work, |corner| out.push(ids[corner]))
}

// Keep the legacy polygon winding, triangulation and fallback in one place.
// Each generated corner is an ordinal in the input face, not a vertex ID.
fn polygon_corners(
    ids: &[u32],
    vertices: &[Vertex],
    work: &mut u64,
    mut emit: impl FnMut(usize),
) -> Result<()> {
    if ids.len() > 4 || (ids.len() == 4 && !convex(ids, vertices)) {
        let p = |i: u32| vertices[i as usize].position;
        let area = ids.windows(2).fold(Vec3::ZERO, |sum, w| {
            sum + (p(w[0]) - p(ids[0])).cross(p(w[1]) - p(ids[0]))
        });
        let (x, y, z) = (area.x.abs(), area.y.abs(), area.z.abs());
        let flat: Vec<[f32; 2]> = ids
            .iter()
            .map(|i| match p(*i) {
                v if x >= y && x >= z => [v.y * area.x.signum(), v.z],
                v if y >= z => [v.z * area.y.signum(), v.x],
                v => [v.x * area.z.signum(), v.y],
            })
            .collect();
        match triangulate_within(work, &flat, &[]) {
            Ok(cut) => {
                cut.into_iter().for_each(|k| emit(k as usize));
                return Ok(());
            }
            Err(_) if *work == 0 => {
                return bad("the polygons of the PLY file take too long to cut into triangles");
            }
            Err(_) => {}
        }
    }
    for k in 2..ids.len() {
        emit(0);
        emit(k - 1);
        emit(k);
    }
    Ok(())
}

fn convex(ids: &[u32], vertices: &[Vertex]) -> bool {
    let p = |k: usize| vertices[ids[k % 4] as usize].position;
    let turn = |k: usize| (p(k + 1) - p(k)).cross(p(k + 2) - p(k + 1));
    (1..4).all(|k| turn(k).dot(turn(0)) >= 0.0)
}

/// Writes a binary PLY file with positions, normals, UVs and, when present, colors.
/// Line meshes are not supported, and point clouds are written without faces.
pub fn to_ply(mesh: &MeshData) -> std::result::Result<Vec<u8>, MeshError> {
    let faces = match mesh.topology() {
        Topology::PointList => &[],
        _ => corners(mesh)?,
    };
    let mut out = ply_export_header(mesh, faces).into_bytes();
    ply_payload(mesh, faces, &mut out);
    Ok(out)
}

/// Writes one bounded static local binary little-endian PLY using the legacy
/// writer's position, normal, file-oriented UV, and optional sRGB float RGBA
/// encoding. The complete file is limited to `max_bytes` (at most 8 MiB),
/// with the default ordinary PLY input vertex/index limits. Output storage is
/// reserved fallibly after checked size and loss admission; transport and
/// other live allocations are not part of this file-byte budget.
///
/// Empty triangles, nonidentity point indices, lines, extra vertex streams
/// (tangent, additional UVs, skin, morph), and linear colors outside [0, 1]
/// are rejected instead of silently dropping or clamping them. This does not
/// export scene transforms, materials, deformation or arbitrary PLY fields.
/// The historical `to_ply` function and its permissive behavior are unchanged.
pub fn to_ply_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    let limits = PlyImportLimits::default();
    if max_bytes > limits.max_file_bytes {
        return bad("PLY export maxBytes exceeds 8 MiB");
    }
    let count = mesh.vertices().len();
    let indices = mesh.indices();
    // Bound the represented topology before scanning attributes or reserving output.
    if count == 0 || count > limits.max_source_vertices {
        return bad("PLY export requires 1 to 250000 stored vertices");
    }
    if indices.len() > limits.max_indices {
        return bad("PLY export index item limit exceeded");
    }
    let faces: &[[u32; 3]] = match mesh.topology() {
        Topology::TriangleList if !indices.is_empty() => corners(mesh)?,
        Topology::PointList if indices.len() == count => &[],
        _ => {
            return bad("PLY export requires nonempty triangles or identity-indexed points");
        }
    };
    if mesh.tangents().is_some()
        || mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("PLY export would omit an extra vertex stream");
    }
    let mut out = ply_export_header(mesh, faces).into_bytes();
    let stride = if mesh.colors().is_some() { 48 } else { 32 };
    let total = count
        .checked_mul(stride)
        .and_then(|n| faces.len().checked_mul(13).and_then(|f| n.checked_add(f)))
        .and_then(|n| out.len().checked_add(n))
        .filter(|&n| n <= max_bytes)
        .ok_or_else(|| {
            MeshFileError::Format(format!("PLY export exceeds maxBytes ({max_bytes})"))
        })?;
    if mesh.topology() == Topology::PointList
        && indices
            .iter()
            .enumerate()
            .any(|(i, &index)| i != index as usize)
    {
        return bad(
            "PLY export point indices must enumerate stored vertices exactly once in order",
        );
    }
    if mesh
        .colors()
        .is_some_and(|colors| colors.iter().flatten().any(|c| !(0.0..=1.0).contains(c)))
    {
        return bad("PLY export requires linear RGBA in [0, 1]");
    }
    mesh.validate()?;
    out.try_reserve_exact(total - out.len())
        .map_err(|_| MeshFileError::Format("PLY export output allocation failed".into()))?;
    ply_payload(mesh, faces, &mut out);
    debug_assert_eq!(out.len(), total);
    Ok(out)
}

/// Writes one bounded static local edge-only binary little-endian PLY.
/// The complete file is limited to `max_bytes` (at most 8 MiB), 250,000
/// stored vertices and 750,000 index items. All stored vertices and every
/// ordered line pair are retained, including unused vertices, repeated,
/// reversed and self pairs. The vertex encoding is the ordinary writer's
/// positions, normals, file-oriented UVs and optional float sRGB RGB/linear alpha.
///
/// Non-line or empty topology, extra vertex streams and linear RGBA outside
/// [0, 1] are rejected rather than silently omitted or clamped. Output is
/// owned and fallibly reserved after checked size and loss admission. No scene,
/// material, deformation or per-edge attributes are exported. The historical
/// PLY writers retain their existing topology restrictions.
pub fn to_ply_edges_bounded(mesh: &MeshData, max_bytes: usize) -> Result<Vec<u8>> {
    let limits = PlyImportLimits::default();
    if max_bytes > limits.max_file_bytes {
        return bad("PLY edge export maxBytes exceeds 8 MiB");
    }
    let count = mesh.vertices().len();
    let indices = mesh.indices();
    if count == 0 || count > limits.max_source_vertices {
        return bad("PLY edge export requires 1 to 250000 stored vertices");
    }
    if indices.len() > limits.max_indices {
        return bad("PLY edge export index item limit exceeded");
    }
    if mesh.topology() != Topology::LineList || indices.is_empty() {
        return bad("PLY edge export requires nonempty lines");
    }
    if mesh.tangents().is_some()
        || mesh.uv1().is_some()
        || mesh.source_uv0().is_some()
        || mesh.joints().is_some()
        || mesh.weights().is_some()
        || !mesh.morph_targets().is_empty()
    {
        return bad("PLY edge export would omit an extra vertex stream");
    }
    // The ordinary vertex-only header ends in the fixed end_header line.
    // Insert the edge schema before it, without changing the legacy writer.
    let mut head = ply_export_header(mesh, &[]);
    head.truncate(head.len() - "end_header\n".len());
    let _ = write!(
        head,
        "element edge {}\nproperty uint vertex1\nproperty uint vertex2\nend_header\n",
        indices.len() / 2
    );
    let mut out = head.into_bytes();
    let stride = if mesh.colors().is_some() { 48 } else { 32 };
    let total = count
        .checked_mul(stride)
        .and_then(|n| indices.len().checked_mul(4).and_then(|i| n.checked_add(i)))
        .and_then(|n| out.len().checked_add(n))
        .filter(|&n| n <= max_bytes)
        .ok_or_else(|| {
            MeshFileError::Format(format!("PLY edge export exceeds maxBytes ({max_bytes})"))
        })?;
    if mesh
        .colors()
        .is_some_and(|colors| colors.iter().flatten().any(|c| !(0.0..=1.0).contains(c)))
    {
        return bad("PLY edge export requires linear RGBA in [0, 1]");
    }
    mesh.validate()?;
    out.try_reserve_exact(total - out.len())
        .map_err(|_| MeshFileError::Format("PLY edge export output allocation failed".into()))?;
    ply_payload(mesh, &[], &mut out);
    out.extend(indices.iter().copied().flat_map(u32::to_le_bytes));
    debug_assert_eq!(out.len(), total);
    Ok(out)
}

fn ply_export_header(mesh: &MeshData, faces: &[[u32; 3]]) -> String {
    let mut head = format!(
        "ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex {}\n",
        mesh.vertices().len()
    );
    for name in ["x", "y", "z", "nx", "ny", "nz", "s", "t"] {
        let _ = writeln!(head, "property float {name}");
    }
    if mesh.colors().is_some() {
        for name in ["red", "green", "blue", "alpha"] {
            let _ = writeln!(head, "property float {name}");
        }
    }
    if !faces.is_empty() {
        let _ = write!(
            head,
            "element face {}\nproperty list uchar uint vertex_indices\n",
            faces.len()
        );
    }
    head.push_str("end_header\n");
    head
}

fn ply_payload(mesh: &MeshData, faces: &[[u32; 3]], out: &mut Vec<u8>) {
    for (i, v) in mesh.vertices().iter().enumerate() {
        let (p, n) = (v.position, v.normal);
        let values = [p.x, p.y, p.z, n.x, n.y, n.z, v.uv[0], 1.0 - v.uv[1]];
        let color = mesh.colors().map(|c| srgb(c[i]));
        let all = values.into_iter().chain(color.into_iter().flatten());
        out.extend(all.flat_map(f32::to_le_bytes));
    }
    for face in faces {
        out.push(3);
        out.extend(face.iter().flat_map(|i| i.to_le_bytes()));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r57_corner_uv_mixed_faces_reuse_duplicates_and_keep_unused_vertices() {
        let data = "ply\nformat ascii 1.0\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nproperty float s\nproperty float t\nelement face 1\nproperty list uchar int vertex_index\nproperty list uchar float texcoord\nelement face 2\nproperty list uchar int vertex_indices\nend_header\n0 0 0 .25 .25\n1 0 0 .25 .25\n1 1 0 .25 .25\n0 1 0 .25 .25\n9 9 9 .5 .5\n3 0 1 2 6 .75 .75 .75 .75 .75 .75\n3 0 2 3\n3 0 2 3\n";
        let mesh = parse_ply(data.as_bytes()).unwrap();
        assert_eq!(mesh.vertices().len(), 7);
        assert_eq!(mesh.triangle_count(), 3);
        assert_eq!(mesh.vertices()[4].position, Vec3::new(9., 9., 9.));
        assert_eq!(mesh.vertices()[4].uv, [0.5; 2]);
        let corners = |range: std::ops::Range<usize>, want| {
            assert!(
                mesh.indices()[range]
                    .iter()
                    .all(|&i| mesh.vertices()[i as usize].uv == want)
            );
        };
        corners(0..3, [0.75, 0.25]);
        corners(3..9, [0.25, 0.75]);
        assert_eq!(mesh.indices()[3..6], mesh.indices()[6..9]);
        assert!(mesh.colors().is_none());
        let invalid_original = data.replace("0 0 0 .25 .25", "0 0 0 NaN .25");
        assert_eq!(
            parse_ply(invalid_original.as_bytes()),
            Err(MeshFileError::Mesh(MeshError::NonFiniteVertex))
        );
    }

    #[test]
    fn r57_selected_corner_uv_item_cap_and_declared_type_checks() {
        assert_eq!(checked_corner_total(MAX_ITEMS - 3, 3).unwrap(), MAX_ITEMS);
        assert!(checked_corner_total(MAX_ITEMS - 3, 4).is_err());
        assert!(checked_corner_total(usize::MAX, 1).is_err());
        let mut indices = vec![0, 1, 2];
        let mut uv = vec![None; 3];
        assert!(reserve_polygon_corners(&mut indices, &mut uv, usize::MAX).is_err());
        assert_eq!(indices, [0, 1, 2]);
        assert_eq!(uv, [None; 3]);
        let huge = format!(
            "ply\nformat ascii 1.0\nelement vertex {}\nproperty float x\nproperty float y\nproperty float z\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nend_header\n",
            MAX_ITEMS
        );
        assert_eq!(
            parse_ply(huge.as_bytes()),
            Err(MeshFileError::Format(
                "PLY face-corner UV item limit".into()
            ))
        );
        let overflow = "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nproperty list uchar double texcoord\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2 256\n";
        assert_eq!(
            parse_ply(overflow.as_bytes()),
            Err(MeshFileError::Format(
                "PLY face-corner list count must be an integer of its declared type".into()
            ))
        );
    }

    #[test]
    fn text_stl_is_read_and_errors_give_the_line() {
        let good = "solid a\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n\
                    vertex 0 1 0\nendloop\nendfacet\nendsolid a\n";
        let mesh = parse_stl(good.as_bytes()).unwrap();
        assert_eq!(
            (mesh.triangle_count(), mesh.vertices()[0].normal),
            (1, Vec3::Z)
        );
        let broken = good.replace("vertex 1 0 0", "vertex 1 zero 0");
        let error = parse_stl(broken.as_bytes()).unwrap_err().to_string();
        assert_eq!(error, "line 5: expected three numbers");
        let short = good.replace("vertex 1 0 0\n", "");
        let error = parse_stl(short.as_bytes()).unwrap_err().to_string();
        assert_eq!(error, "line 7: a facet has 2 corners, expected 3");
    }

    #[test]
    fn a_binary_stl_that_starts_with_solid_is_still_binary() {
        let mut bytes = to_stl(&MeshData::cuboid(1., 1., 1.).unwrap()).unwrap();
        bytes[..5].copy_from_slice(b"solid");
        assert_eq!(parse_stl(&bytes).unwrap().triangle_count(), 12);
        bytes.pop();
        assert!(parse_stl(&bytes).is_err());
    }

    #[test]
    fn stl_files_of_careless_writers_are_read() {
        let mut bytes = to_stl(&MeshData::cuboid(1., 1., 1.).unwrap()).unwrap();
        bytes.extend([0, 0]);
        assert_eq!(parse_stl(&bytes).unwrap().triangle_count(), 12);
        bytes[..5].copy_from_slice(b"solid");
        assert_eq!(parse_stl(&bytes).unwrap().triangle_count(), 12);

        let text = "SOLID part\nFACET NORMAL 0 0 1\nOUTER LOOP\nVERTEX 0 0 0\nVERTEX 1 0 0\n\
                    VERTEX 0 1 0\nENDLOOP\nENDFACET\nENDSOLID part\n";
        assert_eq!(parse_stl(text.as_bytes()).unwrap().triangle_count(), 1);
        let mixed = text.replacen("SOLID", "solid", 1);
        assert_eq!(parse_stl(mixed.as_bytes()).unwrap().triangle_count(), 1);
        // 0xE9 is a letter in Latin-1 and not valid UTF-8.
        let mut latin = text.to_ascii_lowercase().into_bytes();
        latin[7] = 0xE9;
        assert_eq!(parse_stl(&latin).unwrap().triangle_count(), 1);

        let error = parse_stl(b"solid a\nendsolid a\n").unwrap_err();
        assert_eq!(error.to_string(), "the STL file has no facets");
    }

    #[test]
    fn triangle_strips_in_ply_keep_their_area_and_side() {
        let head = "ply\nformat ascii 1.0\nelement vertex 6\nproperty float x\n\
            property float y\nproperty float z\nelement tristrips 1\n\
            property list int int vertex_indices\nend_header\n\
            0 0 0\n0 1 0\n1 0 0\n1 1 0\n2 0 0\n2 1 0\n";
        for (strip, expected) in [("6 1 0 3 2 5 4", 4), ("9 1 0 3 2 -1 3 2 5 4", 4)] {
            let mesh = parse_ply(format!("{head}{strip}\n").as_bytes()).unwrap();
            assert_eq!(mesh.triangle_count(), expected);
            let p = |i: u32| mesh.vertices()[i as usize].position;
            for t in corners(&mesh).unwrap() {
                let face = (p(t[1]) - p(t[0])).cross(p(t[2]) - p(t[0]));
                assert_eq!(face, Vec3::Z);
            }
        }
        assert!(parse_ply(format!("{head}3 0 1 6\n").as_bytes()).is_err());
    }

    #[test]
    fn polygons_of_a_file_share_one_budget() {
        let vertices: Vec<Vertex> = crate::polygon::tests::spiral(2_000)
            .iter()
            .map(|p| Vertex {
                position: Vec3::new(p[0], p[1], 0.0),
                normal: Vec3::ZERO,
                uv: [0.0; 2],
            })
            .collect();
        let face: Vec<f64> = (0..2_000).map(f64::from).collect();
        let (mut work, mut out) = (100_000, Vec::new());
        let mut cut = || add_polygon(&face, &vertices, &mut work, &mut out);
        cut().unwrap();
        let error = (0..5).find_map(|_| cut().err()).unwrap().to_string();
        assert!(error.contains("take too long"), "{error}");

        // Twenty of these faces, 100 KiB in all, kept the reader busy for five seconds.
        let mut file = b"ply\nformat binary_little_endian 1.0\nelement vertex 2000\n\
            property float x\nproperty float y\nproperty float z\nelement face 20\n\
            property list ushort ushort vertex_indices\nend_header\n"
            .to_vec();
        for v in &vertices {
            file.extend(v.position.to_array().into_iter().flat_map(f32::to_le_bytes));
        }
        for _ in 0..20 {
            file.extend(2_000_u16.to_le_bytes());
            file.extend((0..2_000_u16).flat_map(u16::to_le_bytes));
        }
        let start = std::time::Instant::now();
        assert_eq!(parse_ply(&file).unwrap().triangle_count(), 20 * 1_998);
        assert!(start.elapsed().as_secs() < 10, "{:?}", start.elapsed());
    }

    #[test]
    fn text_ply_cuts_concave_polygons_and_reads_bytes_as_colors() {
        // An L shape with six corners, stored as a single face.
        let text = "ply\nformat ascii 1.0\nelement vertex 6\nproperty float x\n\
            property float y\nproperty float z\nproperty uchar red\nproperty uchar green\n\
            property uchar blue\nelement face 1\nproperty list uchar int vertex_indices\n\
            end_header\n0 0 0 255 0 0\n0 0 3 0 255 0\n0 1 3 0 0 255\n0 1 1 0 0 0\n\
            0 3 1 0 0 0\n0 3 0 51 0 0\n6 5 4 3 2 1 0\n";
        let mesh = parse_ply(text.as_bytes()).unwrap();
        assert_eq!(mesh.triangle_count(), 4);
        let p = |i: u32| mesh.vertices()[i as usize].position;
        let area: f32 = corners(&mesh)
            .unwrap()
            .iter()
            .map(|t| (p(t[1]) - p(t[0])).cross(p(t[2]) - p(t[0])).x * 0.5)
            .sum();
        assert_eq!(area, 5.0);
        assert_eq!(mesh.vertices()[3].normal, Vec3::X);
        // 51 of 255 is 0.2 in sRGB.
        assert!((mesh.colors().unwrap()[5][0] - 0.033_105).abs() < 1e-5);
    }

    #[test]
    fn big_endian_ply_and_point_clouds_are_read() {
        let mut bytes = b"ply\nformat binary_big_endian 1.0\nelement vertex 2\n\
            property double x\nproperty short y\nproperty float z\nend_header\n"
            .to_vec();
        for (x, y, z) in [(1.5_f64, -2_i16, 0.25_f32), (4.0, 7, 8.0)] {
            bytes.extend(x.to_be_bytes());
            bytes.extend(y.to_be_bytes());
            bytes.extend(z.to_be_bytes());
        }
        let cloud = parse_ply(&bytes).unwrap();
        assert_eq!(cloud.topology(), Topology::PointList);
        assert_eq!(cloud.vertices()[0].position, Vec3::new(1.5, -2.0, 0.25));
        bytes.pop();
        let error = parse_ply(&bytes).unwrap_err().to_string();
        assert_eq!(error, "the PLY file ends too early");
    }

    #[test]
    fn hostile_files_fail_without_a_panic() {
        let good = to_ply(&MeshData::cuboid(1., 1., 1.).unwrap()).unwrap();
        for i in 0..good.len() {
            let mut bytes = good.clone();
            bytes[i] ^= 0x5a;
            let _ = parse_ply(&bytes);
            let _ = parse_ply(&good[..i]);
            let _ = parse_stl(&bytes);
        }
        let huge = b"ply\nformat ascii 1.0\nelement vertex 99999999999\nend_header\n";
        assert!(parse_ply(huge).is_err());
    }

    #[test]
    fn obj_text_holds_every_corner() {
        let text = to_obj(&MeshData::plane(2.0, 2.0).unwrap()).unwrap();
        let count = |key: &str| text.lines().filter(|l| l.starts_with(key)).count();
        assert_eq!((count("v "), count("vt "), count("vn ")), (4, 4, 4));
        assert!(text.contains("f 1/1/1 2/2/2 3/3/3"));
    }
}
