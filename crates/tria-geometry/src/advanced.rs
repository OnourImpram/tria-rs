//! Advanced procedural mesh generators and mesh processing utilities for Tria.rs.

use std::f32::consts::{PI, TAU};

use tria_math::{CatmullRomCurve3, CubicBezierCurve3, Vec3};

/// Any 3D parametric curve that can be sampled for tube generation.
pub trait SampleCurve3 {
    /// Evaluates a point along the curve for `t` in `[0, 1]`.
    fn sample_point(&self, t: f32) -> Vec3;
    /// Evaluates the tangent along the curve for `t` in `[0, 1]`.
    fn sample_tangent(&self, t: f32) -> Vec3;
}

impl SampleCurve3 for CatmullRomCurve3 {
    fn sample_point(&self, t: f32) -> Vec3 {
        self.point_at(t)
    }
    fn sample_tangent(&self, t: f32) -> Vec3 {
        self.tangent_at(t)
    }
}

impl SampleCurve3 for CubicBezierCurve3 {
    fn sample_point(&self, t: f32) -> Vec3 {
        self.point_at(t)
    }
    fn sample_tangent(&self, t: f32) -> Vec3 {
        self.tangent_at(t)
    }
}

use crate::{MeshData, MeshError, Vertex, primitives::grid_budget};

/// Builds a torus centered at the origin in the XZ plane.
///
/// `major_radius` is the distance from the center of the tube to the center of the torus;
/// `minor_radius` is the radius of the tube.
pub fn torus(
    major_radius: f32,
    minor_radius: f32,
    radial_segments: u32,
    tubular_segments: u32,
) -> Result<MeshData, MeshError> {
    if !major_radius.is_finite()
        || !minor_radius.is_finite()
        || major_radius <= 0.0
        || minor_radius <= 0.0
        || radial_segments < 3
        || tubular_segments < 3
    {
        return Err(MeshError::InvalidPrimitive);
    }
    grid_budget(radial_segments, tubular_segments)?;

    let mut vertices =
        Vec::with_capacity(((radial_segments + 1) * (tubular_segments + 1)) as usize);
    let mut indices = Vec::with_capacity((radial_segments * tubular_segments * 6) as usize);

    for j in 0..=radial_segments {
        let v_frac = j as f32 / radial_segments as f32;
        let v = v_frac * TAU;
        let cos_v = v.cos();
        let sin_v = v.sin();

        for i in 0..=tubular_segments {
            let u_frac = i as f32 / tubular_segments as f32;
            let u = u_frac * TAU;
            let cos_u = u.cos();
            let sin_u = u.sin();

            let r = major_radius + minor_radius * cos_v;
            let position = Vec3::new(r * cos_u, minor_radius * sin_v, r * sin_u);
            let center = Vec3::new(major_radius * cos_u, 0.0, major_radius * sin_u);
            let normal = (position - center).try_normalize().unwrap_or(Vec3::Y);
            vertices.push(Vertex {
                position,
                normal,
                uv: [u_frac, v_frac],
            });
        }
    }

    let stride = tubular_segments + 1;
    for j in 0..radial_segments {
        for i in 0..tubular_segments {
            let a = j * stride + i;
            let b = (j + 1) * stride + i;
            let c = (j + 1) * stride + (i + 1);
            let d = j * stride + (i + 1);
            indices.extend_from_slice(&[a, b, d, b, c, d]);
        }
    }

    MeshData::from_vertices(vertices, indices)
}

fn torus_knot_point(u: f32, p: f32, q: f32, radius: f32) -> Vec3 {
    let cu = (p * u).cos();
    let su = (p * u).sin();
    let qu = q * u;
    let cs = (qu).cos();
    let r = radius * (2.0 + cs) * 0.5;
    Vec3::new(r * cu, radius * qu.sin() * 0.5, r * su)
}

// A torus knot winds around the horizontal radial direction. Use it as a
// single geometric reference instead of independently switching global up
// axes near a vertical tangent. Reject an ill-conditioned represented chart.
fn torus_knot_radial_basis(u: f32, p: f32, tangent: Vec3) -> Option<(Vec3, Vec3)> {
    let radial = Vec3::new((p * u).cos(), 0.0, (p * u).sin());
    let cross = tangent.cross(radial);
    let length = cross.length();
    if !length.is_finite() || length <= 8.0 * f32::EPSILON {
        return None;
    }
    let normal = cross.try_normalize()?;
    let binormal = normal.cross(tangent).try_normalize()?;
    Some((normal, binormal))
}

fn torus_knot_phased_basis(u: f32, p: f32, tangent: Vec3, phase: [f32; 2]) -> Option<(Vec3, Vec3)> {
    let (normal, binormal) = torus_knot_radial_basis(u, p, tangent)?;
    let normal = (normal * phase[0] + binormal * phase[1]).try_normalize()?;
    let binormal = normal.cross(tangent).try_normalize()?;
    Some((normal, binormal))
}

// Anchor the new chart to the first old normal. Admit it only if every
// represented ring supports the same phase, so no knot mixes the two charts.
fn torus_knot_radial_phase(
    radius: f32,
    tube_radius: f32,
    tubular_segments: u32,
    p: f32,
    q: f32,
) -> Option<[f32; 2]> {
    // For a valid ordinary radius the center is bounded by 1.5 * radius.
    // When this conservative f32 bound is not representable, keep the old
    // path instead of changing its finite/invalid input policy.
    if !(radius * 1.5 + tube_radius).is_finite() {
        return None;
    }
    let first = torus_knot_point(0.0, p, q, radius);
    let ahead = torus_knot_point(0.001, p, q, radius);
    let tangent = (ahead - first).try_normalize().unwrap_or(Vec3::X);
    let up = if tangent.y.abs() < 0.99 {
        Vec3::Y
    } else {
        Vec3::Z
    };
    let old = tangent.cross(up).try_normalize().unwrap_or(Vec3::Z);
    let (normal, binormal) = torus_knot_radial_basis(0.0, p, tangent)?;
    let c = old.dot(normal);
    let s = old.dot(binormal);
    let length = c.hypot(s);
    if !(length > 0.0 && length.is_finite()) {
        return None;
    }
    let phase = [c / length, s / length];
    for i in 0..=tubular_segments {
        let u = (i as f32 / tubular_segments as f32) * TAU;
        let a = torus_knot_point(u, p, q, radius);
        let b = torus_knot_point(u + 0.001, p, q, radius);
        let tangent = (b - a).try_normalize().unwrap_or(Vec3::X);
        if !a.is_finite() {
            return None;
        }
        torus_knot_phased_basis(u, p, tangent, phase)?;
    }
    Some(phase)
}

/// Builds a `(p, q)` torus knot centered at the origin.
pub fn torus_knot(
    radius: f32,
    tube_radius: f32,
    tubular_segments: u32,
    radial_segments: u32,
    p: u32,
    q: u32,
) -> Result<MeshData, MeshError> {
    if !radius.is_finite()
        || !tube_radius.is_finite()
        || radius <= 0.0
        || tube_radius <= 0.0
        || tubular_segments < 8
        || radial_segments < 3
        || p == 0
        || q == 0
    {
        return Err(MeshError::InvalidPrimitive);
    }

    grid_budget(tubular_segments, radial_segments)?;

    let pf = p as f32;
    let qf = q as f32;
    let mut vertices =
        Vec::with_capacity(((tubular_segments + 1) * (radial_segments + 1)) as usize);
    let mut indices = Vec::with_capacity((tubular_segments * radial_segments * 6) as usize);

    let mut previous_up = None;
    let mut switched_chart = false;
    for i in 0..=tubular_segments {
        let u_frac = i as f32 / tubular_segments as f32;
        let u = u_frac * TAU;
        let p1 = torus_knot_point(u, pf, qf, radius);
        let p2 = torus_knot_point(u + 0.001, pf, qf, radius);
        let tangent = (p2 - p1).try_normalize().unwrap_or(Vec3::X);
        let approx_up = if tangent.y.abs() < 0.99 {
            Vec3::Y
        } else {
            Vec3::Z
        };
        switched_chart |= previous_up.is_some_and(|previous| previous != approx_up);
        previous_up = Some(approx_up);
        let normal_frame = tangent.cross(approx_up).try_normalize().unwrap_or(Vec3::Z);
        let binormal = normal_frame
            .cross(tangent)
            .try_normalize()
            .unwrap_or(Vec3::Y);

        for j in 0..=radial_segments {
            let v_frac = j as f32 / radial_segments as f32;
            let v = v_frac * TAU;
            let offset_dir = normal_frame * v.cos() + binormal * v.sin();
            let position = p1 + offset_dir * tube_radius;
            let normal = offset_dir.try_normalize().unwrap_or(Vec3::Y);
            vertices.push(Vertex {
                position,
                normal,
                uv: [u_frac * 4.0, v_frac],
            });
        }
    }

    // Keep every no-switch knot on the literal old arithmetic and work path.
    // When the old chart did switch, rewrite the existing vertex allocation
    // only after admitting a continuous basis for every ring. The UV and
    // connectivity streams do not change, and no per-ring fallback can mix
    // the charts after that admission.
    if switched_chart
        && let Some(phase) = torus_knot_radial_phase(radius, tube_radius, tubular_segments, pf, qf)
    {
        let stride = radial_segments as usize + 1;
        for i in 0..=tubular_segments {
            let u = (i as f32 / tubular_segments as f32) * TAU;
            let center = torus_knot_point(u, pf, qf, radius);
            let ahead = torus_knot_point(u + 0.001, pf, qf, radius);
            let tangent = (ahead - center).try_normalize().unwrap_or(Vec3::X);
            let (normal, binormal) = torus_knot_phased_basis(u, pf, tangent, phase)
                .ok_or(MeshError::InvalidPrimitive)?;
            for j in 0..=radial_segments {
                let v = (j as f32 / radial_segments as f32) * TAU;
                let offset = normal * v.cos() + binormal * v.sin();
                let vertex = &mut vertices[i as usize * stride + j as usize];
                vertex.position = center + offset * tube_radius;
                vertex.normal = offset.try_normalize().ok_or(MeshError::InvalidPrimitive)?;
            }
        }
    }

    let stride = radial_segments + 1;
    for i in 0..tubular_segments {
        for j in 0..radial_segments {
            let a = i * stride + j;
            let b = (i + 1) * stride + j;
            let c = (i + 1) * stride + (j + 1);
            let d = i * stride + (j + 1);
            indices.extend_from_slice(&[a, b, d, b, c, d]);
        }
    }

    MeshData::from_vertices(vertices, indices)
}

/// Builds an icosphere by subdividing a regular icosahedron `subdivisions` times (0..=5).
pub fn icosahedron(radius: f32, subdivisions: u32) -> Result<MeshData, MeshError> {
    if !radius.is_finite() || radius <= 0.0 || subdivisions > 5 {
        return Err(MeshError::InvalidPrimitive);
    }

    let phi = (1.0 + 5.0_f32.sqrt()) * 0.5;
    let base_verts = [
        Vec3::new(-1.0, phi, 0.0),
        Vec3::new(1.0, phi, 0.0),
        Vec3::new(-1.0, -phi, 0.0),
        Vec3::new(1.0, -phi, 0.0),
        Vec3::new(0.0, -1.0, phi),
        Vec3::new(0.0, 1.0, phi),
        Vec3::new(0.0, -1.0, -phi),
        Vec3::new(0.0, 1.0, -phi),
        Vec3::new(phi, 0.0, -1.0),
        Vec3::new(phi, 0.0, 1.0),
        Vec3::new(-phi, 0.0, -1.0),
        Vec3::new(-phi, 0.0, 1.0),
    ];

    let mut positions: Vec<Vec3> = base_verts
        .iter()
        .map(|v| v.try_normalize().unwrap_or(Vec3::Y))
        .collect();
    let mut tris: Vec<[u32; 3]> = vec![
        [0, 11, 5],
        [0, 5, 1],
        [0, 1, 7],
        [0, 7, 10],
        [0, 10, 11],
        [1, 5, 9],
        [5, 11, 4],
        [11, 10, 2],
        [10, 7, 6],
        [7, 1, 8],
        [3, 9, 4],
        [3, 4, 2],
        [3, 2, 6],
        [3, 6, 8],
        [3, 8, 9],
        [4, 9, 5],
        [2, 4, 11],
        [6, 2, 10],
        [8, 6, 7],
        [9, 8, 1],
    ];

    for _ in 0..subdivisions {
        let mut cache = std::collections::BTreeMap::<(u32, u32), u32>::new();
        let mut midpoint = |a: u32, b: u32, pos: &mut Vec<Vec3>| -> u32 {
            let key = if a < b { (a, b) } else { (b, a) };
            if let Some(&idx) = cache.get(&key) {
                return idx;
            }
            let mid = (pos[a as usize] + pos[b as usize])
                .try_normalize()
                .unwrap_or(Vec3::Y);
            let idx = pos.len() as u32;
            pos.push(mid);
            cache.insert(key, idx);
            idx
        };

        let mut next_tris = Vec::with_capacity(tris.len() * 4);
        for [a, b, c] in tris {
            let ab = midpoint(a, b, &mut positions);
            let bc = midpoint(b, c, &mut positions);
            let ca = midpoint(c, a, &mut positions);
            next_tris.push([a, ab, ca]);
            next_tris.push([b, bc, ab]);
            next_tris.push([c, ca, bc]);
            next_tris.push([ab, bc, ca]);
        }
        tris = next_tris;
    }

    let vertices: Vec<Vertex> = positions
        .into_iter()
        .map(|n| {
            let u = 0.5 + n.z.atan2(n.x) / TAU;
            let v = 0.5 - n.y.clamp(-1.0, 1.0).asin() / PI;
            Vertex {
                position: n * radius,
                normal: n,
                uv: [u, v],
            }
        })
        .collect();
    let indices: Vec<u32> = tris.into_iter().flatten().collect();

    MeshData::from_vertices(vertices, indices)
}

/// Builds a closed cone aligned along the Y axis centered at the origin.
pub fn cone(radius: f32, height: f32, radial_segments: u32) -> Result<MeshData, MeshError> {
    if !radius.is_finite()
        || !height.is_finite()
        || radius <= 0.0
        || height <= 0.0
        || radial_segments < 3
    {
        return Err(MeshError::InvalidPrimitive);
    }

    grid_budget(radial_segments, 2)?;

    let half_h = height * 0.5;
    let slope = radius / height;
    let mut vertices = Vec::with_capacity((radial_segments as usize + 1) * 3 + 2);
    let mut indices = Vec::with_capacity(radial_segments as usize * 6);

    // Side surface
    for i in 0..=radial_segments {
        let frac = i as f32 / radial_segments as f32;
        let theta = frac * TAU;
        let cos_t = theta.cos();
        let sin_t = theta.sin();
        let normal = Vec3::new(cos_t, slope, sin_t)
            .try_normalize()
            .unwrap_or(Vec3::Y);

        vertices.push(Vertex {
            position: Vec3::new(0.0, half_h, 0.0),
            normal,
            uv: [frac, 0.0],
        });
        vertices.push(Vertex {
            position: Vec3::new(radius * cos_t, -half_h, radius * sin_t),
            normal,
            uv: [frac, 1.0],
        });
    }

    for i in 0..radial_segments {
        let apex = i * 2;
        let base_a = apex + 1;
        let base_b = apex + 3;
        indices.extend_from_slice(&[apex, base_b, base_a]);
    }

    // Bottom cap
    let cap_center = vertices.len() as u32;
    vertices.push(Vertex {
        position: Vec3::new(0.0, -half_h, 0.0),
        normal: -Vec3::Y,
        uv: [0.5, 0.5],
    });
    let cap_ring_start = vertices.len() as u32;
    for i in 0..=radial_segments {
        let frac = i as f32 / radial_segments as f32;
        let theta = frac * TAU;
        let cos_t = theta.cos();
        let sin_t = theta.sin();
        vertices.push(Vertex {
            position: Vec3::new(radius * cos_t, -half_h, radius * sin_t),
            normal: -Vec3::Y,
            uv: [0.5 + 0.5 * cos_t, 0.5 + 0.5 * sin_t],
        });
    }
    for i in 0..radial_segments {
        indices.extend_from_slice(&[cap_center, cap_ring_start + i, cap_ring_start + i + 1]);
    }

    MeshData::from_vertices(vertices, indices)
}

/// Builds a capsule aligned along the Y axis with `cylinder_height` between hemisphere centers.
pub fn capsule(
    radius: f32,
    cylinder_height: f32,
    cap_segments: u32,
    radial_segments: u32,
) -> Result<MeshData, MeshError> {
    if !radius.is_finite()
        || !cylinder_height.is_finite()
        || radius <= 0.0
        || cylinder_height < 0.0
        || cap_segments < 2
        || radial_segments < 3
    {
        return Err(MeshError::InvalidPrimitive);
    }

    grid_budget(cap_segments, radial_segments)?;

    let half_h = cylinder_height * 0.5;
    let mut profile = Vec::with_capacity((cap_segments * 2 + 2) as usize);

    // Bottom hemisphere from -PI/2 to 0
    for i in 0..=cap_segments {
        let t = i as f32 / cap_segments as f32;
        let phi = -PI * 0.5 + t * (PI * 0.5);
        profile.push((radius * phi.cos().max(0.0), -half_h + radius * phi.sin()));
    }
    // Top hemisphere from 0 to +PI/2
    for i in 0..=cap_segments {
        let t = i as f32 / cap_segments as f32;
        let phi = t * (PI * 0.5);
        profile.push((radius * phi.cos().max(0.0), half_h + radius * phi.sin()));
    }

    lathe(&profile, radial_segments)
}

/// Builds a surface of revolution by spinning a 2D `(radius, y)` profile around the Y axis.
///
/// Nonzero meridian chords retain their direction even when their length is
/// too small or large for the usual single-precision normalization.
pub fn lathe(profile: &[(f32, f32)], radial_segments: u32) -> Result<MeshData, MeshError> {
    if profile.len() < 2
        || radial_segments < 3
        || profile
            .iter()
            .any(|&(r, y)| !r.is_finite() || !y.is_finite() || r < 0.0)
    {
        return Err(MeshError::InvalidPrimitive);
    }

    let rings = profile.len();
    grid_budget(u32::try_from(rings).unwrap_or(u32::MAX), radial_segments)?;
    let mut vertices = Vec::with_capacity(rings * (radial_segments as usize + 1));
    let mut indices = Vec::with_capacity((rings - 1) * radial_segments as usize * 6);

    for (j, &(r, y)) in profile.iter().enumerate() {
        let v_frac = j as f32 / (rings - 1) as f32;
        let (dr, dy) = if j == 0 {
            (profile[1].0 - r, profile[1].1 - y)
        } else if j == rings - 1 {
            (r - profile[j - 1].0, y - profile[j - 1].1)
        } else {
            (
                profile[j + 1].0 - profile[j - 1].0,
                profile[j + 1].1 - profile[j - 1].1,
            )
        };
        // Outward normal in (r, y) plane for upward-sweeping profile is (dy, -dr)
        let n_len = (dy * dy + dr * dr).sqrt();
        let (nr, ny) = if n_len.is_finite() && n_len > 1e-6 {
            // Keep the ordinary single-precision path (including signed zeros).
            (dy / n_len, -dr / n_len)
        } else {
            // Recover the represented chord before subtraction and squaring.
            // Finite f32 endpoints have differences whose squares fit in f64,
            // including the smallest nonzero f32 subnormal.
            let before = profile[j.saturating_sub(1)];
            let after = profile[(j + 1).min(rings - 1)];
            let dr = f64::from(after.0) - f64::from(before.0);
            let dy = f64::from(after.1) - f64::from(before.1);
            let length = (dy * dy + dr * dr).sqrt();
            if length == 0.0 {
                // An exactly collapsed chord has no unique normal.
                (1.0, 0.0)
            } else {
                ((dy / length) as f32, (-dr / length) as f32)
            }
        };

        for i in 0..=radial_segments {
            let u_frac = i as f32 / radial_segments as f32;
            let theta = u_frac * TAU;
            let cos_t = theta.cos();
            let sin_t = theta.sin();
            let position = Vec3::new(r * cos_t, y, r * sin_t);
            let normal = Vec3::new(nr * cos_t, ny, nr * sin_t)
                .try_normalize()
                .unwrap_or(Vec3::Y);
            vertices.push(Vertex {
                position,
                normal,
                uv: [u_frac, v_frac],
            });
        }
    }

    let stride = radial_segments + 1;
    for j in 0..(rings as u32 - 1) {
        for i in 0..radial_segments {
            let a = j * stride + i;
            let b = (j + 1) * stride + i;
            let c = (j + 1) * stride + (i + 1);
            let d = j * stride + (i + 1);
            indices.extend_from_slice(&[a, b, d, b, c, d]);
        }
    }

    MeshData::from_vertices(vertices, indices)
}

/// Selects a finite sampled frame normal, retaining ordinary projection
/// while it is perpendicular and the adjacent represented turn is acute.
pub(crate) fn sampled_frame_normal(previous: Vec3, tangent: Vec3, normal: Vec3) -> Option<Vec3> {
    type Wide = [f64; 3];

    fn dot(a: Wide, b: Wide) -> f64 {
        a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    }

    fn cross(a: Wide, b: Wide) -> Wide {
        [
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        ]
    }

    fn unit(v: Wide) -> Option<Wide> {
        let length = dot(v, v).sqrt();
        (length.is_finite() && length > 0.0).then(|| v.map(|x| x / length))
    }

    fn project(n: Wide, t: Wide) -> Option<Wide> {
        let d = dot(n, t);
        unit(std::array::from_fn(|i| n[i] - t[i] * d))
    }

    // Do not round a healthy legacy projection through widened arithmetic.
    let projected = normal - tangent * normal.dot(tangent);
    let legacy = projected.try_normalize();
    let from = previous.to_array().map(f64::from);
    let to = tangent.to_array().map(f64::from);
    let to_length = dot(to, to).sqrt();
    let to_unit = unit(to)?;
    let tolerance = 8.0 * f64::from(f32::EPSILON);
    let perpendicular =
        |n: Vec3| n.is_finite() && dot(n.to_array().map(f64::from), to_unit).abs() <= tolerance;
    let valid_legacy = legacy.filter(|n| perpendicular(*n));
    let turn = dot(from, to);
    if turn > 0.0
        && let Some(n) = valid_legacy
    {
        return Some(n);
    }

    // Promoted represented cross products preserve a nonzero turn axis even
    // when the rounded normalized dot is -1. Exact parallel/antiparallel
    // samples have no unique cross-axis rotation: keep a valid old phase.
    let axis = cross(from, to);
    let axis_length = dot(axis, axis).sqrt();
    if axis_length == 0.0
        && let Some(n) = valid_legacy
    {
        return Some(n);
    }

    let from_length = dot(from, from).sqrt();
    let from_unit = unit(from)?;
    let mut n = project(normal.to_array().map(f64::from), from_unit)?;
    if axis_length > 0.0 {
        let axis = axis.map(|x| x / axis_length);
        let lengths = from_length * to_length;
        let sin = (axis_length / lengths).min(1.0);
        let cos = (turn / lengths).clamp(-1.0, 1.0);
        let along_axis = dot(axis, n);
        let axial_cross = cross(axis, n);
        // Rodrigues with the represented sine and cosine, not an acos angle
        // or a formula dividing by 1+cos near an opposite tangent.
        n = std::array::from_fn(|i| {
            n[i] * cos + axial_cross[i] * sin + axis[i] * along_axis * (1.0 - cos)
        });
    }

    let n = Vec3::from_array(project(n, to_unit)?.map(|x| x as f32));
    perpendicular(n).then_some(n)
}

/// Sweeps a circular cross-section along any [`SampleCurve3`] using sampled
/// frames. Ordinary acute perpendicular projections retain their old phase;
/// nonacute or ill-conditioned projections use a widened cross-axis transport.
/// Exactly antiparallel samples retain a valid previous normal phase because
/// the sampled pair alone does not determine a unique rotation axis.
pub fn tube_along_curve<C: SampleCurve3>(
    curve: &C,
    tubular_segments: u32,
    radius: f32,
    radial_segments: u32,
) -> Result<MeshData, MeshError> {
    if !radius.is_finite() || radius <= 0.0 || tubular_segments < 2 || radial_segments < 3 {
        return Err(MeshError::InvalidPrimitive);
    }
    grid_budget(tubular_segments, radial_segments)?;

    let mut vertices =
        Vec::with_capacity(((tubular_segments + 1) * (radial_segments + 1)) as usize);
    let mut indices = Vec::with_capacity((tubular_segments * radial_segments * 6) as usize);

    let t0 = curve.sample_tangent(0.0).try_normalize().unwrap_or(Vec3::Z);
    let seed = if t0.y.abs() < 0.99 { Vec3::Y } else { Vec3::X };
    let mut normal_frame = t0.cross(seed).try_normalize().unwrap_or(Vec3::X);
    let mut previous_tangent = t0;

    for i in 0..=tubular_segments {
        let u_frac = i as f32 / tubular_segments as f32;
        let center = curve.sample_point(u_frac);
        let tangent = curve.sample_tangent(u_frac).try_normalize().unwrap_or(t0);
        normal_frame = sampled_frame_normal(previous_tangent, tangent, normal_frame)
            .ok_or(MeshError::InvalidPrimitive)?;
        previous_tangent = tangent;
        let binormal = tangent
            .cross(normal_frame)
            .try_normalize()
            .unwrap_or(Vec3::Y);

        for j in 0..=radial_segments {
            let v_frac = j as f32 / radial_segments as f32;
            let v = v_frac * TAU;
            let dir = normal_frame * v.cos() + binormal * v.sin();
            vertices.push(Vertex {
                position: center + dir * radius,
                normal: dir.try_normalize().unwrap_or(Vec3::Y),
                uv: [u_frac, v_frac],
            });
        }
    }

    let stride = radial_segments + 1;
    for i in 0..tubular_segments {
        for j in 0..radial_segments {
            let a = i * stride + j;
            let b = (i + 1) * stride + j;
            let c = (i + 1) * stride + (j + 1);
            let d = i * stride + (j + 1);
            indices.extend_from_slice(&[a, d, b, b, d, c]);
        }
    }

    MeshData::from_vertices(vertices, indices)
}

/// Joins meshes of one topology into a single mesh.
///
/// Vertex colors and second UVs survive when any input has them, and the others count as
/// white and as their first UVs. Tangents and skin weights survive only when every input
/// has them. Morph targets are not supported and give an error.
pub fn merge_meshes(meshes: &[&MeshData]) -> Result<MeshData, MeshError> {
    let topology = meshes
        .first()
        .map(|m| m.topology())
        .filter(|t| {
            meshes
                .iter()
                .all(|m| m.topology() == *t && m.morph_targets().is_empty())
        })
        .ok_or(MeshError::InvalidPrimitive)?;
    let total_v: usize = meshes.iter().map(|m| m.vertices().len()).sum();
    let total_i: usize = meshes.iter().map(|m| m.indices().len()).sum();
    let mut vertices = Vec::with_capacity(total_v);
    let mut indices = Vec::with_capacity(total_i);
    for mesh in meshes {
        let base = u32::try_from(vertices.len()).map_err(|_| MeshError::TooManyVertices)?;
        vertices.extend_from_slice(mesh.vertices());
        for &idx in mesh.indices() {
            let offset = base.checked_add(idx).ok_or(MeshError::TooManyVertices)?;
            indices.push(offset);
        }
    }
    /// The joined stream, or `None` when an input lacks it.
    fn all<'a, T: Copy + 'a>(
        meshes: &[&'a MeshData],
        stream: impl Fn(&'a MeshData) -> Option<&'a [T]>,
    ) -> Option<Vec<T>> {
        let parts: Option<Vec<&[T]>> = meshes.iter().map(|m| stream(m)).collect();
        parts.map(|p| p.concat())
    }
    let mut out = MeshData::from_vertices_with_topology(vertices, indices, topology)?;
    out.set_tangents(all(meshes, MeshData::tangents))?;
    if meshes.iter().any(|m| m.colors().is_some()) {
        let colors = meshes.iter().flat_map(|m| match m.colors() {
            Some(colors) => colors.to_vec(),
            None => vec![[1.0; 4]; m.vertices().len()],
        });
        out.set_colors(Some(colors.collect()))?;
    }
    if meshes.iter().any(|m| m.uv1().is_some()) {
        let uv1 = meshes.iter().flat_map(|m| match m.uv1() {
            Some(uv1) => uv1.to_vec(),
            None => m.vertices().iter().map(|v| v.uv).collect(),
        });
        out.set_uv1(Some(uv1.collect()))?;
    }
    // When every input samples authored UV1, retain its inactive UV0. Mixed
    // primary-UV conventions still merge into the ordinary sampling-coordinate mesh.
    out.set_source_uv0(all(meshes, MeshData::source_uv0))?;
    if let (Some(joints), Some(weights)) = (
        all(meshes, MeshData::joints),
        all(meshes, MeshData::weights),
    ) {
        out.set_joints(Some(joints))?;
        out.set_weights(Some(weights))?;
    }
    Ok(out)
}

/// Recomputes area-weighted smooth vertex normals from triangle geometry.
/// Rebuilds the base geometry only (including primary sampling UVs), without
/// optional streams or inactive authored UV metadata.
pub fn compute_smooth_normals(mesh: &MeshData) -> Result<MeshData, MeshError> {
    let mut vertices = mesh.vertices().to_vec();
    let indices = mesh.indices().to_vec();
    let mut accum = vec![Vec3::ZERO; vertices.len()];

    for tri in indices.as_chunks::<3>().0 {
        let (i0, i1, i2) = (tri[0] as usize, tri[1] as usize, tri[2] as usize);
        let p0 = vertices[i0].position;
        let p1 = vertices[i1].position;
        let p2 = vertices[i2].position;
        let face_normal = (p1 - p0).cross(p2 - p0);
        accum[i0] += face_normal;
        accum[i1] += face_normal;
        accum[i2] += face_normal;
    }

    for (v, n) in vertices.iter_mut().zip(accum) {
        v.normal = n.try_normalize().unwrap_or(v.normal);
    }

    MeshData::from_vertices(vertices, indices)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn huge_segment_counts_are_errors_and_not_crashes() {
        // These overflowed or asked for hundreds of gigabytes.
        const N: u32 = u32::MAX;
        assert!(torus(1.0, 0.2, N, N).is_err());
        assert!(torus_knot(1.0, 0.2, N, N, 2, 3).is_err());
        assert!(cone(1.0, 1.0, N).is_err());
        assert!(capsule(1.0, 1.0, N, N).is_err());
        assert!(capsule(1.0, 1.0, 2, N).is_err());
        assert!(lathe(&[(1.0, 0.0), (1.0, 1.0)], N).is_err());
        assert!(crate::MeshData::cylinder(1.0, 1.0, N).is_err());
    }

    use tria_math::{CatmullRomCurve3, CatmullRomType};

    #[test]
    fn generates_all_advanced_primitives() {
        let t = torus(2.0, 0.5, 16, 24).unwrap();
        assert!(t.triangle_count() > 100);

        let tk = torus_knot(1.5, 0.3, 48, 12, 2, 3).unwrap();
        assert!(tk.triangle_count() > 200);

        let ico0 = icosahedron(1.0, 0).unwrap();
        assert_eq!(ico0.triangle_count(), 20);
        let ico2 = icosahedron(1.0, 2).unwrap();
        assert_eq!(ico2.triangle_count(), 320);

        let cn = cone(1.0, 2.0, 16).unwrap();
        assert_eq!(cn.triangle_count(), 32);

        let cap = capsule(0.5, 1.0, 6, 12).unwrap();
        assert!(cap.triangle_count() > 50);

        let spline = CatmullRomCurve3::new(
            vec![
                Vec3::new(0.0, 0.0, 0.0),
                Vec3::new(1.0, 1.0, 0.0),
                Vec3::new(2.0, 0.0, 1.0),
                Vec3::new(3.0, 1.0, 2.0),
            ],
            false,
            CatmullRomType::Centripetal,
        )
        .unwrap();
        let tube = tube_along_curve(&spline, 16, 0.15, 8).unwrap();
        assert_eq!(tube.triangle_count(), 16 * 8 * 2);

        let merged = merge_meshes(&[&ico0, &cn]).unwrap();
        assert_eq!(
            merged.triangle_count(),
            ico0.triangle_count() + cn.triangle_count()
        );

        // Joining used to drop vertex colors without a word.
        let mut red = ico0.clone();
        red.set_colors(Some(vec![[1.0, 0.0, 0.0, 1.0]; ico0.vertices().len()]))
            .unwrap();
        let colors = merge_meshes(&[&red, &cn]).unwrap();
        let colors = colors.colors().unwrap();
        assert_eq!((colors[0], colors[12]), ([1.0, 0.0, 0.0, 1.0], [1.0; 4]));

        let smoothed = compute_smooth_normals(&ico0).unwrap();
        assert_eq!(smoothed.triangle_count(), ico0.triangle_count());
    }
}
