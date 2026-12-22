//! Operations that turn one mesh into another.
use std::collections::{HashMap, HashSet};

use tria_math::{Mat4, Vec3};

use crate::{MeshData, MeshError, MorphTarget, Topology, Vertex};

type Key = [u32; 3];

/// Bit pattern of a position, with -0 equal to 0.
fn key(p: Vec3) -> Key {
    p.to_array().map(|v| (v + 0.0).to_bits())
}

impl MeshData {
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
        let axis = |v: Vec3| matrix.transform_vector(v);
        let mirrored = axis(Vec3::X).cross(axis(Vec3::Y)).dot(axis(Vec3::Z)) < 0.0;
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
        out.set_colors(self.colors().map(<[_]>::to_vec))?;
        out.set_joints(self.joints().map(<[_]>::to_vec))?;
        out.set_weights(self.weights().map(<[_]>::to_vec))?;
        Ok(out)
    }

    /// Every triangle edge once, as a line mesh.
    pub fn wireframe(&self) -> Result<Self, MeshError> {
        self.outline(|_, _| true)
    }

    /// Edges where two faces meet at more than `angle` radians, and open borders, as a
    /// line mesh. Around 0.02 shows the shape of a box without its diagonals.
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
            let Some(face) = (p[1] - p[0]).cross(p[2] - p[0]).try_normalize() else {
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
/// Fails when the points are fewer than four or lie on one plane.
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
    let faces = hull_faces(points).ok_or(MeshError::InvalidPrimitive)?;
    let mut vertices = Vec::with_capacity(faces.len() * 3);
    for face in &faces {
        let p = face.map(|i| points[i]);
        let normal = (p[1] - p[0]).cross(p[2] - p[0]);
        let normal = normal.try_normalize().unwrap_or(Vec3::ZERO);
        vertices.extend(p.map(|position| Vertex {
            position,
            normal,
            uv: [0.0; 2],
        }));
    }
    let indices = (0..vertices.len() as u32).collect();
    MeshData::from_vertices(vertices, indices)
}

type Double = [f64; 3];

fn sub(a: Double, b: Double) -> Double {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn cross(a: Double, b: Double) -> Double {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn dot(a: Double, b: Double) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

struct Face {
    corners: [usize; 3],
    /// Face across the edge from corner `k` to the next one.
    across: [usize; 3],
    normal: Double,
    offset: f64,
    /// Points in front of this face, not yet inside the hull.
    outside: Vec<usize>,
    alive: bool,
}

/// Quickhull (Barber, Dobkin and Huhdanpaa, 1996) in double precision.
fn hull_faces(points: &[Vec3]) -> Option<Vec<[usize; 3]>> {
    let p: Vec<Double> = points.iter().map(|v| v.to_array().map(f64::from)).collect();
    let farthest = |score: &dyn Fn(Double) -> f64| {
        (0..p.len()).max_by(|a, b| score(p[*a]).total_cmp(&score(p[*b])))
    };
    let a = farthest(&|q| -q[0])?;
    let b = farthest(&|q| dot(sub(q, p[a]), sub(q, p[a])))?;
    let line = sub(p[b], p[a]);
    let c = farthest(&|q| {
        let n = cross(line, sub(q, p[a]));
        dot(n, n)
    })?;
    let plane = cross(line, sub(p[c], p[a]));
    let d = farthest(&|q| dot(plane, sub(q, p[a])).abs())?;
    let size = dot(line, line).sqrt();
    let length = dot(plane, plane).sqrt();
    let eps = size * 1e-6;
    if length <= size * eps || dot(plane, sub(p[d], p[a])).abs() <= length * eps {
        return None;
    }
    let make = |corners: [usize; 3]| {
        let [i, j, k] = corners;
        let n = cross(sub(p[j], p[i]), sub(p[k], p[i]));
        let scale = 1.0 / dot(n, n).sqrt().max(f64::MIN_POSITIVE);
        let normal = n.map(|v| v * scale);
        Face {
            corners,
            across: [0; 3],
            normal,
            offset: dot(normal, p[i]),
            outside: Vec::new(),
            alive: true,
        }
    };
    let (b, c) = if dot(plane, sub(p[d], p[a])) > 0.0 {
        (c, b)
    } else {
        (b, c)
    };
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
    let height = |f: &Face, i: usize| dot(f.normal, p[i]) - f.offset;
    let assign = |faces: &mut [Face], i: usize| {
        if let Some(face) = faces.iter_mut().find(|f| f.alive && height(f, i) > eps) {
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
                if height(&faces[beyond], peak) > eps {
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
        if starts.len() != border.len() || border.iter().any(|(e, _)| !starts.contains_key(&e[1])) {
            // Rounding tore the hole, which happens only within `eps` of the hull.
            faces[next].outside.retain(|i| *i != peak);
            continue;
        }
        let mut loose = Vec::new();
        for at in visible {
            faces[at].alive = false;
            loose.append(&mut faces[at].outside);
        }
        // The set above has no fixed order, and the result must not depend on it.
        loose.sort_unstable();
        for (n, ([i, j], beyond)) in border.iter().copied().enumerate() {
            let mut face = make([i, j, peak]);
            let after = starts[&j];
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
    let alive = faces.into_iter().filter(|f| f.alive);
    Some(alive.map(|f| f.corners).collect())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Solid, icosahedron, polyhedron, rounded_box};
    use tria_math::Quat;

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
            let faces = hull_faces(points).unwrap();
            let mut edges: HashMap<[usize; 2], i32> = HashMap::new();
            for f in &faces {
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
    fn large_hulls_do_not_take_quadratic_time() {
        let mut seed = 3;
        let ball: Vec<Vec3> = std::iter::repeat_with(|| {
            Vec3::new(noise(&mut seed), noise(&mut seed), noise(&mut seed)).try_normalize()
        })
        .flatten()
        .take(30_000)
        .collect();
        // Every point is a corner, and a closed hull of n corners has 2n - 4 faces.
        assert!(convex_hull(&ball).unwrap().triangle_count() > 55_000);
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
