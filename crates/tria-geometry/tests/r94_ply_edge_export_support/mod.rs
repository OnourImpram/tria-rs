//! Independent authored edge-only binary PLY wire, not the product writer.
use std::fmt::Write as _;
use tria_geometry::{MeshData, PlyImportLimits, Topology, Vertex, parse_ply_with_limits};
use tria_math::Vec3;

pub const CAP: usize = 8 * 1024 * 1024;
pub const POS: [[f32; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.375, 0.5, 0.25],
    [0.375, -0.5, 0.25],
    [0.875, 0.5, 0.25],
    [9., 9., -0.0],
];
pub const NORMAL: [[f32; 3]; 5] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [0., 0., -1.],
    [0.; 3],
];
pub const UV: [[f32; 2]; 5] = [
    [0., 0.75],
    [0.25, 0.25],
    [0.5, 0.75],
    [0.75, 0.25],
    [1., 0.5],
];
pub const RGBA: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 0.5],
    [0., 0., 1., 0.25],
    [1., 1., 1., 1.],
    [1., 0., 1., 0.],
];
pub const EDGES: [u32; 10] = [1, 0, 0, 1, 3, 2, 3, 2, 2, 2];
pub const HEADER: &str = "ply\nformat binary_little_endian 1.0\ncomment Tria.rs\n";
pub const ATTRIBUTES: &str = "property float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n";
pub const COLORS: &str =
    "property float red\nproperty float green\nproperty float blue\nproperty float alpha\n";
pub fn header(vertices: usize, edges: usize, color: bool) -> Vec<u8> {
    format!("{HEADER}element vertex {vertices}\n{ATTRIBUTES}{}element edge {edges}\nproperty uint vertex1\nproperty uint vertex2\nend_header\n", if color { COLORS } else { "" }).into_bytes()
}
pub fn wire(color: bool, edited: bool) -> Vec<u8> {
    let mut out = header(5, 5, color);
    for (i, p) in POS.iter().enumerate() {
        let mut p = *p;
        if edited && i == 3 {
            p[0] = 1.125;
        }
        // The historical float sRGB writer maps exact linear 1 to this
        // represented endpoint, not to 1.0. This is a literal authored word.
        let [u, v] = UV[i];
        out.extend(
            p.into_iter()
                .chain(NORMAL[i])
                .chain([u, 1. - v])
                .flat_map(f32::to_le_bytes),
        );
        if color {
            for &x in &RGBA[i][..3] {
                out.extend(if x == 0. { 0_u32 } else { 0x3f7fffff_u32 }.to_le_bytes());
            }
            out.extend(RGBA[i][3].to_le_bytes());
        }
    }
    out.extend(EDGES.into_iter().flat_map(u32::to_le_bytes));
    out
}
pub fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, v| {
        (h ^ u64::from(*v)).wrapping_mul(0x100000001b3)
    })
}
pub fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
pub fn direct(color: bool) -> MeshData {
    let vertices = POS
        .iter()
        .enumerate()
        .map(|(i, &p)| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::from_array(NORMAL[i]),
            uv: UV[i],
        })
        .collect();
    let mut m = MeshData::from_lines(vertices, EDGES.to_vec()).unwrap();
    if color {
        m.set_colors(Some(RGBA.to_vec())).unwrap();
    }
    m
}
pub fn check(m: &MeshData, color: bool, edited: bool) {
    assert_eq!(m.topology(), Topology::LineList);
    assert_eq!(m.indices(), EDGES);
    assert_eq!(m.vertices().len(), 5);
    for (i, v) in m.vertices().iter().enumerate() {
        let mut p = POS[i];
        if edited && i == 3 {
            p[0] = 1.125;
        }
        assert_eq!(v.position.to_array().map(f32::to_bits), p.map(f32::to_bits));
        assert_eq!(
            v.normal.to_array().map(f32::to_bits),
            NORMAL[i].map(f32::to_bits)
        );
        assert_eq!(v.uv.map(f32::to_bits), UV[i].map(f32::to_bits));
    }
    assert_eq!(m.colors(), color.then_some(RGBA.as_slice()));
    assert!(
        m.uv1().is_none()
            && m.source_uv0().is_none()
            && m.tangents().is_none()
            && m.joints().is_none()
            && m.weights().is_none()
            && m.morph_targets().is_empty()
    );
}
pub fn reopen(b: &[u8]) -> MeshData {
    parse_ply_with_limits(b, PlyImportLimits::default()).unwrap()
}
