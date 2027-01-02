mod mtl;
mod polygon;

use std::collections::HashMap;
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Color, Vec3};
use tria_scene::Transform;

use crate::{Asset, AssetError, AssetNode, AssetScene, Limits, Mesh, Primitive, Result, charge};

fn malformed(line: usize, reason: &'static str) -> AssetError {
    AssetError::Wavefront { line, reason }
}

fn statement(raw: &str) -> (&str, &str) {
    let text = raw.split_once('#').map_or(raw, |(s, _)| s).trim();
    text.split_once(char::is_whitespace)
        .map_or((text, ""), |(k, v)| (k, v.trim()))
}

// Match the old str::lines() LF/CRLF handling, but keep whether a physical
// newline was present. A final literal backslash without a newline is data.
fn physical_line(raw: &str) -> (&str, bool) {
    let Some(raw) = raw.strip_suffix('\n') else {
        return (raw, false);
    };
    let raw = raw.strip_suffix('\r').unwrap_or(raw);
    if let Some(prefix) = raw.strip_suffix('\\').filter(|p| !p.contains('#')) {
        // Do not join a backslash in comment text into the next statement.
        (prefix, true)
    } else {
        (raw, false)
    }
}

fn number(field: Option<&str>, line: usize) -> Result<f32> {
    field
        .and_then(|s| s.parse::<f32>().ok())
        .filter(|n| n.is_finite())
        .ok_or_else(|| malformed(line, "expected finite number"))
}

fn index(text: &str, length: usize, line: usize) -> Result<usize> {
    let n = text
        .parse::<i64>()
        .map_err(|_| malformed(line, "invalid index"))?;
    let id = if n > 0 { n - 1 } else { length as i64 + n };
    if id < 0 || id as usize >= length {
        return Err(malformed(line, "index out of range"));
    }
    Ok(id as usize)
}

#[derive(Default)]
struct Tables {
    positions: Vec<(Vec3, Option<[f32; 4]>)>,
    normals: Vec<Vec3>,
    uv: Vec<[f32; 2]>,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Normal {
    Authored(usize),
    Flat(usize),
    Smooth(u32),
    Absent,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Corner {
    position: usize,
    uv: Option<usize>,
    normal: Normal,
}

impl Tables {
    fn add(&mut self, key: &str, args: &str, line: usize, limit: usize) -> Result<()> {
        let mut fields = args.split_whitespace();
        let x = number(fields.next(), line)?;
        if key == "vt" {
            if self.uv.len() >= limit {
                return Err(AssetError::Limit("source texture coordinates"));
            }
            let y = fields
                .next()
                .map(|s| number(Some(s), line))
                .transpose()?
                .unwrap_or(0.);
            // Wavefront commonly stores bottom-left UVs, Tria samples top-left.
            self.uv.push([x, 1. - y]);
            return Ok(());
        }
        let vector = Vec3::new(
            x,
            number(fields.next(), line)?,
            number(fields.next(), line)?,
        );
        if key == "vn" {
            if self.normals.len() >= limit {
                return Err(AssetError::Limit("source normals"));
            }
            self.normals
                .push(vector.try_normalize().unwrap_or(Vec3::ZERO));
        } else {
            if self.positions.len() >= limit {
                return Err(AssetError::Limit("source positions"));
            }
            let mut extra = [1.; 4];
            let mut n = 0;
            for field in fields {
                if n == 4 {
                    return Err(malformed(line, "too many vertex channels"));
                }
                extra[n] = number(Some(field), line)?;
                n += 1;
            }
            let color = match n {
                0 | 1 => None,
                // Files hold display colors.
                3 | 4 => {
                    let [r, g, b, a] = extra;
                    let c = Color::from_srgb(r, g, b, a);
                    Some([c.r, c.g, c.b, c.a])
                }
                _ => return Err(malformed(line, "invalid vertex channel count")),
            };
            self.positions.push((vector, color));
        }
        Ok(())
    }

    fn corner(&self, text: &str, smoothing: u32, line: usize) -> Result<Corner> {
        let mut parts = text.split('/');
        let position = index(parts.next().unwrap_or_default(), self.positions.len(), line)?;
        let tex = parts.next();
        let normal = parts.next();
        if parts.next().is_some() || normal == Some("") || (tex == Some("") && normal.is_none()) {
            return Err(malformed(line, "malformed face corner"));
        }
        let uv = tex
            .filter(|s| !s.is_empty())
            .map(|s| index(s, self.uv.len(), line))
            .transpose()?;
        let normal = match normal {
            Some(s) => Normal::Authored(index(s, self.normals.len(), line)?),
            None if smoothing != 0 => Normal::Smooth(smoothing),
            None => Normal::Flat(line),
        };
        Ok(Corner {
            position,
            uv,
            normal,
        })
    }

    // Polygonal line elements may reference a texture vertex but never a
    // surface normal. Retain their independent position/UV corner key.
    fn line_corner(&self, text: &str, line: usize) -> Result<Corner> {
        let (position, uv) = text
            .split_once('/')
            .map_or((text, None), |(p, t)| (p, Some(t)));
        if uv.is_some_and(|t| t.is_empty() || t.contains('/')) {
            return Err(malformed(line, "malformed line corner"));
        }
        let position = index(position, self.positions.len(), line)?;
        let uv = uv.map(|t| index(t, self.uv.len(), line)).transpose()?;
        Ok(Corner {
            position,
            uv,
            normal: Normal::Absent,
        })
    }
}

type SmoothSums = HashMap<(usize, u32), Vec3>;

#[derive(Default)]
struct Batch {
    topology: Topology,
    ids: HashMap<Corner, u32>,
    vertices: Vec<Vertex>,
    colors: Option<Vec<[f32; 4]>>,
    indices: Vec<u32>,
}

// Material and topology changes retire the corner deduplication table, but
// not the surrounding object's smoothing group. Keep only the smooth output
// vertices' source keys until all faces of this mesh contribute their areas.
struct PendingBatch {
    topology: Topology,
    vertices: Vec<Vertex>,
    colors: Option<Vec<[f32; 4]>>,
    indices: Vec<u32>,
    material: Option<usize>,
    smooth_vertices: Vec<(u32, (usize, u32))>,
}

impl Batch {
    fn vertex_id(
        &mut self,
        corner: Corner,
        src: &Tables,
        area: Vec3,
        limits: &mut Limits,
    ) -> Result<u32> {
        if let Some(&id) = self.ids.get(&corner) {
            return Ok(id);
        }
        charge(&mut limits.max_vertices, 1, "vertices")?;
        let id =
            u32::try_from(self.vertices.len()).map_err(|_| AssetError::Limit("vertex index"))?;
        let (position, color) = src.positions[corner.position];
        if color.is_some() && self.colors.is_none() {
            self.colors = Some(vec![[1.; 4]; self.vertices.len()]);
        }
        if let Some(colors) = &mut self.colors {
            colors.push(color.unwrap_or([1.; 4]));
        }
        let normal = match corner.normal {
            Normal::Authored(i) => src.normals[i],
            Normal::Flat(_) => area.try_normalize().unwrap_or(Vec3::ZERO),
            Normal::Smooth(_) | Normal::Absent => Vec3::ZERO,
        };
        let uv = corner.uv.map_or([0.; 2], |i| src.uv[i]);
        self.vertices.push(Vertex {
            position,
            normal,
            uv,
        });
        self.ids.insert(corner, id);
        Ok(id)
    }

    fn switch_topology(
        &mut self,
        topology: Topology,
        pending: &mut Vec<PendingBatch>,
        material: Option<usize>,
        limits: &mut Limits,
    ) -> Result<()> {
        if self.topology != topology {
            self.flush(pending, material, limits)?;
            self.topology = topology;
        }
        Ok(())
    }

    fn push(
        &mut self,
        face: &[Corner],
        src: &Tables,
        line: usize,
        limits: &mut Limits,
        work: &mut polygon::Work,
        smooth: &mut SmoothSums,
    ) -> Result<()> {
        if face.len() < 3 {
            return Err(malformed(line, "face needs at least three corners"));
        }
        charge(
            &mut limits.max_indices,
            3 * (face.len() - 2),
            "triangle indices",
        )?;
        let (tris, area) = polygon::triangulate(face, src, line, work)?;
        let mut ids = Vec::with_capacity(face.len());
        for &corner in face {
            if let Normal::Smooth(group) = corner.normal {
                *smooth.entry((corner.position, group)).or_default() += area;
            }
            ids.push(self.vertex_id(corner, src, area, limits)?);
        }
        for tri in tris {
            self.indices.extend(tri.map(|i| ids[i]));
        }
        Ok(())
    }

    fn push_line(
        &mut self,
        args: &str,
        src: &Tables,
        line: usize,
        limits: &mut Limits,
    ) -> Result<()> {
        let count = args.split_whitespace().count();
        if count < 2 {
            return Err(malformed(line, "line needs at least two corners"));
        }
        let expanded = (count - 1)
            .checked_mul(2)
            .ok_or(AssetError::Limit("line indices"))?;
        charge(&mut limits.max_indices, expanded, "line indices")?;
        self.indices
            .try_reserve(expanded)
            .map_err(|_| AssetError::Limit("line indices"))?;
        // A line is an open sequence of consecutive pairs. Stream its
        // corners rather than allocating a polygon-sized temporary list.
        // Reset the predecessor for each statement, so unrelated polylines
        // never gain an implicit bridge. Lines do not contribute face areas.
        let mut previous = None;
        for token in args.split_whitespace() {
            let corner = src.line_corner(token, line)?;
            let id = self.vertex_id(corner, src, Vec3::ZERO, limits)?;
            if let Some(prev) = previous {
                self.indices.extend([prev, id]);
            }
            previous = Some(id);
        }
        Ok(())
    }

    fn push_points(
        &mut self,
        args: &str,
        src: &Tables,
        line: usize,
        limits: &mut Limits,
    ) -> Result<()> {
        let count = args.split_whitespace().count();
        if count == 0 {
            return Err(malformed(line, "point needs at least one corner"));
        }
        charge(&mut limits.max_indices, count, "point indices")?;
        self.indices
            .try_reserve(count)
            .map_err(|_| AssetError::Limit("point indices"))?;
        // Each position reference is one point occurrence. Reuse a vertex
        // within this batch without merging repeated indices or face areas.
        for token in args.split_whitespace() {
            if token.contains('/') {
                return Err(malformed(line, "malformed point corner"));
            }
            let corner = Corner {
                position: index(token, src.positions.len(), line)?,
                uv: None,
                normal: Normal::Absent,
            };
            let id = self.vertex_id(corner, src, Vec3::ZERO, limits)?;
            self.indices.push(id);
        }
        Ok(())
    }

    fn flush(
        &mut self,
        pending: &mut Vec<PendingBatch>,
        material: Option<usize>,
        limits: &mut Limits,
    ) -> Result<()> {
        if self.indices.is_empty() {
            return Ok(());
        }
        charge(&mut limits.max_entries, 1, "OBJ batches")?;
        let data = std::mem::take(self);
        let smooth_vertices = data
            .ids
            .into_iter()
            .filter_map(|(corner, id)| match corner.normal {
                Normal::Smooth(group) => Some((id, (corner.position, group))),
                _ => None,
            })
            .collect();
        pending.push(PendingBatch {
            topology: data.topology,
            vertices: data.vertices,
            colors: data.colors,
            indices: data.indices,
            material,
            smooth_vertices,
        });
        Ok(())
    }
}

impl PendingBatch {
    fn finish(mut self, smooth: &SmoothSums) -> Result<Primitive> {
        for (id, key) in self.smooth_vertices {
            let sum = smooth[&key];
            if !sum.is_finite() {
                return Err(AssetError::Invalid("smooth normal overflow"));
            }
            self.vertices[id as usize].normal = sum.try_normalize().unwrap_or(Vec3::ZERO);
        }
        let mut geometry =
            MeshData::from_vertices_with_topology(self.vertices, self.indices, self.topology)
                .map_err(|_| AssetError::Invalid("OBJ mesh"))?;
        // Keep the legacy asset sidecar and the native render mesh aligned.
        geometry
            .set_colors(self.colors.clone())
            .map_err(|_| AssetError::Invalid("OBJ vertex colors"))?;
        Ok(Primitive {
            mesh: geometry,
            uv_sets: Default::default(),
            material: self.material,
            colors: self.colors,
            influences: None,
            morph_targets: Vec::new(),
            flat_normals: false,
        })
    }
}

fn finish_mesh(
    asset: &mut Asset,
    mut mesh: Mesh,
    pending: &mut Vec<PendingBatch>,
    smooth: &mut SmoothSums,
) -> Result<()> {
    for batch in pending.drain(..) {
        mesh.primitives.push(batch.finish(smooth)?);
    }
    smooth.clear();
    if !mesh.primitives.is_empty() {
        asset.nodes.push(AssetNode {
            name: mesh.name.clone(),
            mesh: Some(asset.meshes.len()),
            light: None,
            transform: Transform::IDENTITY,
            children: Vec::new(),
            skin: None,
            weights: None,
        });
        asset.meshes.push(mesh);
    }
    Ok(())
}

/// Import Wavefront OBJ polygon faces and explicit line and point elements.
/// Missing material libraries retain named material slots and produce warnings.
/// A backslash immediately before LF or CRLF, outside comments, joins the
/// next physical line without adding whitespace. Diagnostics identify the
/// first physical line of a continued statement.
/// Polygon boundaries with proper crossings in their dominant-plane projection
/// are rejected before triangulation; vertex-only contacts retain the existing policy.
/// Vertex colors are taken as sRGB from 0 to 1, as other tools write them, and
/// become linear. Uses default limits.
pub fn load_obj(text: &str) -> Result<Asset> {
    load_obj_with(text, Limits::default(), |_| None)
}

/// Import OBJ with an application-supplied resolver for material libraries and
/// `map_Kd`, `map_Ke`, `norm` and standalone `map_d` image names, including complete
/// three-component `-s` / `-o` prefixes. Emissive maps do not change the authored
/// `Ke` factor (zero if omitted). Standalone dissolve maps retain their original
/// source and use the green channel for linear opacity at stage import; the
/// authored `d` / `Tr` multiplier is preserved. Paired diffuse/dissolve maps
/// are not supported: `map_Kd` retains its prior behavior and `map_d` is omitted.
/// Other map options and shorter triplets are omitted. The accepted image name
/// remainder is passed through verbatim without path interpretation. The
/// resolver must not trust names as filesystem paths.
pub fn load_obj_with<'a>(
    text: &str,
    mut limits: Limits,
    mut resolve: impl FnMut(&str) -> Option<&'a [u8]>,
) -> Result<Asset> {
    charge(&mut limits.max_file_bytes, text.len(), "OBJ bytes")?;
    let max_source = limits.max_vertices;
    let mut work = polygon::Work::default();
    let mut asset = Asset::default();
    let mut src = Tables::default();
    let mut library = mtl::Library::default();
    let mut batch = Batch::default();
    let mut pending = Vec::new();
    let mut smooth = SmoothSums::new();
    let mut smoothing = 0;
    let mut material = None;
    let empty = |name: &str| Mesh {
        name: name.to_owned(),
        primitives: Vec::new(),
        weights: Vec::new(),
    };
    let mut mesh = empty("OBJ");
    let mut face = Vec::new();
    let mut physical = text
        .trim_start_matches('\u{feff}')
        .split_inclusive('\n')
        .enumerate();
    let mut logical = String::new();
    while let Some((index, raw)) = physical.next() {
        let line = index + 1;
        let (mut fragment, mut continued) = physical_line(raw);
        let raw = if continued {
            // Reuse a single scratch string only for joined statements. Its
            // logical length cannot exceed the already charged source bytes.
            logical.clear();
            loop {
                logical
                    .try_reserve(fragment.len())
                    .map_err(|_| AssetError::Limit("OBJ continuation bytes"))?;
                logical.push_str(fragment);
                if !continued {
                    break;
                }
                let (_, next) = physical
                    .next()
                    .ok_or_else(|| malformed(line, "unterminated OBJ continuation"))?;
                (fragment, continued) = physical_line(next);
            }
            logical.as_str()
        } else {
            fragment
        };
        let (key, args) = statement(raw);
        match key {
            "v" | "vn" | "vt" => src.add(key, args, line, max_source)?,
            "s" => {
                smoothing = match args {
                    "off" | "0" => 0,
                    "on" => 1,
                    _ => args
                        .parse()
                        .map_err(|_| malformed(line, "invalid smoothing group"))?,
                }
            }
            "mtllib" => {
                for uri in args.split_whitespace() {
                    library.load(&mut asset, uri, &mut limits, &mut resolve)?;
                }
            }
            "usemtl" => {
                batch.flush(&mut pending, material, &mut limits)?;
                if args.is_empty() {
                    return Err(malformed(line, "empty material name"));
                }
                material = Some(library.id(&mut asset, args, &mut limits)?);
            }
            "o" | "g" => {
                batch.flush(&mut pending, material, &mut limits)?;
                finish_mesh(&mut asset, mesh, &mut pending, &mut smooth)?;
                mesh = empty(args);
            }
            "f" => {
                batch.switch_topology(
                    Topology::TriangleList,
                    &mut pending,
                    material,
                    &mut limits,
                )?;
                face.clear();
                for token in args.split_whitespace() {
                    if face.len() >= 256 {
                        return Err(AssetError::Limit("256 corners per polygon"));
                    }
                    face.push(src.corner(token, smoothing, line)?);
                }
                batch.push(&face, &src, line, &mut limits, &mut work, &mut smooth)?;
            }
            "l" => {
                batch.switch_topology(Topology::LineList, &mut pending, material, &mut limits)?;
                batch.push_line(args, &src, line, &mut limits)?;
            }
            "p" => {
                batch.switch_topology(Topology::PointList, &mut pending, material, &mut limits)?;
                batch.push_points(args, &src, line, &mut limits)?;
            }
            _ => (),
        }
    }
    batch.flush(&mut pending, material, &mut limits)?;
    finish_mesh(&mut asset, mesh, &mut pending, &mut smooth)?;
    if asset.meshes.is_empty() {
        return Err(AssetError::Invalid("OBJ contains no faces"));
    }
    library.finish(&mut asset, &mut limits, &mut resolve)?;
    asset.scenes.push(AssetScene {
        name: "OBJ".to_owned(),
        roots: (0..asset.nodes.len()).collect(),
    });
    Ok(asset)
}
