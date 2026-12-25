//! Independent unequal-area OBJ smoothing group control, with three material batches.
#![cfg(feature = "assets")]

use tria::{
    assets::{Limits, load_obj_with},
    prelude::*,
};

const MTL: &[u8] = b"newmtl A\nKd 0.8 0.3 0.2\nnewmtl B\nKd 0.2 0.3 0.8\n";

fn assert_face(mesh: &MeshData, positions: [Vec3; 3]) {
    assert_eq!(mesh.triangle_count(), 1);
    assert_eq!(mesh.vertices().len(), 3);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    for (vertex, position) in mesh.vertices().iter().zip(positions) {
        assert_eq!(vertex.position, position);
    }
}

fn normal_at(mesh: &MeshData, position: Vec3) -> [f32; 3] {
    let mut matches = mesh.vertices().iter().filter(|v| v.position == position);
    let normal = matches.next().unwrap().normal.to_array();
    assert!(matches.next().is_none());
    normal
}

fn close(a: [f32; 3], b: [f32; 3]) -> bool {
    a.into_iter()
        .zip(b)
        .all(|(x, y)| (x - y).abs() < 1e-6)
}

#[test]
fn r39_obj_unequal_area_nonadjacent_smoothing_groups() {
    // Faces one and three share an edge but are separated by a different
    // material batch and smoothing group. Their areas are +Z and 2*+Y;
    // the middle face shares the origin and belongs to group 8 only.
    const SOURCE: &str = r#"mtllib wedge.mtl
o Wedge
v 0 0 0
v 1 0 0
v 0 1 0
v 0 0 2
v -1 0 0
v 0 0 1
s 7
usemtl A
f 1 2 3
s 8
usemtl B
f 1 5 6
s 7
usemtl A
f 2 1 4
"#;
    let exact = Limits {
        max_vertices: 9,
        max_indices: 9,
        max_entries: 5,
        max_file_bytes: SOURCE.len(),
        max_buffer_bytes: MTL.len(),
        ..Limits::default()
    };
    let mut calls = Vec::new();
    let asset = load_obj_with(SOURCE, exact, |uri| {
        calls.push(uri.to_owned());
        (uri == "wedge.mtl").then_some(MTL)
    })
    .unwrap();
    assert_eq!(calls, ["wedge.mtl"]);
    assert!(asset.warnings.is_empty());
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].name, "Wedge");
    let parts = &asset.meshes[0].primitives;
    assert_eq!(parts.len(), 3);
    assert_eq!(
        [parts[0].material, parts[1].material, parts[2].material],
        [Some(0), Some(1), Some(0)]
    );
    let [a, b, c] = [&parts[0].mesh, &parts[1].mesh, &parts[2].mesh];
    assert_face(a, [Vec3::ZERO, Vec3::X, Vec3::Y]);
    assert_face(b, [Vec3::ZERO, -Vec3::X, Vec3::Z]);
    assert_face(c, [Vec3::X, Vec3::ZERO, Vec3::Z * 2.]);
    let norm = 5.0_f32.sqrt();
    let want = [0., 2. / norm, 1. / norm];
    for mesh in [a, c] {
        for position in [Vec3::ZERO, Vec3::X] {
            assert!(close(normal_at(mesh, position), want));
        }
    }
    assert_eq!(normal_at(a, Vec3::Y), [0., 0., 1.]);
    assert_eq!(normal_at(c, Vec3::Z * 2.), [0., 1., 0.]);
    assert!(b.vertices().iter().all(|v| v.normal == Vec3::Y));
}
