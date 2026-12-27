//! Original local mesh/wire oracle and healthy legacy writer behavior.
use super::*;
use std::sync::Arc;
use tria::geometry::{PlyImportLimits, parse_ply_with_limits, to_ply};

pub(super) const CAP: u32 = 8 * 1024 * 1024;
pub(super) const POS: [f32; 9] = [-0.75, -0.5, 0., 0.75, -0.5, 0., 0.25, 0.75, 0.];
pub(super) const UV: [f32; 6] = [0.125, 0.25, 0.875, 0.25, 0.25, 0.875];
pub(super) const TRI: [u32; 3] = [0, 1, 2];
pub(super) const RGBA: [[f32; 4]; 3] = [[1., 0., 0., 0.25], [0., 1., 0., 0.5], [0., 0., 1., 1.]];
pub(super) const COLOR_OTHER: [[f32; 4]; 3] = [
    [0.25, 0.5, 0.75, 0.],
    [0.003_125, 0.125, 0.875, 0.5],
    [0.0625, 0.375, 0.625, 1.],
];
const PREFIX: &[u8] = b"ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n";
const COLOR: &[u8] =
    b"property float red\nproperty float green\nproperty float blue\nproperty float alpha\n";
const FACES: &[u8] = b"element face 1\nproperty list uchar uint vertex_indices\n";
const END: &[u8] = b"end_header\n";
const FILE_ROWS: [[f32; 8]; 3] = [
    [-0.75, -0.5, 0., 0., 0., 1., 0.125, 0.75],
    [0.75, -0.5, 0., 0., 0., 1., 0.875, 0.75],
    [0.25, 0.75, 0., 0., 0., 1., 0.25, 0.125],
];
const FACE_BYTES: [u8; 13] = [3, 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0];

pub(super) fn literal_file(points: bool, edited: bool) -> Vec<u8> {
    let mut head = PREFIX.to_vec();
    if !points {
        head.extend_from_slice(FACES);
    }
    head.extend_from_slice(END);
    let mut rows = FILE_ROWS;
    if edited {
        rows[1][0] = 0.625;
    }
    for r in rows {
        head.extend(r.into_iter().flat_map(f32::to_le_bytes));
    }
    if !points {
        head.extend(FACE_BYTES);
    }
    head
}

pub(super) fn check_color_file(bytes: &[u8], colors: [[f32; 4]; 3]) {
    let header = [PREFIX, COLOR, FACES, END].concat();
    assert_eq!(header.len(), 355);
    assert_eq!(bytes.len(), 512);
    assert_eq!(&bytes[..header.len()], header);
    let body = &bytes[header.len()..];
    for (i, row) in FILE_ROWS.iter().enumerate() {
        let floats = body[48 * i..48 * (i + 1)]
            .as_chunks::<4>()
            .0
            .iter()
            .copied()
            .map(f32::from_le_bytes)
            .collect::<Vec<_>>();
        assert_eq!(&floats[..8], row);
        for (stored, &linear) in floats[8..11].iter().zip(&colors[i][..3]) {
            let x = f64::from(linear);
            let expected = if x <= 0.003_130_8 {
                x * 12.92
            } else {
                1.055 * x.powf(1. / 2.4) - 0.055
            };
            assert!((f64::from(*stored) - expected).abs() <= 0.000_001);
        }
        assert_eq!(floats[11], colors[i][3]);
    }
    assert_eq!(&body[144..], FACE_BYTES);
}

pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(96, 80).unwrap();
    e.set_camera(0., 0., 3., 0., 0., 0., 0.9, 0.1, 20.).unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.stage.post_process.tone_map = tria::render::ToneMapMode::Linear;
    e
}

pub(super) fn create(
    e: &mut TriaEngine,
    mode: &str,
    indices: &[u32],
    colors: Option<[[f32; 4]; 3]>,
) -> u32 {
    e.create_geometry(
        POS.to_vec(),
        Some(indices.to_vec()),
        Some([0., 0., 1.].repeat(3)),
        Some(UV.to_vec()),
        None,
        colors.map(|c| c.into_iter().flatten().collect()),
        None,
        Some(mode.into()),
    )
    .unwrap()
}

pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    let h = e.geometries.get(id).unwrap().handle;
    Arc::clone(e.stage.meshes.get(h).unwrap())
}

pub(super) fn install(e: &mut TriaEngine, mesh: MeshData) -> u32 {
    let h = e.stage.meshes.insert(mesh);
    e.geometries.insert(Geometry::imported(h))
}

pub(super) fn bind(e: &mut TriaEngine, id: u32, x: f32) -> u32 {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "local triangle",
        None,
        Some(id),
        Some(m),
        &[x, 0., 0., 0., 0., 0., 1., 1.25, 0.75, 1.],
        true,
    )
    .unwrap()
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

pub(super) fn edit(e: &mut TriaEngine, id: u32) {
    e.update_geometry_positions_range(id, 1, &[0.625, -0.5, 0.], 1024)
        .unwrap();
}

#[test]
fn r77_ply_export_native_legacy_exact_and_edit_control() {
    let mut e = owner();
    let g = create(&mut e, "triangles", &TRI, None);
    let points = create(&mut e, "points", &TRI, None);
    let subset = create(&mut e, "points", &[2, 0, 2], None);
    let empty_faces = create(&mut e, "triangles", &[], None);
    let lines = create(&mut e, "lines", &[0, 1], None);
    let colored = create(&mut e, "triangles", &TRI, Some(RGBA));
    let other = create(&mut e, "triangles", &TRI, Some(COLOR_OTHER));
    let tri = literal_file(false, false);
    let point = literal_file(true, false);
    assert_eq!((tri.len(), point.len()), (383, 315));
    let before = state(&e);
    assert_eq!(to_ply(&allocation(&e, g)).unwrap(), tri);
    for id in [points, subset, empty_faces] {
        assert_eq!(to_ply(&allocation(&e, id)).unwrap(), point);
    }
    assert!(to_ply(&allocation(&e, lines)).is_err());
    let rgba_file = to_ply(&allocation(&e, colored)).unwrap();
    check_color_file(&rgba_file, RGBA);
    let other_file = to_ply(&allocation(&e, other)).unwrap();
    check_color_file(&other_file, COLOR_OTHER);
    assert_eq!(state(&e), before);
    let direct = parse_ply_with_limits(&tri, PlyImportLimits::default()).unwrap();
    assert_eq!(allocation(&e, g).as_ref(), &direct);
    let imported = e.import_ply(&tri).unwrap();
    assert_eq!(allocation(&e, imported).as_ref(), &direct);
    let p = e.import_ply(&point).unwrap();
    assert_eq!(allocation(&e, p).as_ref(), allocation(&e, points).as_ref());
    let mut reference = owner();
    let reference_id = reference.import_ply(&tri).unwrap();
    bind(&mut e, g, 0.125);
    bind(&mut reference, reference_id, 0.125);
    let rendered = frame(&mut e);
    assert_eq!(rendered, frame(&mut reference));
    // GLB writer receives the same visible local geometry and transformed node.
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(glb, reference.export_scene_glb(false).unwrap());
    let old = allocation(&e, g);
    let copy = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(
        to_ply(&allocation(&e, g)).unwrap(),
        literal_file(false, true)
    );
    assert_eq!(to_ply(&allocation(&e, copy)).unwrap(), tri);
    assert_eq!(to_ply(&old).unwrap(), tri);
    println!(
        "R77_PLY_EXPORT_NATIVE control=legacy tri={} point={} edited={} colors={} other={} rgba={:016x} depth={} glb={} legacy_loss=true line_reject=true",
        fnv(&tri),
        fnv(&point),
        fnv(&literal_file(false, true)),
        fnv(&rgba_file),
        fnv(&other_file),
        fnv(&rendered.0),
        rendered.1.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}
