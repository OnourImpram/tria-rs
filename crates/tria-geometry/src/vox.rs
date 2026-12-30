//! Bounded single-model MagicaVoxel VOX import as exposed unit faces.
use tria_math::{Color, Vec3};

use crate::{MeshData, MeshFileError, Vertex};

const MAX_FILE_BYTES: usize = 8 * 1024 * 1024;
const MAX_VOLUME: usize = 4_194_304;
const MAX_VOXELS: u32 = 250_000;
const MAX_FACES: usize = 62_500;
const SEQUENCE_ERROR: &str = "VOX invalid chunk sequence";
const ALLOCATION_ERROR: &str = "VOX allocation failed";

type Result<T> = std::result::Result<T, MeshFileError>;

fn format_error(message: &str) -> MeshFileError {
    MeshFileError::Format(message.into())
}

fn bad<T>(message: &str) -> Result<T> {
    Err(format_error(message))
}

fn word(bytes: &[u8]) -> u32 {
    u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]])
}

fn reserve<T>(count: usize) -> Result<Vec<T>> {
    let mut out = Vec::new();
    out.try_reserve_exact(count)
        .map_err(|_| format_error(ALLOCATION_ERROR))?;
    Ok(out)
}

struct Shape {
    dims: [usize; 3],
    volume: usize,
}

fn shape(bytes: &[u8]) -> Result<Shape> {
    if bytes.len() != 12 {
        return bad("VOX invalid SIZE chunk");
    }
    let dims = [word(&bytes[..4]), word(&bytes[4..8]), word(&bytes[8..12])];
    if dims.iter().any(|d| !(1..=256).contains(d)) {
        return bad("VOX dimension limit");
    }
    let dims = dims.map(|d| d as usize);
    let volume = dims[0]
        .checked_mul(dims[1])
        .and_then(|area| area.checked_mul(dims[2]))
        .filter(|&volume| volume <= MAX_VOLUME)
        .ok_or_else(|| format_error("VOX volume limit"))?;
    Ok(Shape { dims, volume })
}

fn voxel_rows<'a>(bytes: &'a [u8], shape: &Shape) -> Result<&'a [[u8; 4]]> {
    let (header, rows) = bytes
        .split_first_chunk::<4>()
        .ok_or_else(|| format_error("VOX invalid XYZI chunk"))?;
    let count = u32::from_le_bytes(*header);
    if !(1..=MAX_VOXELS).contains(&count) {
        return bad("VOX voxel count limit");
    }
    if count as usize > shape.volume {
        return bad("VOX voxel count exceeds volume");
    }
    let (rows, remainder) = rows.as_chunks::<4>();
    if !remainder.is_empty() || rows.len() != count as usize {
        return bad("VOX XYZI extent mismatch");
    }
    Ok(rows)
}

struct Model<'a> {
    shape: Shape,
    rows: &'a [[u8; 4]],
    palette: Option<&'a [[u8; 4]]>,
}

fn model(bytes: &[u8]) -> Result<Model<'_>> {
    if bytes.len() > MAX_FILE_BYTES {
        return bad("VOX source byte limit");
    }
    let (header, body) = bytes
        .split_first_chunk::<8>()
        .ok_or_else(|| format_error("VOX invalid header"))?;
    if &header[..4] != b"VOX " {
        return bad("VOX invalid header");
    }
    if !matches!(word(&header[4..8]), 150 | 200) {
        return bad("VOX unsupported version");
    }
    let (main, mut body) = body
        .split_first_chunk::<12>()
        .ok_or_else(|| format_error("VOX invalid MAIN chunk"))?;
    if &main[..4] != b"MAIN" || word(&main[4..8]) != 0 {
        return bad("VOX invalid MAIN chunk");
    }
    if u64::from(word(&main[8..12])) != body.len() as u64 {
        return bad("VOX MAIN extent mismatch");
    }

    // First admit the entire shallow chunk sequence and declared bounds.
    // No occupancy or output allocation is attempted while parsing headers.
    let mut size = None;
    let mut rows = None;
    let mut palette = None;
    while !body.is_empty() {
        let (header, tail) = body
            .split_first_chunk::<12>()
            .ok_or_else(|| format_error("VOX truncated chunk header"))?;
        let length = word(&header[4..8]) as usize;
        let children = word(&header[8..12]) as usize;
        if length
            .checked_add(children)
            .is_none_or(|extent| extent > tail.len())
        {
            return bad("VOX chunk extent mismatch");
        }
        if children != 0 {
            return bad("VOX nested chunks unsupported");
        }
        let (content, rest) = tail.split_at(length);
        body = rest;
        match &header[..4] {
            b"SIZE" if size.is_none() => size = Some(shape(content)?),
            b"XYZI" if size.is_some() && rows.is_none() => {
                rows = Some(voxel_rows(
                    content,
                    size.as_ref().ok_or_else(|| format_error(SEQUENCE_ERROR))?,
                )?);
            }
            b"RGBA" if rows.is_some() && palette.is_none() => {
                let (entries, remainder) = content.as_chunks::<4>();
                if !remainder.is_empty() || entries.len() != 256 {
                    return bad("VOX RGBA extent mismatch");
                }
                palette = Some(entries);
            }
            b"SIZE" | b"XYZI" | b"RGBA" => return bad(SEQUENCE_ERROR),
            _ => return bad("VOX unsupported chunk"),
        }
    }
    Ok(Model {
        shape: size.ok_or_else(|| format_error(SEQUENCE_ERROR))?,
        rows: rows.ok_or_else(|| format_error(SEQUENCE_ERROR))?,
        palette,
    })
}

fn palette_bytes(custom: Option<&[[u8; 4]]>) -> [[u8; 4]; 256] {
    let mut palette = [[0; 4]; 256];
    if let Some(custom) = custom {
        // Palette index zero is empty; RGBA entry 255 is reserved.
        palette[1..].copy_from_slice(&custom[..255]);
        return palette;
    }
    // Ordinary default VOX palette: RGB cube minus black, then four ramps.
    let cube = [255, 204, 153, 102, 51, 0];
    let ramp = [238, 221, 187, 170, 136, 119, 85, 68, 34, 17];
    let mut i = 1;
    for r in cube {
        for g in cube {
            for b in cube {
                if (r, g, b) != (0, 0, 0) {
                    palette[i] = [r, g, b, 255];
                    i += 1;
                }
            }
        }
    }
    for component in 0..4 {
        for v in ramp {
            palette[i] = match component {
                0 => [v, 0, 0, 255],
                1 => [0, v, 0, 255],
                2 => [0, 0, v, 255],
                _ => [v, v, v, 255],
            };
            i += 1;
        }
    }
    debug_assert_eq!(i, palette.len());
    palette
}

struct Grid {
    dims: [usize; 3],
    strides: [usize; 3],
    cells: Vec<u8>,
}

impl Grid {
    fn new(model: &Model<'_>, palette: &[[u8; 4]; 256]) -> Result<Self> {
        let dims = model.shape.dims;
        let strides = [1, dims[0], dims[0] * dims[1]];
        let mut cells = reserve(model.shape.volume)?;
        cells.resize(model.shape.volume, 0);
        for &[x, y, z, color] in model.rows {
            let [x, y, z] = [x, y, z].map(usize::from);
            if x >= dims[0] || y >= dims[1] || z >= dims[2] {
                return bad("VOX coordinate out of range");
            }
            if color == 0 {
                return bad("VOX zero palette index");
            }
            let idx = x + y * strides[1] + z * strides[2];
            if cells[idx] != 0 {
                return bad("VOX duplicate voxel");
            }
            if palette[usize::from(color)][3] != 255 {
                return bad("VOX nonopaque palette entry");
            }
            cells[idx] = color;
        }
        Ok(Self {
            dims,
            strides,
            cells,
        })
    }

    fn visit_faces(
        &self,
        mut visit: impl FnMut([usize; 3], usize, bool, u8) -> Result<()>,
    ) -> Result<()> {
        // Each occupied cell's ordinal is x-fastest, independent of file row
        // order. Neighbor addressing stays inside the same declared dimension.
        for (i, &color) in self.cells.iter().enumerate() {
            if color == 0 {
                continue;
            }
            let pos = [
                i % self.dims[0],
                (i / self.strides[1]) % self.dims[1],
                i / self.strides[2],
            ];
            for (axis, (&at, &extent)) in pos.iter().zip(&self.dims).enumerate() {
                let stride = self.strides[axis];
                if at == 0 || self.cells[i - stride] == 0 {
                    visit(pos, axis, false, color)?;
                }
                if at + 1 == extent || self.cells[i + stride] == 0 {
                    visit(pos, axis, true, color)?;
                }
            }
        }
        Ok(())
    }
}

fn face_vertices(
    dims: [usize; 3],
    mut pos: [usize; 3],
    axis: usize,
    positive: bool,
) -> [Vertex; 4] {
    if positive {
        pos[axis] += 1;
    }
    let u = (axis + 1) % 3;
    let v = (axis + 2) % 3;
    let offsets = if positive {
        [(0, 0), (1, 0), (1, 1), (0, 1)]
    } else {
        [(0, 0), (0, 1), (1, 1), (1, 0)]
    };
    let sign = if positive { 1.0 } else { -1.0 };
    // The right-handed Z-up to centered Y-up rotation maps x,y,z to
    // x,z,-y. Choose the nonzero normal lane directly, preserving +0 lanes.
    let normal = match axis {
        0 => Vec3::new(sign, 0.0, 0.0),
        1 => Vec3::new(0.0, 0.0, -sign),
        _ => Vec3::new(0.0, sign, 0.0),
    };
    offsets.map(|(du, dv)| {
        let mut p = pos;
        p[u] += du;
        p[v] += dv;
        Vertex {
            position: Vec3::new(
                p[0] as f32 - dims[0] as f32 * 0.5,
                p[2] as f32 - dims[2] as f32 * 0.5,
                dims[1] as f32 * 0.5 - p[1] as f32,
            ),
            normal,
            uv: [0.0, 0.0],
        }
    })
}

/// Parses one bounded single-model MagicaVoxel VOX v150 or v200 file.
///
/// Supports an exact MAIN root containing SIZE, XYZI and optional RGBA leaves.
/// Dimensions are 1..=256 each, with at most 4,194,304 cells, 250,000 nonempty
/// unique voxels, 8 MiB source and 62,500 exposed unit quads. Referenced
/// palette entries must be opaque; RGB bytes become linear RGBA. Emits
/// independent face-local vertices with centered Y-up positions, outward
/// normals, zero UVs, deterministic voxel/face order and indexed triangles.
/// No interior faces, greedy meshing, multi-model/scene-graph chunks,
/// animation, remap, materials, network access or implicit node creation.
pub fn parse_vox(bytes: &[u8]) -> Result<MeshData> {
    let model = model(bytes)?;
    let palette = palette_bytes(model.palette);
    let grid = Grid::new(&model, &palette)?;
    let mut faces = 0;
    grid.visit_faces(|_, _, _, _| {
        if faces == MAX_FACES {
            return bad("VOX exposed face limit");
        }
        faces += 1;
        Ok(())
    })?;

    // Every emitted quad has four vertices and six indices; the validated
    // face limit bounds all products and every u32 index before allocation.
    let mut vertices = reserve(faces * 4)?;
    let mut indices = reserve(faces * 6)?;
    let mut colors = reserve(faces * 4)?;
    let colors_linear = palette.map(|[r, g, b, a]| {
        // Same represented sRGB byte inputs as the existing PLY importer.
        let c = Color::from_srgb(
            (f64::from(r) / 255.0) as f32,
            (f64::from(g) / 255.0) as f32,
            (f64::from(b) / 255.0) as f32,
            (f64::from(a) / 255.0) as f32,
        );
        [c.r, c.g, c.b, c.a]
    });
    grid.visit_faces(|pos, axis, positive, color| {
        let i = vertices.len() as u32;
        vertices.extend(face_vertices(grid.dims, pos, axis, positive));
        colors.extend([colors_linear[usize::from(color)]; 4]);
        indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
        Ok(())
    })?;
    debug_assert_eq!(vertices.len(), faces * 4);
    debug_assert_eq!(indices.len(), faces * 6);
    let mut mesh = MeshData::from_vertices(vertices, indices)?;
    mesh.set_colors(Some(colors))?;
    Ok(mesh)
}
