//! Original STL data and independent literal geometry, shared by test-only host scopes.
use super::*;
use std::sync::Arc;
use tria::geometry::parse_stl;

pub(super) const A: [f32; 3] = [-0.75, -0.75, 0.];
pub(super) const B: [f32; 3] = [0., -0.75, 0.];
pub(super) const C: [f32; 3] = [0., 0.75, 0.];
pub(super) const D: [f32; 3] = [-0.75, 0.75, 0.];
pub(super) const E: [f32; 3] = [0.75, -0.75, 0.];
pub(super) const F: [f32; 3] = [0.75, 0.75, 0.5];
const FACETS: [[[f32; 3]; 3]; 4] = [[A, B, C], [A, C, D], [B, E, C], [E, F, C]];
pub(super) const COLORED_POS: [[f32; 3]; 10] = [A, B, C, D, B, E, C, E, F, C];
const PLAIN_POS: [[f32; 3]; 8] = [A, B, C, D, E, E, F, C];
pub(super) const COLORED_IDS: [u32; 12] = [0, 1, 2, 0, 2, 3, 4, 5, 6, 7, 8, 9];
const PLAIN_IDS: [u32; 12] = [0, 1, 2, 0, 2, 3, 1, 4, 2, 5, 6, 7];
pub(super) const ASCII: &[u8] = b"SOLID original\r\nFACET NORMAL 0 0 -1\r\nOUTER LOOP\r\nVERTEX -0.75 -0.75 0\r\nVERTEX 0 -0.75 0\r\nVERTEX 0 0.75 0\r\nENDLOOP\r\nENDFACET\r\nENDSOLID original\r\n";

pub(super) fn binary(marker: &str) -> Vec<u8> {
    let mut bytes = vec![0; 80];
    // Binary length wins even when the literal header begins with solid.
    bytes[..5].copy_from_slice(b"solid");
    match marker {
        "complete" => {
            bytes[12..18].copy_from_slice(b"COLOR=");
            bytes[18..22].copy_from_slice(&[255, 0, 0, 127]);
        }
        "partial" => bytes[74..80].copy_from_slice(b"COLOR="),
        "none" => {}
        _ => panic!("unknown fixture marker"),
    }
    bytes.extend(4u32.to_le_bytes());
    for (i, face) in FACETS.into_iter().enumerate() {
        // Deliberately opposite file normals: the nondegenerate geometry controls.
        bytes.extend([0.0f32, 0., -1.].into_iter().flat_map(f32::to_le_bytes));
        bytes.extend(face.into_iter().flatten().flat_map(f32::to_le_bytes));
        let attribute: u16 = if i < 2 { 0x8000 } else { 31 << 5 };
        bytes.extend(attribute.to_le_bytes());
    }
    assert_eq!(bytes.len(), 284);
    bytes
}

pub(super) fn bad_files() -> Vec<(&'static str, Vec<u8>)> {
    let bytes = binary("complete");
    let mut huge = bytes.clone();
    huge[80..84].copy_from_slice(&u32::MAX.to_le_bytes());
    let mut nonfinite = bytes.clone();
    nonfinite[96..100].copy_from_slice(&f32::NAN.to_le_bytes());
    vec![
        ("truncated", bytes[..283].to_vec()),
        ("declared_count", huge),
        ("nonfinite_position", nonfinite),
        ("ascii_short", b"solid a\nvertex 0 0 0\nendfacet\n".to_vec()),
        ("wrong_format", b"not a mesh\n".to_vec()),
    ]
}

fn normal(i: usize, count: usize) -> Vec3 {
    if i + 3 < count {
        Vec3::Z
    } else {
        let r = 14.0_f32.sqrt().recip();
        Vec3::new(-2. * r, -r, 3. * r)
    }
}

pub(super) fn colored_stream() -> Vec<[f32; 4]> {
    let a = f32::from(127u8) / 255.;
    (0..COLORED_POS.len())
        .map(|i| {
            if i < 4 {
                [1., 0., 0., a]
            } else {
                [0., 1., 0., a]
            }
        })
        .collect()
}

pub(super) fn literal(mesh: &MeshData, colored: bool) {
    let positions: &[[f32; 3]] = if colored { &COLORED_POS } else { &PLAIN_POS };
    let indices: &[u32] = if colored { &COLORED_IDS } else { &PLAIN_IDS };
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), positions.len());
    assert_eq!(mesh.indices(), indices);
    for (i, (v, p)) in mesh.vertices().iter().zip(positions).enumerate() {
        assert_eq!(v.position.to_array(), *p);
        assert!((v.normal - normal(i, positions.len())).length() < 2e-6);
        assert_eq!(v.uv, [0., 0.]);
    }
    let colors = colored_stream();
    if colored {
        assert_eq!(mesh.colors(), Some(colors.as_slice()));
    } else {
        assert!(mesh.colors().is_none());
    }
    assert!(mesh.uv1().is_none() && mesh.tangents().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none());
    assert!(mesh.morph_targets().is_empty());
}

pub(super) fn mesh(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    let handle = e.geometries.get(id).unwrap().handle;
    Arc::clone(e.stage.meshes.get(handle).unwrap())
}

pub(super) fn direct(e: &mut TriaEngine) -> u32 {
    // Independent literal stream, not parsed STL or readback of the loader.
    let n = (0..COLORED_POS.len())
        .flat_map(|i| normal(i, COLORED_POS.len()).to_array())
        .collect();
    e.create_geometry(
        COLORED_POS.into_iter().flatten().collect(),
        Some(COLORED_IDS.to_vec()),
        Some(n),
        None,
        None,
        Some(colored_stream().into_iter().flatten().collect()),
        None,
        None,
    )
    .unwrap()
}

pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(81, 63).unwrap();
    e.set_camera(0., 0., 3., 0., 0., 0., 0.9, 0.1, 20.).unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.stage.post_process.tone_map = tria::render::ToneMapMode::Linear;
    e
}

pub(super) fn bind(e: &mut TriaEngine, id: u32) -> u32 {
    let material = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "original STL mesh",
        None,
        Some(id),
        Some(material),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap()
}

pub(super) fn state(e: &TriaEngine) -> (usize, usize, usize, usize, usize, String) {
    (
        e.geometries.len(),
        e.stage.meshes.len(),
        e.nodes.len(),
        e.materials.len(),
        e.textures.len(),
        e.export_scene_json().unwrap(),
    )
}

pub(super) fn frame(e: &mut TriaEngine) -> (Vec<u8>, Vec<f32>) {
    let rgba = e.render_cpu().unwrap();
    let depth = e.framebuffer.as_ref().unwrap().depth().to_vec();
    assert_eq!(rgba.len(), 81 * 63 * 4);
    assert_eq!(depth.len(), 81 * 63);
    assert!(depth.iter().filter(|&&z| z < 1.).count() > 500);
    assert!(
        rgba.as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[0] > 200 && p[1] < 30)
    );
    assert!(
        rgba.as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[1] > 200 && p[0] < 30)
    );
    (rgba, depth)
}

#[test]
fn r69_stl_legacy_parser_literal_formats() {
    let colored = parse_stl(&binary("complete")).unwrap();
    literal(&colored, true);
    let plain = parse_stl(&binary("none")).unwrap();
    literal(&plain, false);
    assert_eq!(parse_stl(&binary("partial")).unwrap(), plain);
    let mut trailing = binary("complete");
    trailing.extend_from_slice(b"trailing");
    assert_eq!(parse_stl(&trailing).unwrap(), colored);
    let ascii = parse_stl(ASCII).unwrap();
    assert_eq!(ascii.indices(), &[0, 1, 2]);
    assert_eq!(ascii.topology(), Topology::TriangleList);
    assert!(ascii.colors().is_none());
    for (v, p) in ascii.vertices().iter().zip([A, B, C]) {
        assert_eq!(v.position.to_array(), p);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, [0., 0.]);
    }
    for (_, bad) in bad_files() {
        assert!(parse_stl(&bad).is_err());
    }
    println!(
        "R69_STL_NATIVE_PRIOR formats=5 colored_vertices=10 plain_vertices=8 indices=12 hard_normal=true colors_linear=true alpha=true malformed=5"
    );
}

#[test]
fn r69_stl_legacy_independent_geometry_and_cpu() {
    let mut direct_engine = owner();
    let reference = direct(&mut direct_engine);
    literal(&mesh(&direct_engine, reference), true);
    bind(&mut direct_engine, reference);
    let expected = frame(&mut direct_engine);

    // The old workflow can parse and attach with native access, without the new ABI.
    let mut parsed_engine = owner();
    let before = state(&parsed_engine);
    let parsed = parse_stl(&binary("complete")).unwrap();
    let handle = parsed_engine.stage.meshes.insert(parsed);
    let id = parsed_engine.geometries.insert(Geometry::imported(handle));
    let after = state(&parsed_engine);
    assert_eq!((after.0, after.1), (before.0 + 1, before.1 + 1));
    assert_eq!(
        (after.2, after.3, after.4, &after.5),
        (before.2, before.3, before.4, &before.5)
    );
    assert_eq!(frame_after_bind(&mut parsed_engine, id), expected);
    let clone = parsed_engine.clone_geometry(id).unwrap();
    assert_ne!(clone, id);
    assert_eq!(
        mesh(&parsed_engine, clone).as_ref(),
        mesh(&parsed_engine, id).as_ref()
    );
    parsed_engine.remove_geometry(clone).unwrap();
    assert!(parsed_engine.remove_geometry(id).is_err());
    println!(
        "R69_STL_NATIVE_PRIOR route=manual_native geometry_only=true literal_reference=true rgba_depth_exact=true no_auto_node_material=true clone_and_in_use=true"
    );
}

fn frame_after_bind(e: &mut TriaEngine, id: u32) -> (Vec<u8>, Vec<f32>) {
    bind(e, id);
    frame(e)
}
