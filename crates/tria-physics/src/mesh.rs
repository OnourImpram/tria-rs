//! Triangle meshes as fixed colliders.
//!
//! A contact is kept only where the surface comes closest to the body around that place. So
//! a ball on a flat floor touches the face below it and not the edges between faces, which
//! would turn it off its way.
use std::collections::HashMap;

use tria_geometry::{Aabb, BoundsBvh, MeshData, Ray};
use tria_math::Vec3;

/// Cosine of the angle up to which a direction still counts as square to a neighbor.
const SQUARE: f32 = 1e-3;

/// Where on a triangle a point lies.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) enum Region {
    Face,
    /// From this corner to the next one.
    Edge(usize),
    Corner(usize),
}

#[derive(Clone, Debug)]
struct Triangle {
    corners: [Vec3; 3],
    normal: Vec3,
    /// Ranges in [`TriangleMesh::ways`] for the three edges and the three corners.
    edges: [(u32, u32); 3],
    points: [(u32, u32); 3],
}

/// A mesh prepared for contacts. Its front is where the triangles turn counter-clockwise.
#[derive(Clone, Debug)]
pub(crate) struct TriangleMesh {
    triangles: Vec<Triangle>,
    /// Directions from an edge or a corner into the faces and edges that meet there.
    ways: Vec<Vec3>,
    tree: BoundsBvh,
    pub(crate) bounds: Aabb,
}

/// A place where a body goes below the surface. All in the space of the mesh.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Touch {
    /// Unit direction that moves the body out.
    pub normal: Vec3,
    pub depth: f32,
    pub point: Vec3,
}

/// A box in the space of the mesh.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Block {
    pub center: Vec3,
    pub axes: [Vec3; 3],
    pub half: [f32; 3],
}

impl TriangleMesh {
    /// `None` for a mesh without a triangle that has an area.
    pub fn new(mesh: &MeshData) -> Option<Self> {
        // Vertices with one position but different normals or UVs are one corner here.
        let mut ids: HashMap<[u32; 3], usize> = HashMap::new();
        let mut faces: Vec<([usize; 3], [Vec3; 3], Vec3)> = Vec::new();
        for t in mesh.indices().as_chunks::<3>().0 {
            let p = t.map(|i| mesh.vertices()[i as usize].position);
            let normal = (p[1] - p[0]).cross(p[2] - p[0]).try_normalize();
            if let Some(normal) = normal {
                let corners = p.map(|p| {
                    let next = ids.len();
                    let bits = p.to_array().map(|v| (v + 0.0).to_bits());
                    *ids.entry(bits).or_insert(next)
                });
                faces.push((corners, p, normal));
            }
        }
        let bounds = faces.iter().flat_map(|f| f.1);
        let bounds = bounds.fold(None, |b: Option<[Vec3; 2]>, p| {
            Some(b.map_or([p; 2], |[low, high]| [low.min(p), high.max(p)]))
        });
        let [low, high] = bounds?;

        let mut around_edge: HashMap<[usize; 2], Vec<Vec3>> = HashMap::new();
        let mut around_corner: Vec<Vec<Vec3>> = vec![Vec::new(); ids.len()];
        for (corners, p, normal) in &faces {
            for k in 0..3 {
                let (i, j) = (corners[k], corners[(k + 1) % 3]);
                let along = p[(k + 1) % 3] - p[k];
                let along = along.try_normalize().unwrap_or(Vec3::ZERO);
                let edge = around_edge.entry([i.min(j), i.max(j)]).or_default();
                edge.push(normal.cross(along));
                around_corner[i].push(along);
                around_corner[j].push(-along);
            }
        }
        let mut ways = Vec::new();
        let mut store = |list: &[Vec3]| {
            let start = ways.len() as u32;
            ways.extend_from_slice(list);
            (start, ways.len() as u32)
        };
        let corner_ranges: Vec<_> = around_corner.iter().map(|list| store(list)).collect();
        // In the order of the triangles, since the map has no fixed one.
        let mut edge_ranges: HashMap<[usize; 2], (u32, u32)> = HashMap::new();
        let triangles: Vec<Triangle> = faces
            .into_iter()
            .map(|(ids, corners, normal)| Triangle {
                corners,
                normal,
                edges: [0, 1, 2].map(|k| {
                    let (i, j) = (ids[k], ids[(k + 1) % 3]);
                    let edge = [i.min(j), i.max(j)];
                    let range = edge_ranges.entry(edge);
                    *range.or_insert_with(|| store(&around_edge[&edge]))
                }),
                points: ids.map(|i| corner_ranges[i]),
            })
            .collect();
        let boxes = triangles.iter().enumerate().filter_map(|(i, t)| {
            let [a, b, c] = t.corners;
            Some((i, Aabb::new(a.min(b).min(c), a.max(b).max(c))?))
        });
        Some(Self {
            tree: BoundsBvh::new(boxes),
            ways,
            bounds: Aabb::new(low, high)?,
            triangles,
        })
    }

    fn near(&self, bounds: Aabb, mut visit: impl FnMut(&Triangle)) {
        let mut found = Vec::new();
        self.tree.search(
            |b| b.touches(bounds),
            |i| {
                found.push(i);
                true
            },
        );
        // A fixed order, whatever the shape of the tree.
        found.sort_unstable();
        found.iter().for_each(|i| visit(&self.triangles[*i]));
    }

    /// Whether the surface around `region` falls away from `direction` on all sides, so that
    /// nothing next to it is closer.
    fn closest(&self, triangle: &Triangle, region: Region, direction: Vec3) -> bool {
        self.closest_with_tolerance(triangle, region, direction, SQUARE)
    }

    fn closest_with_tolerance(
        &self,
        triangle: &Triangle,
        region: Region,
        direction: Vec3,
        tolerance: f32,
    ) -> bool {
        let (start, end) = match region {
            Region::Face => return true,
            Region::Edge(k) => triangle.edges[k],
            Region::Corner(k) => triangle.points[k],
        };
        let ways = &self.ways[start as usize..end as usize];
        ways.iter().all(|way| way.dot(direction) <= tolerance)
    }

    /// The first hit of a ray from either side: distance and normal towards the ray.
    pub fn raycast(&self, origin: Vec3, direction: Vec3) -> Option<(f32, Vec3)> {
        self.ray_hit(origin, direction, f32::INFINITY, false)
    }

    /// The nearest front face along a finite center path. A closer back face must not
    /// hide a front face behind it (unlike filtering a two-sided raycast afterwards).
    pub(crate) fn front_hit(
        &self,
        origin: Vec3,
        direction: Vec3,
        limit: f32,
    ) -> Option<(f32, Vec3)> {
        // The public raycast is unbounded, but an unrelated floor far along the ray
        // should not trigger a tree traversal on every fast step.
        let end = origin + direction * limit;
        if !Aabb::new(origin.min(end), origin.max(end))?.touches(self.bounds) {
            return None;
        }
        self.ray_hit(origin, direction, limit, true)
    }

    /// First entry of a moving sphere into the front side of a mesh. The swept
    /// bounds limit the triangle set, then each candidate contributes its face,
    /// edge cylinders and vertex spheres. The discrete contact feature and
    /// adjacency checks are reused with a tighter sweep tolerance, so internal
    /// seams do not report impacts on a nearly tangent trajectory.
    pub(crate) fn sphere_hit(
        &self,
        origin: Vec3,
        direction: Vec3,
        limit: f32,
        radius: f32,
    ) -> Option<(f32, Vec3)> {
        let end = origin + direction * limit;
        let reach = Vec3::splat(radius);
        let bounds = Aabb::new(origin.min(end) - reach, origin.max(end) + reach)?;
        if !bounds.touches(self.bounds) {
            return None;
        }
        let dir = direction.to_array().map(f64::from);
        let mut best = None;
        self.near(bounds, |t| {
            // Validate each analytic entry against the *finite* triangle and
            // neighboring features. Reject tangencies and exit roots.
            let mut consider = |distance: f32| {
                if !distance.is_finite()
                    || distance < 0.0
                    || distance > limit
                    || best.is_some_and(|(d, _)| distance >= d)
                {
                    return;
                }
                let center = origin + direction * distance;
                let (point, region) = closest_on_triangle(center, t);
                let away = center - point;
                // A candidate on an infinite edge/cylinder might hit a
                // different feature first. Allow modest local f32 rounding.
                if (away.length() - radius).abs() > radius * 0.01 {
                    return;
                }
                let normal = match region {
                    Region::Face => t.normal,
                    _ => match away.try_normalize() {
                        Some(normal) => normal,
                        None => return,
                    },
                };
                if away.dot(t.normal) < 0.0
                    || normal.dot(t.normal) <= 0.0
                    // A discrete manifold tolerates approximate perpendicularity,
                    // but a sweep that stops the whole step must not treat tiny
                    // seam errors or numerical tangencies as impact events.
                    || direction.dot(normal) >= -1e-5
                    || !self.closest_with_tolerance(t, region, normal, 8.0 * f32::EPSILON)
                {
                    return;
                }
                best = Some((distance, normal));
            };
            let facing = direction.dot(t.normal);
            if facing < 0.0 {
                let height = (origin - t.corners[0]).dot(t.normal);
                consider((radius - height) / facing);
            }
            // Re-express the displacement perpendicular to each edge in
            // double precision before solving its cylinder entry.
            for k in 0..3 {
                let a = t.corners[k];
                let offset = (origin - a).to_array().map(f64::from);
                if let Some(d) = entry_distance(offset, dir, radius) {
                    consider(d);
                }
                let edge = (t.corners[(k + 1) % 3] - a).to_array().map(f64::from);
                let square = dot64(edge, edge);
                if square == 0.0 {
                    continue;
                }
                let perpendicular = |v: [f64; 3]| {
                    let scale = dot64(v, edge) / square;
                    std::array::from_fn(|i| v[i] - scale * edge[i])
                };
                if let Some(d) = entry_distance(perpendicular(offset), perpendicular(dir), radius) {
                    consider(d);
                }
            }
        });
        best
    }

    fn ray_hit(
        &self,
        origin: Vec3,
        direction: Vec3,
        limit: f32,
        front_only: bool,
    ) -> Option<(f32, Vec3)> {
        let ray = Ray::new(origin, direction)?;
        let (_, hit) = self.tree.nearest(ray, |i| {
            let t = &self.triangles[i];
            let front = t.normal.dot(direction) < 0.0;
            if front_only && !front {
                return None;
            }
            let [a, b, c] = t.corners;
            let hit = ray.intersect_triangle(a, b, c)?;
            if hit.distance > limit {
                return None;
            }
            let normal = if front { t.normal } else { -t.normal };
            Some((hit.distance, (hit.distance, normal)))
        })?;
        Some(hit)
    }

    /// Contacts of a ball. One that went through the surface by less than its radius is
    /// pushed back out.
    pub fn ball(&self, center: Vec3, radius: f32, out: &mut Vec<Touch>) {
        let reach = Vec3::splat(radius);
        let Some(bounds) = Aabb::new(center - reach, center + reach) else {
            return;
        };
        let first = out.len();
        let mut sunk: Option<Touch> = None;
        self.near(bounds, |t| {
            let (point, region) = closest_on_triangle(center, t);
            let away = center - point;
            if region == Region::Face {
                let height = away.dot(t.normal);
                let touch = Touch {
                    normal: t.normal,
                    depth: radius - height,
                    point,
                };
                if height >= 0.0 && height < radius {
                    out.push(touch);
                } else if height < 0.0
                    && height > -radius
                    && sunk.is_none_or(|s| touch.depth < s.depth)
                {
                    sunk = Some(touch);
                }
                return;
            }
            self.rounded(t, region, away, point, radius, out);
        });
        if out.len() == first {
            out.extend(sunk);
        }
    }

    /// A contact with an edge or corner of `t`, where `away` leads to the center of a ball.
    fn rounded(
        &self,
        t: &Triangle,
        region: Region,
        away: Vec3,
        point: Vec3,
        radius: f32,
        out: &mut Vec<Touch>,
    ) {
        let distance = away.length();
        if distance >= radius {
            return;
        }
        // A center right on the edge has no direction of its own.
        let normal = away.try_normalize().filter(|_| distance > radius * 1e-4);
        let normal = normal.unwrap_or(t.normal);
        if normal.dot(t.normal) > 0.0 && self.closest(t, region, normal) {
            out.push(Touch {
                normal,
                depth: radius - distance,
                point,
            });
        }
    }

    /// Contacts of a capsule between the centers `a` and `b` of its ends. One whose axis runs
    /// through a face is pushed back out.
    pub fn capsule(&self, a: Vec3, b: Vec3, radius: f32, out: &mut Vec<Touch>) {
        let first = out.len();
        self.ball(a, radius, out);
        let along = b - a;
        let length = along.length_squared();
        if length <= 1e-12 {
            return;
        }
        self.ball(b, radius, out);
        // Between the ends only edges and corners can stick into it.
        let reach = Vec3::splat(radius);
        let Some(bounds) = Aabb::new(a.min(b) - reach, a.max(b) + reach) else {
            return;
        };
        self.near(bounds, |t| {
            for k in 0..3 {
                let (p, q) = (t.corners[k], t.corners[(k + 1) % 3]);
                let share = (p - a).dot(along) / length;
                if share > 0.0 && share < 1.0 {
                    let away = a + along * share - p;
                    self.rounded(t, Region::Corner(k), away, p, radius, out);
                }
                let edge = q - p;
                if let Some((s, e)) = crossing(a, along, p, edge)
                    && s > 0.0
                    && s < 1.0
                    && e > 0.0
                    && e < 1.0
                {
                    let point = p + edge * e;
                    let away = a + along * s - point;
                    self.rounded(t, Region::Edge(k), away, point, radius, out);
                }
            }
        });
        if out.len() > first {
            return;
        }
        let mut sunk: Option<Touch> = None;
        self.near(bounds, |t| {
            let [start, end] = [a, b].map(|p| (p - t.corners[0]).dot(t.normal));
            if (start > 0.0) == (end > 0.0) {
                return;
            }
            let through = a + along * (start / (start - end));
            let (low, depth) = if start < end {
                (a, radius - start)
            } else {
                (b, radius - end)
            };
            let is_face = closest_on_triangle(through, t).1 == Region::Face;
            if is_face && sunk.is_none_or(|s| depth < s.depth) {
                sunk = Some(Touch {
                    normal: t.normal,
                    depth,
                    point: low + t.normal * (depth - radius),
                });
            }
        });
        out.extend(sunk);
    }

    /// Contacts of a box. One whose center went through a face by less than its own reach is
    /// pushed back out.
    pub fn block(&self, block: &Block, out: &mut Vec<Touch>) {
        let mut reach = Vec3::ZERO;
        for (axis, half) in block.axes.iter().zip(block.half) {
            reach += Vec3::new(axis.x.abs(), axis.y.abs(), axis.z.abs()) * half;
        }
        let Some(bounds) = Aabb::new(block.center - reach, block.center + reach) else {
            return;
        };
        let first = out.len();
        self.near(bounds, |t| self.block_triangle(block, t, out));
        if out.len() > first {
            return;
        }
        let mut sunk: Option<Touch> = None;
        self.near(bounds, |t| {
            let (point, region) = closest_on_triangle(block.center, t);
            let height = (block.center - point).dot(t.normal);
            let reach = block.reach(t.normal);
            let depth = reach - height;
            let is_sunk = region == Region::Face && height < 0.0 && height > -reach;
            if is_sunk && sunk.is_none_or(|s| depth < s.depth) {
                sunk = Some(Touch {
                    normal: t.normal,
                    depth,
                    point,
                });
            }
        });
        out.extend(sunk);
    }

    /// Separating axes between a box and a triangle (Akenine-Möller, 2001). Only ways out
    /// that the neighbors of the triangle allow count, and its normal always does.
    fn block_triangle(&self, block: &Block, t: &Triangle, out: &mut Vec<Touch>) {
        enum Way {
            Face,
            Side(usize, f32),
            Edges(usize, usize),
        }
        let corners = t.corners.map(|p| p - block.center);
        let height = -corners[0].dot(t.normal);
        let depth = block.reach(t.normal) - height;
        if height < 0.0 || depth <= 0.0 {
            return;
        }
        let mut best = (depth, t.normal, Way::Face);
        // `None` when the axis separates the two, otherwise both ways out along it.
        let spans = |axis: Vec3| {
            let reach = block.reach(axis);
            let at = corners.map(|p| p.dot(axis));
            let (low, high) = (at[0].min(at[1]).min(at[2]), at[0].max(at[1]).max(at[2]));
            let ways = [(reach + high, axis), (reach - low, -axis)];
            (ways[0].0 > 0.0 && ways[1].0 > 0.0).then_some(ways)
        };
        let allowed = |way: Vec3| {
            // The part of the triangle that reaches furthest along the way out.
            let at = corners.map(|p| p.dot(way));
            let top = at[0].max(at[1]).max(at[2]);
            let slack = 1e-4 * (at[0].abs() + at[1].abs() + at[2].abs());
            let up = at.map(|v| v >= top - slack);
            let region = match up {
                [true, true, true] => Region::Face,
                [true, true, _] => Region::Edge(0),
                [_, true, true] => Region::Edge(1),
                [true, _, true] => Region::Edge(2),
                [true, ..] => Region::Corner(0),
                [_, true, _] => Region::Corner(1),
                _ => Region::Corner(2),
            };
            way.dot(t.normal) >= 0.0 && self.closest(t, region, way)
        };
        for (i, axis) in block.axes.into_iter().enumerate() {
            let Some(ways) = spans(axis) else {
                return;
            };
            for ((depth, way), sign) in ways.into_iter().zip([1.0, -1.0]) {
                if depth < best.0 && allowed(way) {
                    best = (depth, way, Way::Side(i, sign));
                }
            }
        }
        for (i, axis) in block.axes.into_iter().enumerate() {
            for k in 0..3 {
                let edge = corners[(k + 1) % 3] - corners[k];
                // Nearly parallel edges have no useful direction between them.
                let across = axis.cross(edge);
                if across.length_squared() < 1e-6 * edge.length_squared() {
                    continue;
                }
                let Some(ways) = across.try_normalize().map(&spans) else {
                    continue;
                };
                let Some(ways) = ways else {
                    return;
                };
                for (depth, way) in ways {
                    // Faces make steadier contacts than edges of about the same depth.
                    if depth * 1.05 < best.0 && allowed(way) {
                        best = (depth, way, Way::Edges(i, k));
                    }
                }
            }
        }

        let (depth, normal, way) = best;
        let mut add = |point: Vec3, depth: f32| {
            out.push(Touch {
                normal,
                depth,
                point: point + block.center,
            });
        };
        match way {
            Way::Face => {
                // The side of the box that looks most at the triangle, cut to its outline.
                let facing = (0..3).max_by(|a, b| {
                    let along = |i: &usize| block.axes[*i].dot(normal).abs();
                    along(a).total_cmp(&along(b))
                });
                let mut side = block.side(facing.unwrap_or(0), -normal);
                for k in 0..3 {
                    let edge = corners[(k + 1) % 3] - corners[k];
                    let outward = edge.cross(normal);
                    side = cut(&side, outward, outward.dot(corners[k]));
                }
                for p in side {
                    let height = (p - corners[0]).dot(normal);
                    if height <= 0.0 {
                        add(p - normal * height, -height);
                    }
                }
            }
            Way::Side(i, sign) => {
                let mut outline = corners.to_vec();
                for j in (0..3).filter(|j| *j != i) {
                    let axis = block.axes[j];
                    outline = cut(&outline, axis, block.half[j]);
                    outline = cut(&outline, -axis, block.half[j]);
                }
                for p in outline {
                    let inside = block.half[i] + p.dot(block.axes[i]) * sign;
                    if inside >= 0.0 {
                        add(p, inside);
                    }
                }
            }
            Way::Edges(i, k) => {
                // The edge of the box along axis `i` that lies deepest.
                let mut middle = Vec3::ZERO;
                for j in (0..3).filter(|j| *j != i) {
                    let toward = if block.axes[j].dot(normal) > 0.0 {
                        -1.0
                    } else {
                        1.0
                    };
                    middle += block.axes[j] * (block.half[j] * toward);
                }
                let (p, edge) = (corners[k], corners[(k + 1) % 3] - corners[k]);
                if let Some((_, e)) = crossing(middle, block.axes[i], p, edge) {
                    add(p + edge * e.clamp(0.0, 1.0), depth);
                }
            }
        }
    }
}

impl Block {
    /// How far the box extends from its center along unit `v`.
    fn reach(&self, v: Vec3) -> f32 {
        let parts = self.axes.iter().zip(self.half);
        parts.map(|(axis, half)| axis.dot(v).abs() * half).sum()
    }

    /// Corners of the side across axis `i` that looks along `toward`, relative to the center.
    fn side(&self, i: usize, toward: Vec3) -> Vec<Vec3> {
        let sign = if self.axes[i].dot(toward) >= 0.0 {
            1.0
        } else {
            -1.0
        };
        let middle = self.axes[i] * (self.half[i] * sign);
        let (j, k) = ((i + 1) % 3, (i + 2) % 3);
        let (u, v) = (self.axes[j] * self.half[j], self.axes[k] * self.half[k]);
        vec![
            middle - u - v,
            middle + u - v,
            middle + u + v,
            middle - u + v,
        ]
    }
}

/// Part of a polygon where `normal * p <= offset` (Sutherland and Hodgman, 1974).
fn cut(polygon: &[Vec3], normal: Vec3, offset: f32) -> Vec<Vec3> {
    let mut out = Vec::with_capacity(polygon.len() + 1);
    for (i, &p) in polygon.iter().enumerate() {
        let q = polygon[(i + 1) % polygon.len()];
        let (a, b) = (p.dot(normal) - offset, q.dot(normal) - offset);
        if a <= 0.0 {
            out.push(p);
        }
        if (a < 0.0 && b > 0.0) || (a > 0.0 && b < 0.0) {
            out.push(p + (q - p) * (a / (a - b)));
        }
    }
    out
}

fn dot64(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(a, b)| a * b).sum()
}

/// Entry (not exit) into a sphere/cylinder of radius `r`. The other root
/// is often far from zero, so use the stable reciprocal form for the near
/// root. Starting inside is left to the ordinary overlap solver.
fn entry_distance(offset: [f64; 3], direction: [f64; 3], r: f32) -> Option<f32> {
    let a = dot64(direction, direction);
    let b = dot64(offset, direction);
    let c = dot64(offset, offset) - f64::from(r).powi(2);
    let discriminant = b * b - a * c;
    if a <= 0.0 || b >= 0.0 || c < 0.0 || discriminant <= 0.0 {
        return None;
    }
    let distance = (c / (-b + discriminant.sqrt())) as f32;
    distance.is_finite().then_some(distance)
}

/// Shares along the lines `p + d * s` and `q + e * t` where they come closest, or `None` for
/// parallel lines.
fn crossing(p: Vec3, d: Vec3, q: Vec3, e: Vec3) -> Option<(f32, f32)> {
    let r = p - q;
    let (dd, ee, de) = (d.dot(d), e.dot(e), d.dot(e));
    let square = dd * ee - de * de;
    if square <= 1e-6 * dd * ee {
        return None;
    }
    let (dr, er) = (d.dot(r), e.dot(r));
    Some(((de * er - dr * ee) / square, (dd * er - de * dr) / square))
}

/// Closest point of a triangle and the part it lies on (Ericson, 2005, section 5.1.5).
fn closest_on_triangle(p: Vec3, t: &Triangle) -> (Vec3, Region) {
    let [a, b, c] = t.corners;
    let (ab, ac) = (b - a, c - a);
    let ap = p - a;
    let (d1, d2) = (ab.dot(ap), ac.dot(ap));
    if d1 <= 0.0 && d2 <= 0.0 {
        return (a, Region::Corner(0));
    }
    let bp = p - b;
    let (d3, d4) = (ab.dot(bp), ac.dot(bp));
    if d3 >= 0.0 && d4 <= d3 {
        return (b, Region::Corner(1));
    }
    if d1 * d4 - d3 * d2 <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
        return (a + ab * (d1 / (d1 - d3)), Region::Edge(0));
    }
    let cp = p - c;
    let (d5, d6) = (ab.dot(cp), ac.dot(cp));
    if d6 >= 0.0 && d5 <= d6 {
        return (c, Region::Corner(2));
    }
    if d5 * d2 - d1 * d6 <= 0.0 && d2 >= 0.0 && d6 <= 0.0 {
        return (a + ac * (d2 / (d2 - d6)), Region::Edge(2));
    }
    if d3 * d6 - d5 * d4 <= 0.0 && d4 - d3 >= 0.0 && d5 - d6 >= 0.0 {
        let share = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        return (b + (c - b) * share, Region::Edge(1));
    }
    (p - t.normal * ap.dot(t.normal), Region::Face)
}

/// Keeps at most four contacts for each direction, far apart from each other. More of them
/// cost time and push several times.
pub(crate) fn thin_out(touches: &mut Vec<Touch>) {
    touches.sort_by(|a, b| b.depth.total_cmp(&a.depth));
    let mut kept: Vec<Touch> = Vec::with_capacity(touches.len().min(8));
    while let Some(first) = touches.first().copied() {
        let (mut group, rest): (Vec<Touch>, Vec<Touch>) = touches
            .iter()
            .partition(|t| t.normal.dot(first.normal) > 0.999);
        *touches = rest;
        let start = kept.len();
        kept.push(first);
        while kept.len() < start + 4 {
            let nearest = |t: &Touch| {
                let all = kept[start..].iter();
                all.map(|k| k.point.distance(t.point))
                    .fold(f32::MAX, f32::min)
            };
            let far = group.iter().map(nearest).enumerate();
            let far = far.max_by(|a, b| a.1.total_cmp(&b.1));
            // Neighboring triangles find the same place on their common edge.
            let Some((i, _)) = far.filter(|(_, distance)| *distance > 1e-3) else {
                break;
            };
            kept.push(group.swap_remove(i));
        }
    }
    *touches = kept;
}
