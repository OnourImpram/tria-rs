//! Tangent-Bitangent-Normal (TBN) tangent-space generation for normal mapping.

use tria_math::{Vec3, Vec4};

use crate::MeshData;

/// Computes per-vertex tangent vectors `(tx, ty, tz, handedness)` using Lengyel's MikkTSpace-compatible
/// UV-derivative formulation, Gram-Schmidt orthogonalized against each vertex normal.
///
/// The `w` component is `+1.0` or `-1.0` such that `bitangent = normal.cross(tangent.xyz()) * w`.
#[must_use]
pub fn compute_tangents(mesh: &MeshData) -> Vec<Vec4> {
    let vertices = mesh.vertices();
    let indices = mesh.indices();
    let mut tan1 = vec![Vec3::ZERO; vertices.len()];
    let mut tan2 = vec![Vec3::ZERO; vertices.len()];

    for tri in indices.as_chunks::<3>().0 {
        let (i0, i1, i2) = (tri[0] as usize, tri[1] as usize, tri[2] as usize);
        let v0 = vertices[i0];
        let v1 = vertices[i1];
        let v2 = vertices[i2];

        let e1 = v1.position - v0.position;
        let e2 = v2.position - v0.position;
        let du1 = v1.uv[0] - v0.uv[0];
        let dv1 = v1.uv[1] - v0.uv[1];
        let du2 = v2.uv[0] - v0.uv[0];
        let dv2 = v2.uv[1] - v0.uv[1];

        let det = du1 * dv2 - du2 * dv1;
        if det.abs() < 1e-8 || !det.is_finite() {
            continue;
        }
        let inv_det = 1.0 / det;
        let sdir = (e1 * dv2 - e2 * dv1) * inv_det;
        let tdir = (e2 * du1 - e1 * du2) * inv_det;

        tan1[i0] += sdir;
        tan1[i1] += sdir;
        tan1[i2] += sdir;
        tan2[i0] += tdir;
        tan2[i1] += tdir;
        tan2[i2] += tdir;
    }

    let mut out = Vec::with_capacity(vertices.len());
    for (i, v) in vertices.iter().enumerate() {
        let n = v.normal.try_normalize().unwrap_or(Vec3::Y);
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
