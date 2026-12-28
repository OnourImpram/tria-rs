//! Literal ordinary OBJ wire controls independent of the bounded writer.
use super::*;
use std::sync::Arc;
use tria::geometry::{to_obj, to_ply, to_stl};

pub(super) const CAP: u32 = 8 * 1024 * 1024;
pub(super) const P: [[f32; 3]; 4] = [[0., 0., 0.], [2., 0., 0.], [0., 1., 0.], [3., 3., 0.]];
pub(super) const UV: [[f32; 2]; 4] = [[0., 0.25], [1., 0.5], [0.5, 1.], [0.25, 0.]];
pub(super) const TRI: [u32; 6] = [0, 1, 2, 2, 1, 0];
pub(super) const LINE: [u32; 8] = [0, 1, 1, 0, 1, 2, 1, 2];
pub(super) const POINT: [u32; 3] = [2, 0, 2];
// Independent literal file-oriented UVs, one-based references and record order.
pub(super) const TRI_WIRE: &str = "# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nf 1/1/1 2/2/2 3/3/3\nf 3/3/3 2/2/2 1/1/1\n";
pub(super) const LINE_WIRE: &str = "# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nl 1/1 2/2\nl 2/2 1/1\nl 2/2 3/3\nl 2/2 3/3\n";
pub(super) const POINT_WIRE: &str =
    "# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\np 3\np 1\np 3\n";
pub(super) const EDITED_WIRE: &str = "# Tria.rs\nv 0 0 0\nv 3 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nf 1/1/1 2/2/2 3/3/3\nf 3/3/3 2/2/2 1/1/1\n";
pub(super) const COLORS: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0.25, 0.5, 1., 1.],
    [0., 0., 1., 1.],
];
pub(super) fn mesh(topology: Topology, ix: &[u32]) -> MeshData {
    let vertices = P
        .iter()
        .zip(UV)
        .map(|(&p, uv)| Vertex {
            position: Vec3::from(p),
            normal: Vec3::Z,
            uv,
        })
        .collect();
    MeshData::from_vertices_with_topology(vertices, ix.to_vec(), topology).unwrap()
}
pub(super) fn cases() -> [(Topology, &'static [u32], &'static str); 3] {
    [
        (Topology::TriangleList, &TRI, TRI_WIRE),
        (Topology::LineList, &LINE, LINE_WIRE),
        (Topology::PointList, &POINT, POINT_WIRE),
    ]
}
pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(80, 64).unwrap();
    e.set_camera(1., 0.5, 8., 1., 0.5, 0., 0.9, 0.1, 30.)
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
pub(super) fn bind(e: &mut TriaEngine, g: u32) {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "local OBJ",
        None,
        Some(g),
        Some(m),
        &[0.25, 0., 0., 0., 0., 0., 1., 1.25, 0.75, 1.],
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
    assert_eq!(rgba.len(), 80 * 64 * 4);
    assert_eq!(depth.len(), 80 * 64);
    assert!(depth.iter().any(|&z| z < 1.));
    assert!(
        rgba.as_chunks::<4>()
            .0
            .iter()
            .any(|v| v[..3].iter().any(|&x| x > 40))
    );
    (rgba, depth)
}
pub(super) fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, v| {
        (h ^ u64::from(*v)).wrapping_mul(0x100000001b3)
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
pub(super) fn edit(e: &mut TriaEngine, g: u32) {
    e.update_geometry_positions_range(g, 1, &[3., 0., 0.], 1024)
        .unwrap();
}
pub(super) fn rgb_rows(text: &str) {
    let rows: Vec<_> = text.lines().filter(|x| x.starts_with("v ")).collect();
    assert_eq!(rows.len(), 4);
    for ((row, pos), color) in rows.iter().zip(P).zip(COLORS) {
        let f: Vec<_> = row.split_whitespace().collect();
        assert_eq!(f.len(), 7);
        assert_eq!([f[1], f[2], f[3]].map(|x| x.parse::<f32>().unwrap()), pos);
        for (&c, v) in color[..3].iter().zip(&f[4..7]) {
            let linear = f64::from(c);
            let expected = if linear <= 0.0031308 {
                12.92 * linear
            } else {
                1.055 * linear.powf(1. / 2.4) - 0.055
            };
            assert!((v.parse::<f64>().unwrap() - expected).abs() < 1e-5);
        }
    }
}

#[test]
fn r84_obj_export_native_legacy_order_and_rgb() {
    for (topology, ix, wire) in cases() {
        assert_eq!(to_obj(&mesh(topology, ix)).unwrap(), wire);
        let mut colored = mesh(topology, ix);
        colored.set_colors(Some(COLORS.to_vec())).unwrap();
        let opaque = to_obj(&colored).unwrap();
        rgb_rows(&opaque);
        let half = COLORS.map(|[r, g, b, _]| [r, g, b, 0.5]);
        colored.set_colors(Some(half.to_vec())).unwrap();
        assert_eq!(to_obj(&colored).unwrap(), opaque);
    }
    assert_eq!(
        to_obj(&MeshData::from_vertices(Vec::new(), Vec::new()).unwrap()).unwrap(),
        "# Tria.rs\n"
    );
    for topology in [Topology::LineList, Topology::PointList] {
        assert!(to_obj(&mesh(topology, &[])).is_err());
    }
    println!(
        "R84_OBJ_NATIVE case=healthy-wire triangle={} line={} point={} rgb=true legacy_alpha_omitted=true empty_legacy=true",
        hex(TRI_WIRE.as_bytes()),
        hex(LINE_WIRE.as_bytes()),
        hex(POINT_WIRE.as_bytes())
    );
}

#[test]
fn r84_obj_export_native_legacy_static_scene_and_range() {
    let mut e = owner();
    let m = mesh(Topology::TriangleList, &TRI);
    let g = install(&mut e, m.clone());
    assert_eq!(e.export_geometry_ply(g, CAP).unwrap(), to_ply(&m).unwrap());
    assert_eq!(e.export_geometry_stl(g, CAP).unwrap(), to_stl(&m).unwrap());
    bind(&mut e, g);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let original = allocation(&e, g);
    assert_eq!(to_obj(&original).unwrap(), TRI_WIRE);
    assert_eq!(state(&e), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    let clone = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(to_obj(&allocation(&e, g)).unwrap(), EDITED_WIRE);
    assert_eq!(to_obj(&allocation(&e, clone)).unwrap(), TRI_WIRE);
    assert_eq!(to_obj(&original).unwrap(), TRI_WIRE);
    println!(
        "R84_OBJ_NATIVE case=healthy-scene edited={} rgba={:016x} depth={} glb={:016x} ply_stl=true range=true clone=true",
        hex(EDITED_WIRE.as_bytes()),
        fnv(&image.0),
        image.1.iter().filter(|&&z| z < 1.).count(),
        fnv(&glb)
    );
}
