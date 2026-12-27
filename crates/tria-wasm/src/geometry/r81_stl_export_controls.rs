//! Original ordered-facet wire oracle and existing local static geometry controls.
use super::*;
use std::sync::Arc;
use tria::geometry::{parse_stl, to_ply, to_stl};

pub(super) const CAP: u32 = 8 * 1024 * 1024;
pub(super) const POS: [[f32; 3]; 5] = [
    [1., 2., 3.],
    [3., 2., 3.],
    [1., 5., 3.],
    [1., 2., 7.],
    [10., 11., 12.],
];
pub(super) const TRI: [u32; 9] = [2, 0, 1, 0, 3, 1, 2, 1, 0];
const UV: [[f32; 2]; 5] = [
    [0.125, 0.25],
    [0.875, 0.25],
    [0.25, 0.875],
    [0.5, 0.25],
    [0.75, 0.5],
];

// These literal wire rows are NOT generated from mesh vertices or its index
// stream. Their oriented facet normals follow three axis-aligned face planes.
pub(super) fn rows(edited: bool) -> [[[f32; 3]; 4]; 3] {
    let b = if edited { [4., 2., 3.] } else { [3., 2., 3.] };
    [
        [[0., 0., 1.], [1., 5., 3.], [1., 2., 3.], b],
        [[0., 1., 0.], [1., 2., 3.], [1., 2., 7.], b],
        [[0., 0., -1.], [1., 5., 3.], b, [1., 2., 3.]],
    ]
}
pub(super) fn header(count: u32) -> Vec<u8> {
    let mut b = b"Tria.rs binary".to_vec();
    b.resize(80, 0);
    b.extend(count.to_le_bytes());
    b
}
pub(super) fn literal(edited: bool) -> Vec<u8> {
    let mut b = header(3);
    for face in rows(edited) {
        b.extend(face.into_iter().flatten().flat_map(f32::to_le_bytes));
        b.extend([0, 0]);
    }
    assert_eq!(b.len(), 234);
    b
}
pub(super) fn mesh(indices: &[u32], topology: Topology) -> MeshData {
    let vertices = POS
        .iter()
        .zip(UV)
        .map(|(&p, uv)| Vertex {
            position: Vec3::from(p),
            // Authored shading normal is not any wire facet normal.
            normal: Vec3::X,
            uv,
        })
        .collect();
    MeshData::from_vertices_with_topology(vertices, indices.to_vec(), topology).unwrap()
}
pub(super) fn assert_roundtrip(m: &MeshData, edited: bool) {
    assert_eq!(m.topology(), Topology::TriangleList);
    assert_eq!(m.vertices().len(), 9);
    assert_eq!(m.indices(), [0, 1, 2, 3, 4, 5, 6, 7, 8]);
    assert!(m.colors().is_none());
    for (vertices, face) in m.vertices().as_chunks::<3>().0.iter().zip(rows(edited)) {
        for (vertex, p) in vertices.iter().zip(face[1..].iter()) {
            assert_eq!(vertex.position.to_array(), *p);
            assert_eq!(vertex.normal.to_array(), face[0]);
            assert_eq!(vertex.uv, [0., 0.]);
        }
    }
}
pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(96, 80).unwrap();
    e.set_camera(2., 3., 14., 2., 3., 3., 0.9, 0.1, 30.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.stage.post_process.tone_map = tria::render::ToneMapMode::Linear;
    e
}
pub(super) fn install(e: &mut TriaEngine, mesh: MeshData) -> u32 {
    let h = e.stage.meshes.insert(mesh);
    e.geometries.insert(Geometry::imported(h))
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    let h = e.geometries.get(id).unwrap().handle;
    Arc::clone(e.stage.meshes.get(h).unwrap())
}
pub(super) fn bind(e: &mut TriaEngine, id: u32) {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "local facets",
        None,
        Some(id),
        Some(m),
        &[0.125, 0., 0., 0., 0., 0., 1., 1.25, 0.75, 1.],
        true,
    )
    .unwrap();
}
pub(super) fn state(e: &TriaEngine) -> ([usize; 5], String, String) {
    (
        [
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.materials.len(),
            e.textures.len(),
        ],
        e.export_scene_json().unwrap(),
        e.telemetry_json(),
    )
}
pub(super) fn frame(e: &mut TriaEngine) -> (Vec<u8>, Vec<f32>) {
    let rgba = e.render_cpu().unwrap();
    let depth = e.framebuffer.as_ref().unwrap().depth().to_vec();
    assert_eq!(rgba.len(), 96 * 80 * 4);
    assert_eq!(depth.len(), 96 * 80);
    assert!(depth.iter().any(|&v| v < 1.));
    assert!(
        rgba.as_chunks::<4>()
            .0
            .iter()
            .any(|v| v[..3].iter().any(|&x| x > 40))
    );
    (rgba, depth)
}
pub(super) fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |hash, v| {
        (hash ^ u64::from(*v)).wrapping_mul(0x100000001b3)
    })
}
pub(super) fn hex(b: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(b.len() * 2);
    for v in b {
        write!(out, "{v:02x}").unwrap();
    }
    out
}
pub(super) fn edit(e: &mut TriaEngine, id: u32) {
    e.update_geometry_positions_range(id, 1, &[4., 2., 3.], 1024)
        .unwrap();
}

#[test]
fn r81_stl_export_native_legacy_wire_reader_and_range_control() {
    let mut e = owner();
    let m = mesh(&TRI, Topology::TriangleList);
    let g = install(&mut e, m.clone());
    let wire = literal(false);
    let edited = literal(true);
    assert_eq!(fnv(&wire), 0xcede50b6dfc4b385);
    assert_eq!(fnv(&edited), 0xaf992efcf6d6c845);
    assert_eq!(to_stl(&m).unwrap(), wire);
    let mut colored = m.clone();
    colored
        .set_colors(Some(vec![[1., 0., 0., 0.5]; 5]))
        .unwrap();
    // Existing native STL writer intentionally remains colorless.
    assert_eq!(to_stl(&colored).unwrap(), wire);
    for (topology, indices) in [
        (Topology::PointList, &[0][..]),
        (Topology::LineList, &[0, 1][..]),
    ] {
        assert!(to_stl(&mesh(indices, topology)).is_err());
    }
    assert_eq!(
        to_stl(&mesh(&[], Topology::TriangleList)).unwrap(),
        header(0)
    );
    let decoded = parse_stl(&wire).unwrap();
    assert_roundtrip(&decoded, false);
    let imported = e.import_stl(&wire).unwrap();
    assert_eq!(allocation(&e, imported).as_ref(), &decoded);
    assert_eq!(to_stl(&decoded).unwrap(), wire);
    let ply = e.export_geometry_ply(g, CAP).unwrap();
    assert_eq!(ply, to_ply(&m).unwrap());
    bind(&mut e, g);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let original = allocation(&e, g);
    assert_eq!(to_stl(&original).unwrap(), wire);
    assert_eq!(state(&e), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    let clone = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(to_stl(&allocation(&e, g)).unwrap(), edited);
    assert_eq!(to_stl(&allocation(&e, clone)).unwrap(), wire);
    assert_eq!(to_stl(&original).unwrap(), wire);
    println!(
        "R81_STL_EXPORT_NATIVE case=legacy wire={} edited={} ply={:016x} rgba={:016x} depth={} glb={} topology=true colored_legacy=true empty_legacy=true range=true",
        hex(&wire),
        hex(&edited),
        fnv(&ply),
        fnv(&image.0),
        image.1.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}
