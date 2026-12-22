//! Flat shapes with holes: triangulation, faces and extrusion.
use tria_math::Vec3;

use crate::{MeshData, MeshError, Vertex};

const MAX_POINTS: usize = 1 << 14;

type Point = [f32; 2];

/// Twice the signed area of a triangle, positive when counter-clockwise.
fn turn(a: Point, b: Point, c: Point) -> f64 {
    let [ax, ay] = a.map(f64::from);
    let [bx, by] = b.map(f64::from);
    let [cx, cy] = c.map(f64::from);
    (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
}

/// Twice the signed area of a closed contour.
fn area(points: &[Point]) -> f64 {
    let first = points[0];
    points.windows(2).map(|w| turn(first, w[0], w[1])).sum()
}

fn inside(p: Point, [a, b, c]: [Point; 3]) -> bool {
    turn(a, b, p) >= 0.0 && turn(b, c, p) >= 0.0 && turn(c, a, p) >= 0.0
}

/// Splits a polygon with holes into counter-clockwise triangles.
///
/// Contours may run in either direction, must not repeat their first point at the end,
/// and may be concave. Indices count through `contour` first and then through each hole.
/// A contour that crosses itself, or a hole outside `contour`, is an error.
///
/// ```
/// use tria_geometry::triangulate;
/// let square = [[0., 0.], [4., 0.], [4., 4.], [0., 4.]];
/// let hole = [[1., 1.], [1., 3.], [3., 3.], [3., 1.]];
/// assert_eq!(triangulate(&square, &[&hole]).unwrap().len(), 8 * 3);
/// ```
pub fn triangulate(contour: &[Point], holes: &[&[Point]]) -> Result<Vec<u32>, MeshError> {
    let rings = std::iter::once(contour).chain(holes.iter().copied());
    let total: usize = rings.clone().map(<[Point]>::len).sum();
    if total > MAX_POINTS {
        return Err(MeshError::TooManyVertices);
    }
    if rings.clone().any(|r| r.len() < 3)
        || rings.clone().flatten().flatten().any(|v| !v.is_finite())
    {
        return Err(MeshError::InvalidPrimitive);
    }
    let points: Vec<Point> = rings.clone().flatten().copied().collect();
    let mut expected = 0.0;
    let mut loops: Vec<Vec<u32>> = Vec::with_capacity(holes.len() + 1);
    let mut start = 0;
    for (i, ring) in rings.enumerate() {
        let size = area(ring);
        let mut order: Vec<u32> = (start..start + ring.len() as u32).collect();
        // The outer contour turns counter-clockwise and holes turn clockwise.
        if (size > 0.0) != (i == 0) {
            order.reverse();
        }
        expected += if i == 0 { size.abs() } else { -size.abs() };
        start += ring.len() as u32;
        loops.push(order);
    }
    let mut outline = loops.remove(0);
    let at = |i: u32| points[i as usize];
    let right = |ring: &Vec<u32>| ring.iter().map(|i| at(*i)[0]).fold(f32::MIN, f32::max);
    loops.sort_by(|a, b| right(b).total_cmp(&right(a)));
    for hole in loops {
        bridge(&mut outline, &hole, &points).ok_or(MeshError::InvalidPrimitive)?;
    }
    let indices = clip_ears(outline, &points).ok_or(MeshError::InvalidPrimitive)?;
    let covered: f64 = indices
        .as_chunks::<3>()
        .0
        .iter()
        .map(|t| turn(at(t[0]), at(t[1]), at(t[2])))
        .sum();
    // Crossing contours cover more or less than the enclosed area.
    if expected <= 0.0 || (covered - expected).abs() > expected * 1e-4 {
        return Err(MeshError::InvalidPrimitive);
    }
    Ok(indices)
}

/// Joins `hole` to the outline with a cut from its rightmost point (Eberly, 2008).
fn bridge(outline: &mut Vec<u32>, hole: &[u32], points: &[Point]) -> Option<()> {
    let at = |i: u32| points[i as usize];
    let from = (0..hole.len()).max_by(|a, b| at(hole[*a])[0].total_cmp(&at(hole[*b])[0]))?;
    let m = at(hole[from]);
    let count = outline.len();
    // Nearest edge hit by a ray from `m` towards +X.
    let mut best: Option<(f64, usize)> = None;
    for i in 0..count {
        let (a, b) = (at(outline[i]), at(outline[(i + 1) % count]));
        // An outline edge with its inside on the left faces the ray when it goes up.
        if !(a[1] <= m[1] && b[1] >= m[1] && a[1] < b[1]) {
            continue;
        }
        let share = f64::from(m[1] - a[1]) / f64::from(b[1] - a[1]);
        let x = f64::from(a[0]) + share * f64::from(b[0] - a[0]);
        if x >= f64::from(m[0]) && best.is_none_or(|(near, _)| x < near) {
            let end = if a[0] > b[0] { i } else { (i + 1) % count };
            best = Some((x, end));
        }
    }
    let (x, mut to) = best?;
    let hit = [x as f32, m[1]];
    let p = at(outline[to]);
    let corner = if p[1] < m[1] {
        [m, p, hit]
    } else {
        [m, hit, p]
    };
    // A reflex corner inside the triangle blocks the view, so take the one closest in angle.
    let slope = |q: Point| {
        let [dx, dy] = [f64::from(q[0] - m[0]), f64::from(q[1] - m[1]).abs()];
        (dy.atan2(dx), dx.hypot(dy))
    };
    let mut nearest = slope(p);
    for i in 0..count {
        let q = at(outline[i]);
        let (before, after) = (
            at(outline[(i + count - 1) % count]),
            at(outline[(i + 1) % count]),
        );
        if q[0] >= m[0] && turn(before, q, after) <= 0.0 && inside(q, corner) {
            let key = slope(q);
            if key < nearest && opens_towards(before, q, after, m) {
                (nearest, to) = (key, i);
            }
        }
    }
    // Several outline corners share a position after earlier cuts. Take the one that
    // looks at the hole.
    let place = at(outline[to]);
    to = (0..count)
        .filter(|i| at(outline[*i]) == place)
        .find(|i| {
            let before = at(outline[(i + count - 1) % count]);
            opens_towards(before, place, at(outline[(i + 1) % count]), m)
        })
        .unwrap_or(to);
    let cut = hole[from..]
        .iter()
        .chain(&hole[..=from])
        .copied()
        .chain([outline[to]]);
    let cut: Vec<u32> = cut.collect();
    outline.splice(to + 1..to + 1, cut);
    Some(())
}

/// Whether `target` lies within the interior angle at `q`.
fn opens_towards(before: Point, q: Point, after: Point, target: Point) -> bool {
    let (left_of_in, left_of_out) = (turn(before, q, target) > 0.0, turn(q, after, target) > 0.0);
    if turn(before, q, after) > 0.0 {
        left_of_in && left_of_out
    } else {
        left_of_in || left_of_out
    }
}

fn clip_ears(mut ring: Vec<u32>, points: &[Point]) -> Option<Vec<u32>> {
    let at = |i: u32| points[i as usize];
    let mut out = Vec::with_capacity(ring.len() * 3);
    let (mut i, mut misses) = (0, 0);
    while ring.len() > 2 {
        let n = ring.len();
        if misses > n {
            return None;
        }
        i %= n;
        let ids = [ring[(i + n - 1) % n], ring[i], ring[(i + 1) % n]];
        let corner = ids.map(at);
        let size = turn(corner[0], corner[1], corner[2]);
        if size == 0.0 {
            // A straight corner encloses nothing. Dropping it is exact, but a lone corner
            // on a straight side still belongs to a neighbor, so prefer real ears first.
            if misses < n / 2 && n > 3 {
                (i, misses) = (i + 1, misses + 1);
                continue;
            }
            ring.remove(i);
            misses = 0;
            continue;
        }
        let blocked = size < 0.0
            || (0..n).any(|k| {
                let q = at(ring[k]);
                !corner.contains(&q)
                    && inside(q, corner)
                    && turn(at(ring[(k + n - 1) % n]), q, at(ring[(k + 1) % n])) <= 0.0
            });
        if blocked {
            (i, misses) = (i + 1, misses + 1);
        } else {
            out.extend(ids);
            ring.remove(i);
            // Skipping one corner avoids long fans of thin triangles.
            (i, misses) = (i + 1, 0);
        }
    }
    Some(out)
}

/// A flat face in the XY plane that looks towards +Z. UVs equal the coordinates.
pub fn shape(contour: &[Point], holes: &[&[Point]]) -> Result<MeshData, MeshError> {
    let indices = triangulate(contour, holes)?;
    let points = contour.iter().chain(holes.iter().copied().flatten());
    let vertices = points.map(|p| flat(*p, 0.0, Vec3::Z)).collect();
    MeshData::from_vertices(vertices, indices)
}

fn flat(p: Point, z: f32, normal: Vec3) -> Vertex {
    Vertex {
        position: Vec3::new(p[0], p[1], z),
        normal,
        uv: p,
    }
}

/// A solid between Z = 0 and Z = `depth` with walls around the contour and every hole.
///
/// ```
/// use tria_geometry::extrude_shape;
/// let plate = [[0., 0.], [3., 0.], [3., 1.], [1., 1.], [1., 3.], [0., 3.]];
/// let solid = extrude_shape(&plate, &[], 0.5).unwrap();
/// assert_eq!(solid.triangle_count(), 2 * 4 + 6 * 2);
/// ```
pub fn extrude_shape(
    contour: &[Point],
    holes: &[&[Point]],
    depth: f32,
) -> Result<MeshData, MeshError> {
    if !(depth.is_finite() && depth > 0.0) {
        return Err(MeshError::InvalidPrimitive);
    }
    let caps = triangulate(contour, holes)?;
    let rings = || std::iter::once(contour).chain(holes.iter().copied());
    let count = rings().map(<[Point]>::len).sum::<usize>() as u32;
    let mut vertices = Vec::with_capacity(count as usize * 6);
    let mut indices = Vec::with_capacity(caps.len() * 2 + count as usize * 6);
    vertices.extend(rings().flatten().map(|p| flat(*p, depth, Vec3::Z)));
    vertices.extend(rings().flatten().map(|p| flat(*p, 0.0, -Vec3::Z)));
    indices.extend(&caps);
    for t in caps.as_chunks::<3>().0 {
        indices.extend([t[0] + count, t[2] + count, t[1] + count]);
    }
    for (i, ring) in rings().enumerate() {
        // Walk with the solid on the left, so the outside is on the right.
        let forward = (area(ring) > 0.0) == (i == 0);
        let n = ring.len();
        let mut along = 0.0;
        for k in 0..n {
            let (a, b) = if forward {
                (ring[k], ring[(k + 1) % n])
            } else {
                (ring[n - 1 - k], ring[(2 * n - 2 - k) % n])
            };
            let edge = Vec3::new(b[0] - a[0], b[1] - a[1], 0.0);
            let Some(normal) = edge.cross(Vec3::Z).try_normalize() else {
                continue;
            };
            let base = vertices.len() as u32;
            let next = along + edge.length();
            for (p, u, z) in [
                (a, along, 0.0),
                (b, next, 0.0),
                (b, next, depth),
                (a, along, depth),
            ] {
                vertices.push(Vertex {
                    uv: [u, depth - z],
                    ..flat(p, z, normal)
                });
            }
            indices.extend([base, base + 1, base + 2, base, base + 2, base + 3]);
            along = next;
        }
    }
    MeshData::from_vertices(vertices, indices)
}

/// Extrudes a contour in the XZ plane along Y, centered on Y = 0.
///
/// The contour may be concave and run in either direction. [`extrude_shape`] also takes
/// holes.
pub fn extrude_polygon(contour: &[Point], depth: f32) -> Result<MeshData, MeshError> {
    let solid = extrude_shape(contour, &[], depth)?;
    // A quarter turn about X maps Y to Z and Z to -Y, so winding stays intact.
    let turn = |v: Vec3| Vec3::new(v.x, -v.z, v.y);
    let vertices = solid.vertices().iter().map(|v| Vertex {
        position: turn(v.position) + Vec3::Y * (depth * 0.5),
        normal: turn(v.normal),
        uv: v.uv,
    });
    MeshData::from_vertices(vertices.collect(), solid.indices().to_vec())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Signed volume, which is positive only for a closed mesh that faces outward.
    fn volume(mesh: &MeshData) -> f32 {
        let v = |i: u32| mesh.vertices()[i as usize].position;
        let faces = mesh.indices().as_chunks::<3>().0.iter();
        faces
            .map(|t| v(t[0]).dot(v(t[1]).cross(v(t[2]))) / 6.0)
            .sum()
    }

    fn circle(x: f32, y: f32, r: f32, n: usize) -> Vec<Point> {
        let angle = |i| std::f32::consts::TAU * i as f32 / n as f32;
        (0..n)
            .map(|i| [x + r * angle(i).cos(), y + r * angle(i).sin()])
            .collect()
    }

    #[test]
    fn concave_contours_extrude_to_their_true_volume_in_both_directions() {
        // A fan from the centroid covered the notch of this shape.
        let mut notch = vec![[0., 0.], [6., 0.], [6., 6.], [5., 6.], [5., 1.], [0., 1.]];
        for _ in 0..2 {
            let solid = extrude_polygon(&notch, 2.0).unwrap();
            assert!((volume(&solid) - 22.0).abs() < 1e-3, "{}", volume(&solid));
            let bounds = solid.bounds().unwrap();
            assert_eq!((bounds.min().y, bounds.max().y), (-1.0, 1.0));
            notch.reverse();
        }
    }

    #[test]
    fn many_holes_keep_the_exact_area() {
        let plate = [[-10., -10.], [10., -10.], [10., 10.], [-10., 10.]];
        for (rows, sides) in [(1, 3), (3, 7), (6, 16)] {
            let step = 18.0 / rows as f32;
            let holes: Vec<_> = (0..rows * rows)
                .map(|i| {
                    let (x, y) = ((i % rows) as f32 + 0.5, (i / rows) as f32 + 0.5);
                    circle(x * step - 9.0, y * step - 9.0, step * 0.4, sides)
                })
                .collect();
            let refs: Vec<&[Point]> = holes.iter().map(Vec::as_slice).collect();
            let removed: f64 = holes.iter().map(|h| area(h) / 2.0).sum();
            let solid = extrude_shape(&plate, &refs, 1.0).unwrap();
            assert!((f64::from(volume(&solid)) - (400.0 - removed)).abs() < 0.01);
            let triangles = triangulate(&plate, &refs).unwrap().len() / 3;
            assert_eq!(triangles, 4 + holes.len() * (sides + 2) - 2);
        }
    }

    #[test]
    fn random_star_contours_with_a_hole_triangulate() {
        let mut state = 7_u32;
        let mut random = || {
            state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (state >> 8) as f32 / 16_777_216.0
        };
        for n in 3..120 {
            let star: Vec<Point> = circle(0., 0., 1., n)
                .into_iter()
                .map(|p| {
                    let r = 4.0 + 6.0 * random();
                    [p[0] * r, p[1] * r]
                })
                .collect();
            let hole = circle(0.1, 0.0, 0.8, 5 + n % 9);
            triangulate(&star, &[&hole]).unwrap_or_else(|e| panic!("{n}: {e}"));
        }
    }

    #[test]
    fn invalid_contours_are_rejected() {
        let bow = [[0., 0.], [2., 2.], [2., 0.], [0., 2.]];
        let square = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]];
        let away = [[5., 5.], [6., 5.], [6., 6.]];
        for result in [
            triangulate(&bow, &[]),
            triangulate(&square, &[&away]),
            triangulate(&square[..2], &[]),
            triangulate(&[[0., 0.], [1., 0.], [2., 0.]], &[]),
            triangulate(&[[0., 0.], [1., 0.], [f32::NAN, 1.]], &[]),
        ] {
            assert_eq!(result, Err(MeshError::InvalidPrimitive));
        }
    }
}
