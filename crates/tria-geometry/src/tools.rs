//! Operations that turn one mesh into another.
use std::collections::{HashMap, HashSet};

use tria_math::{Mat4, Vec3};

use crate::{MeshData, MeshError, MorphTarget, Topology, Vertex};

type Key = [u32; 3];

/// Bit pattern of a position, with -0 equal to 0.
fn key(p: Vec3) -> Key {
    p.to_array().map(|v| (v + 0.0).to_bits())
}

// The ordinary f32 path is the outline's existing admission and sharp-edge
// policy. Recover a lost face only when that normal cannot be formed.
fn outline_face_normal(p: [Vec3; 3]) -> Option<Vec3> {
    if let Some(normal) = (p[1] - p[0]).cross(p[2] - p[0]).try_normalize() {
        return Some(normal);
    }
    // Widen the represented positions before subtracting or multiplying:
    // widening an already zero or overflowing f32 area cannot recover it.
    let [a, b, c] = p.map(|v| v.to_array().map(f64::from));
    let ab: [f64; 3] = core::array::from_fn(|i| b[i] - a[i]);
    let ac: [f64; 3] = core::array::from_fn(|i| c[i] - a[i]);
    let [x, y, z] = [
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    ];
    let length = (x * x + y * y + z * z).sqrt();
    if !(length > 0.0 && length.is_finite()) {
        return None;
    }
    let normal = Vec3::new(
        (x / length) as f32,
        (y / length) as f32,
        (z / length) as f32,
    );
    normal.is_finite().then_some(normal)
}

/// Checks both count limits before allocating the corner map or output indices.
fn expanded_index_count(count: usize, max_vertices: usize) -> Result<u32, MeshError> {
    if count > max_vertices {
        return Err(MeshError::TooManyVertices);
    }
    u32::try_from(count).map_err(|_| MeshError::TooManyVertices)
}

impl MeshData {
    /// Copies one vertex for every original index occurrence, in index order.
    ///
    /// The result retains the topology, primitive order, all optional vertex attributes,
    /// and each named morph target. Its indices are sequential, and unused vertices are
    /// omitted. The source is unchanged. Derived bounds and skin/morph metadata are
    /// rebuilt from the copied streams.
    ///
    /// Returns [`MeshError::TooManyVertices`] before allocating output if the number of
    /// occurrences exceeds `max_vertices` or `u32::MAX`. This is a vertex-count budget,
    /// not a byte or allocator guarantee: every present stream is copied. Empty index
    /// streams produce empty meshes with the same topology and optional stream presence.
    pub fn expanded_indices(&self, max_vertices: usize) -> Result<Self, MeshError> {
        let count = expanded_index_count(self.indices().len(), max_vertices)?;
        let keep: Vec<usize> = self.indices().iter().map(|&i| i as usize).collect();
        self.gather(&keep, (0..count).collect())
    }

    /// Merges vertices whose attributes all round to the same multiple of `tolerance`, and
    /// drops vertices that no index uses. Triangles, seams and hard edges stay as they are.
    ///
    /// The first of the merged vertices stays, unchanged. Merged values differ by at most
    /// `tolerance`, but values on two sides of a rounding border stay apart however close
    /// they are. A tolerance of 0 merges equal vertices only.
    ///
    /// ```
    /// use tria_geometry::MeshData;
    /// let one = MeshData::uv_sphere(1.0, 16, 8).unwrap();
    /// let twice: Vec<_> = one.indices().iter().map(|i| one.vertices()[*i as usize]).collect();
    /// let loose = MeshData::from_vertices(twice, (0..one.indices().len() as u32).collect()).unwrap();
    /// assert!(loose.welded(0.0).unwrap().vertices().len() <= one.vertices().len());
    /// ```
    pub fn welded(&self, tolerance: f32) -> Result<Self, MeshError> {
        if !(tolerance.is_finite() && tolerance >= 0.0) {
            return Err(MeshError::InvalidPrimitive);
        }
        // Bits of the rounded number, since a tiny tolerance leaves the range of any integer.
        let snap = |v: f32| -> u64 {
            let v = f64::from(v);
            let cell = if tolerance > 0.0 {
                (v / f64::from(tolerance)).round()
            } else {
                v
            };
            (cell + 0.0).to_bits()
        };
        let mut seen: HashMap<Vec<u64>, u32> = HashMap::with_capacity(self.vertices().len());
        let mut keep: Vec<usize> = Vec::new();
        let mut indices = Vec::with_capacity(self.indices().len());
        for &index in self.indices() {
            let i = index as usize;
            let v = &self.vertices()[i];
            let mut id: Vec<u64> = Vec::with_capacity(8);
            let mut add = |values: &[f32]| id.extend(values.iter().map(|v| snap(*v)));
            add(&v.position.to_array());
            add(&v.normal.to_array());
            add(&v.uv);
            self.tangents().inspect(|s| add(&s[i]));
            self.uv1().inspect(|s| add(&s[i]));
            self.source_uv0().inspect(|s| add(&s[i]));
            self.colors().inspect(|s| add(&s[i]));
            self.weights().inspect(|s| add(&s[i]));
            for t in self.morph_targets() {
                for deltas in [&t.position_deltas, &t.normal_deltas, &t.tangent_deltas] {
                    deltas.get(i).inspect(|d| add(*d));
                }
            }
            self.joints().inspect(|s| id.extend(s[i].map(u64::from)));
            indices.push(*seen.entry(id).or_insert_with(|| {
                keep.push(i);
                keep.len() as u32 - 1
            }));
        }
        self.gather(&keep, indices)
    }

    /// Copies the vertices at `keep` with every stream and uses new indices.
    fn gather(&self, keep: &[usize], indices: Vec<u32>) -> Result<Self, MeshError> {
        fn pick<T: Copy>(from: &[T], keep: &[usize]) -> Vec<T> {
            // Empty morph streams stay empty.
            keep.iter().filter_map(|i| from.get(*i).copied()).collect()
        }
        let vertices = pick(self.vertices(), keep);
        let mut out = Self::from_vertices_with_topology(vertices, indices, self.topology())?;
        out.set_tangents(self.tangents().map(|s| pick(s, keep)))?;
        out.set_uv1(self.uv1().map(|s| pick(s, keep)))?;
        out.set_source_uv0(self.source_uv0().map(|s| pick(s, keep)))?;
        out.set_colors(self.colors().map(|s| pick(s, keep)))?;
        out.set_joints(self.joints().map(|s| pick(s, keep)))?;
        out.set_weights(self.weights().map(|s| pick(s, keep)))?;
        let morphs = self.morph_targets().iter().map(|t| MorphTarget {
            position_deltas: pick(&t.position_deltas, keep),
            normal_deltas: pick(&t.normal_deltas, keep),
            tangent_deltas: pick(&t.tangent_deltas, keep),
            name: t.name.clone(),
        });
        out.set_morph_targets(morphs.collect())?;
        Ok(out)
    }

    /// Bakes a transform into the vertices. A mirroring transform also turns triangles
    /// around, so they still face outward. The mesh must not have morph targets.
    ///
    /// ```
    /// use tria_geometry::MeshData;
    /// use tria_math::{Mat4, Vec3};
    /// let up = MeshData::cuboid(1.0, 1.0, 1.0).unwrap()
    ///     .transformed(Mat4::from_translation(Vec3::Y)).unwrap();
    /// assert_eq!(up.bounds().unwrap().min().y, 0.5);
    /// ```
    pub fn transformed(&self, matrix: Mat4) -> Result<Self, MeshError> {
        let normal = matrix
            .inverse_transpose_affine()
            .filter(|_| self.morph_targets().is_empty())
            .ok_or(MeshError::InvalidPrimitive)?;
        self.transformed_base(matrix, normal)
    }

    /// Bakes an affine transform into an unskinned mesh with position-only morph targets.
    ///
    /// Base attributes use the same transform and reflection rules as
    /// [`Self::transformed`]. Each position delta uses only the linear part of
    /// the matrix, never its translation. Optional streams and named empty
    /// targets are preserved, and bounds and morph extents are rebuilt.
    ///
    /// Rejects present joint or weight streams (even an unpaired stream) and
    /// non-empty normal or tangent morph streams. This operation does not
    /// retarget skinning or regenerate normals/tangents of the morphed pose.
    /// The source is unchanged on success or error. Like the base transform,
    /// arbitrary floating-point poses need not commute bit-for-bit.
    pub fn transformed_with_position_morphs(&self, matrix: Mat4) -> Result<Self, MeshError> {
        self.validate()?;
        if self.joints().is_some()
            || self.weights().is_some()
            || self
                .morph_targets()
                .iter()
                .any(|target| !target.normal_deltas.is_empty() || !target.tangent_deltas.is_empty())
        {
            return Err(MeshError::InvalidPrimitive);
        }
        let normal = matrix
            .inverse_transpose_affine()
            .ok_or(MeshError::InvalidPrimitive)?;
        let mut out = self.transformed_base(matrix, normal)?;
        let morphs = self
            .morph_targets()
            .iter()
            .map(|target| MorphTarget {
                name: target.name.clone(),
                position_deltas: target
                    .position_deltas
                    .iter()
                    .map(|&[x, y, z]| matrix.transform_vector(Vec3::new(x, y, z)).to_array())
                    .collect(),
                ..Default::default()
            })
            .collect();
        out.set_morph_targets(morphs)?;
        Ok(out)
    }

    // Shared with the legacy morph-free transform after its original admission check.
    fn transformed_base(&self, matrix: Mat4, normal: Mat4) -> Result<Self, MeshError> {
        let axis = |v: Vec3| matrix.transform_vector(v);
        // Match the widened determinant used by Mat4::inverse_affine, which
        // already admitted this matrix. The f32 triple product can lose its
        // sign through underflow or overflow despite a usable inverse.
        let column = |i: usize| {
            [
                matrix.elements[i],
                matrix.elements[i + 1],
                matrix.elements[i + 2],
            ]
            .map(f64::from)
        };
        let [x, y, z] = [0, 4, 8].map(column);
        let yz = [
            y[1] * z[2] - y[2] * z[1],
            y[2] * z[0] - y[0] * z[2],
            y[0] * z[1] - y[1] * z[0],
        ];
        let mirrored = x[0] * yz[0] + x[1] * yz[1] + x[2] * yz[2] < 0.0;
        let vertices: Option<Vec<Vertex>> = self
            .vertices()
            .iter()
            .map(|v| {
                let turned = normal.transform_vector(v.normal).try_normalize();
                Some(Vertex {
                    position: matrix.transform_point(v.position)?,
                    normal: turned.unwrap_or(Vec3::ZERO),
                    uv: v.uv,
                })
            })
            .collect();
        let vertices = vertices.ok_or(MeshError::NonFiniteVertex)?;
        let mut indices = self.indices().to_vec();
        if mirrored && self.topology() == Topology::TriangleList {
            indices
                .as_chunks_mut::<3>()
                .0
                .iter_mut()
                .for_each(|t| t.swap(1, 2));
        }
        let mut out = Self::from_vertices_with_topology(vertices, indices, self.topology())?;
        let turn = |t: &[f32; 4]| {
            let v = axis(Vec3::new(t[0], t[1], t[2]))
                .try_normalize()
                .unwrap_or(Vec3::ZERO);
            [v.x, v.y, v.z, if mirrored { -t[3] } else { t[3] }]
        };
        out.set_tangents(self.tangents().map(|s| s.iter().map(turn).collect()))?;
        out.set_uv1(self.uv1().map(<[_]>::to_vec))?;
        out.set_source_uv0(self.source_uv0().map(<[_]>::to_vec))?;
        out.set_colors(self.colors().map(<[_]>::to_vec))?;
        out.set_joints(self.joints().map(<[_]>::to_vec))?;
        out.set_weights(self.weights().map(<[_]>::to_vec))?;
        Ok(out)
    }

    /// Every edge of an admitted triangle once, as a line mesh.
    ///
    /// A face whose ordinary f32 normal cannot normalize is retried with
    /// widened represented-position arithmetic; faces without a usable
    /// normal are omitted. Equal geometric positions share an edge.
    pub fn wireframe(&self) -> Result<Self, MeshError> {
        self.outline(|_, _| true)
    }

    /// Edges where two faces meet at more than `angle` radians, and open borders, as a
    /// line mesh. Around 0.02 shows the shape of a box without its diagonals.
    /// Uses the same face admission as [`Self::wireframe`].
    ///
    /// ```
    /// use tria_geometry::MeshData;
    /// let cube = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
    /// assert_eq!(cube.edges(0.02).unwrap().primitive_count(), 12);
    /// assert_eq!(cube.wireframe().unwrap().primitive_count(), 18);
    /// ```
    pub fn edges(&self, angle: f32) -> Result<Self, MeshError> {
        let limit = angle.clamp(0.0, std::f32::consts::PI).cos();
        self.outline(|a, b| a.dot(b) < limit)
    }

    fn outline(&self, sharp: impl Fn(Vec3, Vec3) -> bool) -> Result<Self, MeshError> {
        if self.topology() != Topology::TriangleList {
            return Err(MeshError::InvalidIndexCount);
        }
        struct Edge {
            ends: [Vec3; 2],
            faces: Vec<Vec3>,
        }
        let mut order: Vec<Edge> = Vec::new();
        let mut lookup: HashMap<[Key; 2], usize> = HashMap::new();
        for t in self.indices().as_chunks::<3>().0 {
            let p = [0, 1, 2].map(|k| self.vertices()[t[k] as usize].position);
            let Some(face) = outline_face_normal(p) else {
                continue;
            };
            for k in 0..3 {
                let ends = [p[k], p[(k + 1) % 3]];
                let mut id = ends.map(key);
                id.sort_unstable();
                let slot = *lookup.entry(id).or_insert_with(|| {
                    let faces = Vec::with_capacity(2);
                    order.push(Edge { ends, faces });
                    order.len() - 1
                });
                order[slot].faces.push(face);
            }
        }
        let mut vertices = Vec::new();
        for edge in &order {
            // An open border or an edge with three faces always shows.
            let shown = match edge.faces[..] {
                [a, b] => sharp(a, b),
                _ => true,
            };
            if shown {
                vertices.extend(edge.ends.map(|position| Vertex {
                    position,
                    normal: Vec3::ZERO,
                    uv: [0.0; 2],
                }));
            }
        }
        let indices = (0..vertices.len() as u32).collect();
        Self::from_lines(vertices, indices)
    }
}

/// Smallest convex solid around a set of points, with flat normals.
///
/// Points within about a millionth of the size of the cloud above a face, or within the
/// rounding of `f32` far from the origin, count as part of that face on the ordinary path.
/// If the absolute rounding tolerance rejects the initial simplex, retry with the relative
/// tolerance only when it admits that simplex and every represented coordinate maps exactly
/// to the relative grid. The ordinary successful path and the relative degeneracy tolerance
/// are unchanged. Fails for fewer than four points, coplanar points and other rejected inputs.
///
/// ```
/// use tria_geometry::{MeshData, convex_hull};
/// let cube = MeshData::cuboid(2.0, 2.0, 2.0).unwrap();
/// let points: Vec<_> = cube.vertices().iter().map(|v| v.position).collect();
/// assert_eq!(convex_hull(&points).unwrap().triangle_count(), 12);
/// ```
pub fn convex_hull(points: &[Vec3]) -> Result<MeshData, MeshError> {
    if points.iter().any(|p| !p.is_finite()) {
        return Err(MeshError::NonFiniteVertex);
    }
    let faces = hull_faces(points, &mut 0).ok_or(MeshError::InvalidPrimitive)?;
    let mut vertices = Vec::with_capacity(faces.len() * 3);
    for face in &faces {
        vertices.extend(face.corners.map(|i| Vertex {
            position: points[i],
            normal: Vec3::from_array(face.normal.map(|v| v as f32)),
            uv: [0.0; 2],
        }));
    }
    let indices = (0..vertices.len() as u32).collect();
    MeshData::from_vertices(vertices, indices)
}

/// A point as whole steps of a grid across the cloud. Sides of a plane are exact there.
type Step = [i64; 3];

/// Grid steps along the longest side of the cloud, as a power of two. The volume of a
/// tetrahedron in this grid still fits into 128 bits, and rounding to it moves a coordinate
/// far less than `f32` does.
const GRID_BITS: i32 = 40;

fn sub(a: Step, b: Step) -> [i128; 3] {
    [0, 1, 2].map(|k| i128::from(a[k] - b[k]))
}
fn cross(a: [i128; 3], b: [i128; 3]) -> [i128; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn dot(a: [i128; 3], b: [i128; 3]) -> i128 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn length(a: [i128; 3]) -> f64 {
    a.map(|v| v as f64)
        .iter()
        .map(|v| v * v)
        .sum::<f64>()
        .sqrt()
}

struct Face {
    corners: [usize; 3],
    /// Face across the edge from corner `k` to the next one.
    across: [usize; 3],
    /// Outward, and as long as twice the area.
    exact: [i128; 3],
    /// Outward, of length one.
    normal: [f64; 3],
    /// Points in front of this face, not yet inside the hull.
    outside: Vec<usize>,
    alive: bool,
}

// A translated cloud rejected by the absolute rounding tolerance may still have
// no actual loss when mapped to the existing relative grid. Check original
// represented coordinates, not just the rounded grid steps.
fn exact_hull_grid(points: &[Vec3], low: [f64; 3], scale: f64, grid: &[Step]) -> bool {
    points.len() == grid.len()
        && points.iter().zip(grid).all(|(point, steps)| {
            let point = point.to_array().map(f64::from);
            (0..3).all(|k| {
                let a = point[k];
                let b = -low[k];
                let delta = a + b;
                // Error-free TwoSum: these finite promoted f32 terms are well
                // within f64's exponent range, and the residual detects a
                // represented low part lost before the power-of-two scaling.
                let b_virtual = delta - a;
                let residual = (a - (delta - b_virtual)) + (b - b_virtual);
                residual == 0.0
                    && (0..=(1_i64 << GRID_BITS)).contains(&steps[k])
                    && delta * scale == steps[k] as f64
            })
        })
}

/// Quickhull (Barber, Dobkin and Huhdanpaa, 1996). `steps` counts the points held against
/// a face.
///
/// Whether a face sees a point is decided without rounding, so the result is convex. Only
/// the choice of points that are worth a corner has a tolerance.
fn hull_faces(points: &[Vec3], steps: &mut u64) -> Option<Vec<Face>> {
    let (mut low, mut high) = (*points.first()?, *points.first()?);
    for p in points {
        (low, high) = (low.min(*p), high.max(*p));
    }
    let wide = |v: Vec3| v.to_array().map(f64::from);
    let (low, high) = (wide(low), wide(high));
    let size = (0..3).map(|k| high[k] - low[k]).fold(0.0, f64::max);
    if size == 0.0 {
        return None;
    }
    let scale = 2.0_f64.powi(GRID_BITS - size.log2().ceil() as i32);
    let p: Vec<Step> = points
        .iter()
        .map(|v| {
            let v = wide(*v);
            [0, 1, 2].map(|k| ((v[k] - low[k]) * scale).round() as i64)
        })
        .collect();
    let farthest = |score: &dyn Fn(Step) -> f64| {
        (0..p.len()).max_by(|a, b| score(p[*a]).total_cmp(&score(p[*b])))
    };
    let a = farthest(&|q| -q[0] as f64)?;
    let b = farthest(&|q| length(sub(q, p[a])))?;
    let line = sub(p[b], p[a]);
    let c = farthest(&|q| length(cross(line, sub(q, p[a]))))?;
    let plane = cross(line, sub(p[c], p[a]));
    let d = farthest(&|q| dot(plane, sub(q, p[a])).unsigned_abs() as f64)?;
    let largest = [low, high]
        .concat()
        .into_iter()
        .fold(0.0, |m: f64, v| m.max(v.abs()));
    let rounding = largest * scale * 4.0 * f64::from(f32::EPSILON);
    let relative_eps = length(line) * 1e-6;
    let eps = relative_eps.max(rounding);
    let above = dot(plane, sub(p[d], p[a]));
    let rejects = |eps| {
        length(plane) <= length(line) * eps || above.unsigned_abs() as f64 <= length(plane) * eps
    };
    let eps = if rejects(eps) {
        // The existing relative admission still has to accept the same
        // simplex. Only an exactly represented grid can drop the absolute
        // rounding allowance, and only after the ordinary path rejects.
        if rejects(relative_eps) || !exact_hull_grid(points, low, scale, &p) {
            return None;
        }
        relative_eps
    } else {
        eps
    };
    let make = |corners: [usize; 3]| {
        let [i, j, k] = corners;
        let exact = cross(sub(p[j], p[i]), sub(p[k], p[i]));
        let scale = 1.0 / length(exact);
        Face {
            corners,
            across: [0; 3],
            exact,
            normal: exact.map(|v| v as f64 * scale),
            outside: Vec::new(),
            alive: true,
        }
    };
    let (b, c) = if above > 0 { (c, b) } else { (b, c) };
    let mut faces = vec![
        make([a, b, c]),
        make([a, d, b]),
        make([b, d, c]),
        make([c, d, a]),
    ];
    for (face, across) in [[1, 2, 3], [3, 2, 0], [1, 3, 0], [2, 1, 0]]
        .into_iter()
        .enumerate()
    {
        faces[face].across = across;
    }
    let height = |f: &Face, i: usize| {
        let along = sub(p[i], p[f.corners[0]]).map(|v| v as f64);
        (0..3).map(|k| f.normal[k] * along[k]).sum::<f64>()
    };
    let sees = |f: &Face, i: usize| dot(f.exact, sub(p[i], p[f.corners[0]])) > 0;
    let mut assign = |faces: &mut [Face], i: usize| {
        let mut held = faces.iter_mut().filter(|f| f.alive);
        if let Some(face) = held.find(|f| {
            *steps += 1;
            height(f, i) > eps
        }) {
            face.outside.push(i);
        }
    };
    for i in 0..p.len() {
        assign(&mut faces, i);
    }
    let mut next = 0;
    while next < faces.len() {
        let peak = faces[next]
            .outside
            .iter()
            .copied()
            .max_by(|a, b| height(&faces[next], *a).total_cmp(&height(&faces[next], *b)));
        let Some(peak) = peak.filter(|_| faces[next].alive) else {
            next += 1;
            continue;
        };
        // Faces that see the peak, found by walking outward from this one. `border` has the
        // edge of each side of the hole they leave, and the face beyond it.
        let mut border: Vec<([usize; 2], usize)> = Vec::new();
        let mut seen = vec![next];
        let mut visible = HashSet::from([next]);
        while let Some(at) = seen.pop() {
            let (corners, across) = (faces[at].corners, faces[at].across);
            for (k, beyond) in across.into_iter().enumerate() {
                if visible.contains(&beyond) {
                    continue;
                }
                if sees(&faces[beyond], peak) {
                    visible.insert(beyond);
                    seen.push(beyond);
                } else {
                    border.push(([corners[k], corners[(k + 1) % 3]], beyond));
                }
            }
        }
        let first = faces.len();
        // Every border corner starts one edge and ends another, so new faces meet there.
        let starts: HashMap<usize, usize> = border
            .iter()
            .enumerate()
            .map(|(n, (edge, _))| (edge[0], first + n))
            .collect();
        let mut loose = Vec::new();
        for at in visible {
            faces[at].alive = false;
            loose.append(&mut faces[at].outside);
        }
        // The set above has no fixed order, and the result must not depend on it.
        loose.sort_unstable();
        for (n, ([i, j], beyond)) in border.iter().copied().enumerate() {
            let mut face = make([i, j, peak]);
            let after = *starts.get(&j)?;
            face.across = [beyond, after, first];
            faces.push(face);
            let side = (0..3).find(|k| {
                faces[beyond].corners[*k] == j && faces[beyond].corners[(*k + 1) % 3] == i
            })?;
            faces[beyond].across[side] = first + n;
        }
        for n in first..faces.len() {
            let after = faces[n].across[1];
            faces[after].across[2] = n;
        }
        for i in loose.into_iter().filter(|i| *i != peak) {
            assign(&mut faces[first..], i);
        }
    }
    faces.retain(|f| f.alive);
    Some(faces)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Solid, icosahedron, polyhedron, rounded_box};
    use tria_math::Quat;

    #[test]
    fn expanded_index_count_preflights_budget_and_u32_capacity() {
        assert_eq!(expanded_index_count(0, 0), Ok(0));
        assert_eq!(expanded_index_count(6, 5), Err(MeshError::TooManyVertices));
        assert_eq!(expanded_index_count(6, 6), Ok(6));
        assert_eq!(expanded_index_count(6, usize::MAX), Ok(6));

        // Exercise the pre-allocation count check without constructing a huge mesh.
        let max = u32::MAX as usize;
        assert_eq!(expanded_index_count(max, max), Ok(u32::MAX));
        if let Some(over) = max.checked_add(1) {
            assert_eq!(
                expanded_index_count(over, usize::MAX),
                Err(MeshError::TooManyVertices)
            );
        }
    }

    #[test]
    fn welding_keeps_streams_seams_and_shape() {
        let mesh = MeshData::cuboid(1.0, 2.0, 3.0).unwrap();
        let count = mesh.vertices().len();
        let mut loose = MeshData::from_vertices(
            [mesh.vertices(), mesh.vertices()].concat(),
            mesh.indices()
                .iter()
                .zip([0, count as u32].into_iter().cycle())
                .map(|(i, copy)| i + copy)
                .collect(),
        )
        .unwrap();
        let red: Vec<_> = (0..count * 2)
            .map(|i| [(i % count) as f32, 0., 0., 1.])
            .collect();
        loose.set_colors(Some(red)).unwrap();
        let tight = loose.welded(1e-4).unwrap();
        // Hard edges keep 24 vertices.
        assert_eq!((tight.vertices().len(), tight.triangle_count()), (24, 12));
        for (a, b) in tight.indices().iter().zip(loose.indices()) {
            let (a, b) = (*a as usize, *b as usize);
            assert_eq!(tight.vertices()[a], loose.vertices()[b]);
            assert_eq!(tight.colors().unwrap()[a], loose.colors().unwrap()[b]);
        }
        // Different colors must not merge.
        let mixed: Vec<_> = (0..count * 2).map(|i| [i as f32, 0., 0., 1.]).collect();
        loose.set_colors(Some(mixed)).unwrap();
        assert!(loose.welded(1e-4).unwrap().vertices().len() > 24);
    }

    #[test]
    fn welding_rounds_to_multiples_of_the_tolerance() {
        let kept = |a: f32, b: f32| {
            let vertex = |x: f32| Vertex {
                position: Vec3::X * x,
                normal: Vec3::Z,
                uv: [0.0; 2],
            };
            let pair = MeshData::from_points(vec![vertex(a), vertex(b)], vec![0, 1]).unwrap();
            let kept = pair.welded(0.01).unwrap();
            assert_eq!(kept.vertices()[0].position.x, a);
            kept.vertices().len()
        };
        assert_eq!(kept(0.996, 1.004), 1);
        assert_eq!(kept(0.994, 0.996), 2);
    }

    #[test]
    fn transforms_keep_surfaces_facing_outward() {
        let ball = icosahedron(1.0, 2).unwrap();
        let turn = Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.7);
        let turn = turn.and_then(Mat4::from_quat).unwrap();
        let scale = Vec3::new(-2.0, 0.5, 1.0);
        let egg = ball.transformed(turn * Mat4::from_scale(scale)).unwrap();
        for t in egg.indices().as_chunks::<3>().0 {
            let v = [0, 1, 2].map(|k| egg.vertices()[t[k] as usize]);
            let face = (v[1].position - v[0].position).cross(v[2].position - v[0].position);
            assert!(face.dot(v[0].position) > 0.0);
            assert!(v.iter().all(|v| v.normal.dot(face) > 0.0));
        }
        let flat = turn * Mat4::from_scale(Vec3::new(1.0, 0.0, 1.0));
        assert!(ball.transformed(flat).is_err());
    }

    #[test]
    fn edge_lines_follow_the_faces() {
        let count = |solid| {
            let mesh = polyhedron(solid, 1.0, 0).unwrap();
            mesh.edges(0.02).unwrap().primitive_count()
        };
        assert_eq!(count(Solid::Tetrahedron), 6);
        assert_eq!(count(Solid::Octahedron), 12);
        assert_eq!(count(Solid::Dodecahedron), 30);
        assert_eq!(count(Solid::Icosahedron), 30);
        assert_eq!(
            MeshData::plane(1.0, 1.0)
                .unwrap()
                .edges(0.5)
                .unwrap()
                .primitive_count(),
            4
        );
    }

    #[test]
    fn hulls_hold_every_point_and_are_closed() {
        let mut state = 11_u32;
        let mut random = || {
            state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (state >> 8) as f32 / 8_388_608.0 - 1.0
        };
        let cloud: Vec<Vec3> = (0..3000)
            .map(|_| Vec3::new(random(), random(), random()))
            .collect();
        let grid: Vec<Vec3> = (0..343)
            .map(|i| Vec3::new((i % 7) as f32, (i / 7 % 7) as f32, (i / 49) as f32))
            .collect();
        let soft = rounded_box(3.0, 2.0, 1.0, 0.3, 5).unwrap();
        let soft: Vec<Vec3> = soft.vertices().iter().map(|v| v.position).collect();
        for points in [&cloud, &grid, &soft] {
            let faces = hull_faces(points, &mut 0).unwrap();
            let mut edges: HashMap<[usize; 2], i32> = HashMap::new();
            for f in faces.iter().map(|f| f.corners) {
                let [a, b, c] = f.map(|i| points[i]);
                let normal = (b - a).cross(c - a).try_normalize().unwrap();
                for p in points {
                    assert!((*p - a).dot(normal) < 1e-3);
                }
                for k in 0..3 {
                    *edges.entry([f[k], f[(k + 1) % 3]]).or_default() += 1;
                    *edges.entry([f[(k + 1) % 3], f[k]]).or_default() -= 1;
                }
            }
            assert!(edges.values().all(|n| *n == 0));
        }
        assert!(convex_hull(&[Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::X + Vec3::Y]).is_err());
        assert!(convex_hull(&[Vec3::ZERO; 9]).is_err());
    }

    /// Deterministic points in [-1, 1].
    fn noise(seed: &mut u32) -> f32 {
        *seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (*seed >> 8) as f32 / (1 << 23) as f32 - 1.0
    }

    #[test]
    fn hulls_are_closed_and_hold_every_point() {
        let mut seed = 7;
        for round in 0..60 {
            let count = 4 + round * 9;
            let points: Vec<Vec3> = (0..count)
                .map(|_| {
                    let p = Vec3::new(noise(&mut seed), noise(&mut seed), noise(&mut seed));
                    // Grids and balls have many points on or near common planes.
                    match round % 3 {
                        0 => p,
                        1 => Vec3::from_array(p.to_array().map(|v| (v * 3.0).round())),
                        _ => p.try_normalize().unwrap(),
                    }
                })
                .collect();
            let Ok(hull) = convex_hull(&points) else {
                assert!(count < 14, "{count} points");
                continue;
            };
            let mut edges = std::collections::HashMap::new();
            for t in hull.indices().as_chunks::<3>().0 {
                let v = t.map(|i| hull.vertices()[i as usize].position);
                let normal = (v[1] - v[0]).cross(v[2] - v[0]).try_normalize().unwrap();
                for p in &points {
                    assert!(normal.dot(*p - v[0]) < 2e-5, "round {round}");
                }
                for k in 0..3 {
                    let bits = |p: Vec3| p.to_array().map(|v| (v + 0.0).to_bits());
                    let (a, b) = (bits(v[k]), bits(v[(k + 1) % 3]));
                    *edges.entry((a.min(b), a.max(b))).or_insert(0) += if a < b { 1 } else { -1 };
                }
            }
            assert!(edges.values().all(|n| *n == 0), "round {round} has a hole");
        }
    }

    #[test]
    fn large_hulls_take_little_more_than_linear_work() {
        let work = |count: usize| {
            let mut seed = 3;
            let ball: Vec<Vec3> = std::iter::repeat_with(|| {
                Vec3::new(noise(&mut seed), noise(&mut seed), noise(&mut seed)).try_normalize()
            })
            .flatten()
            .take(count)
            .collect();
            let mut steps = 0;
            // Nearly every point is a corner, and a closed hull of n corners has 2n - 4 faces.
            assert!(hull_faces(&ball, &mut steps).unwrap().len() > count * 18 / 10);
            steps
        };
        let (small, large) = (work(3_000), work(30_000));
        assert!(large < small * 20, "{small} steps, then {large}");
    }

    #[test]
    fn hulls_far_from_the_origin_face_outward() {
        // Rounding far from the origin is larger than a tolerance made from the size alone,
        // and folded faces of nearly flat sides into the solid.
        let mut seed = 5;
        for round in 0..400 {
            let far = [0.0, 1e2, 1e3, 1e4][round % 4];
            let mut n = || noise(&mut seed);
            let (at, axis) = (Vec3::new(n(), n(), n()) * far, Vec3::new(n(), n(), n()));
            let turn = Quat::from_axis_angle(axis, n() * 3.0).and_then(Mat4::from_quat);
            let turn = turn.unwrap();
            // Close to a lattice, with noise around the tolerance.
            let rough = [0.0, 1e-5, 1e-6][round % 3];
            let points: Vec<Vec3> = (0..125)
                .map(|i| Vec3::new((i % 5) as f32, (i / 5 % 5) as f32, (i / 25) as f32))
                .map(|p| p + Vec3::new(n(), n(), n()) * rough)
                .map(|p| turn.transform_vector(p) + at)
                .collect();
            let hull = convex_hull(&points).unwrap();
            for v in hull.vertices() {
                let front = points.iter().map(|p| (*p - v.position).dot(v.normal));
                let front = front.fold(0.0, f32::max);
                assert!(front < 1e-4 + far * 1e-6, "round {round}: {front} in front");
            }
        }
    }

    #[test]
    fn a_tiny_weld_tolerance_merges_nothing_distinct() {
        // Rounded coordinates left the range of 64-bit integers and all became one of two.
        let ball = MeshData::uv_sphere(1.0, 24, 12).unwrap();
        let exact = ball.welded(0.0).unwrap().vertices().len();
        assert_eq!(ball.welded(1e-30).unwrap().vertices().len(), exact);
        assert_eq!(
            ball.welded(f32::MIN_POSITIVE).unwrap().vertices().len(),
            exact
        );
    }
}
