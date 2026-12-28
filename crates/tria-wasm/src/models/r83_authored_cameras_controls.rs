//! Independent authored camera wire and retained raw/native controls.
use super::*;
use tria::assets::GltfCameraProjection;

pub(super) const SOURCE: &str = r#"{"asset":{"version":"2.0"},"cameras":[{"name":"duplicate","type":"perspective","perspective":{"aspectRatio":1.5,"yfov":0.75,"znear":0.25,"zfar":16}},{"name":"duplicate","type":"orthographic","orthographic":{"xmag":2,"ymag":1,"znear":0,"zfar":20}},{"type":"perspective","perspective":{"yfov":1,"znear":0.5}},{"name":"","type":"orthographic","orthographic":{"xmag":-2,"ymag":1,"znear":-0.0,"zfar":12}}],"nodes":[{"name":"rig","translation":[3,0,0],"children":[1,2]},{"name":"front","camera":0,"translation":[0,0,4]},{"name":"shared","camera":0,"translation":[1,0,4]},{"name":"ortho","camera":1,"translation":[0,2,5]},{"name":"infinite","camera":2},{"name":"excluded","camera":0}],"scenes":[{"nodes":[0,3,4]},{"nodes":[5]}],"scene":0}"#;
pub(super) const LIMIT: u32 = 2 << 20;
pub(super) const RECORD_LIMIT: usize = 16_384;
pub(super) const NAME_LIMIT: usize = 1 << 20;
pub(super) const NAME: &str = "\u{feff}Καμέρα Ç📷\"\0\n";
pub(super) const ORDINALS: [u32; 5] = [1, 2, 3, 4, 5];
pub(super) const CAMERAS: [u32; 5] = [0, 0, 1, 2, 0];
pub(super) const NAMES: [&str; 4] = ["front", "shared", "ortho", "infinite"];
pub(super) const XYZ: [[f32; 3]; 4] = [[3., 0., 4.], [4., 0., 4.], [0., 2., 5.], [0., 0., 0.]];
pub(super) const TRS: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];

pub(super) fn glb(source: &str) -> Vec<u8> {
    let n = source.len().next_multiple_of(4);
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(((20 + n) as u32).to_le_bytes());
    out.extend((n as u32).to_le_bytes());
    out.extend(b"JSON");
    out.extend(source.as_bytes());
    out.resize(20 + n, b' ');
    out
}

pub(super) fn named_source(name_json: &str) -> String {
    format!(
        r#"{{"asset":{{"version":"2.0"}},"cameras":[{{"name":{name_json},"type":"perspective","perspective":{{"yfov":1,"znear":0.5}}}}],"scenes":[{{}}]}}"#
    )
}

pub(super) fn many_source(n: usize, bound: bool) -> String {
    let mut source = String::from(r#"{"asset":{"version":"2.0"},"cameras":["#);
    for i in 0..n {
        if i != 0 {
            source.push(',');
        }
        source.push_str(r#"{"type":"perspective","perspective":{"yfov":1,"znear":0.5}}"#);
    }
    if bound {
        source.push_str(r#"],"nodes":[{"name":"cap-bound","camera":0}],"scenes":[{"nodes":[0]}]}"#);
    } else {
        source.push_str(r#"],"scenes":[{}]}"#);
    }
    source
}

pub(super) fn find(e: &TriaEngine, root: u32, name: &str) -> u32 {
    let ids = e.find_nodes(Some(name.to_owned()), Some(root)).unwrap();
    assert_eq!(ids.len(), 1);
    ids[0]
}

pub(super) fn ids(e: &TriaEngine, m: u32) -> [Option<u32>; 5] {
    let root = e.model_root(m).unwrap();
    assert!(
        e.find_nodes(Some("excluded".into()), Some(root))
            .unwrap()
            .is_empty()
    );
    let mut out = [None; 5];
    for (i, name) in NAMES.into_iter().enumerate() {
        let id = find(e, root, name);
        assert_eq!(e.node_local_to_world(id, &[0., 0., 0.]).unwrap(), XYZ[i]);
        out[i] = Some(id);
    }
    out
}

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(48, 40).unwrap();
    e.set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let geometry = e.primitive_geometry("box").unwrap();
    let material = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "ordinary visible",
        None,
        Some(geometry),
        Some(material),
        &TRS,
        true,
    )
    .unwrap();
    e
}

pub(super) fn frame(e: &mut TriaEngine) -> Vec<u8> {
    let bytes = e.render_cpu().unwrap();
    assert_eq!(bytes.len(), 48 * 40 * 4);
    let (pixels, remainder) = bytes.as_chunks::<4>();
    assert!(remainder.is_empty());
    assert!(pixels.iter().any(|p| p[0] > 40));
    bytes
}

type Snapshot = (String, Vec<u8>, Vec<u8>, String, Vec<f32>, [usize; 6]);
pub(super) fn snapshot(e: &TriaEngine) -> Snapshot {
    (
        e.export_scene_json().unwrap(),
        e.export_scene_glb(false).unwrap(),
        e.export_scene_glb(true).unwrap(),
        e.telemetry_json(),
        e.camera_values(),
        [
            e.models.len(),
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len(),
            e.stage.scene.len(),
        ],
    )
}

pub(super) fn hex_bytes(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut hex = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut hex, "{b:02x}").unwrap();
    }
    hex
}

pub(super) fn put(out: &mut Vec<u8>, n: u32) {
    out.extend(n.to_le_bytes());
}
pub(super) fn raw_packet(binding: [Option<u32>; 5]) -> Vec<u8> {
    let mut out = Vec::new();
    for w in [1, 4, 5, 18] {
        put(&mut out, w);
    }
    let definitions = [
        ([0, 7, 0, 9], [0.75_f32, 0.25, 1.5, 16.]),
        ([1, 1, 9, 9], [2., 1., 0., 20.]),
        ([0, 0, 18, 0], [1., 0.5, 0., 0.]),
        ([1, 1, 18, 0], [-2., 1., -0., 12.]),
    ];
    for (head, values) in definitions {
        for n in head {
            put(&mut out, n);
        }
        for n in values {
            put(&mut out, n.to_bits());
        }
    }
    for ((source, camera), id) in ORDINALS.into_iter().zip(CAMERAS).zip(binding) {
        for w in [source, camera, u32::from(id.is_some()), id.unwrap_or(0)] {
            put(&mut out, w);
        }
    }
    out.extend(b"duplicateduplicate");
    assert_eq!(out.len(), 242);
    out
}

pub(super) fn named_packet(name: &str) -> Vec<u8> {
    let mut out = Vec::new();
    for w in [
        1,
        1,
        0,
        name.len() as u32,
        0,
        1,
        0,
        name.len() as u32,
        1_f32.to_bits(),
        0.5_f32.to_bits(),
        0,
        0,
    ] {
        put(&mut out, w);
    }
    out.extend(name.as_bytes());
    out
}

#[test]
fn r83_camera_native_existing_metadata_and_active_view() {
    let source = glb(SOURCE);
    println!(
        "R83_CAM_NATIVE_WIRE json={} glb={}",
        hex_bytes(SOURCE.as_bytes()),
        hex_bytes(&source)
    );
    let parsed = load_gltf_with_sampler_filters(&source, Limits::default(), |_| None).unwrap();
    let json =
        load_gltf_with_sampler_filters(SOURCE.as_bytes(), Limits::default(), |_| None).unwrap();
    assert_eq!(parsed.cameras(), json.cameras());
    assert_eq!(parsed.camera_bindings(), json.camera_bindings());
    let cameras = parsed.cameras();
    assert_eq!(cameras.len(), 4);
    assert_eq!(cameras[0].name.as_deref(), Some("duplicate"));
    assert_eq!(cameras[1].name.as_deref(), Some("duplicate"));
    assert_eq!(cameras[2].name, None);
    assert_eq!(cameras[3].name.as_deref(), Some(""));
    assert_eq!(
        cameras[0].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: Some(1.5),
            yfov: 0.75,
            znear: 0.25,
            zfar: Some(16.)
        }
    );
    assert_eq!(
        cameras[1].projection,
        GltfCameraProjection::Orthographic {
            xmag: 2.,
            ymag: 1.,
            znear: 0.,
            zfar: 20.
        }
    );
    assert_eq!(
        cameras[2].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: None,
            yfov: 1.,
            znear: 0.5,
            zfar: None
        }
    );
    match cameras[3].projection {
        GltfCameraProjection::Orthographic {
            xmag,
            ymag,
            znear,
            zfar,
        } => {
            assert_eq!([xmag, ymag, zfar], [-2., 1., 12.]);
            assert_eq!(znear.to_bits(), (-0_f32).to_bits());
        }
        _ => panic!("wrong retained camera kind"),
    }
    assert_eq!(
        parsed
            .camera_bindings()
            .iter()
            .map(|b| b.source_node as u32)
            .collect::<Vec<_>>(),
        ORDINALS
    );
    assert_eq!(
        parsed
            .camera_bindings()
            .iter()
            .map(|b| b.camera_index as u32)
            .collect::<Vec<_>>(),
        CAMERAS
    );
    let mut e = engine();
    let before = frame(&mut e);
    let active = e.camera_values();
    let m = e.load_glb(&source, "camera rig", false).unwrap();
    let live = ids(&e, m);
    assert_eq!(live.iter().flatten().count(), 4);
    assert!(e.model_clips(m).unwrap().is_empty());
    assert!(e.model_materials(m).unwrap().is_empty());
    assert_eq!(e.camera_values(), active);
    assert_eq!(frame(&mut e), before);
    let plain = e.export_scene_glb(false).unwrap();
    let active_file = e.export_scene_glb(true).unwrap();
    assert!(
        load_gltf_with_sampler_filters(&plain, Limits::default(), |_| None)
            .unwrap()
            .cameras()
            .is_empty()
    );
    assert_eq!(
        load_gltf_with_sampler_filters(&active_file, Limits::default(), |_| None)
            .unwrap()
            .cameras()
            .len(),
        1
    );
    println!(
        "R83_CAM_NATIVE healthy=metadata defs=4 bindings=5 selected=4 signed_zero=true duplicate_names=true active_frame_exact=true ordinary_export=true"
    );
}

#[test]
fn r83_camera_native_existing_large_metadata_and_unbound() {
    let mut e = TriaEngine::new(8, 8).unwrap();
    for (n, bound) in [
        (RECORD_LIMIT, false),
        (RECORD_LIMIT + 1, false),
        (RECORD_LIMIT - 1, true),
        (RECORD_LIMIT, true),
    ] {
        let glb = glb(&many_source(n, bound));
        let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
        assert_eq!(parsed.cameras().len(), n);
        assert_eq!(parsed.camera_bindings().len(), usize::from(bound));
        let m = e.load_glb(&glb, "metadata only", false).unwrap();
        e.remove_node(e.model_root(m).unwrap()).unwrap();
    }
    for n in [NAME_LIMIT, NAME_LIMIT + 1] {
        let name = format!("\"{}\"", "q".repeat(n));
        let glb = glb(&named_source(&name));
        let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
        assert_eq!(parsed.cameras()[0].name.as_ref().unwrap().len(), n);
        let m = e.load_glb(&glb, "metadata only", false).unwrap();
        e.remove_node(e.model_root(m).unwrap()).unwrap();
    }
    assert_eq!(e.models.len(), 0);
    assert_eq!(e.nodes.len(), 0);
    println!(
        "R83_CAM_NATIVE healthy=retention_limits legacy_count_at_and_over=true legacy_combined_at_and_over=true legacy_name_at_and_over=true retirement=true"
    );
}
