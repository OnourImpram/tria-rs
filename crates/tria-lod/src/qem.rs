//! Garland-Heckbert Quadric Error Metric (QEM) edge-collapse mesh simplification.

use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};

use tria_geometry::{MeshData, MeshError, Topology, Vertex};
use tria_math::Vec3;

/// Symmetric 4x4 error quadric stored as 10 upper-triangular `f64` entries.
#[derive(Clone, Copy, Debug, Default)]
struct Quadric {
    // [a00, a01, a02, a03, a11, a12, a13, a22, a23, a33]
    m: [f64; 10],
}

impl Quadric {
    fn from_plane(a: f64, b: f64, c: f64, d: f64, weight: f64) -> Self {
        Self {
            m: [
                a * a * weight,
                a * b * weight,
                a * c * weight,
                a * d * weight,
                b * b * weight,
                b * c * weight,
                b * d * weight,
                c * c * weight,
                c * d * weight,
                d * d * weight,
            ],
        }
    }

    fn add(self, rhs: Self) -> Self {
        Self {
            m: core::array::from_fn(|i| self.m[i] + rhs.m[i]),
        }
    }

    fn evaluate(self, p: [f64; 3]) -> f64 {
        let [x, y, z] = p;
        let q = self.m;
        (q[0] * x * x
            + 2.0 * q[1] * x * y
            + 2.0 * q[2] * x * z
            + 2.0 * q[3] * x
            + q[4] * y * y
            + 2.0 * q[5] * y * z
            + 2.0 * q[6] * y
            + q[7] * z * z
            + 2.0 * q[8] * z
            + q[9])
            .max(0.0)
    }

    /// Solves `A * x = -b` for the optimal contraction point if well-conditioned.
    fn solve_optimal(self) -> Option<[f64; 3]> {
        let [a00, a01, a02, a03, a11, a12, a13, a22, a23, _] = self.m;
        let c00 = a11 * a22 - a12 * a12;
        let c01 = -(a01 * a22 - a12 * a02);
        let c02 = a01 * a12 - a11 * a02;
        let c11 = a00 * a22 - a02 * a02;
        let c12 = -(a00 * a12 - a01 * a02);
        let c22 = a00 * a11 - a01 * a01;
        let det = a00 * c00 + a01 * c01 + a02 * c02;
        let scale = (a00.abs() + a11.abs() + a22.abs()).powi(3).max(1.0);
        if !det.is_finite() || det.abs() <= 1e-12 * scale {
            return None;
        }
        let inv = 1.0 / det;
        let bx = -a03;
        let by = -a13;
        let bz = -a23;
        let x = (c00 * bx + c01 * by + c02 * bz) * inv;
        let y = (c01 * bx + c11 * by + c12 * bz) * inv;
        let z = (c02 * bx + c12 * by + c22 * bz) * inv;
        (x.is_finite() && y.is_finite() && z.is_finite()).then_some([x, y, z])
    }
}

#[derive(Clone, Copy, Debug)]
struct OrderedF64(f64);

impl PartialEq for OrderedF64 {
    fn eq(&self, other: &Self) -> bool {
        self.0.to_bits() == other.0.to_bits()
    }
}
impl Eq for OrderedF64 {}
impl PartialOrd for OrderedF64 {
    fn partial_cmp(&self, other: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(other))
    }
}
impl Ord for OrderedF64 {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.0.total_cmp(&other.0)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
struct EdgeEntry {
    cost: OrderedF64,
    v0: usize,
    v1: usize,
    ver0: u32,
    ver1: u32,
}

#[derive(Clone, Debug)]
struct QemVertex {
    pos: [f64; 3],
    normal: [f64; 3],
    uv: [f64; 2],
    quadric: Quadric,
    version: u32,
    alive: bool,
    boundary: bool,
    tris: Vec<usize>,
}

#[derive(Clone, Copy, Debug)]
struct QemTri {
    v: [usize; 3],
    alive: bool,
}

fn sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn norm(a: [f64; 3]) -> Option<([f64; 3], f64)> {
    let len = dot(a, a).sqrt();
    (len > 1e-12 && len.is_finite()).then_some(([a[0] / len, a[1] / len, a[2] / len], len))
}

fn dist_sq(a: [f64; 3], b: [f64; 3]) -> f64 {
    let d = sub(a, b);
    dot(d, d)
}

fn choose_contraction(verts: &[QemVertex], v0: usize, v1: usize) -> (f64, [f64; 3], f64) {
    let q = verts[v0].quadric.add(verts[v1].quadric);
    let p0 = verts[v0].pos;
    let p1 = verts[v1].pos;
    let mid = [
        0.5 * (p0[0] + p1[0]),
        0.5 * (p0[1] + p1[1]),
        0.5 * (p0[2] + p1[2]),
    ];
    let edge_len_sq = dist_sq(p0, p1).max(1e-18);

    let mut best_pos = mid;
    let mut best_cost = q.evaluate(mid);

    for cand in [p0, p1] {
        let c = q.evaluate(cand);
        if c < best_cost {
            best_cost = c;
            best_pos = cand;
        }
    }
    if let Some(opt) = q.solve_optimal() {
        // Guard against wild extrapolation spikes on nearly singular creases.
        if dist_sq(opt, mid) <= 4.0 * edge_len_sq {
            let c = q.evaluate(opt);
            if c <= best_cost {
                best_cost = c;
                best_pos = opt;
            }
        }
    }

    let edge = sub(p1, p0);
    let t = (dot(sub(best_pos, p0), edge) / edge_len_sq).clamp(0.0, 1.0);
    (best_cost, best_pos, t)
}

fn violates_link_or_flip(
    verts: &[QemVertex],
    tris: &[QemTri],
    v0: usize,
    v1: usize,
    new_pos: [f64; 3],
) -> bool {
    let mut n0 = BTreeSet::new();
    let mut n1 = BTreeSet::new();
    let mut shared_tris = 0usize;

    for &ti in &verts[v0].tris {
        let t = tris[ti];
        if !t.alive {
            continue;
        }
        if t.v.contains(&v1) {
            shared_tris += 1;
            continue;
        }
        for &vid in &t.v {
            if vid != v0 {
                n0.insert(vid);
            }
        }
        if would_flip(verts, t.v, v0, new_pos) {
            return true;
        }
    }
    for &ti in &verts[v1].tris {
        let t = tris[ti];
        if !t.alive || t.v.contains(&v0) {
            continue;
        }
        for &vid in &t.v {
            if vid != v1 {
                n1.insert(vid);
            }
        }
        if would_flip(verts, t.v, v1, new_pos) {
            return true;
        }
    }

    let common = n0.intersection(&n1).count();
    if shared_tris == 2 && common > 2 {
        return true;
    }
    if shared_tris == 1 && common > 1 {
        return true;
    }
    if shared_tris == 0 {
        return true;
    }
    false
}

fn would_flip(verts: &[QemVertex], tri: [usize; 3], replaced: usize, new_pos: [f64; 3]) -> bool {
    let old_p = [verts[tri[0]].pos, verts[tri[1]].pos, verts[tri[2]].pos];
    let mut new_p = old_p;
    for (k, &vid) in tri.iter().enumerate() {
        if vid == replaced {
            new_p[k] = new_pos;
        }
    }
    let old_n = cross(sub(old_p[1], old_p[0]), sub(old_p[2], old_p[0]));
    let new_n = cross(sub(new_p[1], new_p[0]), sub(new_p[2], new_p[0]));
    let Some((on, _)) = norm(old_n) else {
        return false;
    };
    let Some((nn, _)) = norm(new_n) else {
        return true;
    };
    dot(on, nn) < 0.05
}

/// Simplifies a triangle mesh to at most `target_triangles` using Garland-Heckbert
/// Quadric Error Metric (QEM) iterative edge collapse with boundary preservation.
/// An actual collapse creates a render LOD with positions, normals and primary
/// UVs only; secondary and inactive authored UV coordinates are not invented.
/// An already-small mesh is cloned unchanged.
pub fn simplify_mesh_qem(mesh: &MeshData, target_triangles: usize) -> Result<MeshData, MeshError> {
    if mesh.topology() != Topology::TriangleList {
        return Err(MeshError::InvalidPrimitive);
    }
    let orig_tris = mesh.triangle_count();
    if orig_tris <= target_triangles || orig_tris == 0 {
        return Ok(mesh.clone());
    }

    let mut verts: Vec<QemVertex> = mesh
        .vertices()
        .iter()
        .map(|v| QemVertex {
            pos: [
                f64::from(v.position.x),
                f64::from(v.position.y),
                f64::from(v.position.z),
            ],
            normal: [
                f64::from(v.normal.x),
                f64::from(v.normal.y),
                f64::from(v.normal.z),
            ],
            uv: [f64::from(v.uv[0]), f64::from(v.uv[1])],
            quadric: Quadric::default(),
            version: 0,
            alive: true,
            boundary: false,
            tris: Vec::new(),
        })
        .collect();

    let mut tris = Vec::with_capacity(orig_tris);
    let mut edge_uses: BTreeMap<(usize, usize), Vec<usize>> = BTreeMap::new();

    for tri in mesh.indices().as_chunks::<3>().0 {
        let a = tri[0] as usize;
        let b = tri[1] as usize;
        let c = tri[2] as usize;
        if a == b || b == c || a == c {
            continue;
        }
        let ti = tris.len();
        tris.push(QemTri {
            v: [a, b, c],
            alive: true,
        });
        verts[a].tris.push(ti);
        verts[b].tris.push(ti);
        verts[c].tris.push(ti);

        let pa = verts[a].pos;
        let pb = verts[b].pos;
        let pc = verts[c].pos;
        if let Some((n, area2)) = norm(cross(sub(pb, pa), sub(pc, pa))) {
            let d = -dot(n, pa);
            let q = Quadric::from_plane(n[0], n[1], n[2], d, (0.5 * area2).max(1e-12));
            verts[a].quadric = verts[a].quadric.add(q);
            verts[b].quadric = verts[b].quadric.add(q);
            verts[c].quadric = verts[c].quadric.add(q);
        }

        for (u, v) in [(a, b), (b, c), (c, a)] {
            let key = if u < v { (u, v) } else { (v, u) };
            edge_uses.entry(key).or_default().push(ti);
        }
    }

    // Add perpendicular boundary penalty planes for open edges to preserve silhouettes.
    const BOUNDARY_WEIGHT: f64 = 100.0;
    for (&(u, v), users) in &edge_uses {
        if users.len() == 1 {
            verts[u].boundary = true;
            verts[v].boundary = true;
            let t = tris[users[0]];
            let pu = verts[u].pos;
            let pv = verts[v].pos;
            let edge_dir = sub(pv, pu);
            let p0 = verts[t.v[0]].pos;
            let p1 = verts[t.v[1]].pos;
            let p2 = verts[t.v[2]].pos;
            if let (Some((fnorm, _)), Some((_, elen))) =
                (norm(cross(sub(p1, p0), sub(p2, p0))), norm(edge_dir))
                && let Some((bn, _)) = norm(cross(edge_dir, fnorm))
            {
                let d = -dot(bn, pu);
                let penalty =
                    Quadric::from_plane(bn[0], bn[1], bn[2], d, BOUNDARY_WEIGHT * elen * elen);
                verts[u].quadric = verts[u].quadric.add(penalty);
                verts[v].quadric = verts[v].quadric.add(penalty);
            }
        }
    }

    let mut heap: BinaryHeap<Reverse<EdgeEntry>> = BinaryHeap::with_capacity(edge_uses.len());
    for &(v0, v1) in edge_uses.keys() {
        let (cost, _, _) = choose_contraction(&verts, v0, v1);
        heap.push(Reverse(EdgeEntry {
            cost: OrderedF64(cost),
            v0,
            v1,
            ver0: verts[v0].version,
            ver1: verts[v1].version,
        }));
    }

    let mut live_tris = tris.len();
    while live_tris > target_triangles {
        let Some(Reverse(entry)) = heap.pop() else {
            break;
        };
        let v0 = entry.v0;
        let v1 = entry.v1;
        if !verts[v0].alive
            || !verts[v1].alive
            || verts[v0].version != entry.ver0
            || verts[v1].version != entry.ver1
        {
            continue;
        }
        // Avoid collapsing an interior vertex onto a boundary vertex in a way that shrinks open borders.
        let (keep, drop) = if verts[v1].boundary && !verts[v0].boundary {
            (v1, v0)
        } else {
            (v0, v1)
        };
        let (_, new_pos, t) = choose_contraction(&verts, keep, drop);
        if violates_link_or_flip(&verts, &tris, keep, drop, new_pos) {
            continue;
        }

        // Collapse `drop` into `keep`.
        let n_interp = [
            verts[keep].normal[0] * (1.0 - t) + verts[drop].normal[0] * t,
            verts[keep].normal[1] * (1.0 - t) + verts[drop].normal[1] * t,
            verts[keep].normal[2] * (1.0 - t) + verts[drop].normal[2] * t,
        ];
        verts[keep].normal = norm(n_interp).map_or(verts[keep].normal, |(n, _)| n);
        verts[keep].uv = [
            verts[keep].uv[0] * (1.0 - t) + verts[drop].uv[0] * t,
            verts[keep].uv[1] * (1.0 - t) + verts[drop].uv[1] * t,
        ];
        verts[keep].pos = new_pos;
        verts[keep].quadric = verts[keep].quadric.add(verts[drop].quadric);
        verts[keep].boundary |= verts[drop].boundary;
        verts[keep].version += 1;
        verts[drop].alive = false;

        let drop_tris = core::mem::take(&mut verts[drop].tris);
        for ti in drop_tris {
            if !tris[ti].alive {
                continue;
            }
            for vid in &mut tris[ti].v {
                if *vid == drop {
                    *vid = keep;
                }
            }
            let [a, b, c] = tris[ti].v;
            if a == b || b == c || a == c {
                tris[ti].alive = false;
                live_tris -= 1;
            } else {
                verts[keep].tris.push(ti);
            }
        }
        verts[keep].tris.retain(|&ti| tris[ti].alive);

        // Collect unique neighbor vertices of `keep` and push refreshed edge entries.
        let mut neighbors = BTreeSet::new();
        for &ti in &verts[keep].tris {
            for &vid in &tris[ti].v {
                if vid != keep && verts[vid].alive {
                    neighbors.insert(vid);
                }
            }
        }
        for nb in neighbors {
            let (a, b) = if keep < nb { (keep, nb) } else { (nb, keep) };
            let (cost, _, _) = choose_contraction(&verts, a, b);
            heap.push(Reverse(EdgeEntry {
                cost: OrderedF64(cost),
                v0: a,
                v1: b,
                ver0: verts[a].version,
                ver1: verts[b].version,
            }));
        }
    }

    // Compact surviving vertices and triangles deterministically.
    let mut remap: Vec<Option<u32>> = vec![None; verts.len()];
    let mut out_verts = Vec::new();
    let mut out_indices = Vec::with_capacity(live_tris * 3);

    for t in &tris {
        if !t.alive {
            continue;
        }
        for &vid in &t.v {
            let idx = if let Some(existing) = remap[vid] {
                existing
            } else {
                let next = out_verts.len() as u32;
                let qv = &verts[vid];
                out_verts.push(Vertex {
                    position: Vec3::new(qv.pos[0] as f32, qv.pos[1] as f32, qv.pos[2] as f32),
                    normal: Vec3::new(
                        qv.normal[0] as f32,
                        qv.normal[1] as f32,
                        qv.normal[2] as f32,
                    ),
                    uv: [qv.uv[0] as f32, qv.uv[1] as f32],
                });
                remap[vid] = Some(next);
                next
            };
            out_indices.push(idx);
        }
    }

    MeshData::from_vertices(out_verts, out_indices)
}
