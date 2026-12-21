use tria_math::Vec3;

use crate::Aabb;

/// Interleaved CPU vertex attributes.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Vertex {
    /// Object-space position.
    pub position: Vec3,
    /// Object-space normal; zero is allowed for degenerate or unlit geometry.
    pub normal: Vec3,
    /// Texture coordinates.
    pub uv: [f32; 2],
}

/// Validated indexed triangle mesh.
#[derive(Clone, Debug, PartialEq)]
pub struct MeshData {
    vertices: Vec<Vertex>,
    indices: Vec<u32>,
    bounds: Option<Aabb>,
}

/// Mesh construction error.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MeshError {
    /// Index count is not divisible by three.
    NonTriangularIndexCount,
    /// An index references a missing vertex.
    IndexOutOfBounds,
    /// A position, normal or texture coordinate is non-finite.
    NonFiniteVertex,
    /// Primitive dimensions or tessellation parameters are invalid.
    InvalidPrimitive,
    /// The requested procedural mesh exceeds the vertex budget.
    TooManyVertices,
}

impl std::fmt::Display for MeshError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::NonTriangularIndexCount => "triangle index count must be divisible by three",
            Self::IndexOutOfBounds => "mesh index out of bounds",
            Self::NonFiniteVertex => "non-finite vertex attribute",
            Self::InvalidPrimitive => "invalid primitive dimensions or tessellation",
            Self::TooManyVertices => "procedural mesh exceeds vertex budget",
        })
    }
}

impl std::error::Error for MeshError {}

fn validate_indices(vertex_count: usize, indices: &[u32]) -> Result<(), MeshError> {
    if !indices.chunks_exact(3).remainder().is_empty() {
        return Err(MeshError::NonTriangularIndexCount);
    }
    if indices.iter().any(|index| *index as usize >= vertex_count) {
        return Err(MeshError::IndexOutOfBounds);
    }
    Ok(())
}

impl MeshData {
    /// Builds a triangle mesh preserving all supplied normals and texture coordinates.
    /// Empty meshes are valid. Every attribute must be finite, even on unreferenced vertices.
    pub fn from_vertices(vertices: Vec<Vertex>, indices: Vec<u32>) -> Result<Self, MeshError> {
        validate_indices(vertices.len(), &indices)?;
        let mut min = Vec3::ONE * f32::INFINITY;
        let mut max = Vec3::ONE * f32::NEG_INFINITY;
        for vertex in &vertices {
            if !vertex.position.is_finite()
                || !vertex.normal.is_finite()
                || !vertex.uv.iter().all(|uv| uv.is_finite())
            {
                return Err(MeshError::NonFiniteVertex);
            }
            min = min.min(vertex.position);
            max = max.max(vertex.position);
        }
        Ok(Self {
            vertices,
            indices,
            bounds: Aabb::new(min, max),
        })
    }

    /// Generates area-weighted normals in double precision, preserving small triangles.
    /// Vertices without a usable normal receive zero, as do the initial UVs.
    pub fn from_positions(positions: Vec<Vec3>, indices: Vec<u32>) -> Result<Self, MeshError> {
        validate_indices(positions.len(), &indices)?;
        let mut normals = vec![[0.0_f64; 3]; positions.len()];
        for tri in indices.chunks_exact(3) {
            let p = |i: usize| positions[tri[i] as usize].to_array().map(f64::from);
            let [a, b, c] = [p(0), p(1), p(2)];
            let ab: [f64; 3] = core::array::from_fn(|i| b[i] - a[i]);
            let ac: [f64; 3] = core::array::from_fn(|i| c[i] - a[i]);
            let cross = [
                ab[1] * ac[2] - ab[2] * ac[1],
                ab[2] * ac[0] - ab[0] * ac[2],
                ab[0] * ac[1] - ab[1] * ac[0],
            ];
            for &index in tri {
                for (component, addition) in normals[index as usize].iter_mut().zip(cross) {
                    *component += addition;
                }
            }
        }
        let vertices = positions
            .into_iter()
            .zip(normals)
            .map(|(position, [x, y, z])| {
                let length = (x * x + y * y + z * z).sqrt();
                let normal = if length > 0.0 {
                    Vec3::new(
                        (x / length) as f32,
                        (y / length) as f32,
                        (z / length) as f32,
                    )
                } else {
                    Vec3::ZERO
                };
                Vertex {
                    position,
                    normal,
                    uv: [0.0, 0.0],
                }
            })
            .collect();
        Self::from_vertices(vertices, indices)
    }

    /// Vertex attributes.
    #[must_use]
    pub fn vertices(&self) -> &[Vertex] {
        &self.vertices
    }

    /// Triangle indices.
    #[must_use]
    pub fn indices(&self) -> &[u32] {
        &self.indices
    }

    /// Bounds, or `None` for an empty mesh.
    #[must_use]
    pub const fn bounds(&self) -> Option<Aabb> {
        self.bounds
    }

    /// Triangle count.
    #[must_use]
    pub fn triangle_count(&self) -> usize {
        self.indices.len() / 3
    }
}

#[cfg(test)]
mod tests {
    use super::{MeshData, MeshError};
    use tria_math::Vec3;

    #[test]
    fn triangle_generates_normal_and_bounds() {
        let mesh =
            MeshData::from_positions(vec![Vec3::ZERO, Vec3::X, Vec3::Y], vec![0, 1, 2]).unwrap();

        assert_eq!(mesh.triangle_count(), 1);
        assert_eq!(mesh.vertices()[0].normal, Vec3::Z);
        assert_eq!(mesh.bounds().unwrap().max(), Vec3::new(1.0, 1.0, 0.0));
    }

    #[test]
    fn rejects_invalid_indices() {
        assert_eq!(
            MeshData::from_positions(vec![Vec3::ZERO], vec![0, 1]),
            Err(MeshError::NonTriangularIndexCount)
        );
        assert_eq!(
            MeshData::from_positions(vec![Vec3::ZERO], vec![0, 2, 0]),
            Err(MeshError::IndexOutOfBounds)
        );
    }
}
