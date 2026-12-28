//! Narrowphase collision detection (including OBB-OBB SAT with face clipping
//! and capsule manifolds) and analytic physics raycasting.

use std::sync::Arc;

use tria_geometry::Aabb;
use tria_math::{Mat3, Quat, Vec3};

use crate::{
    BodyId, ColliderShape, ContactManifold, RaycastHit, RigidBody,
    mesh::{Block, Touch, TriangleMesh, thin_out},
    precision::{Wide, entry_distance},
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

/// The spherical limit of a capsule has exactly the same collision geometry
/// as a sphere. Keep the public body shape and its pose unchanged.
pub(crate) fn spherical_geometry(shape: ColliderShape) -> ColliderShape {
    match shape {
        ColliderShape::Capsule {
            radius,
            half_height: 0.0,
        } => ColliderShape::Sphere { radius },
        _ => shape,
    }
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
    match (spherical_geometry(ba.shape), spherical_geometry(bb.shape)) {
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
    match spherical_geometry(bb.shape) {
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

/// Mesh, box and rounded-shape contacts on a sphere have an analytic radial lever arm.
/// Reconstruct it without subtracting large world coordinates (which could
/// otherwise add spurious torque or weaken the response of a tiny sphere).
/// The arm changes sign for an interior or sunken sphere.
pub(crate) fn contact_arms(c: &ContactManifold, bodies: &[RigidBody]) -> (Vec3, Vec3) {
    let (a, b) = (&bodies[c.body_a.0], &bodies[c.body_b.0]);
    let mut ra = c.point - a.position;
    let mut rb = c.point - b.position;
    match (spherical_geometry(a.shape), spherical_geometry(b.shape)) {
        (
            ColliderShape::Sphere { radius: radius_a },
            ColliderShape::Sphere { radius: radius_b },
        ) => {
            // The shared midpoint of the two radial witnesses is on the
            // center line. Recover both arms locally: subtracting a rounded
            // world point can otherwise invent a normal-impulse torque.
            ra = c.normal * (radius_a - 0.5 * c.penetration);
            rb = -c.normal * (radius_b - 0.5 * c.penetration);
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Mesh(_) | ColliderShape::Box { .. }) => {
            ra = c.normal * (radius - c.penetration);
        }
        (ColliderShape::Mesh(_) | ColliderShape::Box { .. }, ColliderShape::Sphere { radius }) => {
            rb = -c.normal * (radius - c.penetration);
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Capsule { .. }) => {
            ra = c.normal * (radius - 0.5 * c.penetration);
        }
        (ColliderShape::Capsule { .. }, ColliderShape::Sphere { radius }) => {
            rb = -c.normal * (radius - 0.5 * c.penetration);
        }
        _ => {}
    }
    (ra, rb)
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
    let base = Wide::from(pa);
    rounded_axes_contact(
        [a, b],
        base,
        [Wide::from(Vec3::ZERO), Wide::from(pb) - base],
        [ra, rb],
        Wide::from(Vec3::Y),
    )
}

// The f32 plane projection may lose an overlap or create one during
// tangential translation. Only override an opposite legacy predicate
// when both the represented unit-normal convention and geometric
// radius cutoff have the same proven side. Retain ambiguous cases.
fn sphere_plane_disagreement(
    center: Vec3,
    normal: Vec3,
    offset: f32,
    radius: f32,
    legacy: f32,
) -> Option<f64> {
    if !(center.is_finite()
        && normal.is_finite()
        && offset.is_finite()
        && radius.is_finite()
        && radius > 0.0
        && legacy.is_finite())
    {
        return None;
    }
    // Every product of two represented finite f32 values is exact in
    // f64. The subsequent sums/differences may still lose precision.
    let p = center.to_array().map(f64::from);
    let n = normal.to_array().map(f64::from);
    let terms = [p[0] * n[0], p[1] * n[1], p[2] * n[2]];
    let offset = f64::from(offset);
    let r = f64::from(radius);
    let projected = terms[0] + terms[1] + terms[2] - offset;
    if !projected.is_finite() || (projected < r) == (legacy < radius) {
        return None;
    }
    // The plane contract supplies a unit normal, rounded to f32.
    // An authored nonunit normal lies outside this narrow correction.
    // Include its residual length error in the cutoff uncertainty so
    // a rounding-only difference near exact tangency cannot flip it.
    let length_error = (Wide(n).length() - 1.0).abs();
    if !length_error.is_finite() || length_error > 8.0 * f64::from(f32::EPSILON) {
        return None;
    }
    let scale = terms.into_iter().map(f64::abs).sum::<f64>() + offset.abs() + r;
    let uncertainty = 16.0 * f64::EPSILON * scale + r * length_error;
    ((projected - r).abs() > uncertainty).then_some(projected)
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
    if let Some(projected) = sphere_plane_disagreement(pa, normal, offset, radius, dist) {
        let r = f64::from(radius);
        if projected >= r {
            return None;
        }
        let penetration = (r - projected) as f32;
        let point = (Wide::from(pa) - Wide::from(normal) * projected).narrow();
        return (penetration > 0.0 && penetration.is_finite() && point.is_finite()).then_some(
            ContactManifold {
                body_a: a,
                body_b: b,
                normal: -normal,
                penetration,
                point,
            },
        );
    }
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

/// A contact of a rounded shape's centerline witness and a local box.
/// For an external witness the exact separation selects the finite feature;
/// for an interior witness the normal points opposite the exit direction,
/// and the point is on the nearest *actual* face in that exit direction.
fn rounded_box_feature(
    center: Wide,
    closest: Wide,
    half: Wide,
    radius: f64,
) -> Option<(Wide, f64, Wide)> {
    let diff = closest - center;
    let distance = diff.length();
    if distance > radius {
        return None;
    }
    if distance > 0.0 {
        return Some((diff / distance, radius - distance, closest));
    }
    let depth = half - Wide(center.0.map(f64::abs));
    let axis = (0..3).min_by(|&i, &j| depth.0[i].total_cmp(&depth.0[j]))?;
    let mut outward = [0.0; 3];
    outward[axis] = if center.0[axis] >= 0.0 { 1.0 } else { -1.0 };
    let outward = Wide(outward);
    let face_dist = depth.0[axis].max(0.0);
    Some((-outward, radius + face_dist, center + outward * face_dist))
}

fn sphere_obb(
    a: BodyId,
    sphere_pos: Vec3,
    radius: f32,
    b: BodyId,
    box_body: &RigidBody,
    half: Vec3,
) -> Option<ContactManifold> {
    if !(sphere_pos.is_finite()
        && box_body.position.is_finite()
        && half.is_finite()
        && half.x > 0.0
        && half.y > 0.0
        && half.z > 0.0
        && radius.is_finite()
        && radius > 0.0)
    {
        return None;
    }
    let basis = Mat3::from_quat(box_body.rotation).ok()?;
    let axes = [basis.col(0), basis.col(1), basis.col(2)].map(Wide::from);
    // Widen before subtracting and retain the local closest feature. A
    // rounded world-space closest point can otherwise move the feature by
    // more than the radius of a tiny sphere, or alter its normal completely.
    let relative = Wide::from(sphere_pos) - Wide::from(box_body.position);
    let center = Wide(axes.map(|axis| axis.dot(relative)));
    let half = Wide::from(half);
    let closest = Wide(core::array::from_fn(|i| {
        center.0[i].clamp(-half.0[i], half.0[i])
    }));
    let (normal, penetration, point) =
        rounded_box_feature(center, closest, half, f64::from(radius))?;
    let world = |v: Wide| axes[0] * v.0[0] + axes[1] * v.0[1] + axes[2] * v.0[2];
    let point = (Wide::from(box_body.position) + world(point)).narrow();
    let penetration = penetration as f32;
    if !(point.is_finite() && penetration.is_finite()) {
        return None;
    }
    Some(ContactManifold {
        body_a: a,
        body_b: b,
        normal: world(normal).unit()?.narrow(),
        penetration,
        point,
    })
}

fn capsule_axis(body: &RigidBody) -> Option<Wide> {
    Wide::from(body.rotation.rotate_vec3(Vec3::Y)?).unit()
}

/// Select a direction perpendicular to a nondegenerate centerline when the
/// closest points coincide. Sliding along a long, overlapping capsule axis
/// cannot resolve its radial penetration.
fn radial_axis(axis: Wide) -> Wide {
    let reference = if axis.0[0].abs() < 0.7 {
        Vec3::X
    } else {
        Vec3::Y
    };
    axis.cross(Wide::from(reference))
        .unit()
        .unwrap_or(Wide::from(Vec3::Z))
}

/// Rounded-segment witness contact in a shared relative frame. Only narrow the
/// final world point; rounding each endpoint first loses local geometry at
/// large translations.
fn rounded_axes_contact(
    ids: [BodyId; 2],
    base: Wide,
    points: [Wide; 2],
    radii: [f32; 2],
    coincident_normal: Wide,
) -> Option<ContactManifold> {
    if !base.finite()
        || !points.iter().all(|p| p.finite())
        || !radii.iter().all(|r| r.is_finite() && *r > 0.0)
    {
        return None;
    }
    let [ra, rb] = radii.map(f64::from);
    let delta = points[1] - points[0];
    let distance = delta.length();
    let penetration = ra + rb - distance;
    if penetration <= 0.0 {
        return None;
    }
    let normal = delta.unit().unwrap_or(coincident_normal);
    let point = (base + points[0] + normal * (ra - 0.5 * penetration)).narrow();
    let penetration = penetration as f32;
    if !(point.is_finite() && penetration.is_finite()) {
        return None;
    }
    Some(ContactManifold {
        body_a: ids[0],
        body_b: ids[1],
        normal: normal.narrow(),
        penetration,
        point,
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
    if !half_height.is_finite() || half_height < 0.0 {
        return None;
    }
    let axis = capsule_axis(cap_body)?;
    let base = Wide::from(cap_body.position);
    let relative = Wide::from(sphere_pos) - base;
    let h = f64::from(half_height);
    let closest = axis * relative.dot(axis).clamp(-h, h);
    let fallback = if h == 0.0 {
        Wide::from(Vec3::Y)
    } else {
        radial_axis(axis)
    };
    rounded_axes_contact(
        [a, b],
        base,
        [closest, relative],
        [radius, sphere_radius],
        fallback,
    )
}

/// Exact finite-segment closest candidates in relative coordinates: include
/// each endpoint's projection onto the other segment and the unconstrained
/// interior line-pair minimum when both parameters are in range. The
/// cross-product denominator avoids catastrophic cancellation of
/// |a|²|b|²-(a·b)² for nearly parallel segments.
fn closest_wide_segments(
    a0: Wide,
    a1: Wide,
    b0: Wide,
    b1: Wide,
    exactly_parallel: bool,
) -> (Wide, Wide) {
    let (d, e) = (a1 - a0, b1 - b0);
    let (dd, ee) = (d.dot(d), e.dot(e));
    let cross = d.cross(e);
    let denominator = cross.dot(cross);
    let project = |p: Wide, start: Wide, along: Wide, length_sq: f64| {
        if length_sq > 0.0 {
            start + along * ((p - start).dot(along) / length_sq).clamp(0.0, 1.0)
        } else {
            start
        }
    };
    // Parallel segments can share a whole interval of equally close points.
    // Use its midpoint rather than an arbitrary extremity that would apply
    // a normal impulse at a long lever arm for symmetric side-by-side contact.
    if (exactly_parallel || denominator == 0.0) && dd > 0.0 && ee > 0.0 {
        let (s0, s1) = ((b0 - a0).dot(d) / dd, (b1 - a0).dot(d) / dd);
        let lo = s0.min(s1).max(0.0);
        let hi = s0.max(s1).min(1.0);
        if lo <= hi {
            let pa = a0 + d * ((lo + hi) * 0.5);
            return (pa, project(pa, b0, e, ee));
        }
    }
    let mut best = (a0, project(a0, b0, e, ee));
    let mut best_sq = (best.1 - best.0).dot(best.1 - best.0);
    let mut consider = |p: Wide, q: Wide| {
        let diff = q - p;
        let distance_sq = diff.dot(diff);
        if distance_sq < best_sq {
            best = (p, q);
            best_sq = distance_sq;
        }
    };
    // Include the exact interior minimum, including finite-segment
    // boundaries. Endpoint cases below are also needed when this pair lies
    // outside either segment or the lines are parallel.
    if denominator > 0.0 {
        let r = a0 - b0;
        let s = e.cross(r).dot(cross) / denominator;
        let t = d.cross(r).dot(cross) / denominator;
        if (0.0..=1.0).contains(&s) && (0.0..=1.0).contains(&t) {
            consider(a0 + d * s, b0 + e * t);
        }
    }
    consider(a1, project(a1, b0, e, ee));
    for p in [b0, b1] {
        consider(project(p, a0, d, dd), p);
    }
    best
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
    if !ha.is_finite() || !hb.is_finite() || ha < 0.0 || hb < 0.0 {
        return None;
    }
    let base = Wide::from(ba.position);
    let relative = Wide::from(bb.position) - base;
    let u = capsule_axis(ba)?;
    let v = capsule_axis(bb)?;
    let (pa, pb) = (u * f64::from(ha), v * f64::from(hb));
    let axis_cross = u.cross(v);
    // Evaluate exact parallelism on the axes, before endpoint construction
    // can add roundoff from relative positions and unequal lengths.
    let exactly_parallel = axis_cross.dot(axis_cross) == 0.0;
    let (c1, c2) = closest_wide_segments(-pa, pa, relative - pb, relative + pb, exactly_parallel);
    let fallback = if ha > 0.0 && hb > 0.0 {
        axis_cross.unit().unwrap_or_else(|| radial_axis(u))
    } else if ha > 0.0 {
        radial_axis(u)
    } else if hb > 0.0 {
        radial_axis(v)
    } else {
        Wide::from(Vec3::Y)
    };
    rounded_axes_contact([a, b], base, [c1, c2], [ra, rb], fallback)
}

/// Closest points between a finite segment and a local axis-aligned box.
/// Squared clearance on each interval between the six slab crossings is a
/// convex quadratic. Evaluate its clamped stationary point and all breakpoints
/// instead of using a finite number of alternating projections.
fn closest_segment_box(p0: Wide, p1: Wide, half: Wide) -> (Wide, Wide) {
    let delta = p1 - p0;
    let mut breaks = [0.0; 8];
    breaks[1] = 1.0;
    let mut count = 2;
    for i in 0..3 {
        if delta.0[i] != 0.0 {
            for side in [-half.0[i], half.0[i]] {
                let t = (side - p0.0[i]) / delta.0[i];
                if t > 0.0 && t < 1.0 {
                    breaks[count] = t;
                    count += 1;
                }
            }
        }
    }
    let breaks = &mut breaks[..count];
    breaks.sort_unstable_by(f64::total_cmp);
    let witness = |t: f64| {
        let segment = p0 + delta * t;
        let on_box = Wide(core::array::from_fn(|i| {
            segment.0[i].clamp(-half.0[i], half.0[i])
        }));
        let diff = on_box - segment;
        (segment, on_box, diff.dot(diff))
    };
    let mut best = (f64::INFINITY, 0.0, p0, p0);
    let mut consider = |t: f64| {
        let (segment, on_box, distance_sq) = witness(t);
        // For a segment that intersects the box, prefer an interior witness
        // rather than an entry point on a slab. The subsequent response is a
        // representative nearest-face contact, not a deep-overlap MTV.
        let interior = half
            .0
            .into_iter()
            .zip(segment.0)
            .map(|(h, x)| h - x.abs())
            .fold(f64::INFINITY, f64::min);
        if distance_sq < best.0 || (distance_sq == 0.0 && best.0 == 0.0 && interior > best.1) {
            best = (distance_sq, interior, segment, on_box);
        }
        distance_sq
    };
    for &t in breaks.iter() {
        consider(t);
    }
    let mut flat = (f64::INFINITY, 0.0_f64, 0.0_f64);
    for interval in breaks.windows(2) {
        let (lo, hi) = (interval[0], interval[1]);
        if lo == hi {
            continue;
        }
        let mid = (lo + hi) * 0.5;
        let at = p0 + delta * mid;
        let (mut a, mut b) = (0.0, 0.0);
        for i in 0..3 {
            let edge = if at.0[i] < -half.0[i] {
                -half.0[i]
            } else if at.0[i] > half.0[i] {
                half.0[i]
            } else {
                continue;
            };
            a += delta.0[i] * delta.0[i];
            b += delta.0[i] * (p0.0[i] - edge);
        }
        if a > 0.0 {
            consider((-b / a).clamp(lo, hi));
        } else {
            let distance_sq = consider(mid);
            // A zero quadratic coefficient means that the exterior
            // coordinates are constant on this interval. Retain its exact
            // positive-clearance minimum, not an angle/distance tolerance.
            if a == 0.0 && distance_sq > 0.0 && distance_sq.is_finite() {
                if distance_sq < flat.0 {
                    flat = (distance_sq, lo, hi);
                } else if distance_sq == flat.0 {
                    // Equal minimizing intervals of this convex distance
                    // form a connected interval, including slab breakpoints.
                    flat.1 = flat.1.min(lo);
                    flat.2 = flat.2.max(hi);
                }
            }
        }
    }
    // Only a flat interval at the actual nonzero global minimum replaces
    // the legacy witness. Its midpoint is a representative contact that
    // does not pick an arbitrary end of the same capsule on axial reversal.
    // Unique minima and the zero-clearance/deep-overlap heuristic are
    // unchanged. Recheck the represented distance before using the point.
    if flat.0 == best.0 && best.0 > 0.0 && flat.1 < flat.2 {
        let (segment, on_box, distance_sq) = witness((flat.1 + flat.2) * 0.5);
        if distance_sq == best.0 {
            return (segment, on_box);
        }
    }
    (best.2, best.3)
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
    if !(cap_body.position.is_finite()
        && box_body.position.is_finite()
        && half.is_finite()
        && half.x > 0.0
        && half.y > 0.0
        && half.z > 0.0
        && radius.is_finite()
        && radius > 0.0
        && half_height.is_finite()
        && half_height >= 0.0)
    {
        return None;
    }
    let basis = Mat3::from_quat(box_body.rotation).ok()?;
    let axes = [basis.col(0), basis.col(1), basis.col(2)].map(Wide::from);
    let local = |v: Wide| Wide(axes.map(|axis| axis.dot(v)));
    let world = |v: Wide| axes[0] * v.0[0] + axes[1] * v.0[1] + axes[2] * v.0[2];
    // Widen before subtraction and construct the segment in box-local
    // coordinates; subtracting rounded world-space endpoints can lose a
    // small contact in a translated scene.
    let center = local(Wide::from(cap_body.position) - Wide::from(box_body.position));
    let up = Wide::from(cap_body.rotation.rotate_vec3(Vec3::Y)?).unit()?;
    let reach = local(up) * f64::from(half_height);
    let h = Wide::from(half);
    let (segment, on_box) = closest_segment_box(center - reach, center + reach, h);
    // If the axis intersects the box, this remains a representative
    // nearest-face contact, not a whole-capsule deep-overlap MTV.
    let (normal, penetration, point) = rounded_box_feature(segment, on_box, h, f64::from(radius))?;
    Some(ContactManifold {
        body_a: a,
        body_b: b,
        normal: world(normal).unit()?.narrow(),
        penetration: penetration as f32,
        point: (Wide::from(box_body.position) + world(point)).narrow(),
    })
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

/// A skipped near-parallel edge direction may still separate the boxes.
/// Prove separation only; never promote it to a contact response axis.
/// The same finite direction must separate both the represented f32-axis
/// support geometry and the normalized represented-quaternion geometry.
/// Otherwise preserve the existing near-parallel skip.
fn skipped_cross_separates(
    ba: &RigidBody,
    bb: &RigidBody,
    ha: Vec3,
    hb: Vec3,
    axes_a: &[Vec3; 3],
    axes_b: &[Vec3; 3],
    (ea, eb): (usize, usize),
) -> bool {
    let half_a = Wide::from(ha);
    let half_b = Wide::from(hb);
    let delta = Wide::from(bb.position) - Wide::from(ba.position);
    if !(delta.finite()
        && half_a.finite()
        && half_b.finite()
        && half_a.0.iter().chain(&half_b.0).all(|&h| h > 0.0))
    {
        return false;
    }
    let a = (*axes_a).map(Wide::from);
    let b = (*axes_b).map(Wide::from);
    let Some(axis) = a[ea].cross(b[eb]).unit() else {
        return false;
    };
    // Any finite direction proves separation if the support intervals are
    // disjoint. Use relative represented centers, and reject only a gap
    // comfortably greater than the rounding scale of these f64 projections.
    let scale = delta.0.iter().map(|x| x.abs()).sum::<f64>()
        + half_a.0.iter().chain(&half_b.0).sum::<f64>();
    let margin = 512.0 * f64::EPSILON * scale;
    let distance = delta.dot(axis).abs();
    let radius = |axes: [Wide; 3], half: Wide| {
        axes.iter()
            .zip(half.0)
            .map(|(u, h)| h * u.dot(axis).abs())
            .sum::<f64>()
    };
    let separates = |a: [Wide; 3], b: [Wide; 3]| {
        let support = radius(a, half_a) + radius(b, half_b);
        distance.is_finite()
            && support.is_finite()
            && margin.is_finite()
            && distance - support > margin
    };
    if !separates(a, b) {
        return false;
    }
    // Only a positive first proof pays for the independently normalized
    // quaternion axes. A disagreement or invalid rotation is inconclusive.
    let [ax, ay, az] = [Vec3::X, Vec3::Y, Vec3::Z].map(|v| Wide::from(v).rotate(ba.rotation));
    let [bx, by, bz] = [Vec3::X, Vec3::Y, Vec3::Z].map(|v| Wide::from(v).rotate(bb.rotation));
    let (Some(ax), Some(ay), Some(az), Some(bx), Some(by), Some(bz)) = (ax, ay, az, bx, by, bz)
    else {
        return false;
    };
    separates([ax, ay, az], [bx, by, bz])
}

#[derive(Clone, Copy)]
enum SatAxisKind {
    FaceA(usize),
    FaceB(usize),
    EdgeEdge(usize, usize),
}

/// Pick a spatially distributed four-vertex subset only for finite,
/// equal-positive-depth flat face contacts. The clipped polygon is cyclic
/// and has at most eight corners. Unequal depths, small manifolds and
/// questionable represented geometry keep the old depth-priority path.
///
/// For a convex polygon, maximizing projected quadrilateral area retains
/// broad support rather than four consecutive points on one side. Relative
/// f64 coordinates avoid world-offset cancellation; an exact area tie
/// retains the first combination in the original cyclic index order.
fn flat_face_support_subset(
    clipped: &[(f32, ContactManifold)],
    normal: Vec3,
) -> Option<[usize; 4]> {
    let n = clipped.len();
    if !(5..=8).contains(&n) {
        return None;
    }
    let depth = clipped[0].0;
    if !(depth.is_finite() && depth > 0.0 && clipped.iter().all(|&(d, _)| d == depth)) {
        return None;
    }

    let axis = Wide::from(normal);
    let axis_length = axis.length();
    if !(axis.finite() && axis_length.is_finite() && axis_length > 0.0) {
        return None;
    }
    let origin = Wide::from(clipped[0].1.point);
    let mut relative = [Wide([0.0; 3]); 8];
    let mut extent = 0.0_f64;
    for (dst, (_, contact)) in relative.iter_mut().zip(clipped) {
        *dst = Wide::from(contact.point) - origin;
        if !dst.finite() {
            return None;
        }
        extent = extent.max(dst.length());
    }
    let points = &relative[..n];
    if !(extent.is_finite() && extent > 0.0) {
        return None;
    }
    // Equal represented depths are necessary, not sufficient for a safe
    // reduction. Keep a conservative local coplanarity guard, allowing
    // ordinary f32 contact point/normal rounding (not world-scale error).
    let plane_tolerance = 16.0 * f64::from(f32::EPSILON) * extent * axis_length;
    if points.iter().any(|p| p.dot(axis).abs() > plane_tolerance) {
        return None;
    }

    // The order came from convex face clipping. Require a strictly convex
    // projected polygon before using its cyclic index order; duplicate,
    // collinear or uncertain points retain legacy selection.
    let winding = (points[1] - points[0])
        .cross(points[2] - points[0])
        .dot(axis);
    if !winding.is_finite() || winding == 0.0 {
        return None;
    }
    for (i, &start) in points.iter().enumerate() {
        let j = (i + 1) % n;
        let edge = points[j] - start;
        for (k, &point) in points.iter().enumerate() {
            if k == i || k == j {
                continue;
            }
            let side = edge.cross(point - start).dot(axis);
            if !side.is_finite()
                || side == 0.0
                || side.is_sign_positive() != winding.is_sign_positive()
            {
                return None;
            }
        }
    }

    // The cyclic order also fixes the quadrilateral triangulation and the
    // response ordering of the selected contacts. At most C(8,4)=70
    // combinations, only on the exceptional tied face path, no allocation.
    let mut best = None;
    let mut largest = 0.0;
    for i in 0..n - 3 {
        for j in i + 1..n - 2 {
            for k in j + 1..n - 1 {
                for l in k + 1..n {
                    let a = points[j] - points[i];
                    let b = points[k] - points[i];
                    let c = points[l] - points[i];
                    let area = (a.cross(b) + b.cross(c)).dot(axis).abs();
                    if area.is_finite() && area > largest {
                        largest = area;
                        best = Some([i, j, k, l]);
                    }
                }
            }
        }
    }
    best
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
            // Exactly zero represented directions keep the old fast path.
            // A nonzero near-parallel edge direction can only reject a
            // separated pair; overlapping pairs keep the old axis ranking.
            if raw != Vec3::ZERO
                && let SatAxisKind::EdgeEdge(ea, eb) = kind
                && skipped_cross_separates(ba, bb, ha, hb, &axes_a, &axes_b, (ea, eb))
            {
                return false;
            }
            return true;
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
                if let Some(indices) = flat_face_support_subset(&clipped, best_axis) {
                    out.extend(indices.map(|i| clipped[i].1));
                } else {
                    for (_, m) in clipped.into_iter().take(4) {
                        out.push(m);
                    }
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
    origin: Wide,
    dir: Wide,
    raw_dir: Wide,
    max_dist: f64,
) -> Option<(f64, RaycastHit)> {
    let hit = match body.shape {
        ColliderShape::Sphere { radius } => ray_sphere(origin, dir, body.position, radius)
            .or_else(|| certified_sphere_tangent(origin, raw_dir, body.position, radius)),
        ColliderShape::Plane { normal, offset } => ray_plane(origin, dir, normal, offset),
        ColliderShape::Box { half_extents } => ray_obb(origin, dir, body, half_extents),
        ColliderShape::Capsule {
            radius,
            half_height,
        } => ray_capsule(origin, dir, body, radius, half_height).or_else(|| {
            // A zero-height capsule is the same spherical solid. Preserve
            // the existing capsule result and orientation validation.
            if half_height == 0.0 && capsule_axis(body).is_some() {
                certified_sphere_tangent(origin, raw_dir, body.position, radius)
            } else {
                None
            }
        }),
        ColliderShape::Mesh(id) => {
            let back = unturned(body);
            let start = (origin - Wide::from(body.position)).rotate(back)?;
            let along = dir.rotate(back)?;
            let (distance, normal) = meshes.get(id.0)?.raycast_precise(start, along, max_dist)?;
            Some((distance, Wide::from(normal).rotate(body.rotation)?.narrow()))
        }
    }?;
    // A rounded squared radius test can erase a positive represented
    // origin residual. Only revisit a zero entry from a spherical solid:
    // the existing exact point-overlap predicate keeps true inside and
    // boundary entries, including the capsule's orientation/fallback.
    let hit = if hit.0 == 0.0
        && let ColliderShape::Sphere { radius } = spherical_geometry(body.shape)
        && !crate::primitive_overlap::overlaps(body, origin, 0.0)
    {
        if max_dist == 0.0 {
            return None;
        }
        recover_spherical_ray_entry(origin, dir, raw_dir, body.position, radius)?
    } else {
        hit
    };
    if !hit.0.is_finite() || hit.0 < 0.0 || hit.0 > max_dist {
        return None;
    }
    // Reconstruct the point before rounding the public distance. For long
    // rays the surface point can remain representable even when the f32
    // distance has fewer significant bits than the shape's radius.
    let point = (origin + dir * hit.0).narrow();
    point.is_finite().then_some((
        hit.0,
        RaycastHit {
            body: id,
            distance: hit.0 as f32,
            point,
            normal: hit.1.try_normalize()?,
        },
    ))
}

// A normalized f64 ray can round an exact tangent's squared clearance
// slightly above r². Retain every existing hit. For a missing sphere ray
// only, certify exact tangency on the original represented direction and
// relative coordinates, using error-free sum/product checks. If any part
// of the proof is inexact, keep the old miss rather than clamp a negative
// discriminant (which could admit a genuine near miss). This is a bounded
// ray-only certificate, not an exhaustive predicate or a CCD change.
fn certified_sphere_tangent(
    origin: Wide,
    raw_dir: Wide,
    center: Vec3,
    radius: f32,
) -> Option<(f64, Vec3)> {
    if !(origin.finite()
        && raw_dir.finite()
        && center.is_finite()
        && radius.is_finite()
        && radius > 0.0)
    {
        return None;
    }
    // TwoSum: a zero residual proves the represented sum is exact.
    let add = |a: f64, b: f64| {
        let hi = a + b;
        let vb = hi - a;
        let lo = (a - (hi - vb)) + (b - vb);
        (hi.is_finite() && lo == 0.0).then_some(hi)
    };
    // A product of up to four finite f32-scale represented values,
    // or their exact sums/differences here, is within the f64 exponent
    // range; a zero FMA residual certifies the rounded product.
    let mul = |a: f64, b: f64| {
        let hi = a * b;
        (hi.is_finite() && a.mul_add(b, -hi) == 0.0).then_some(hi)
    };
    let dot =
        |a: [f64; 3], b: [f64; 3]| add(add(mul(a[0], b[0])?, mul(a[1], b[1])?)?, mul(a[2], b[2])?);
    let [cx, cy, cz] = center.to_array().map(f64::from);
    let o = [
        add(origin.0[0], -cx)?,
        add(origin.0[1], -cy)?,
        add(origin.0[2], -cz)?,
    ];
    let d = raw_dir.0;
    let a = dot(d, d)?;
    let b = dot(o, d)?;
    if a <= 0.0 || b >= 0.0 {
        return None;
    }
    let cross = [
        add(mul(o[1], d[2])?, -mul(o[2], d[1])?)?,
        add(mul(o[2], d[0])?, -mul(o[0], d[2])?)?,
        add(mul(o[0], d[1])?, -mul(o[1], d[0])?)?,
    ];
    let r = f64::from(radius);
    if dot(cross, cross)? != mul(mul(r, r)?, a)? {
        return None;
    }
    // Prove an exact representable world distance, not an approximate
    // normalized ray parameter, so the existing maximum-distance and
    // nearest-hit comparisons remain strict even at the tangent.
    let length = a.sqrt();
    if mul(length, length)? != a {
        return None;
    }
    let distance = -b / length;
    let parameter = -b / a;
    if mul(distance, length)? != -b || mul(parameter, a)? != -b {
        return None;
    }
    let radial = Wide([
        add(o[0], mul(d[0], parameter)?)?,
        add(o[1], mul(d[1], parameter)?)?,
        add(o[2], mul(d[2], parameter)?)?,
    ]);
    Some((distance, radial.unit()?.narrow()))
}

// A fixed error-free expansion, ordered from low to high significance.
// In this ray-only path every coefficient term is an exact promoted
// finite f32 product (including powers of two). The discriminant uses
// TwoProduct residuals: even its smallest possible nonzero product is
// a multiple of 2^-596, and its largest is well below f64 overflow.
fn ray_expansion<const N: usize>(terms: [f64; N]) -> [f64; N] {
    let mut expansion = [0.0; N];
    for (i, mut value) in terms.into_iter().enumerate() {
        for component in &mut expansion[..i] {
            let sum = value + *component;
            let virtual_component = sum - value;
            *component = (value - (sum - virtual_component)) + (*component - virtual_component);
            value = sum;
        }
        expansion[i] = value;
    }
    expansion
}

// The highest nonzero component is the exact sign. Keep that sign
// when estimating a magnitude for the ordinary widened root calculation.
fn ray_expansion_value(expansion: &[f64]) -> Option<f64> {
    let leading = expansion
        .iter()
        .rev()
        .copied()
        .find(|&v| v != 0.0)
        .unwrap_or(0.0);
    if leading == 0.0 {
        return Some(0.0);
    }
    let value = expansion.iter().sum::<f64>();
    (value.is_finite() && value != 0.0 && value.signum() == leading.signum()).then_some(value)
}

// The only caller previously returned zero for a sphere/zero-height
// capsule, but the represented origin is outside. Use the original
// promoted origin, center and raw direction, not a rounded offset or a
// normalized direction, to certify approach and discriminant signs.
// This does not replace ordinary ray admission, solver CCD or the
// existing exact-tangent certificate.
fn recover_spherical_ray_entry(
    origin: Wide,
    dir: Wide,
    raw_dir: Wide,
    center: Vec3,
    radius: f32,
) -> Option<(f64, Vec3)> {
    let [x, y, z] = origin.0;
    let [cx, cy, cz] = center.to_array().map(f64::from);
    let [dx, dy, dz] = raw_dir.0;
    let r = f64::from(radius);
    let a = ray_expansion([dx * dx, dy * dy, dz * dz]);
    let b = ray_expansion([x * dx, -(cx * dx), y * dy, -(cy * dy), z * dz, -(cz * dz)]);
    let c = ray_expansion([
        x * x,
        cx * cx,
        -2.0 * (x * cx),
        y * y,
        cy * cy,
        -2.0 * (y * cy),
        z * z,
        cz * cz,
        -2.0 * (z * cz),
        -(r * r),
    ]);
    let aa = ray_expansion_value(&a)?;
    let bb = ray_expansion_value(&b)?;
    let cc = ray_expansion_value(&c)?;
    if !(aa > 0.0 && bb < 0.0 && cc > 0.0) {
        return None;
    }

    // Exact b² - a*c from coefficient expansions. Do not make a
    // negative discriminant into contact by tolerance or clamping.
    let mut terms = [0.0; 2 * (6 * 6 + 3 * 10)];
    let mut next = 0;
    let mut product = |lhs: f64, rhs: f64| {
        let hi = lhs * rhs;
        terms[next] = lhs.mul_add(rhs, -hi);
        terms[next + 1] = hi;
        next += 2;
    };
    for &lhs in &b {
        for &rhs in &b {
            product(lhs, rhs);
        }
    }
    for &lhs in &a {
        for &rhs in &c {
            product(-lhs, rhs);
        }
    }
    let discriminant = ray_expansion_value(&ray_expansion(terms))?;
    if discriminant < 0.0 {
        return None;
    }
    if discriminant == 0.0 {
        // The existing tangent path requires exact representable distance.
        return certified_sphere_tangent(origin, raw_dir, center, radius)
            .filter(|(distance, _)| *distance > 0.0);
    }

    // Stable reciprocal first root, converted from the raw ray parameter
    // to world distance. Positive internal distances stay positive even
    // if the separately rounded public f32 point or distance loses bits.
    let distance = cc / (-bb + discriminant.sqrt()) * aa.sqrt();
    if !(distance.is_finite() && distance > 0.0) {
        return None;
    }
    let normal = (origin - Wide::from(center) + dir * distance)
        .unit()?
        .narrow();
    Some((distance, normal))
}

fn ray_sphere(origin: Wide, dir: Wide, center: Vec3, radius: f32) -> Option<(f64, Vec3)> {
    let offset = origin - Wide::from(center);
    let t = entry_distance(offset, dir, f64::from(radius))?;
    let normal = (offset + dir * t).unit().map_or(Vec3::Y, Wide::narrow);
    Some((t, normal))
}

fn ray_plane(origin: Wide, dir: Wide, normal: Vec3, offset: f32) -> Option<(f64, Vec3)> {
    let n = Wide::from(normal);
    let denom = n.dot(dir);
    if denom == 0.0 || !denom.is_finite() || !offset.is_finite() {
        return None;
    }
    let t = (f64::from(offset) - n.dot(origin)) / denom;
    if t < 0.0 || !t.is_finite() {
        return None;
    }
    Some((t, if denom < 0.0 { normal } else { -normal }))
}

fn ray_obb(origin: Wide, dir: Wide, body: &RigidBody, half: Vec3) -> Option<(f64, Vec3)> {
    if !(body.position.is_finite()
        && half.is_finite()
        && half.x > 0.0
        && half.y > 0.0
        && half.z > 0.0)
    {
        return None;
    }
    let axes = Mat3::from_quat(body.rotation).ok()?;
    let axes = [axes.col(0), axes.col(1), axes.col(2)];
    let rel = origin - Wide::from(body.position);
    let o = axes.map(|a| rel.dot(Wide::from(a)));
    let d = axes.map(|a| dir.dot(Wide::from(a)));
    let h = half.to_array().map(f64::from);

    let mut t_min = 0.0_f64;
    let mut t_max = f64::INFINITY;
    // When the origin is inside, choose the nearest face as a representative
    // outward direction. This also gives a consistent normal at distance zero.
    let nearest = (0..3).min_by(|&a, &b| (h[a] - o[a].abs()).total_cmp(&(h[b] - o[b].abs())))?;
    let mut hit_normal = axes[nearest] * if o[nearest] >= 0.0 { 1.0 } else { -1.0 };

    for i in 0..3 {
        if d[i] == 0.0 {
            if o[i] < -h[i] || o[i] > h[i] {
                return None;
            }
        } else {
            let mut t1 = (-h[i] - o[i]) / d[i];
            let mut t2 = (h[i] - o[i]) / d[i];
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
    Some((t_min, hit_normal))
}

fn ray_capsule(
    origin: Wide,
    dir: Wide,
    body: &RigidBody,
    radius: f32,
    half_height: f32,
) -> Option<(f64, Vec3)> {
    let r = f64::from(radius);
    let half = f64::from(half_height);
    if !(body.position.is_finite() && r > 0.0 && r.is_finite() && half >= 0.0 && half.is_finite()) {
        return None;
    }
    let up = capsule_axis(body)?;
    let rel = origin - Wide::from(body.position);
    let radial = |p: Wide| p - up * p.dot(up);
    let from_axis = rel - up * rel.dot(up).clamp(-half, half);
    if from_axis.dot(from_axis) <= r * r {
        let fallback = if up.0[0].abs() < 0.8 {
            Vec3::X
        } else {
            Vec3::Z
        };
        let normal = from_axis
            .unit()
            .or_else(|| radial(Wide::from(fallback)).unit())?;
        return Some((0.0, normal.narrow()));
    }

    let mut best: Option<(f64, Wide)> = None;
    let mut consider = |t: f64, normal: Wide| {
        if let Some(normal) = normal.unit()
            && best.is_none_or(|(bt, _)| t < bt)
        {
            best = Some((t, normal));
        }
    };
    // Cylinder and hemispheres are restricted to their respective axial
    // ranges; a cap's interior hemisphere is not an exterior hit.
    if let Some(t) = entry_distance(radial(rel), radial(dir), r) {
        let hit = rel + dir * t;
        if hit.dot(up).abs() <= half {
            consider(t, radial(hit));
        }
    }
    for sign in [-1.0, 1.0] {
        let offset = rel - up * (sign * half);
        if let Some(t) = entry_distance(offset, dir, r) {
            let normal = offset + dir * t;
            // Roundoff can put an exact seam root on either hemisphere's rim.
            if normal.dot(up) * sign >= -64.0 * f64::EPSILON * (rel.length() + t + r) {
                consider(t, normal);
            }
        }
    }
    best.map(|(t, n)| (t, n.narrow()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn certified_tangent_rejects_non_tangent_inexact_and_backward_rays() {
        let dir = Wide::from(Vec3::new(12.0, -5.0, 0.0));
        let origin = Wide::from(Vec3::new(-19.0, 22.0, 0.0));
        assert_eq!(
            certified_sphere_tangent(origin, dir, Vec3::ZERO, 13.0),
            Some((26.0, Vec3::new(5.0 / 13.0, 12.0 / 13.0, 0.0)))
        );
        assert!(certified_sphere_tangent(origin, -dir, Vec3::ZERO, 13.0).is_none());
        for y in [
            f32::from_bits(22.0_f32.to_bits() - 1),
            f32::from_bits(22.0_f32.to_bits() + 1),
        ] {
            assert!(
                certified_sphere_tangent(
                    Wide::from(Vec3::new(-19.0, y, 0.0)),
                    dir,
                    Vec3::ZERO,
                    13.0
                )
                .is_none()
            );
        }
        // Relative subtraction loses a finite unit at a large translation.
        // Do not certify a tangent using a rounded relative coordinate.
        let huge = 2.0_f32.powi(56);
        assert!(
            certified_sphere_tangent(
                Wide::from(Vec3::new(-huge, 13.0, 0.0)),
                Wide::from(Vec3::X),
                Vec3::X,
                13.0
            )
            .is_none()
        );
        // True tangency but irrational world distance: deliberately no
        // fallback when the strict representable cutoff cannot be certified.
        assert!(
            certified_sphere_tangent(
                Wide::from(Vec3::new(-1.0, -1.0, 1.0)),
                Wide::from(Vec3::new(1.0, 1.0, 0.0)),
                Vec3::ZERO,
                1.0
            )
            .is_none()
        );
    }

    fn octagonal_face_contacts(
        normal: Vec3,
        point: impl Fn(f32, f32) -> Vec3,
    ) -> Vec<(f32, ContactManifold)> {
        [
            (-0.5, -1.0),
            (-1.0, -0.5),
            (-1.0, 0.5),
            (-0.5, 1.0),
            (0.5, 1.0),
            (1.0, 0.5),
            (1.0, -0.5),
            (0.5, -1.0),
        ]
        .map(|(x, z)| {
            let depth = 0.25;
            (
                depth,
                ContactManifold {
                    body_a: BodyId(0),
                    body_b: BodyId(1),
                    normal,
                    penetration: depth,
                    point: point(x, z),
                },
            )
        })
        .to_vec()
    }

    #[test]
    fn flat_face_support_subset_maximizes_area_and_keeps_cyclic_ties() {
        // This exact binary octagon has two maximum-area alternating
        // quadrilaterals. Keep the earliest cyclic index combination.
        // Exercise both windings, a translated origin and an oblique plane.
        for origin in [Vec3::ZERO, Vec3::new(8192.0, -4096.0, 16384.0)] {
            for oblique in [false, true] {
                let normal = if oblique {
                    Vec3::new(1.0, 1.0, 0.0).try_normalize().unwrap()
                } else {
                    Vec3::Y
                };
                let mut points = octagonal_face_contacts(normal, |x, z| {
                    origin + Vec3::new(x, if oblique { -x } else { 0.0 }, z)
                });
                for reverse in [false, true] {
                    if reverse {
                        points.reverse();
                    }
                    for axis in [normal, -normal] {
                        let picked = flat_face_support_subset(&points, axis).unwrap();
                        assert_eq!(picked, [0, 2, 4, 6]);
                        let centered = picked
                            .into_iter()
                            .fold(Vec3::ZERO, |sum, i| sum + (points[i].1.point - origin));
                        assert_eq!(centered, Vec3::ZERO);
                    }
                }
            }
        }
    }

    #[test]
    fn flat_face_support_subset_preserves_unequal_depth_small_and_untrusted_geometry() {
        let original = octagonal_face_contacts(Vec3::Y, |x, z| Vec3::new(x, 0.0, z));
        // Four points, unequal depths, and zero-depth ties always keep old
        // priority. The caller's original sorting/selection is untouched.
        assert_eq!(flat_face_support_subset(&original[..4], Vec3::Y), None);
        let mut unequal = original.clone();
        unequal[0].0 = 0.5;
        unequal[0].1.penetration = 0.5;
        assert_eq!(flat_face_support_subset(&unequal, Vec3::Y), None);
        let mut zero = original.clone();
        for (depth, contact) in &mut zero {
            *depth = 0.0;
            contact.penetration = 0.0;
        }
        assert_eq!(flat_face_support_subset(&zero, Vec3::Y), None);

        let mut duplicate = original.clone();
        duplicate[1].1.point = duplicate[0].1.point;
        assert_eq!(flat_face_support_subset(&duplicate, Vec3::Y), None);
        let mut unordered = original.clone();
        unordered.swap(1, 5);
        assert_eq!(flat_face_support_subset(&unordered, Vec3::Y), None);
        let mut out_of_plane = original.clone();
        out_of_plane[1].1.point.y = 0.125;
        assert_eq!(flat_face_support_subset(&out_of_plane, Vec3::Y), None);
        let mut invalid = original.clone();
        invalid[1].1.point.x = f32::NAN;
        assert_eq!(flat_face_support_subset(&invalid, Vec3::Y), None);
        assert_eq!(flat_face_support_subset(&original, Vec3::ZERO), None);
        let mut oversized = original.clone();
        oversized.push(original[0]);
        assert_eq!(flat_face_support_subset(&oversized, Vec3::Y), None);
    }

    #[test]
    fn spherical_plane_disagreements_use_only_proven_wide_predicates() {
        let n = f32::from_bits(0x3f35_04f3);
        let normal = Vec3::new(n, n, 0.0);
        let radius = 0.125;
        for (delta, offset, overlaps) in [
            (51.0 / 64.0, 897.0 / 2048.0, false),
            (59.0 / 32.0, 2415.0 / 2048.0, true),
        ] {
            let projected = f64::from(delta) * f64::from(n) - f64::from(offset);
            for t in [0.0, 32768.0, -32768.0] {
                let center = Vec3::new(t, -t + delta, 0.0);
                let legacy = center.dot(normal) - offset;
                let precise = sphere_plane_disagreement(center, normal, offset, radius, legacy);
                assert_eq!(precise, (t != 0.0).then_some(projected));
                let contact = sphere_plane(BodyId(0), center, radius, BodyId(1), normal, offset);
                assert_eq!(contact.is_some(), overlaps);
                if let Some(c) = contact {
                    if t == 0.0 {
                        // The old retained contact must be unchanged.
                        assert_eq!(c.penetration.to_bits(), (radius - legacy).to_bits());
                        assert_eq!(c.point, center - normal * legacy);
                    } else {
                        assert_eq!(c.penetration, (f64::from(radius) - projected) as f32);
                        assert_eq!(
                            c.point,
                            (Wide::from(center) - Wide::from(normal) * projected).narrow()
                        );
                    }
                    assert_eq!(c.normal, -normal);
                }
            }
        }
    }

    #[test]
    fn spherical_plane_disagreement_keeps_ambiguous_and_invalid_cases() {
        let n = f32::from_bits(0x3f35_04f3);
        let normal = Vec3::new(n, n, 0.0);
        let radius = 0.125;
        // The widened unnormalized projection lies just inside, but
        // the represented plane's geometric cutoff lies outside.
        let center = Vec3::new(
            f32::from_bits(0x3e35_042a),
            f32::from_bits(0x3649_539c),
            0.0,
        );
        let legacy = center.dot(normal);
        let wide_n = Wide::from(normal);
        let projected = Wide::from(center).dot(wide_n);
        assert_eq!(legacy, radius);
        assert!(projected < f64::from(radius));
        assert!(projected >= f64::from(radius) * wide_n.length());
        assert!(sphere_plane_disagreement(center, normal, 0.0, radius, legacy).is_none());

        // A small apparent discrepancy after very large cancelling
        // products is within the conservative f64 accumulation bound.
        let h = 2.0_f32.powi(56);
        let center = Vec3::new(h, -h, 51.0 / 64.0);
        let large_n = Vec3::new(0.5, 0.5, n);
        let offset = center.dot(large_n) - radius;
        let legacy = center.dot(large_n) - offset;
        assert_eq!(legacy, radius);
        assert!(
            Wide::from(center).dot(Wide::from(large_n)) - f64::from(offset) < f64::from(radius)
        );
        assert!(sphere_plane_disagreement(center, large_n, offset, radius, legacy).is_none());

        // This same finite disagreement with an authored nonunit normal
        // is outside the supported unit-normal contract.
        let center = Vec3::new(32768.0, -32768.0 + 59.0 / 32.0, 0.0);
        let nonunit = normal * 2.0;
        let offset = 2.0 * (2415.0 / 2048.0) + radius;
        let legacy = center.dot(nonunit) - offset;
        assert!(legacy > radius);
        assert!(
            Wide::from(center).dot(Wide::from(nonunit)) - f64::from(offset) < f64::from(radius)
        );
        assert!(sphere_plane_disagreement(center, nonunit, offset, radius, legacy).is_none());

        for (p, n, offset, r, legacy) in [
            (Vec3::splat(f32::NAN), normal, 0.0, radius, 0.0),
            (center, Vec3::splat(f32::INFINITY), 0.0, radius, 0.0),
            (center, normal, f32::NAN, radius, 0.0),
            (center, normal, 0.0, 0.0, 0.0),
            (center, normal, 0.0, f32::INFINITY, 0.0),
            (center, normal, 0.0, radius, f32::NAN),
        ] {
            assert!(sphere_plane_disagreement(p, n, offset, r, legacy).is_none());
        }
    }

    #[test]
    fn external_flat_box_witness_centers_full_clipped_and_two_slab_intervals() {
        // Exact binary geometry. Only the exterior coordinates are constant;
        // the minimizing interval can be clipped by one or two other slabs.
        let cases = [
            (
                [1.25, -1.0, 0.0],
                [1.25, 1.0, 0.0],
                [1.0, 2.0, 1.0],
                [1.25, 0.0, 0.0],
                [1.0, 0.0, 0.0],
            ),
            (
                [1.25, -0.75, 0.0],
                [1.25, 1.25, 0.0],
                [1.0, 0.5, 1.0],
                [1.25, 0.0, 0.0],
                [1.0, 0.0, 0.0],
            ),
            (
                [1.25, -2.0, -0.5],
                [1.25, 2.0, 1.5],
                [1.0, 0.75, 0.75],
                [1.25, -0.125, 0.4375],
                [1.0, -0.125, 0.4375],
            ),
            (
                [1.25, -0.75, 1.125],
                [1.25, 1.25, 1.125],
                [1.0, 0.5, 1.0],
                [1.25, 0.0, 1.125],
                [1.0, 0.0, 1.0],
            ),
        ];
        for scale in [2.0_f64.powi(-24), 1.0, 2.0_f64.powi(24)] {
            let scaled = |v| Wide(v) * scale;
            for (p, q, half, expected_segment, expected_box) in cases {
                let (p, q, half) = (scaled(p), scaled(q), scaled(half));
                for (a, b) in [(p, q), (q, p)] {
                    let (segment, on_box) = closest_segment_box(a, b, half);
                    assert_eq!(segment.0, scaled(expected_segment).0);
                    assert_eq!(on_box.0, scaled(expected_box).0);
                }
            }
        }
    }

    #[test]
    fn external_box_witness_preserves_nonflat_unique_minima() {
        let half = Wide([1.0; 3]);
        // A very small but nonzero exterior slope must not be treated
        // as parallel by an epsilon. The nearer endpoint is unique.
        let p = Wide([1.25, -0.5, 0.0]);
        let q = Wide([1.25 + 2.0_f64.powi(-30), 0.5, 0.0]);
        for (a, b) in [(p, q), (q, p)] {
            let (segment, on_box) = closest_segment_box(a, b, half);
            assert_eq!(segment.0, p.0);
            assert_eq!(on_box.0, [1.0, -0.5, 0.0]);
        }
        // Strictly convex distance to an exterior box edge has a
        // unique interior stationary point, not a flat interval.
        let p = Wide([1.125, 0.0, 1.375]);
        let q = Wide([1.375, 0.0, 1.125]);
        for (a, b) in [(p, q), (q, p)] {
            let (segment, on_box) = closest_segment_box(a, b, half);
            assert_eq!(segment.0, [1.25, 0.0, 1.25]);
            assert_eq!(on_box.0, [1.0, 0.0, 1.0]);
        }
    }

    #[test]
    fn box_witness_preserves_zero_clearance_and_degenerate_segment() {
        let half = Wide([0.5, 2.0, 0.5]);
        let p = Wide([0.125, -1.0, 0.0]);
        let q = Wide([0.125, 1.0, 0.0]);
        // Equal interior scores retain the original first endpoint.
        for (a, b) in [(p, q), (q, p)] {
            let (segment, on_box) = closest_segment_box(a, b, half);
            assert_eq!(segment.0, a.0);
            assert_eq!(on_box.0, a.0);
        }
        // Entry/exit points yield to the old more-interior witness.
        let half = Wide([1.0; 3]);
        for (a, b) in [
            (Wide([-2.0, 0.0, 0.0]), Wide([2.0, 0.0, 0.0])),
            (Wide([2.0, 0.0, 0.0]), Wide([-2.0, 0.0, 0.0])),
        ] {
            let (segment, on_box) = closest_segment_box(a, b, half);
            assert_eq!(segment.0, [0.0; 3]);
            assert_eq!(on_box.0, [0.0; 3]);
        }
        for (p, expected) in [
            (Wide([1.25, 0.5, 0.25]), [1.0, 0.5, 0.25]),
            (Wide([0.125, 0.25, 0.5]), [0.125, 0.25, 0.5]),
        ] {
            let (segment, on_box) = closest_segment_box(p, p, half);
            assert_eq!(segment.0, p.0);
            assert_eq!(on_box.0, expected);
        }
    }

    // The extra SAT path is separation-only even when its edge directions
    // are very close. Cover represented scales and translations without
    // introducing a tolerance tied to the world origin.
    #[test]
    fn skipped_cross_proves_near_parallel_separation_without_rejecting_touch() {
        for scale in [0.125, 1., 8.] {
            let half = Vec3::new(1., 0.01, 0.01) * scale;
            for origin in [Vec3::ZERO, Vec3::new(-2., 3., 4.) * scale] {
                let a = RigidBody::static_box(origin, half);
                let aa = body_axes(&a);
                let mut b = RigidBody::static_box(origin, half);
                b.rotation = Quat::new(1., 0., -0.00028, 0.00028);
                let bb = body_axes(&b);
                let raw = aa[0].cross(bb[0]);
                assert!(raw != Vec3::ZERO && raw.length_squared() < 1e-6);
                b.position = origin + Vec3::new(0., -0.02025, 0.02025) * scale;
                assert!(skipped_cross_separates(
                    &a,
                    &b,
                    half,
                    half,
                    &aa,
                    &bb,
                    (0, 0)
                ));
                assert!(skipped_cross_separates(
                    &b,
                    &a,
                    half,
                    half,
                    &bb,
                    &aa,
                    (0, 0)
                ));
                b.position = origin + Vec3::new(0., -0.01975, 0.01975) * scale;
                assert!(!skipped_cross_separates(
                    &a,
                    &b,
                    half,
                    half,
                    &aa,
                    &bb,
                    (0, 0)
                ));
            }
            // Exactly touching in the relative represented input (avoid
            // translation rounding in this deliberately zero-gap control).
            let a = RigidBody::static_box(Vec3::ZERO, half);
            let mut b = RigidBody::static_box(Vec3::new(0., -0.02, 0.02) * scale, half);
            b.rotation = Quat::new(1., 0., -0.00028, 0.00028);
            let aa = body_axes(&a);
            let bb = body_axes(&b);
            assert!(!skipped_cross_separates(
                &a,
                &b,
                half,
                half,
                &aa,
                &bb,
                (0, 0)
            ));
            b.rotation = Quat::IDENTITY;
            assert!(!skipped_cross_separates(
                &a,
                &b,
                half,
                half,
                &aa,
                &aa,
                (0, 0)
            ));
        }
    }

    #[test]
    fn skipped_cross_requires_both_support_proofs_and_finite_geometry() {
        let half = Vec3::new(1., 0.01, 0.01);
        let a = RigidBody::static_box(Vec3::ZERO, half);
        let mut b = RigidBody::static_box(Vec3::new(0., -0.02025, 0.02025), half);
        b.rotation = Quat::new(1., 0., -0.00028, 0.00028);
        let aa = body_axes(&a);
        let bb = body_axes(&b);
        assert!(skipped_cross_separates(
            &a,
            &b,
            half,
            half,
            &aa,
            &bb,
            (0, 0)
        ));
        // A deliberately inconsistent represented-axis witness cannot
        // reject geometry whose normalized quaternion support overlaps this
        // candidate interval. The second proof is not optional.
        b.rotation = Quat::new(1., 0., 0.00128, 0.00128);
        assert!(!skipped_cross_separates(
            &a,
            &b,
            half,
            half,
            &aa,
            &bb,
            (0, 0)
        ));
        b.rotation = Quat::new(f32::NAN, 0., 0., 0.);
        assert!(!skipped_cross_separates(
            &a,
            &b,
            half,
            half,
            &aa,
            &bb,
            (0, 0)
        ));
        b.rotation = Quat::new(1., 0., -0.00028, 0.00028);
        let invalid = Vec3::new(1., f32::NAN, 0.01);
        assert!(!skipped_cross_separates(
            &a,
            &b,
            invalid,
            half,
            &aa,
            &bb,
            (0, 0)
        ));
    }
}
