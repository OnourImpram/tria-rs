//! Tangent-Bitangent-Normal (TBN) tangent-space generation for normal mapping.

use tria_math::{Vec3, Vec4};

use crate::{MeshData, Topology, Vertex};

// Keep the ordinary derivative and its admission test in the original f32
// operation order. Do not replace ordinary output wholesale with widened
// normalization.
fn ordinary_derivatives(v0: Vertex, v1: Vertex, v2: Vertex) -> Option<(Vec3, Vec3)> {
    let e1 = v1.position - v0.position;
    let e2 = v2.position - v0.position;
    let du1 = v1.uv[0] - v0.uv[0];
    let dv1 = v1.uv[1] - v0.uv[1];
    let du2 = v2.uv[0] - v0.uv[0];
    let dv2 = v2.uv[1] - v0.uv[1];

    let det = du1 * dv2 - du2 * dv1;
    if det.abs() < 1e-8 || !det.is_finite() {
        return None;
    }
    let inv_det = 1.0 / det;
    let sdir = (e1 * dv2 - e2 * dv1) * inv_det;
    let tdir = (e2 * du1 - e1 * du2) * inv_det;
    Some((sdir, tdir))
}

type Wide = [f64; 3];

// The relative threshold checks cancellation between represented products,
// not UV chart area or the ratio of its U/V extents.
const RELATIVE_LIMIT: f64 = 8.0 * f64::EPSILON;

fn wide_dot(a: Wide, b: Wide) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn wide_cross(a: Wide, b: Wide) -> Wide {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn wide_unit(v: Wide) -> Option<Wide> {
    if !v.iter().all(|x| x.is_finite()) {
        return None;
    }
    let scale = v.into_iter().map(f64::abs).fold(0.0, f64::max);
    if scale == 0.0 {
        return None;
    }
    let scaled = v.map(|x| x / scale);
    let length = wide_dot(scaled, scaled).sqrt();
    Some(scaled.map(|x| x / length))
}

#[derive(Clone, Copy, Default)]
struct WideDerivatives {
    tangent: Wide,
    bitangent: Wide,
}

impl WideDerivatives {
    fn from_ordinary(tangent: Vec3, bitangent: Vec3) -> Option<Self> {
        if !tangent.is_finite() || !bitangent.is_finite() {
            return None;
        }
        Some(Self {
            tangent: tangent.to_array().map(f64::from),
            bitangent: bitangent.to_array().map(f64::from),
        })
    }

    fn from_triangle(v0: Vertex, v1: Vertex, v2: Vertex) -> Option<Self> {
        // Widen the inputs before subtracting, multiplying or dividing.
        // An already rounded zero/infinite f32 det is too late.
        let a = v0.position.to_array().map(f64::from);
        let b = v1.position.to_array().map(f64::from);
        let c = v2.position.to_array().map(f64::from);
        let e1: Wide = std::array::from_fn(|k| b[k] - a[k]);
        let e2: Wide = std::array::from_fn(|k| c[k] - a[k]);
        let [u0, w0] = v0.uv.map(f64::from);
        let [u1, w1] = v1.uv.map(f64::from);
        let [u2, w2] = v2.uv.map(f64::from);
        let (du1, dv1, du2, dv2) = (u1 - u0, w1 - w0, u2 - u0, w2 - w0);
        let p = du1 * dv2;
        let q = du2 * dv1;
        let det = p - q;
        if !det.is_finite() || det.abs() <= RELATIVE_LIMIT * (p.abs() + q.abs()) {
            return None;
        }
        let t: Wide = std::array::from_fn(|k| (e1[k] * dv2 - e2[k] * dv1) / det);
        let b: Wide = std::array::from_fn(|k| (e2[k] * du1 - e1[k] * du2) / det);
        if !t.iter().chain(&b).all(|x| x.is_finite()) {
            return None;
        }
        Some(Self {
            tangent: t,
            bitangent: b,
        })
    }

    fn recoverable(v0: Vertex, v1: Vertex, v2: Vertex) -> Option<Self> {
        let pair = Self::from_triangle(v0, v1, v2)?;
        // Only promote a skipped chart with two represented nonparallel
        // surface directions. Leave an unusable/near-collinear geometry
        // chart on the original fallback rather than inventing a frame.
        let t = wide_unit(pair.tangent)?;
        let b = wide_unit(pair.bitangent)?;
        if !wide_cross(t, b).iter().any(|x| x.abs() > RELATIVE_LIMIT) {
            return None;
        }
        Some(pair)
    }

    fn add(&mut self, rhs: Self) {
        for (x, y) in self.tangent.iter_mut().zip(rhs.tangent) {
            *x += y;
        }
        for (x, y) in self.bitangent.iter_mut().zip(rhs.bitangent) {
            *x += y;
        }
    }

    fn finish(self, normal: Vec3) -> Option<Vec4> {
        if !self
            .tangent
            .iter()
            .chain(&self.bitangent)
            .all(|x| x.is_finite())
        {
            return None;
        }
        let n = wide_unit(normal.to_array().map(f64::from))?;
        // Scale the accumulated derivatives only AFTER summing them in
        // original triangle order; avoid unbounded squared lengths,
        // underflowing tangent/bitangent products, or per-face normalization.
        let t = wide_unit(self.tangent);
        let tangent = t
            .and_then(|t| {
                let ndot = wide_dot(n, t);
                let ortho: Wide = std::array::from_fn(|k| t[k] - n[k] * ndot);
                if ortho.iter().any(|x| x.abs() > RELATIVE_LIMIT) {
                    wide_unit(ortho)
                } else {
                    None
                }
            })
            .map(|t| Vec3::from_array(t.map(|x| x as f32)))
            .unwrap_or_else(|| {
                let fallback = if normal.y.abs() < 0.99 {
                    Vec3::Y
                } else {
                    Vec3::X
                };
                normal.cross(fallback).try_normalize().unwrap_or(Vec3::X)
            });
        let handedness = if t
            .zip(wide_unit(self.bitangent))
            .is_some_and(|(t, b)| wide_dot(wide_cross(n, t), b) < 0.0)
        {
            -1.0
        } else {
            1.0
        };
        Some(Vec4::extend(tangent, handedness))
    }
}

// Allocate only if the original f32 gate actually loses a recoverable chart.
// Slot lookup is per vertex; the wider sums are compact over affected vertices.
struct Recovery {
    slots: Vec<usize>,
    sums: Vec<Option<WideDerivatives>>,
}

impl Recovery {
    fn new(vertex_count: usize) -> Self {
        Self {
            slots: vec![usize::MAX; vertex_count],
            sums: Vec::new(),
        }
    }

    fn mark(&mut self, indices: [usize; 3]) {
        for i in indices {
            if self.slots[i] == usize::MAX {
                self.slots[i] = self.sums.len();
                self.sums.push(Some(WideDerivatives::default()));
            }
        }
    }

    fn accumulate(&mut self, mesh: &MeshData) {
        let vertices = mesh.vertices();
        for tri in mesh.indices().as_chunks::<3>().0 {
            let indices = tri.map(|i| i as usize);
            let slots = indices.map(|i| self.slots[i]);
            if slots.iter().all(|&i| i == usize::MAX) {
                continue;
            }
            let [v0, v1, v2] = indices.map(|i| vertices[i]);
            // All incident contributions, not just newly admitted faces.
            // For an ordinary chart where wider determinant admission is
            // uncertain, retain its original finite f32 derivative instead.
            let pair = if let Some((t, b)) = ordinary_derivatives(v0, v1, v2) {
                WideDerivatives::from_triangle(v0, v1, v2)
                    .or_else(|| WideDerivatives::from_ordinary(t, b))
            } else if let Some(pair) = WideDerivatives::recoverable(v0, v1, v2) {
                Some(pair)
            } else {
                continue;
            };
            for i in slots.into_iter().filter(|&i| i != usize::MAX) {
                if let (Some(sum), Some(pair)) = (&mut self.sums[i], pair) {
                    sum.add(pair);
                } else {
                    // A previously admitted incident face with no usable
                    // derivative cannot be silently dropped from this sum.
                    self.sums[i] = None;
                }
            }
        }
    }

    fn finish(&self, i: usize, normal: Vec3) -> Option<Vec4> {
        self.sums
            .get(self.slots[i])
            .copied()
            .flatten()?
            .finish(normal)
    }
}

/// Computes indexed per-vertex tangent vectors (tx, ty, tz, handedness)
/// from UV derivatives, Gram-Schmidt orthogonalized against the vertex normal.
///
/// The w component is +1.0 or -1.0 such that bitangent = normal.cross(tangent.xyz()) * w.
/// Indexed triangle charts omitted solely by the ordinary determinant gate can
/// recover from reliable widened UV derivatives, including small atlas charts
/// and large or anisotropic UV coordinates. Other vertices retain the ordinary
/// calculation, and degenerate or numerically uncertain charts keep their
/// fallback. This is not full MikkTSpace grouping, splitting, or pose evaluation.
#[must_use]
pub fn compute_tangents(mesh: &MeshData) -> Vec<Vec4> {
    let vertices = mesh.vertices();
    let indices = mesh.indices();
    let mut tan1 = vec![Vec3::ZERO; vertices.len()];
    let mut tan2 = vec![Vec3::ZERO; vertices.len()];
    let mut recovery: Option<Recovery> = None;

    for tri in indices.as_chunks::<3>().0 {
        let (i0, i1, i2) = (tri[0] as usize, tri[1] as usize, tri[2] as usize);
        let v0 = vertices[i0];
        let v1 = vertices[i1];
        let v2 = vertices[i2];

        let Some((sdir, tdir)) = ordinary_derivatives(v0, v1, v2) else {
            if mesh.topology() == Topology::TriangleList
                && WideDerivatives::recoverable(v0, v1, v2).is_some()
            {
                recovery
                    .get_or_insert_with(|| Recovery::new(vertices.len()))
                    .mark([i0, i1, i2]);
            }
            continue;
        };

        tan1[i0] += sdir;
        tan1[i1] += sdir;
        tan1[i2] += sdir;
        tan2[i0] += tdir;
        tan2[i1] += tdir;
        tan2[i2] += tdir;
    }

    if let Some(recovery) = &mut recovery {
        recovery.accumulate(mesh);
    }
    let mut out = Vec::with_capacity(vertices.len());
    for (i, v) in vertices.iter().enumerate() {
        let n = v.normal.try_normalize().unwrap_or(Vec3::Y);
        if let Some(tangent) = recovery.as_ref().and_then(|r| r.finish(i, n)) {
            out.push(tangent);
            continue;
        }
        let t = tan1[i];
        // Gram-Schmidt orthogonalize
        let ortho = t - n * n.dot(t);
        let tangent = ortho.try_normalize().unwrap_or_else(|| {
            let fallback = if n.y.abs() < 0.99 { Vec3::Y } else { Vec3::X };
            n.cross(fallback).try_normalize().unwrap_or(Vec3::X)
        });
        let handedness = if n.cross(t).dot(tan2[i]) < 0.0 {
            -1.0
        } else {
            1.0
        };
        out.push(Vec4::extend(tangent, handedness));
    }

    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::torus;

    #[test]
    fn tangents_are_unit_and_orthogonal_to_normals() {
        let mesh = torus(1.5, 0.4, 12, 16).unwrap();
        let tangents = compute_tangents(&mesh);
        assert_eq!(tangents.len(), mesh.vertices().len());
        for (v, t) in mesh.vertices().iter().zip(tangents.iter()) {
            let tv = t.truncate();
            assert!((tv.length() - 1.0).abs() < 1e-4);
            assert!(tv.dot(v.normal).abs() < 1e-4);
            assert!(t.w == 1.0 || t.w == -1.0);
        }
    }
}
