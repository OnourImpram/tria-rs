//! Discs, regular solids and rounded boxes.
use std::f32::consts::{FRAC_PI_4, PI, TAU};

use tria_math::Vec3;

use crate::{MeshData, MeshError, Vertex};

/// A regular solid with all corners on a sphere.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Solid {
    /// Four triangles.
    Tetrahedron,
    /// Eight triangles.
    Octahedron,
    /// Twelve pentagons, 36 triangles.
    Dodecahedron,
    /// Twenty triangles.
    Icosahedron,
}

const T: f32 = 1.618_034;
const R: f32 = 0.618_034;

#[rustfmt::skip]
const DODECAHEDRON: [[f32; 3]; 20] = [
    [-1., -1., -1.], [-1., -1., 1.], [-1., 1., -1.], [-1., 1., 1.],
    [1., -1., -1.], [1., -1., 1.], [1., 1., -1.], [1., 1., 1.],
    [0., -R, -T], [0., -R, T], [0., R, -T], [0., R, T],
    [-R, -T, 0.], [-R, T, 0.], [R, -T, 0.], [R, T, 0.],
    [-T, 0., -R], [T, 0., -R], [-T, 0., R], [T, 0., R],
];
#[rustfmt::skip]
const PENTAGONS: [[u8; 5]; 12] = [
    [3, 11, 7, 15, 13], [7, 19, 17, 6, 15], [17, 4, 8, 10, 6], [8, 0, 16, 2, 10],
    [0, 12, 1, 18, 16], [6, 10, 2, 13, 15], [2, 16, 18, 3, 13], [18, 1, 9, 11, 3],
    [4, 14, 12, 0, 8], [11, 9, 5, 19, 7], [19, 5, 14, 4, 17], [1, 12, 14, 5, 9],
];
#[rustfmt::skip]
const ICOSAHEDRON: ([[f32; 3]; 12], [[u8; 3]; 20]) = (
    [
        [-1., T, 0.], [1., T, 0.], [-1., -T, 0.], [1., -T, 0.],
        [0., -1., T], [0., 1., T], [0., -1., -T], [0., 1., -T],
        [T, 0., -1.], [T, 0., 1.], [-T, 0., -1.], [-T, 0., 1.],
    ],
    [
        [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4],
        [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8],
        [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
    ],
);

fn faces(solid: Solid) -> Vec<[Vec3; 3]> {
    let v = |[x, y, z]: [f32; 3]| Vec3::new(x, y, z);
    match solid {
        Solid::Tetrahedron => {
            let p = [[1., 1., 1.], [-1., -1., 1.], [-1., 1., -1.], [1., -1., -1.]].map(v);
            [[2, 1, 0], [0, 3, 2], [1, 3, 0], [2, 3, 1]]
                .map(|f| f.map(|i: usize| p[i]))
                .to_vec()
        }
        Solid::Octahedron => (0..8_u8)
            .map(|i| {
                let sign = |bit: u8| if i & bit == 0 { 1.0 } else { -1.0 };
                let (x, y, z) = (Vec3::X * sign(1), Vec3::Y * sign(2), Vec3::Z * sign(4));
                // An odd number of mirrors turns the winding around.
                if i.count_ones().is_multiple_of(2) {
                    [x, y, z]
                } else {
                    [x, z, y]
                }
            })
            .collect(),
        Solid::Dodecahedron => PENTAGONS
            .iter()
            .flat_map(|f| [[0, 1, 2], [0, 2, 3], [0, 3, 4]].map(|t| t.map(|k: usize| f[k])))
            .map(|t| t.map(|i| v(DODECAHEDRON[i as usize])))
            .collect(),
        Solid::Icosahedron => ICOSAHEDRON
            .1
            .iter()
            .map(|t| t.map(|i| v(ICOSAHEDRON.0[i as usize])))
            .collect(),
    }
}

/// Builds a regular solid of the given circumradius.
///
/// `detail` splits every edge into `detail + 1` parts and moves the new corners onto the
/// sphere, up to 64. Flat faces have flat normals at detail 0, and higher detail gives
/// smooth ones. UVs wrap once around Y without a smeared seam.
///
/// ```
/// use tria_geometry::{Solid, polyhedron};
/// assert_eq!(polyhedron(Solid::Dodecahedron, 1.0, 0).unwrap().triangle_count(), 36);
/// assert_eq!(polyhedron(Solid::Octahedron, 1.0, 3).unwrap().triangle_count(), 8 * 16);
/// ```
pub fn polyhedron(solid: Solid, radius: f32, detail: u32) -> Result<MeshData, MeshError> {
    if !(radius.is_finite() && radius > 0.0) || detail > 64 {
        return Err(MeshError::InvalidPrimitive);
    }
    let n = detail + 1;
    let mut vertices = Vec::new();
    for [a, b, c] in faces(solid) {
        let flat = (b - a).cross(c - a).try_normalize();
        let point = |i: u32, j: u32| {
            // Sum from the smallest index up, so faces that share an edge round alike.
            let k = n - i - j;
            let mut parts = [(a, k), (b, i), (c, j)];
            parts.sort_by(|p, q| {
                let key = |v: Vec3| v.to_array().map(f32::to_bits);
                key(p.0).cmp(&key(q.0))
            });
            let sum = parts
                .into_iter()
                .fold(Vec3::ZERO, |sum, (v, w)| sum + v * w as f32);
            sum.try_normalize().unwrap_or(Vec3::Y)
        };
        let mut emit = |corners: [Vec3; 3]| {
            let center = corners[0] + corners[1] + corners[2];
            let around = |p: Vec3| p.z.atan2(-p.x) / TAU + 0.5;
            let middle = around(center);
            for p in corners {
                // A pole has no angle of its own.
                let mut u = if p.x.abs() + p.z.abs() < 1e-6 {
                    middle
                } else {
                    around(p)
                };
                if u - middle > 0.5 {
                    u -= 1.0;
                } else if middle - u > 0.5 {
                    u += 1.0;
                }
                vertices.push(Vertex {
                    position: p * radius,
                    normal: if detail == 0 { flat.unwrap_or(p) } else { p },
                    uv: [u, 0.5 - p.y.clamp(-1.0, 1.0).asin() / PI],
                });
            }
        };
        for i in 0..n {
            for j in 0..n - i {
                emit([point(i, j), point(i + 1, j), point(i, j + 1)]);
                if i + j + 1 < n {
                    emit([point(i + 1, j), point(i + 1, j + 1), point(i, j + 1)]);
                }
            }
        }
    }
    let indices = (0..vertices.len() as u32).collect();
    MeshData::from_vertices(vertices, indices)?.welded(0.0)
}

/// Builds a flat ring in the XY plane that looks towards +Z.
///
/// `start` and `sweep` are angles in radians from +X, and a sweep of `TAU` closes the
/// ring. An `inner` radius of 0 gives a disc, see [`disc`].
pub fn ring(
    inner: f32,
    outer: f32,
    segments: u32,
    rings: u32,
    start: f32,
    sweep: f32,
) -> Result<MeshData, MeshError> {
    if ![inner, outer, start, sweep].iter().all(|v| v.is_finite())
        || inner < 0.0
        || outer <= inner
        || sweep <= 0.0
        || sweep > TAU + 1e-5
        || !(1..=4096).contains(&segments)
        || (segments < 3 && sweep >= TAU - 1e-5)
        || !(1..=256).contains(&rings)
    {
        return Err(MeshError::InvalidPrimitive);
    }
    let mut vertices = Vec::with_capacity(((segments + 1) * (rings + 1)) as usize);
    let mut indices = Vec::with_capacity((segments * rings * 6) as usize);
    for r in 0..=rings {
        let radius = inner + (outer - inner) * r as f32 / rings as f32;
        // The radial blend stays between its finite authored radii, but
        // multiplying before division can overflow. Retain the ordinary
        // finite calculation exactly and retry only an overflowing radius.
        let radius = if radius.is_finite() {
            radius
        } else {
            let inner = f64::from(inner);
            let outer = f64::from(outer);
            (inner + (outer - inner) * f64::from(r) / f64::from(rings)) as f32
        };
        for s in 0..=segments {
            // The last column repeats the first exactly on a closed ring.
            let closed = sweep >= TAU - 1e-5 && s == segments;
            let share = if closed {
                0.0
            } else {
                s as f32 / segments as f32
            };
            let (sin, cos) = (start + sweep * share).sin_cos();
            let (x, y) = (radius * cos, radius * sin);
            vertices.push(Vertex {
                position: Vec3::new(x, y, 0.0),
                normal: Vec3::Z,
                uv: [0.5 + x / outer * 0.5, 0.5 - y / outer * 0.5],
            });
        }
    }
    for r in 0..rings {
        for s in 0..segments {
            let a = r * (segments + 1) + s;
            let (b, c, d) = (a + segments + 1, a + segments + 2, a + 1);
            indices.extend([a, b, c]);
            if r > 0 || inner > 0.0 {
                indices.extend([a, c, d]);
            }
        }
    }
    MeshData::from_vertices(vertices, indices)
}

/// Builds a full disc in the XY plane that looks towards +Z.
pub fn disc(radius: f32, segments: u32) -> Result<MeshData, MeshError> {
    ring(0.0, radius, segments, 1, 0.0, TAU)
}

/// Builds a box centered on the origin whose edges and corners are rounded.
///
/// `radius` is at most half the shortest side. `segments` rounds each edge, from 1 to 32.
///
/// ```
/// use tria_geometry::rounded_box;
/// let phone = rounded_box(0.7, 1.5, 0.08, 0.03, 4).unwrap();
/// assert_eq!(phone.bounds().unwrap().half_extents().y, 0.75);
/// ```
pub fn rounded_box(
    width: f32,
    height: f32,
    depth: f32,
    radius: f32,
    segments: u32,
) -> Result<MeshData, MeshError> {
    let size = Vec3::new(width, height, depth);
    let shortest = width.min(height).min(depth);
    if !size.is_finite()
        || !radius.is_finite()
        || radius <= 0.0
        || radius * 2.0 > shortest
        || !(1..=32).contains(&segments)
    {
        return Err(MeshError::InvalidPrimitive);
    }
    let core = (size * 0.5 - Vec3::ONE * radius).max(Vec3::ZERO);
    // Slopes run from -1 to 0 around one edge, then from 0 to 1 around the other.
    let steps = 2 * (segments + 1);
    let slope = |i: u32| {
        let (sign, k) = if i <= segments {
            (-1.0, segments - i)
        } else {
            (1.0, i - segments - 1)
        };
        let t = if k == segments {
            1.0
        } else {
            (FRAC_PI_4 * k as f32 / segments as f32).tan()
        };
        (sign, sign * t)
    };
    let mut vertices = Vec::with_capacity((6 * steps * steps) as usize);
    let mut indices = Vec::with_capacity((36 * (steps - 1) * (steps - 1)) as usize);
    for (normal, right, up) in [
        (Vec3::X, -Vec3::Z, Vec3::Y),
        (-Vec3::X, Vec3::Z, Vec3::Y),
        (Vec3::Y, Vec3::X, -Vec3::Z),
        (-Vec3::Y, Vec3::X, Vec3::Z),
        (Vec3::Z, Vec3::X, Vec3::Y),
        (-Vec3::Z, -Vec3::X, Vec3::Y),
    ] {
        let base = vertices.len() as u32;
        let half = size * 0.5;
        let extent = |axis: Vec3| axis.component_mul(half).dot(axis);
        for j in 0..steps {
            for i in 0..steps {
                let ((side_x, tx), (side_y, ty)) = (slope(i), slope(j));
                let out = (normal + right * tx + up * ty)
                    .try_normalize()
                    .unwrap_or(normal);
                let corner = normal + right * side_x + up * side_y;
                let position = core.component_mul(corner) + out * radius;
                vertices.push(Vertex {
                    position,
                    normal: out,
                    uv: [
                        0.5 + position.dot(right) / extent(right) * 0.5,
                        0.5 - position.dot(up) / extent(up) * 0.5,
                    ],
                });
            }
        }
        for j in 0..steps - 1 {
            for i in 0..steps - 1 {
                let a = base + j * steps + i;
                let (b, c, d) = (a + 1, a + steps + 1, a + steps);
                indices.extend([a, b, c, a, c, d]);
            }
        }
    }
    MeshData::from_vertices(vertices, indices)
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use std::collections::HashMap;

    /// Every edge must occur once in each direction, and the volume must be positive.
    pub(crate) fn closed_volume(mesh: &MeshData) -> f32 {
        let mut edges: HashMap<[[u32; 3]; 2], i32> = HashMap::new();
        let mut volume = 0.0;
        for t in mesh.indices().as_chunks::<3>().0 {
            let p = [0, 1, 2].map(|k| mesh.vertices()[t[k] as usize].position);
            volume += p[0].dot(p[1].cross(p[2])) / 6.0;
            // Rounding can differ by one step between faces.
            let key = p.map(|p| p.to_array().map(|v| ((v * 1e4).round() + 0.0).to_bits()));
            for k in 0..3 {
                let (a, b) = (key[k], key[(k + 1) % 3]);
                if a != b {
                    *edges.entry([a, b]).or_default() += 1;
                    *edges.entry([b, a]).or_default() -= 1;
                }
            }
        }
        assert!(edges.values().all(|n| *n == 0), "the surface has a gap");
        volume
    }

    #[test]
    fn solids_are_closed_and_have_the_textbook_volume() {
        for (solid, volume) in [
            (Solid::Tetrahedron, 0.513_2),
            (Solid::Octahedron, 1.333_3),
            (Solid::Dodecahedron, 2.785_2),
            (Solid::Icosahedron, 2.536_2),
        ] {
            let flat = polyhedron(solid, 1.0, 0).unwrap();
            let got = closed_volume(&flat);
            assert!((got - volume).abs() < 1e-3, "{solid:?} {got}");
            let round = polyhedron(solid, 2.0, 20).unwrap();
            let sphere = 4.0 / 3.0 * PI * 8.0;
            assert!((closed_volume(&round) / sphere - 1.0).abs() < 0.03);
            for v in round.vertices() {
                assert!((v.position.length() - 2.0).abs() < 1e-5);
            }
            // No triangle spans the texture seam.
            for t in round.indices().as_chunks::<3>().0 {
                let u = [0, 1, 2].map(|k| round.vertices()[t[k] as usize].uv[0]);
                let span = u.iter().fold(f32::MIN, |a, b| a.max(*b))
                    - u.iter().fold(f32::MAX, |a, b| a.min(*b));
                assert!(span <= 0.5, "{solid:?} {u:?}");
            }
        }
    }

    #[test]
    fn rounded_boxes_are_closed_with_exact_size_and_outward_normals() {
        for (size, radius, segments) in [
            ([2.0, 1.0, 3.0], 0.2, 1),
            ([2.0, 1.0, 3.0], 0.25, 6),
            ([1.0, 1.0, 1.0], 0.5, 12),
        ] {
            let mesh = rounded_box(size[0], size[1], size[2], radius, segments).unwrap();
            let volume = closed_volume(&mesh);
            let [a, b, c] = size.map(|s| s - 2.0 * radius);
            let exact = a * b * c
                + 2.0 * radius * (a * b + b * c + c * a)
                + PI * radius * radius * (a + b + c)
                + 4.0 / 3.0 * PI * radius.powi(3);
            assert!(volume > exact * 0.95 && volume < exact, "{volume} {exact}");
            let half = mesh.bounds().unwrap().half_extents().to_array();
            for k in 0..3 {
                assert!((half[k] - size[k] * 0.5).abs() < 1e-6);
            }
            for v in mesh.vertices() {
                assert!(v.normal.dot(v.position) > 0.0);
                assert!((v.normal.length() - 1.0).abs() < 1e-5);
            }
        }
        assert!(rounded_box(1.0, 1.0, 1.0, 0.6, 2).is_err());
    }

    #[test]
    fn rings_cover_their_area_and_face_forward() {
        let area = |mesh: &MeshData| -> f32 {
            let p = |i: u32| mesh.vertices()[i as usize].position;
            let faces = mesh.indices().as_chunks::<3>().0.iter();
            faces
                .map(|t| (p(t[1]) - p(t[0])).cross(p(t[2]) - p(t[0])).z * 0.5)
                .sum()
        };
        let disc = disc(2.0, 200).unwrap();
        assert_eq!(disc.triangle_count(), 200);
        assert!((area(&disc) - 4.0 * PI).abs() < 0.01);
        let half = ring(1.0, 2.0, 100, 3, 0.3, PI).unwrap();
        assert_eq!(half.triangle_count(), 600);
        assert!((area(&half) - 1.5 * PI).abs() < 0.01);
        assert!(ring(2.0, 1.0, 8, 1, 0.0, TAU).is_err());
    }
}
