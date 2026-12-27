//! Flat shapes with holes: triangulation, faces and plain extrusion.
use std::collections::BTreeSet;

use tria_math::Vec3;

use crate::{Aabb, BoundsBvh, ExtrudeOptions, MeshData, MeshError, Vertex, extrude_with};

const MAX_POINTS: usize = 1 << 14;

pub(crate) type Point = [f32; 2];

/// Twice the signed area of a triangle, positive when counter-clockwise.
pub(crate) fn turn(a: Point, b: Point, c: Point) -> f64 {
    let [ax, ay] = a.map(f64::from);
    let [bx, by] = b.map(f64::from);
    let [cx, cy] = c.map(f64::from);
    (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
}

/// Twice the signed area of a closed contour.
pub(crate) fn area(points: &[Point]) -> f64 {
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
/// A proper crossing between authored boundary segments is an error, as is a hole outside
/// `contour`. Endpoint contacts and collinear edges retain the ordinary triangulator policy.
///
/// ```
/// use tria_geometry::triangulate;
/// let square = [[0., 0.], [4., 0.], [4., 4.], [0., 4.]];
/// let hole = [[1., 1.], [1., 3.], [3., 3.], [3., 1.]];
/// assert_eq!(triangulate(&square, &[&hole]).unwrap().len(), 8 * 3);
/// ```
pub fn triangulate(contour: &[Point], holes: &[&[Point]]) -> Result<Vec<u32>, MeshError> {
    // Preserve admission order before constructing a bounded edge roster. The
    // private work-budgeted PLY cut deliberately keeps its historical policy.
    let rings = std::iter::once(contour).chain(holes.iter().copied());
    let total = rings.clone().map(<[Point]>::len).sum::<usize>();
    if total > MAX_POINTS {
        return Err(MeshError::TooManyVertices);
    }
    if rings.clone().any(|r| r.len() < 3)
        || rings.clone().flatten().flatten().any(|v| !v.is_finite())
    {
        return Err(MeshError::InvalidPrimitive);
    }
    if has_proper_crossing(rings, total) {
        return Err(MeshError::InvalidPrimitive);
    }
    triangulate_within(&mut { u64::MAX }, contour, holes)
}

// Sign of the exact orientation of three finite represented f32 points.
// Every promoted f32 product is exact in f64 (at most 48 significant bits),
// even at the extreme f32 exponents. Use the six products directly: forming
// coordinate differences first could lose the small term that determines sign.
fn orientation_sign(a: Point, b: Point, c: Point) -> i8 {
    let [ax, ay] = a.map(f64::from);
    let [bx, by] = b.map(f64::from);
    let [cx, cy] = c.map(f64::from);
    let terms = [ax * by, bx * cy, cx * ay, -ay * bx, -by * cx, -cy * ax];
    let sum: f64 = terms.iter().sum();
    let magnitude: f64 = terms.iter().map(|v| v.abs()).sum();
    // Six terms, no f64 overflow or underflow: this deliberately loose sum
    // rounding bound certifies the ordinary sign, not a geometry tolerance.
    if sum.abs() > 16.0 * f64::EPSILON * magnitude {
        return if sum > 0.0 { 1 } else { -1 };
    }
    // Grow a nonoverlapping expansion with error-free TwoSum. Six input
    // scalars need at most six components; the largest nonzero component
    // determines the exact sign even after extreme cancellation.
    let mut expansion = [0.0; 6];
    let mut len = 0;
    for term in terms {
        let previous = expansion;
        let previous_len = len;
        len = 0;
        let mut q = term;
        for &value in &previous[..previous_len] {
            let high = q + value;
            let b = high - q;
            let low = (q - (high - b)) + (value - b);
            if low != 0.0 {
                expansion[len] = low;
                len += 1;
            }
            q = high;
        }
        if q != 0.0 {
            expansion[len] = q;
            len += 1;
        }
    }
    let largest = expansion[..len].last().copied().unwrap_or(0.0);
    if largest > 0.0 {
        1
    } else if largest < 0.0 {
        -1
    } else {
        0
    }
}

fn proper_crossing([a, b]: [Point; 2], [c, d]: [Point; 2]) -> bool {
    orientation_sign(a, b, c) * orientation_sign(a, b, d) < 0
        && orientation_sign(c, d, a) * orientation_sign(c, d, b) < 0
}

fn has_proper_crossing<'a>(rings: impl Iterator<Item = &'a [Point]>, total: usize) -> bool {
    let mut edges = Vec::with_capacity(total);
    for ring in rings {
        for (&a, &b) in ring.iter().zip(ring.iter().cycle().skip(1)) {
            let (p, q) = (place(a), place(b));
            let bounds = Aabb::new(p.min(q), p.max(q)).expect("finite planar endpoints");
            edges.push(([a, b], bounds));
        }
    }
    let tree = BoundsBvh::new(
        edges
            .iter()
            .enumerate()
            .map(|(i, &(_, bounds))| (i, bounds)),
    );
    for (i, &(edge, bounds)) in edges.iter().enumerate() {
        let mut crossed = false;
        tree.search(
            |node| bounds.touches(node),
            |j| {
                let (other, other_bounds) = edges[j];
                crossed = j > i && bounds.touches(other_bounds) && proper_crossing(edge, other);
                !crossed
            },
        );
        if crossed {
            return true;
        }
    }
    false
}

/// Internal historical cut, with steps taken from `work`. It fails with 0 left when they do not
/// suffice. The private PLY path does not run the public authored-crossing preflight.
pub(crate) fn triangulate_within(
    work: &mut u64,
    contour: &[Point],
    holes: &[&[Point]],
) -> Result<Vec<u32>, MeshError> {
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
    let indices = clip_ears(outline, &points, work).ok_or(MeshError::InvalidPrimitive)?;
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

fn place(p: Point) -> Vec3 {
    Vec3::new(p[0], p[1], 0.0)
}

/// An outline that loses its corners one by one.
struct Ring<'a> {
    points: Vec<Point>,
    before: Vec<usize>,
    after: Vec<usize>,
    /// Corners that can lie inside an ear: still there, and straight or turning inward.
    blocks: Vec<bool>,
    /// The corners that block at the start.
    tree: BoundsBvh,
    /// Corners that began to block later, which needs corners that share a position.
    late: Vec<usize>,
    ears: BTreeSet<usize>,
    straight: BTreeSet<usize>,
    work: &'a mut u64,
}

impl Ring<'_> {
    fn corner(&self, k: usize) -> [Point; 3] {
        [self.before[k], k, self.after[k]].map(|i| self.points[i])
    }

    /// Whether another corner lies in the triangle at `k`. `None` when the work is used up.
    fn blocked(&mut self, k: usize) -> Option<bool> {
        let corner = self.corner(k);
        let [a, b, c] = corner.map(place);
        let bounds = Aabb::new(a.min(b).min(c), a.max(b).max(c))?;
        // A box outside one side of the triangle cannot hold a blocking corner.
        let touches = |area: Aabb| {
            let (low, high) = (area.min(), area.max());
            area.touches(bounds)
                && [0, 1, 2].into_iter().all(|i| {
                    let (p, q) = (corner[i], corner[(i + 1) % 3]);
                    let x = if q[1] > p[1] { low.x } else { high.x };
                    let y = if q[0] > p[0] { high.y } else { low.y };
                    turn(p, q, [x, y]) >= 0.0
                })
        };
        let (mut found, mut steps) = (false, 1);
        let mut test = |i: usize| {
            steps += 1;
            let q = self.points[i];
            found = self.blocks[i] && !corner.contains(&q) && inside(q, corner);
            !found
        };
        if self.late.iter().all(|i| test(*i)) {
            self.tree.search(touches, test);
        }
        let rest = self.work.checked_sub(steps);
        *self.work = rest.unwrap_or(0);
        rest.map(|_| found)
    }

    /// Sorts the corner at `k` into the sets after one of its neighbors changed.
    fn update(&mut self, k: usize) -> Option<()> {
        let [a, b, c] = self.corner(k);
        let size = turn(a, b, c);
        if size <= 0.0 && !self.blocks[k] {
            self.late.push(k);
        }
        self.blocks[k] = size <= 0.0;
        self.ears.remove(&k);
        self.straight.remove(&k);
        if size == 0.0 {
            self.straight.insert(k);
        } else if size > 0.0 && !self.blocked(k)? {
            self.ears.insert(k);
        }
        Some(())
    }
}

/// Cuts every second corner off a convex outline until nothing is left.
fn clip_convex(mut outline: Vec<u32>, points: &[Point]) -> Option<Vec<u32>> {
    let mut out = Vec::with_capacity(outline.len() * 3);
    while outline.len() > 2 {
        let n = outline.len();
        for k in (1..n).step_by(2) {
            let ids = [k - 1, k, (k + 1) % n].map(|k| outline[k]);
            let [a, b, c] = ids.map(|i| points[i as usize]);
            if turn(a, b, c) <= 0.0 {
                return None;
            }
            out.extend(ids);
        }
        let mut k = 0;
        outline.retain(|_| {
            k += 1;
            k % 2 == 1
        });
    }
    Some(out)
}

fn clip_ears(outline: Vec<u32>, points: &[Point], work: &mut u64) -> Option<Vec<u32>> {
    let n = outline.len();
    let at = |k: usize| points[outline[k % n] as usize];
    let turns = |k| turn(at(k + n - 1), at(k), at(k + 1));
    let blocks: Vec<bool> = (0..n).map(|k| turns(k) <= 0.0).collect();
    if !blocks.contains(&true) {
        return clip_convex(outline, points);
    }
    let points: Vec<Point> = (0..n).map(at).collect();
    let tree = BoundsBvh::new((0..n).filter(|k| blocks[*k]).filter_map(|k| {
        let p = place(points[k]);
        Some((k, Aabb::new(p, p)?))
    }));
    let mut ring = Ring {
        points,
        before: (0..n).map(|k| (k + n - 1) % n).collect(),
        after: (0..n).map(|k| (k + 1) % n).collect(),
        blocks,
        tree,
        late: Vec::new(),
        ears: BTreeSet::new(),
        straight: BTreeSet::new(),
        work,
    };
    for k in 0..n {
        ring.update(k)?;
    }
    let mut out = Vec::with_capacity(n * 3);
    let (mut left, mut from, mut searched) = (n, 0, false);
    while left > 2 {
        let next = ring.ears.range(from..).next().or(ring.ears.first());
        let k = if let Some(&k) = next {
            // Corners that share a position can block an ear after it was found.
            if ring.blocked(k)? {
                ring.ears.remove(&k);
                continue;
            }
            out.extend([ring.before[k], k, ring.after[k]].map(|i| outline[i]));
            k
        } else if !searched {
            // Cutting an ear only changes its two neighbors, except where corners share a
            // position, so look at every corner again before giving up.
            searched = true;
            let mut k = from;
            for _ in 0..left {
                ring.update(k)?;
                k = ring.after[k];
            }
            continue;
        } else {
            // A straight corner encloses nothing. Dropping it is exact, but a lone corner
            // on a straight side still belongs to a neighbor, so real ears go first.
            *ring.straight.first()?
        };
        let (before, after) = (ring.before[k], ring.after[k]);
        (ring.after[before], ring.before[after]) = (after, before);
        ring.blocks[k] = false;
        ring.ears.remove(&k);
        ring.straight.remove(&k);
        left -= 1;
        ring.update(before)?;
        ring.update(after)?;
        // Skipping one corner avoids long fans of thin triangles.
        (from, searched) = (ring.after[after], false);
    }
    Some(out)
}

/// A flat face in the XY plane that looks towards +Z. UVs equal the coordinates.
pub fn shape(contour: &[Point], holes: &[&[Point]]) -> Result<MeshData, MeshError> {
    let indices = triangulate(contour, holes)?;
    let points = contour.iter().chain(holes.iter().copied().flatten());
    let vertices = points.map(|p| Vertex {
        position: place(*p),
        normal: Vec3::Z,
        uv: *p,
    });
    MeshData::from_vertices(vertices.collect(), indices)
}

/// A solid between Z = 0 and Z = `depth` with walls around the contour and every hole. See
/// [`extrude_with`] for beveled edges.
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
    let options = ExtrudeOptions {
        depth,
        ..Default::default()
    };
    extrude_with(contour, holes, &options)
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
pub(crate) mod tests {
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

    /// A long band rolled up, so ears are soon left at both ends only.
    pub(crate) fn spiral(n: usize) -> Vec<Point> {
        let at = |i: usize, wide: f32| {
            let angle = i as f32 * 0.05;
            let r = 1.0 + angle * 0.1 + wide;
            [r * angle.cos(), r * angle.sin()]
        };
        let out = (0..n / 2).map(|i| at(i, 0.0));
        out.chain((0..n / 2).rev().map(|i| at(i, 0.2))).collect()
    }

    #[test]
    fn long_outlines_take_little_more_than_linear_work() {
        // 8,000 corners took half a minute.
        let start = std::time::Instant::now();
        let used = |n: usize| {
            let mut work = u64::MAX;
            let spiral = spiral(n);
            let cut = triangulate_within(&mut work, &spiral, &[]).unwrap();
            assert_eq!(cut.len(), (n - 2) * 3);
            u64::MAX - work
        };
        let (short, long) = (used(1_000), used(16_000));
        assert!(long < short * 32, "{short} steps, then {long}");
        assert!(start.elapsed().as_secs() < 10, "{:?}", start.elapsed());
        let mut little = 1_000;
        let stopped = triangulate_within(&mut little, &spiral(1_000), &[]);
        assert_eq!((stopped, little), (Err(MeshError::InvalidPrimitive), 0));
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
