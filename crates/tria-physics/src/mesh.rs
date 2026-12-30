//! Triangle meshes as fixed colliders.
//!
//! A contact is kept only where the surface comes closest to the body around that place. So
//! a ball on a flat floor touches the face below it and not the edges between faces, which
//! would turn it off its way.
use std::collections::HashMap;

use tria_geometry::{Aabb, BoundsBvh, MeshData, Ray};
use tria_math::Vec3;

use crate::precision::{Wide, entry_distance};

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

/// An analytic impact on the mesh, retaining the precise travel parameter and
/// the actual finite feature instead of recovering the contact from a rounded pose.
#[derive(Clone, Copy, Debug)]
pub(crate) struct SweepHit {
    pub distance: f64,
    pub touch: Touch,
}

/// A box in the space of the mesh.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Block {
    pub center: Vec3,
    pub axes: [Vec3; 3],
    pub half: [f32; 3],
}

// A failed ordinary cross may have lost a real area through cancellation,
// underflow or overflow. Preserve every successful f32 normal, and retry
// only when all three existing edge directions remain usable.
fn recover_face_normal(p: [Vec3; 3]) -> Option<Vec3> {
    if !p.into_iter().all(Vec3::is_finite) {
        return None;
    }
    let [a, b, c] = p;
    for edge in [b - a, c - b, a - c] {
        if !edge.is_finite() || edge == Vec3::ZERO || edge.try_normalize().is_none() {
            return None;
        }
    }

    // Expanding the cross of differences into original coordinate products
    // avoids dropping a small coordinate even when widening the edges.
    // Every product of two represented f32 inputs is exact in f64.
    let [a, b, c] = p.map(|v| Wide::from(v).0);
    let mut cross = [0.0; 3];
    for (i, lane) in cross.iter_mut().enumerate() {
        let j = (i + 1) % 3;
        let k = (i + 2) % 3;
        *lane = certified_face_cross_lane([
            b[j] * c[k],
            -b[k] * c[j],
            -a[j] * c[k],
            a[k] * c[j],
            -b[j] * a[k],
            b[k] * a[j],
        ])?;
    }

    // The certified cross has a nonzero magnitude only for real area.
    // Its nonzero components lie between 2^-298 and 6 * 2^256 in
    // magnitude, so their squares are safely in the f64 normal range.
    // Narrow the unit vector, not the area.
    let normal = Wide(cross).unit()?.narrow();
    (normal.is_finite() && normal != Vec3::ZERO).then_some(normal)
}

// Retain all residuals of the six signed products, or decline recovery.
// Every intermediate sum and residual is within the normal f64 exponent
// range (or zero). Require the final scalar to be exactly representable.
fn certified_face_cross_lane(terms: [f64; 6]) -> Option<f64> {
    let two_sum = |a: f64, b: f64| {
        let sum = a + b;
        let virtual_b = sum - a;
        let residual = (a - (sum - virtual_b)) + (b - virtual_b);
        (sum, residual)
    };
    let (mut high, mut low) = (0.0, 0.0);
    for term in terms {
        let (sum, error) = two_sum(high, term);
        let (residual, secondary) = two_sum(low, error);
        if secondary != 0.0 {
            return None;
        }
        high = sum;
        low = residual;
    }
    let (sum, remainder) = two_sum(high, low);
    (remainder == 0.0).then_some(sum)
}

impl TriangleMesh {
    /// `None` for a mesh without a triangle that has an area.
    pub fn new(mesh: &MeshData) -> Option<Self> {
        // Vertices with one position but different normals or UVs are one corner here.
        let mut ids: HashMap<[u32; 3], usize> = HashMap::new();
        let mut faces: Vec<([usize; 3], [Vec3; 3], Vec3)> = Vec::new();
        for t in mesh.indices().as_chunks::<3>().0 {
            let p = t.map(|i| mesh.vertices()[i as usize].position);
            let normal = (p[1] - p[0])
                .cross(p[2] - p[0])
                .try_normalize()
                .or_else(|| recover_face_normal(p));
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

    /// Visits only possible local surface candidates and stops after the
    /// first certified hit. The tree's leaf visitation order is not exposed.
    pub(crate) fn overlaps_sphere_surface(
        &self,
        query: &crate::primitive_overlap::MeshSphereQuery,
    ) -> bool {
        let mut hit = false;
        self.tree.search(
            |bounds| query.touches_bounds(bounds),
            |i| {
                hit = query.touches_triangle(self.triangles[i].corners);
                !hit
            },
        );
        hit
    }

    /// A read-only swept volume query, with no contact adjacency or impact
    /// state. The prepared tree prunes only definite lower-bound misses.
    pub(crate) fn overlaps_swept_sphere_surface(
        &self,
        query: &crate::primitive_overlap::MeshSweptSphereQuery,
    ) -> bool {
        let mut hit = false;
        self.tree.search(
            |bounds| query.touches_bounds(bounds),
            |i| {
                hit = query.touches_triangle(self.triangles[i].corners);
                !hit
            },
        );
        hit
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

    /// Two-sided physics ray query with the relative origin and parameter
    /// kept in f64. Near-first BVH traversal still prunes distant branches.
    /// This does not replace the separate one-sided center-crossing fallback.
    pub(crate) fn raycast_precise(
        &self,
        origin: Wide,
        direction: Wide,
        limit: f64,
    ) -> Option<(f64, Vec3)> {
        let (_, hit) = self.tree.nearest_by_entry(
            |bounds| {
                ray_bounds_entry(origin, direction, bounds)
                    .filter(|&near| near <= limit + 32.0 * f64::EPSILON * limit.max(1.0))
            },
            |i| {
                let triangle = &self.triangles[i];
                let distance = precise_triangle_distance(origin, direction, triangle.corners)?;
                if distance > limit {
                    return None;
                }
                let normal = if Wide::from(triangle.normal).dot(direction) < 0.0 {
                    triangle.normal
                } else {
                    -triangle.normal
                };
                Some((distance, (distance, normal)))
            },
        )?;
        Some(hit)
    }

    /// The nearest front face along a finite center path. A closer back face must not
    /// hide a front face behind it (unlike filtering a two-sided raycast afterwards).
    pub(crate) fn front_hit(
        &self,
        origin: Vec3,
        direction: Vec3,
        limit: f32,
    ) -> Option<(f32, Vec3)> {
        // This fallback only considers a finite center path. An unrelated
        // floor should not trigger a tree traversal on every fast step.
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
        limit: f64,
        radius: f32,
    ) -> Option<SweepHit> {
        if !(radius > 0.0 && radius.is_finite() && limit.is_finite() && limit >= 0.0) {
            return None;
        }
        let direction = Wide::from(direction);
        let origin = Wide::from(origin);
        let end = (origin + direction * limit).narrow();
        let origin32 = origin.narrow();
        // Outward-round the bounds by one representable coordinate. A radius
        // smaller than a world-coordinate ULP must not remove a boundary candidate.
        let reach = Vec3::splat(radius);
        let low = (origin32.min(end) - reach).to_array().map(f32::next_down);
        let high = (origin32.max(end) + reach).to_array().map(f32::next_up);
        let bounds = Aabb::new(
            Vec3::new(low[0], low[1], low[2]),
            Vec3::new(high[0], high[1], high[2]),
        )?;
        if !bounds.touches(self.bounds) {
            return None;
        }
        let r = f64::from(radius);
        let mut best: Option<SweepHit> = None;
        self.near(bounds, |t| {
            // Widen *before* subtracting. Absolute mesh coordinates and the
            // origin may be far away even for a short local impact.
            let base = Wide::from(t.corners[0]);
            let corners = t.corners.map(|v| Wide::from(v) - base);
            let from = origin - base;
            let Some(front) = corners[1].cross(corners[2]).unit() else {
                return;
            };
            let mut consider = |distance: f64, initial: bool| {
                if !distance.is_finite()
                    || distance < 0.0
                    || distance > limit
                    || best.is_some_and(|b| distance > b.distance)
                {
                    return;
                }
                let center = from + direction * distance;
                let (point, region) = closest_wide(center, corners, front);
                let away = center - point;
                let separation = away.length();
                // Accept only a true root against the finite triangle. The
                // tolerance covers f64 reconstruction, not a percentage of
                // radius (which can turn actual clearance into a collision).
                let roundoff = 64.0 * f64::EPSILON * (from.length() + distance + r) + r * 1e-10;
                if (initial && separation > r) || (!initial && (separation - r).abs() > roundoff) {
                    return;
                }
                let normal = if region == Region::Face {
                    front
                } else {
                    away.unit().unwrap_or(front)
                };
                if away.dot(front) < 0.0
                    || normal.dot(front) <= 0.0
                    // Preserve one-sidedness and do not arrest tangencies or
                    // numerical seam noise when moving along the surface.
                    || direction.dot(normal) >= -1e-5
                    || !self.closest_with_tolerance(
                        t,
                        region,
                        normal.narrow(),
                        8.0 * f32::EPSILON,
                    )
                {
                    return;
                }
                let touch = Touch {
                    normal: normal.narrow(),
                    depth: (r - separation).max(0.0) as f32,
                    point: (point + base).narrow(),
                };
                // Equal-time candidates retain triangle order, except that a
                // genuinely deeper starting overlap takes precedence.
                if best.is_none_or(|b| {
                    distance < b.distance || (distance == b.distance && touch.depth > b.touch.depth)
                }) {
                    best = Some(SweepHit { distance, touch });
                }
            };
            consider(0.0, true);
            let facing = direction.dot(front);
            if facing < 0.0 {
                consider((r - from.dot(front)) / facing, false);
            }
            for k in 0..3 {
                let offset = from - corners[k];
                if let Some(d) = entry_distance(offset, direction, r) {
                    consider(d, false);
                }
                let edge = corners[(k + 1) % 3] - corners[k];
                if let Some(edge) = edge.unit() {
                    let perpendicular = |v: Wide| v - edge * v.dot(edge);
                    if let Some(d) =
                        entry_distance(perpendicular(offset), perpendicular(direction), r)
                    {
                        consider(d, false);
                    }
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

    /// Recover a strictly interior contact on an exposed mesh boundary
    /// edge if the legacy capsule path did not produce a contact.
    fn precise_exposed_edge(
        &self,
        t: &Triangle,
        k: usize,
        a: Vec3,
        b: Vec3,
        radius: f32,
        out: &mut Vec<Touch>,
    ) {
        let (start, end) = t.edges[k];
        // A single incident face is an exposed edge. Do not expand
        // shared-edge, crease, seam or nonmanifold contact behavior.
        if end - start != 1 {
            return;
        }
        let (p, q) = (t.corners[k], t.corners[(k + 1) % 3]);
        let Some((point, away, distance)) = precise_interior_edge(a, b, p, q, radius) else {
            return;
        };
        let normal = if distance > f64::from(radius) * 1e-4 {
            (away / distance).narrow()
        } else {
            t.normal
        };
        let point = point.narrow();
        let depth = (f64::from(radius) - distance) as f32;
        let region = Region::Edge(k);
        if point.is_finite()
            && normal.is_finite()
            && depth.is_finite()
            && depth > 0.0
            && normal.dot(t.normal) > 0.0
            && self.closest(t, region, normal)
        {
            out.push(Touch {
                normal,
                depth,
                point,
            });
        }
    }

    /// Contacts of a capsule between the centers `a` and `b` of its ends. One whose axis runs
    /// through a face is pushed back out. Recover omitted exposed boundary-edge
    /// contacts only if the legacy cap, corner, edge and plane paths have no touch.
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
        // Keep recovered touches separate. If any legacy feature (even
        // a later triangle or the face-crossing fallback) succeeds, retain
        // that manifold unchanged. Reuse this existing candidate traversal.
        let mut recovered = Vec::new();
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
                if out.len() == first {
                    self.precise_exposed_edge(t, k, a, b, radius, &mut recovered);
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
        if let Some(sunk) = sunk {
            out.push(sunk);
        } else {
            out.extend(recovered);
        }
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
                let Some(ways) = across.try_normalize().map(spans) else {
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

/// Conservative slab entry for the represented mesh bounds.
fn ray_bounds_entry(origin: Wide, direction: Wide, bounds: Aabb) -> Option<f64> {
    let (low, high) = (Wide::from(bounds.min()), Wide::from(bounds.max()));
    let (mut near, mut far) = (0.0_f64, f64::INFINITY);
    for i in 0..3 {
        let (o, d) = (origin.0[i], direction.0[i]);
        if d == 0.0 {
            if o < low.0[i] || o > high.0[i] {
                return None;
            }
        } else {
            let a = (low.0[i] - o) / d;
            let b = (high.0[i] - o) / d;
            near = near.max(a.min(b));
            far = far.min(a.max(b));
            if near > far {
                return None;
            }
        }
    }
    near.is_finite().then_some(near)
}

/// Same ray-aligned edge-function construction as geometry's triangle ray
/// test, but without narrowing the transformed origin or the hit distance.
/// Opposite shared edges use identical products with their signs reversed.
fn precise_triangle_distance(origin: Wide, direction: Wide, corners: [Vec3; 3]) -> Option<f64> {
    let d = direction.0;
    let mut z = 0;
    if d[1].abs() > d[z].abs() {
        z = 1;
    }
    if d[2].abs() > d[z].abs() {
        z = 2;
    }
    if d[z] == 0.0 {
        return None;
    }
    let x = (z + 1) % 3;
    let y = (z + 2) % 3;
    let [a, b, c] = corners.map(|p| {
        let p = (Wide::from(p) - origin).0;
        let t = p[z] / d[z];
        [p[x] - t * d[x], p[y] - t * d[y], t]
    });
    let edge = |p: [f64; 3], q: [f64; 3]| p[0] * q[1] - p[1] * q[0];
    let weights = [edge(b, c), edge(c, a), edge(a, b)];
    if weights.iter().any(|&w| w < 0.0) && weights.iter().any(|&w| w > 0.0) {
        return None;
    }
    let denominator = weights.iter().sum::<f64>();
    if denominator == 0.0 || !denominator.is_finite() {
        return None;
    }
    let t = (weights[0] * a[2] + weights[1] * b[2] + weights[2] * c[2]) / denominator;
    (t.is_finite() && t >= 0.0).then_some(t)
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

/// A finite, strictly interior segment/edge witness within the capsule radius.
/// Form the relative directions from the represented endpoints in f64. The
/// cross-product denominator avoids the cancellation in the dot determinant.
/// Use the actual relative witness separation rather than treating two
/// infinite lines as intersecting or rounding their points independently.
fn precise_interior_edge(
    a: Vec3,
    b: Vec3,
    p: Vec3,
    q: Vec3,
    radius: f32,
) -> Option<(Wide, Wide, f64)> {
    let [a, b, p, q] = [a, b, p, q].map(Wide::from);
    let radius = f64::from(radius);
    if !(radius > 0.0 && radius.is_finite() && [a, b, p, q].iter().all(|v| v.finite())) {
        return None;
    }
    // Cheap conservative interval rejection on represented endpoints.
    // This does not affect the existing BVH or legacy f32 candidates.
    for i in 0..3 {
        let lo = a.0[i].min(b.0[i]);
        let hi = a.0[i].max(b.0[i]);
        let edge_lo = p.0[i].min(q.0[i]);
        let edge_hi = p.0[i].max(q.0[i]);
        if edge_lo - hi >= radius || lo - edge_hi >= radius {
            return None;
        }
    }
    let (d, e, r) = (b - a, q - p, a - p);
    let cross = d.cross(e);
    let square = cross.dot(cross);
    if !(square > 0.0 && square.is_finite()) {
        return None;
    }
    let s = -r.cross(e).dot(cross) / square;
    let t = -r.cross(d).dot(cross) / square;
    if !(s > 0.0 && s < 1.0 && t > 0.0 && t < 1.0) {
        return None;
    }
    let point = p + e * t;
    let away = r + d * s - e * t;
    let distance = away.length();
    (point.finite() && away.finite() && distance.is_finite() && distance < radius)
        .then_some((point, away, distance))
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

/// Double-precision closest feature for sweeps, in triangle-relative coordinates.
fn closest_wide(p: Wide, [a, b, c]: [Wide; 3], normal: Wide) -> (Wide, Region) {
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
    (p - normal * ap.dot(normal), Region::Face)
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

#[cfg(test)]
mod exposed_edge_tests {
    use super::*;

    #[test]
    fn precise_exposed_crossing_resolves_represented_near_parallel_interior() {
        let a = Vec3::new(-5.0, 0.0175, -0.0225);
        let b = Vec3::new(5.0, 0.0225, -0.0175);
        let p = Vec3::X * 10.0;
        let q = -p;
        let radius = 0.02839;
        assert!(crossing(a, b - a, p, q - p).is_none());
        // Symmetric represented endpoints have a closest midpoint at x=0.
        let y = (f64::from(a.y) + f64::from(b.y)) * 0.5;
        let z = (f64::from(a.z) + f64::from(b.z)) * 0.5;
        let expected = y.hypot(z);
        for (a, b) in [(a, b), (b, a)] {
            for (p, q) in [(p, q), (q, p)] {
                let (point, away, distance) = precise_interior_edge(a, b, p, q, radius).unwrap();
                assert!(point.length() < 1e-8);
                assert!(away.0[0].abs() < 1e-8);
                assert!((away.0[1] - y).abs() < 1e-10);
                assert!((away.0[2] - z).abs() < 1e-10);
                assert!((distance - expected).abs() < 1e-10);
            }
        }
        assert!(precise_interior_edge(a, b, p, q, 0.0282).is_none());
    }

    #[test]
    fn precise_exposed_crossing_handles_finite_wide_scale_arithmetic() {
        // Direct arithmetic helper controls, not a claim about admission
        // or complete simulation of shapes at these scales.
        for scale in [1e-25_f32, 1.0, 1e19] {
            let a = Vec3::new(-scale, scale, 0.0);
            let b = Vec3::new(scale, scale, 0.0);
            let p = -Vec3::Z * scale;
            let q = Vec3::Z * scale;
            let (point, away, distance) = precise_interior_edge(a, b, p, q, 2.0 * scale).unwrap();
            assert_eq!(point.0, [0.0; 3]);
            assert_eq!(away.0, [0.0, f64::from(scale), 0.0]);
            assert!((distance / f64::from(scale) - 1.0).abs() < 1e-15);
        }
    }

    #[test]
    fn precise_exposed_crossing_rejects_noninterior_parallel_and_invalid_inputs() {
        let a = Vec3::new(-1.0, 1.0, 0.0);
        let b = Vec3::new(1.0, 1.0, 0.0);
        let p = -Vec3::Z;
        let q = Vec3::Z;
        assert!(precise_interior_edge(a, b, p, q, 1.0).is_none());
        assert!(precise_interior_edge(a, b, p, q, 1.0_f32.next_up()).is_some());
        assert!(precise_interior_edge(a, b, -Vec3::X, Vec3::X, 2.0).is_none());
        assert!(precise_interior_edge(a, a, p, q, 2.0).is_none());
        assert!(precise_interior_edge(a, b, p, p, 2.0).is_none());
        // Both boundary cases intersect the infinite lines but put a
        // parameter on an endpoint, which belongs to the legacy paths.
        assert!(precise_interior_edge(Vec3::ZERO, Vec3::X, -Vec3::Y, Vec3::Y, 1.0).is_none());
        assert!(precise_interior_edge(-Vec3::X, Vec3::X, Vec3::ZERO, Vec3::Y, 1.0).is_none());
        for invalid in [-1.0, 0.0, f32::INFINITY, f32::NAN] {
            assert!(precise_interior_edge(a, b, p, q, invalid).is_none());
        }
        assert!(precise_interior_edge(Vec3::new(f32::NAN, 0.0, 0.0), b, p, q, 2.0).is_none());
        assert!(precise_interior_edge(a, b, p, Vec3::new(0.0, f32::INFINITY, 0.0), 2.0).is_none());
    }

    #[test]
    fn precise_exposed_recovery_keeps_existing_cap_manifold() {
        let a = Vec3::new(-5.0, 0.0175, -0.0225);
        let b = Vec3::new(5.0, 0.0225, -0.0175);
        let radius = 0.02839;
        let edge = [Vec3::X * 10.0, -Vec3::X * 10.0, Vec3::Z * 10.0];
        let support = [
            Vec3::new(-4.0, 0.0, -0.5),
            Vec3::new(-6.0, 0.0, -0.5),
            Vec3::new(-5.0, 0.0, 0.5),
        ];
        let built = |vertices, indices| {
            TriangleMesh::new(&MeshData::from_positions(vertices, indices).unwrap()).unwrap()
        };
        let edge_only = built(edge.to_vec(), vec![0, 1, 2]);
        let support_only = built(support.to_vec(), vec![0, 1, 2]);
        let both = built([edge, support].concat(), vec![0, 1, 2, 3, 4, 5]);
        let mut recovered = Vec::new();
        edge_only.capsule(a, b, radius, &mut recovered);
        assert_eq!(recovered.len(), 1);
        let mut legacy = Vec::new();
        support_only.capsule(a, b, radius, &mut legacy);
        assert!(!legacy.is_empty());
        assert!(legacy.iter().any(|c| c.normal == Vec3::Y));
        let mut actual = Vec::new();
        both.capsule(a, b, radius, &mut actual);
        let fields = |touches: &[Touch]| {
            touches
                .iter()
                .map(|c| (c.normal, c.depth, c.point))
                .collect::<Vec<_>>()
        };
        assert_eq!(fields(&actual), fields(&legacy));
    }
}
