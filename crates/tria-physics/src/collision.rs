//! Narrowphase collision detection (including OBB-OBB SAT with face clipping
//! and capsule manifolds) and analytic physics raycasting.

use std::sync::Arc;

use tria_geometry::Aabb;
use tria_math::{Mat3, Quat, Vec3};

use crate::{
    BodyId, ColliderShape, ContactManifold, RaycastHit, RigidBody,
    mesh::{Block, Touch, TriangleMesh, thin_out},
};

/// Computes the 3 orthonormal world axes of a rigid body.
pub(crate) fn body_axes(body: &RigidBody) -> [Vec3; 3] {
    let m = Mat3::from_quat(body.rotation).unwrap_or(Mat3::IDENTITY);
    [m.col(0), m.col(1), m.col(2)]
}

/// Computes the capsule world-space segment endpoints `(a, b)` along local `+Y`.
pub(crate) fn capsule_segment(body: &RigidBody, half_height: f32) -> (Vec3, Vec3) {
    let up = body.rotation.rotate_vec3(Vec3::Y).unwrap_or(Vec3::Y);
    let offset = up * half_height.max(0.0);
    (body.position - offset, body.position + offset)
}

/// Collects all narrowphase contact points between `(a, ba)` and `(b, bb)`.
///
/// Every emitted manifold has `body_a = a`, `body_b = b`, and `normal` pointing
/// from `a` toward `b`.
pub(crate) fn collide_pair(
    a: BodyId,
    ba: &RigidBody,
    b: BodyId,
    bb: &RigidBody,
    meshes: &[Arc<TriangleMesh>],
    out: &mut Vec<ContactManifold>,
) {
    let start = out.len();
    match (ba.shape, bb.shape) {
        (ColliderShape::Sphere { radius: ra }, ColliderShape::Sphere { radius: rb }) => {
            if let Some(m) = sphere_sphere(a, ba.position, ra, b, bb.position, rb) {
                out.push(m);
            }
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Plane { normal, offset }) => {
            if let Some(m) = sphere_plane(a, ba.position, radius, b, normal, offset) {
                out.push(m);
            }
        }
        (ColliderShape::Plane { .. }, ColliderShape::Sphere { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (ColliderShape::Box { half_extents }, ColliderShape::Plane { normal, offset }) => {
            obb_plane(a, ba, half_extents, b, normal, offset, out);
        }
        (ColliderShape::Plane { .. }, ColliderShape::Box { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (
            ColliderShape::Capsule {
                radius,
                half_height,
            },
            ColliderShape::Plane { normal, offset },
        ) => {
            capsule_plane(a, ba, radius, half_height, b, normal, offset, out);
        }
        (ColliderShape::Plane { .. }, ColliderShape::Capsule { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Box { half_extents }) => {
            if let Some(m) = sphere_obb(a, ba.position, radius, b, bb, half_extents) {
                out.push(m);
            }
        }
        (ColliderShape::Box { .. }, ColliderShape::Sphere { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (ColliderShape::Box { half_extents: ha }, ColliderShape::Box { half_extents: hb }) => {
            obb_obb_sat(a, ba, ha, b, bb, hb, out);
        }
        (
            ColliderShape::Capsule {
                radius,
                half_height,
            },
            ColliderShape::Sphere { radius: sr },
        ) => {
            if let Some(m) = capsule_sphere(a, ba, radius, half_height, b, bb.position, sr) {
                out.push(m);
            }
        }
        (ColliderShape::Sphere { .. }, ColliderShape::Capsule { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (
            ColliderShape::Capsule {
                radius: ra,
                half_height: ha,
            },
            ColliderShape::Capsule {
                radius: rb,
                half_height: hb,
            },
        ) => {
            if let Some(m) = capsule_capsule(a, ba, ra, ha, b, bb, rb, hb) {
                out.push(m);
            }
        }
        (
            ColliderShape::Capsule {
                radius,
                half_height,
            },
            ColliderShape::Box { half_extents },
        ) => {
            if let Some(m) = capsule_obb(a, ba, radius, half_height, b, bb, half_extents) {
                out.push(m);
            }
        }
        (ColliderShape::Box { .. }, ColliderShape::Capsule { .. }) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
        (ColliderShape::Plane { .. }, ColliderShape::Plane { .. }) => {}
        (ColliderShape::Mesh(_), ColliderShape::Mesh(_) | ColliderShape::Plane { .. })
        | (ColliderShape::Plane { .. }, ColliderShape::Mesh(_)) => {}
        (ColliderShape::Mesh(id), _) => {
            if let Some(mesh) = meshes.get(id.0) {
                mesh_contacts(a, ba, mesh, b, bb, out);
            }
        }
        (_, ColliderShape::Mesh(_)) => {
            collide_pair(b, bb, a, ba, meshes, out);
            flip_range(out, start, a, b);
        }
    }
}

/// The inverse of a body's rotation.
pub(crate) fn unturned(body: &RigidBody) -> Quat {
    let q = body.rotation;
    Quat::new(q.w, -q.x, -q.y, -q.z)
}

/// World bounds of a mesh that takes the pose of `body`.
pub(crate) fn mesh_aabb(body: &RigidBody, mesh: &TriangleMesh) -> Option<Aabb> {
    let shape = ColliderShape::Box {
        half_extents: mesh.bounds.half_extents(),
    };
    let position = body.position + body.rotation.rotate_vec3(mesh.bounds.center())?;
    let hull = RigidBody {
        position,
        shape,
        ..*body
    };
    hull.world_aabb()
}

fn mesh_contacts(
    a: BodyId,
    ba: &RigidBody,
    mesh: &TriangleMesh,
    b: BodyId,
    bb: &RigidBody,
    out: &mut Vec<ContactManifold>,
) {
    let back = unturned(ba);
    let turn = |v: Vec3| back.rotate_vec3(v).unwrap_or(v);
    let local = |p: Vec3| turn(p - ba.position);
    let mut touches = Vec::new();
    match bb.shape {
        ColliderShape::Sphere { radius } => mesh.ball(local(bb.position), radius, &mut touches),
        ColliderShape::Capsule {
            radius,
            half_height,
        } => {
            let (p, q) = capsule_segment(bb, half_height);
            mesh.capsule(local(p), local(q), radius, &mut touches);
        }
        ColliderShape::Box { half_extents } => {
            let block = Block {
                center: local(bb.position),
                axes: body_axes(bb).map(turn),
                half: half_extents.to_array(),
            };
            mesh.block(&block, &mut touches);
        }
        ColliderShape::Plane { .. } | ColliderShape::Mesh(_) => {}
    }
    thin_out(&mut touches);
    let forth = |v: Vec3| ba.rotation.rotate_vec3(v).unwrap_or(v);
    out.extend(touches.iter().map(|t: &Touch| ContactManifold {
        body_a: a,
        body_b: b,
        normal: forth(t.normal),
        penetration: t.depth,
        point: ba.position + forth(t.point),
    }));
}

fn flip_range(out: &mut [ContactManifold], start: usize, a: BodyId, b: BodyId) {
    for m in &mut out[start..] {
        m.body_a = a;
        m.body_b = b;
        m.normal = -m.normal;
    }
}

fn sphere_sphere(
    a: BodyId,
    pa: Vec3,
    ra: f32,
    b: BodyId,
    pb: Vec3,
    rb: f32,
) -> Option<ContactManifold> {
    let delta = pb - pa;
    let dist_sq = delta.length_squared();
    let min_d = ra + rb;
    if dist_sq < min_d * min_d {
        let dist = dist_sq.sqrt();
        let normal = delta.try_normalize().unwrap_or(Vec3::Y);
        Some(ContactManifold {
            body_a: a,
            body_b: b,
            normal,
            penetration: min_d - dist,
            point: pa + normal * (ra - 0.5 * (min_d - dist)),
        })
    } else {
        None
    }
}

fn sphere_plane(
    a: BodyId,
    pa: Vec3,
    radius: f32,
    b: BodyId,
    normal: Vec3,
    offset: f32,
) -> Option<ContactManifold> {
    let dist = pa.dot(normal) - offset;
    if dist < radius {
        Some(ContactManifold {
            body_a: a,
            body_b: b,
            normal: -normal,
            penetration: radius - dist,
            point: pa - normal * dist,
        })
    } else {
        None
    }
}

fn obb_plane(
    a: BodyId,
    ba: &RigidBody,
    half: Vec3,
    b: BodyId,
    normal: Vec3,
    offset: f32,
    out: &mut Vec<ContactManifold>,
) {
    let axes = body_axes(ba);
    let mut contacts = Vec::with_capacity(8);
    for sx in [-1.0_f32, 1.0] {
        for sy in [-1.0_f32, 1.0] {
            for sz in [-1.0_f32, 1.0] {
                let corner = ba.position
                    + axes[0] * (half.x * sx)
                    + axes[1] * (half.y * sy)
                    + axes[2] * (half.z * sz);
                let dist = corner.dot(normal) - offset;
                if dist < 0.0 {
                    contacts.push((
                        -dist,
                        ContactManifold {
                            body_a: a,
                            body_b: b,
                            normal: -normal,
                            penetration: -dist,
                            point: corner - normal * dist,
                        },
                    ));
                }
            }
        }
    }
    // Keep up to 8 corners in deterministic depth-descending order.
    contacts.sort_by(|x, y| y.0.total_cmp(&x.0));
    for (_, m) in contacts {
        out.push(m);
    }
}

#[allow(clippy::too_many_arguments)]
fn capsule_plane(
    a: BodyId,
    ba: &RigidBody,
    radius: f32,
    half_height: f32,
    b: BodyId,
    normal: Vec3,
    offset: f32,
    out: &mut Vec<ContactManifold>,
) {
    let (p0, p1) = capsule_segment(ba, half_height);
    for end in [p0, p1] {
        let dist = end.dot(normal) - offset;
        if dist < radius {
            out.push(ContactManifold {
                body_a: a,
                body_b: b,
                normal: -normal,
                penetration: radius - dist,
                point: end - normal * dist,
            });
        }
    }
}

fn closest_point_on_obb(point: Vec3, center: Vec3, axes: &[Vec3; 3], half: Vec3) -> (Vec3, Vec3) {
    let rel = point - center;
    let hx = half.x;
    let hy = half.y;
    let hz = half.z;
    let local = Vec3::new(rel.dot(axes[0]), rel.dot(axes[1]), rel.dot(axes[2]));
    let clamped = Vec3::new(
        local.x.clamp(-hx, hx),
        local.y.clamp(-hy, hy),
        local.z.clamp(-hz, hz),
    );
    let world = center + axes[0] * clamped.x + axes[1] * clamped.y + axes[2] * clamped.z;
    (world, local)
}

fn sphere_obb(
    a: BodyId,
    sphere_pos: Vec3,
    radius: f32,
    b: BodyId,
    box_body: &RigidBody,
    half: Vec3,
) -> Option<ContactManifold> {
    let axes = body_axes(box_body);
    let (closest, local) = closest_point_on_obb(sphere_pos, box_body.position, &axes, half);
    let diff = closest - sphere_pos;
    let dist_sq = diff.length_squared();
    if dist_sq > radius * radius {
        return None;
    }
    if dist_sq > 1e-10 {
        let dist = dist_sq.sqrt();
        let normal = diff / dist; // from sphere (a) toward box (b)
        return Some(ContactManifold {
            body_a: a,
            body_b: b,
            normal,
            penetration: radius - dist,
            point: closest,
        });
    }
    // Sphere center lies inside the box: push out along nearest face.
    let dx = half.x - local.x.abs();
    let dy = half.y - local.y.abs();
    let dz = half.z - local.z.abs();
    let (face_normal, face_dist) = if dx <= dy && dx <= dz {
        (axes[0] * if local.x >= 0.0 { -1.0 } else { 1.0 }, dx)
    } else if dy <= dz {
        (axes[1] * if local.y >= 0.0 { -1.0 } else { 1.0 }, dy)
    } else {
        (axes[2] * if local.z >= 0.0 { -1.0 } else { 1.0 }, dz)
    };
    Some(ContactManifold {
        body_a: a,
        body_b: b,
        normal: face_normal,
        penetration: radius + face_dist,
        point: sphere_pos + face_normal * face_dist,
    })
}

fn capsule_sphere(
    a: BodyId,
    cap_body: &RigidBody,
    radius: f32,
    half_height: f32,
    b: BodyId,
    sphere_pos: Vec3,
    sphere_radius: f32,
) -> Option<ContactManifold> {
    let (p0, p1) = capsule_segment(cap_body, half_height);
    let closest = closest_point_on_segment(sphere_pos, p0, p1);
    sphere_sphere(a, closest, radius, b, sphere_pos, sphere_radius)
}

fn closest_point_on_segment(p: Vec3, a: Vec3, b: Vec3) -> Vec3 {
    let ab = b - a;
    let len_sq = ab.length_squared();
    if len_sq <= 1e-12 {
        return a;
    }
    let t = ((p - a).dot(ab) / len_sq).clamp(0.0, 1.0);
    a + ab * t
}

/// Exact closest points between segments `(p1, q1)` and `(p2, q2)` (Ericson §5.1.9).
fn closest_points_segments(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3) -> (Vec3, Vec3) {
    let d1 = q1 - p1;
    let d2 = q2 - p2;
    let r = p1 - p2;
    let a = d1.dot(d1);
    let e = d2.dot(d2);
    let f = d2.dot(r);
    let eps = 1e-12_f32;

    let (s, t) = if a <= eps && e <= eps {
        (0.0, 0.0)
    } else if a <= eps {
        (0.0, (f / e).clamp(0.0, 1.0))
    } else {
        let c = d1.dot(r);
        if e <= eps {
            ((-c / a).clamp(0.0, 1.0), 0.0)
        } else {
            let b = d1.dot(d2);
            let denom = a * e - b * b;
            let mut s = if denom != 0.0 {
                ((b * f - c * e) / denom).clamp(0.0, 1.0)
            } else {
                0.0
            };
            let mut t = (b * s + f) / e;
            if t < 0.0 {
                t = 0.0;
                s = (-c / a).clamp(0.0, 1.0);
            } else if t > 1.0 {
                t = 1.0;
                s = ((b - c) / a).clamp(0.0, 1.0);
            }
            (s, t)
        }
    };
    (p1 + d1 * s, p2 + d2 * t)
}

#[allow(clippy::too_many_arguments)]
fn capsule_capsule(
    a: BodyId,
    ba: &RigidBody,
    ra: f32,
    ha: f32,
    b: BodyId,
    bb: &RigidBody,
    rb: f32,
    hb: f32,
) -> Option<ContactManifold> {
    let (p1, q1) = capsule_segment(ba, ha);
    let (p2, q2) = capsule_segment(bb, hb);
    let (c1, c2) = closest_points_segments(p1, q1, p2, q2);
    sphere_sphere(a, c1, ra, b, c2, rb)
}

fn capsule_obb(
    a: BodyId,
    cap_body: &RigidBody,
    radius: f32,
    half_height: f32,
    b: BodyId,
    box_body: &RigidBody,
    half: Vec3,
) -> Option<ContactManifold> {
    let (p0, p1) = capsule_segment(cap_body, half_height);
    let axes = body_axes(box_body);
    let mut best_seg = p0;
    let mut best_dist_sq = f32::INFINITY;

    for seed in [p0, (p0 + p1) * 0.5, p1] {
        let mut s = seed;
        for _ in 0..4 {
            let (bp, _) = closest_point_on_obb(s, box_body.position, &axes, half);
            s = closest_point_on_segment(bp, p0, p1);
        }
        let (bp, _) = closest_point_on_obb(s, box_body.position, &axes, half);
        let d2 = (bp - s).length_squared();
        if d2 < best_dist_sq {
            best_dist_sq = d2;
            best_seg = s;
        }
    }
    sphere_obb(a, best_seg, radius, b, box_body, half)
}

fn support_obb(center: Vec3, axes: &[Vec3; 3], half: Vec3, dir: Vec3) -> Vec3 {
    let h = [half.x, half.y, half.z];
    let mut p = center;
    for i in 0..3 {
        let sign = if dir.dot(axes[i]) >= 0.0 { 1.0 } else { -1.0 };
        p += axes[i] * (h[i] * sign);
    }
    p
}

/// Projects box half-extents onto a unit axis.
fn obb_radius_on_axis(axes: &[Vec3; 3], half: Vec3, axis: Vec3) -> f32 {
    half.x * axes[0].dot(axis).abs()
        + half.y * axes[1].dot(axis).abs()
        + half.z * axes[2].dot(axis).abs()
}

/// Sutherland-Hodgman polygon clipping against a single plane `dot(normal, p) <= offset`.
fn clip_polygon_plane(poly: &[Vec3], normal: Vec3, offset: f32) -> Vec<Vec3> {
    if poly.is_empty() {
        return Vec::new();
    }
    let mut out = Vec::with_capacity(poly.len() + 1);
    let mut prev = poly[poly.len() - 1];
    let mut prev_dist = prev.dot(normal) - offset;
    for &curr in poly {
        let curr_dist = curr.dot(normal) - offset;
        let prev_in = prev_dist <= 1e-5;
        let curr_in = curr_dist <= 1e-5;
        if curr_in != prev_in {
            let denom = prev_dist - curr_dist;
            if denom.abs() > 1e-9 {
                let t = (prev_dist / denom).clamp(0.0, 1.0);
                out.push(prev + (curr - prev) * t);
            }
        }
        if curr_in {
            out.push(curr);
        }
        prev = curr;
        prev_dist = curr_dist;
    }
    out
}

/// Returns the 4 vertices (CCW or consistent loop) of the box face most aligned with `dir`.
fn incident_face_quad(center: Vec3, axes: &[Vec3; 3], half: Vec3, dir: Vec3) -> [Vec3; 4] {
    let h = [half.x, half.y, half.z];
    let mut best_idx = 0;
    let mut best_abs = -1.0_f32;
    let mut best_sign = 1.0_f32;
    for (i, &axis) in axes.iter().enumerate() {
        let d = axis.dot(dir);
        if d.abs() > best_abs {
            best_abs = d.abs();
            best_idx = i;
            best_sign = if d >= 0.0 { 1.0 } else { -1.0 };
        }
    }
    let u_idx = (best_idx + 1) % 3;
    let v_idx = (best_idx + 2) % 3;
    let face_center = center + axes[best_idx] * (h[best_idx] * best_sign);
    let u = axes[u_idx] * h[u_idx];
    let v = axes[v_idx] * h[v_idx];
    [
        face_center - u - v,
        face_center + u - v,
        face_center + u + v,
        face_center - u + v,
    ]
}

/// Returns the two endpoints of the supporting edge along `axis_idx` in direction `dir`.
fn supporting_edge(
    center: Vec3,
    axes: &[Vec3; 3],
    half: Vec3,
    edge_axis: usize,
    dir: Vec3,
) -> (Vec3, Vec3) {
    let h = [half.x, half.y, half.z];
    let mut mid = center;
    for i in 0..3 {
        if i != edge_axis {
            let sign = if dir.dot(axes[i]) >= 0.0 { 1.0 } else { -1.0 };
            mid += axes[i] * (h[i] * sign);
        }
    }
    let ext = axes[edge_axis] * h[edge_axis];
    (mid - ext, mid + ext)
}

#[derive(Clone, Copy)]
enum SatAxisKind {
    FaceA(usize),
    FaceB(usize),
    EdgeEdge(usize, usize),
}

/// Full 15-axis Separating Axis Theorem (SAT) OBB-OBB narrowphase with
/// Sutherland-Hodgman face clipping for stable flat-face resting and stacking.
fn obb_obb_sat(
    a: BodyId,
    ba: &RigidBody,
    ha: Vec3,
    b: BodyId,
    bb: &RigidBody,
    hb: Vec3,
    out: &mut Vec<ContactManifold>,
) {
    let axes_a = body_axes(ba);
    let axes_b = body_axes(bb);
    let delta = bb.position - ba.position;

    let mut min_overlap = f32::INFINITY;
    let mut best_axis = Vec3::Y;
    let mut best_kind = SatAxisKind::FaceA(0);

    let test_axis = |raw: Vec3,
                     bias: f32,
                     kind: SatAxisKind,
                     min_overlap: &mut f32,
                     best_axis: &mut Vec3,
                     best_kind: &mut SatAxisKind|
     -> bool {
        let len_sq = raw.length_squared();
        if len_sq < 1e-6 {
            return true; // Near-parallel cross-product axis; ignore.
        }
        let mut axis = raw / len_sq.sqrt();
        if axis.dot(delta) < 0.0 {
            axis = -axis;
        }
        let ra = obb_radius_on_axis(&axes_a, ha, axis);
        let rb = obb_radius_on_axis(&axes_b, hb, axis);
        let dist = delta.dot(axis).abs();
        let overlap = ra + rb - dist;
        if overlap <= 0.0 {
            return false; // Separating axis found.
        }
        // Favor face normals slightly over edge-edge axes to stabilize box stacks.
        if overlap * bias < *min_overlap {
            *min_overlap = overlap;
            *best_axis = axis;
            *best_kind = kind;
        }
        true
    };

    for (i, &axis) in axes_a.iter().enumerate() {
        if !test_axis(
            axis,
            1.0,
            SatAxisKind::FaceA(i),
            &mut min_overlap,
            &mut best_axis,
            &mut best_kind,
        ) {
            return;
        }
    }
    for (j, &axis) in axes_b.iter().enumerate() {
        if !test_axis(
            axis,
            1.0,
            SatAxisKind::FaceB(j),
            &mut min_overlap,
            &mut best_axis,
            &mut best_kind,
        ) {
            return;
        }
    }
    for (i, &aa) in axes_a.iter().enumerate() {
        for (j, &ab) in axes_b.iter().enumerate() {
            let cross = aa.cross(ab);
            if !test_axis(
                cross,
                1.05,
                SatAxisKind::EdgeEdge(i, j),
                &mut min_overlap,
                &mut best_axis,
                &mut best_kind,
            ) {
                return;
            }
        }
    }

    // Contact generation.
    match best_kind {
        SatAxisKind::EdgeEdge(ea, eb) => {
            let (a0, a1) = supporting_edge(ba.position, &axes_a, ha, ea, best_axis);
            let (b0, b1) = supporting_edge(bb.position, &axes_b, hb, eb, -best_axis);
            let (ca, cb) = closest_points_segments(a0, a1, b0, b1);
            out.push(ContactManifold {
                body_a: a,
                body_b: b,
                normal: best_axis,
                penetration: min_overlap,
                point: (ca + cb) * 0.5,
            });
        }
        SatAxisKind::FaceA(ref_idx) | SatAxisKind::FaceB(ref_idx) => {
            let ref_is_a = matches!(best_kind, SatAxisKind::FaceA(_));
            let (ref_pos, ref_axes, ref_half, inc_pos, inc_axes, inc_half, ref_normal) = if ref_is_a
            {
                (
                    ba.position,
                    &axes_a,
                    ha,
                    bb.position,
                    &axes_b,
                    hb,
                    best_axis,
                )
            } else {
                (
                    bb.position,
                    &axes_b,
                    hb,
                    ba.position,
                    &axes_a,
                    ha,
                    -best_axis,
                )
            };
            let rh = [ref_half.x, ref_half.y, ref_half.z];
            let face_offset = ref_pos.dot(ref_normal) + rh[ref_idx];
            let mut poly = incident_face_quad(inc_pos, inc_axes, inc_half, -ref_normal).to_vec();

            // Clip incident face against the 4 side planes of the reference face.
            for side in 0..3 {
                if side == ref_idx {
                    continue;
                }
                let s_axis = ref_axes[side];
                let c_dot = ref_pos.dot(s_axis);
                poly = clip_polygon_plane(&poly, s_axis, c_dot + rh[side]);
                poly = clip_polygon_plane(&poly, -s_axis, -c_dot + rh[side]);
                if poly.is_empty() {
                    break;
                }
            }

            let mut clipped = Vec::with_capacity(poly.len());
            for v in poly {
                let pen = face_offset - v.dot(ref_normal);
                if pen >= -1e-4 {
                    clipped.push((
                        pen.max(0.0),
                        ContactManifold {
                            body_a: a,
                            body_b: b,
                            normal: best_axis,
                            penetration: pen.max(0.0),
                            point: v + ref_normal * (pen * 0.5),
                        },
                    ));
                }
            }
            if clipped.is_empty() {
                let sup = support_obb(inc_pos, inc_axes, inc_half, -ref_normal);
                out.push(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal: best_axis,
                    penetration: min_overlap,
                    point: sup,
                });
            } else {
                clipped.sort_by(|x, y| y.0.total_cmp(&x.0));
                for (_, m) in clipped.into_iter().take(4) {
                    out.push(m);
                }
            }
        }
    }
}

/// Performs an analytic raycast against a single [`RigidBody`].
pub(crate) fn raycast_body(
    id: BodyId,
    body: &RigidBody,
    meshes: &[Arc<TriangleMesh>],
    origin: Vec3,
    dir: Vec3,
    max_dist: f32,
) -> Option<RaycastHit> {
    let hit = match body.shape {
        ColliderShape::Sphere { radius } => ray_sphere(origin, dir, body.position, radius),
        ColliderShape::Plane { normal, offset } => ray_plane(origin, dir, normal, offset),
        ColliderShape::Box { half_extents } => ray_obb(origin, dir, body, half_extents),
        ColliderShape::Capsule {
            radius,
            half_height,
        } => ray_capsule(origin, dir, body, radius, half_height),
        ColliderShape::Mesh(id) => {
            let back = unturned(body);
            let start = back.rotate_vec3(origin - body.position)?;
            let (distance, normal) = meshes.get(id.0)?.raycast(start, back.rotate_vec3(dir)?)?;
            Some((distance, body.rotation.rotate_vec3(normal)?))
        }
    }?;
    (hit.0 >= 0.0 && hit.0 <= max_dist).then(|| RaycastHit {
        body: id,
        distance: hit.0,
        point: origin + dir * hit.0,
        normal: hit.1,
    })
}

fn ray_sphere(origin: Vec3, dir: Vec3, center: Vec3, radius: f32) -> Option<(f32, Vec3)> {
    let oc = origin - center;
    let b = oc.dot(dir);
    let c = oc.length_squared() - radius * radius;
    if c > 0.0 && b > 0.0 {
        return None;
    }
    let disc = b * b - c;
    if disc < 0.0 {
        return None;
    }
    let t = (-b - disc.sqrt()).max(0.0);
    let n = ((origin + dir * t) - center)
        .try_normalize()
        .unwrap_or(Vec3::Y);
    Some((t, n))
}

fn ray_plane(origin: Vec3, dir: Vec3, normal: Vec3, offset: f32) -> Option<(f32, Vec3)> {
    let denom = normal.dot(dir);
    if denom.abs() <= 1e-7 {
        return None;
    }
    let t = (offset - normal.dot(origin)) / denom;
    if t < 0.0 {
        return None;
    }
    let out_n = if denom < 0.0 { normal } else { -normal };
    Some((t, out_n))
}

fn ray_obb(origin: Vec3, dir: Vec3, body: &RigidBody, half: Vec3) -> Option<(f32, Vec3)> {
    let axes = body_axes(body);
    let rel = origin - body.position;
    let lo = Vec3::new(rel.dot(axes[0]), rel.dot(axes[1]), rel.dot(axes[2]));
    let ld = Vec3::new(dir.dot(axes[0]), dir.dot(axes[1]), dir.dot(axes[2]));
    let h = [half.x, half.y, half.z];
    let o = lo.to_array();
    let d = ld.to_array();

    let mut t_min = 0.0_f32;
    let mut t_max = f32::INFINITY;
    let mut hit_normal = Vec3::Y;

    for i in 0..3 {
        if d[i].abs() <= 1e-8 {
            if o[i] < -h[i] || o[i] > h[i] {
                return None;
            }
        } else {
            let inv = 1.0 / d[i];
            let mut t1 = (-h[i] - o[i]) * inv;
            let mut t2 = (h[i] - o[i]) * inv;
            let mut n_sign = -1.0_f32;
            if t1 > t2 {
                core::mem::swap(&mut t1, &mut t2);
                n_sign = 1.0;
            }
            if t1 > t_min {
                t_min = t1;
                hit_normal = axes[i] * n_sign;
            }
            t_max = t_max.min(t2);
            if t_min > t_max {
                return None;
            }
        }
    }
    if t_min >= 0.0 {
        Some((t_min, hit_normal))
    } else {
        None
    }
}

fn ray_capsule(
    origin: Vec3,
    dir: Vec3,
    body: &RigidBody,
    radius: f32,
    half_height: f32,
) -> Option<(f32, Vec3)> {
    let (p0, p1) = capsule_segment(body, half_height);
    let mut best: Option<(f32, Vec3)> = None;
    let mut consider = |cand: Option<(f32, Vec3)>| {
        if let Some((t, n)) = cand
            && t >= 0.0
            && best.is_none_or(|(bt, _)| t < bt)
        {
            best = Some((t, n));
        }
    };
    consider(ray_sphere(origin, dir, p0, radius));
    consider(ray_sphere(origin, dir, p1, radius));

    let up = body.rotation.rotate_vec3(Vec3::Y).unwrap_or(Vec3::Y);
    let rel = origin - body.position;
    let d_perp = dir - up * dir.dot(up);
    let r_perp = rel - up * rel.dot(up);
    let a = d_perp.dot(d_perp);
    if a > 1e-10 {
        let b = d_perp.dot(r_perp);
        let c = r_perp.dot(r_perp) - radius * radius;
        let disc = b * b - a * c;
        if disc >= 0.0 {
            let t = (-b - disc.sqrt()) / a;
            if t >= 0.0 {
                let hit = origin + dir * t;
                let y = (hit - body.position).dot(up);
                if y.abs() <= half_height {
                    let axis_pt = body.position + up * y;
                    let n = (hit - axis_pt).try_normalize().unwrap_or(up);
                    consider(Some((t, n)));
                }
            }
        }
    }
    best
}
