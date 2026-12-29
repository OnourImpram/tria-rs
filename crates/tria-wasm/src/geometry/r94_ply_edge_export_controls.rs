//! Existing edge-only import, raw attributes and legacy export controls.
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use super::{MeshData, TriaEngine};
use std::fmt::Write as _;
pub(super) const CAP: u32 = 8 * 1024 * 1024;
pub(super) const POS: [[f32; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.375, 0.5, 0.25],
    [0.375, -0.5, 0.25],
    [0.875, 0.5, 0.25],
    [9., 9., -0.0],
];
pub(super) const NORMAL: [[f32; 3]; 5] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [0., 0., -1.],
    [0.; 3],
];
pub(super) const UV: [[f32; 2]; 5] = [
    [0., 0.75],
    [0.25, 0.25],
    [0.5, 0.75],
    [0.75, 0.25],
    [1., 0.5],
];
pub(super) const COLOR: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 0.5],
    [0., 0., 1., 0.25],
    [1., 1., 1., 1.],
    [1., 0., 1., 0.],
];
pub(super) const EDGES: [u32; 10] = [1, 0, 0, 1, 3, 2, 3, 2, 2, 2];

pub(super) fn gold(color: bool, edited: bool) -> Vec<u8> {
    let mut b=b"ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n".to_vec();
    if color {
        b.extend_from_slice(b"property float red\nproperty float green\nproperty float blue\nproperty float alpha\n");
    }
    b.extend_from_slice(
        b"element edge 5\nproperty uint vertex1\nproperty uint vertex2\nend_header\n",
    );
    for (i, mut p) in POS.into_iter().enumerate() {
        if edited && i == 3 {
            p[0] = 1.125;
        }
        let [u, v] = UV[i];
        b.extend(
            p.into_iter()
                .chain(NORMAL[i])
                .chain([u, 1. - v])
                .flat_map(f32::to_le_bytes),
        );
        if color {
            for &x in &COLOR[i][..3] {
                b.extend(if x == 0. { 0_u32 } else { 0x3f7fffff_u32 }.to_le_bytes());
            }
            b.extend(COLOR[i][3].to_le_bytes());
        }
    }
    b.extend(EDGES.into_iter().flat_map(u32::to_le_bytes));
    b
}
pub(super) fn packet(color: bool, edited: bool) -> Vec<u8> {
    let mut b = Vec::new();
    for x in [1_u32, 1, 5, 10, if color { 4 } else { 0 }] {
        b.extend(x.to_le_bytes());
    }
    for (i, mut p) in POS.into_iter().enumerate() {
        if edited && i == 3 {
            p[0] = 1.125;
        }
        b.extend(p.into_iter().flat_map(f32::to_le_bytes));
    }
    b.extend(NORMAL.into_iter().flatten().flat_map(f32::to_le_bytes));
    b.extend(UV.into_iter().flatten().flat_map(f32::to_le_bytes));
    if color {
        b.extend(COLOR.into_iter().flatten().flat_map(f32::to_le_bytes));
    }
    b.extend(EDGES.into_iter().flat_map(u32::to_le_bytes));
    b
}
pub(super) fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
pub(super) fn literal(e: &mut TriaEngine, color: bool) -> u32 {
    e.create_geometry(
        POS.into_iter().flatten().collect(),
        Some(EDGES.to_vec()),
        Some(NORMAL.into_iter().flatten().collect()),
        Some(UV.into_iter().flatten().collect()),
        None,
        color.then(|| COLOR.into_iter().flatten().collect()),
        None,
        Some("lines".into()),
    )
    .unwrap()
}
pub(super) fn bind(e: &mut TriaEngine, id: u32) {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "PLY edge graph",
        None,
        Some(id),
        Some(m),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
}
pub(super) fn assert_mesh(m: &MeshData) {
    assert_eq!(m.vertices().len(), 5);
    assert_eq!(m.indices(), EDGES);
    assert_eq!(m.vertices()[4].position.z.to_bits(), 0x80000000);
    assert_eq!(m.colors(), Some(COLOR.as_slice()));
}
#[test]
fn r94_ply_edges_raw_existing_import_and_legacy() {
    let mut e = owner();
    let plain = gold(false, false);
    let color = gold(true, false);
    let id = e.import_ply(&color).unwrap();
    let uncolored = e.import_ply(&plain).unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        packet(true, false)
    );
    assert_eq!(
        e.geometry_attributes_snapshot(uncolored, 2048).unwrap(),
        packet(false, false)
    );
    assert_mesh(&allocation(&e, id));
    e.remove_geometry(uncolored).unwrap();
    let manual = literal(&mut e, true);
    assert_eq!(
        e.geometry_attributes_snapshot(manual, 2048).unwrap(),
        packet(true, false)
    );
    e.remove_geometry(manual).unwrap();
    let c = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(c, 3, &[1.125, 0.5, 0.25], 2048)
        .unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(c, 2048).unwrap(),
        packet(true, true)
    );
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        packet(true, false)
    );
    e.remove_geometry(c).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    assert_eq!(
        e.export_geometry_ply(id, CAP).unwrap_err().0,
        "PLY export requires nonempty triangles or identity-indexed points"
    );
    let obj = e.export_geometry_obj(id, CAP).unwrap_err();
    // Selected bounded OBJ export rejects nonopaque source vertex colors.
    assert_eq!(obj.0, "OBJ export requires opaque linear RGB in [0, 1]");
    assert!(e.export_geometry_stl(id, CAP).is_err());
    assert_eq!(state(&e), before);
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        packet(true, false)
    );
    println!(
        "R94_PLY_EDGES_RAW case=healthy plain={} colored={} packet={} frame={} depth={} glb={} clone=true old_ply_denied=true old_stl_denied=true",
        hex(&plain),
        hex(&color),
        hex(&packet(true, false)),
        hex(&image.0),
        hex(&image
            .1
            .iter()
            .flat_map(|x| x.to_le_bytes())
            .collect::<Vec<_>>()),
        hex(&bytes)
    );
}
