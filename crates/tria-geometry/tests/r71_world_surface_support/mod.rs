use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};

pub type HitFields = (usize, Vec3, f32, [f32; 3]);

pub fn vertices(positions: &[[f32; 3]]) -> Vec<Vertex> {
    positions
        .iter()
        .map(|&[x, y, z]| Vertex {
            position: Vec3::new(x, y, z),
            normal: Vec3::Z,
            uv: [0.25, 0.75],
        })
        .collect()
}

pub fn mesh(positions: &[[f32; 3]], indices: &[u32]) -> MeshData {
    MeshData::from_vertices(vertices(positions), indices.to_vec()).unwrap()
}

pub const CANDIDATES: [[f32; 3]; 6] = [
    [1., -1., -1.],
    [1., 1., -1.],
    [1., 0., 1.],
    [-1., 2., -1.],
    [1., 2., -1.],
    [0., 2., 1.],
];
pub const ORDER: [u32; 6] = [0, 1, 2, 3, 4, 5];
pub const REVERSED_ORDER: [u32; 6] = [3, 4, 5, 0, 1, 2];
pub const SCALE_FOUR_BAKED: [[f32; 3]; 6] = [
    [4., -1., -2.],
    [4., 1., -2.],
    [4., 0., 2.],
    [-4., 2., -2.],
    [4., 2., -2.],
    [0., 2., 2.],
];
pub const ROTATED_REFLECTED_BAKED: [[f32; 3]; 6] = [
    [7., 1., -1.],
    [9., 1., -1.],
    [8., 1., 3.],
    [10., -7., -1.],
    [10., 1., -1.],
    [10., -3., 3.],
];

pub fn scaled() -> Mat4 {
    Mat4::from_scale(Vec3::new(4., 1., 2.))
}

pub fn rotated_reflected() -> Mat4 {
    // x'=8+y, y'=-3+4x, z'=1+2z; determinant -8.
    Mat4::from_cols([
        0., 4., 0., 0., 1., 0., 0., 0., 0., 0., 2., 0., 8., -3., 1., 1.,
    ])
}

pub fn shear() -> Mat4 {
    // x'=x+2y, y'=y, z'=z.
    Mat4::from_cols([
        1., 0., 0., 0., 2., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ])
}

pub fn local(mesh: &MeshData, point: Vec3, cutoff: f32) -> Option<HitFields> {
    mesh.closest_surface_point(point, cutoff)
        .map(|h| (h.triangle, h.position, h.distance, h.barycentric))
}

pub fn below(x: f32) -> f32 {
    f32::from_bits(x.to_bits() - 1)
}
