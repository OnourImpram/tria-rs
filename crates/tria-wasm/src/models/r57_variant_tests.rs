use super::*;
use std::cell::Cell;

const URI: &str = "mesh%20data  A.bin";
const DOC: &str = r#"{"asset":{"version":"2.0"},
"extensionsUsed":["KHR_materials_variants","KHR_materials_unlit"],
"extensionsRequired":["KHR_materials_variants"],
"extensions":{"KHR_materials_variants":{"variants":[{"name":"Colorway"},{"name":"Colorway"},{"name":""}]}},
"buffers":[{"byteLength":36,"uri":"mesh%20data  A.bin"}],
"bufferViews":[{"buffer":0,"byteLength":36}],
"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-1,-1,0],"max":[1,1,0]}],
"materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"extensions":{"KHR_materials_unlit":{}}},
{"pbrMetallicRoughness":{"baseColorFactor":[0,1,0,1]},"extensions":{"KHR_materials_unlit":{}}},
{"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"extensions":{"KHR_materials_unlit":{}}}],
"meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0,
"extensions":{"KHR_materials_variants":{"mappings":[{"material":1,"variants":[0]},{"material":2,"variants":[1]}]}}}]}],
"nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}"#;

fn bin() -> Vec<u8> {
    [-1_f32, -1., 0., 1., -1., 0., 0., 1., 0.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect()
}

fn glb() -> Vec<u8> {
    let mut json = DOC
        .replace(r#","uri":"mesh%20data  A.bin""#, "")
        .into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let bin = bin();
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(
        u32::try_from(28 + json.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    out.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend(b"JSON");
    out.extend(json);
    out.extend(u32::try_from(bin.len()).unwrap().to_le_bytes());
    out.extend(b"BIN\0");
    out.extend(bin);
    out
}

fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(64, 64).unwrap();
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 100.)
        .unwrap();
    e
}

fn center(pixels: &[u8]) -> &[u8] {
    assert_eq!(pixels.len(), 64 * 64 * 4);
    &pixels[(32 * 64 + 32) * 4..(32 * 64 + 32) * 4 + 4]
}

#[test]
fn r57_selected_native_load_uses_ordinal_before_resource_resolution_and_keeps_default() {
    let calls = Cell::new(0);
    let mut e = engine();
    e.gltf_from(DOC, "default", false, |uri| {
        calls.set(calls.get() + 1);
        assert_eq!(uri, URI);
        Some(bin())
    })
    .unwrap();
    assert_eq!(calls.get(), 1);
    assert_eq!(center(&e.render_cpu().unwrap()), [255, 0, 0, 255]);
    assert_eq!(
        e.gltf_material_variant_names(DOC.as_bytes()).unwrap(),
        ["Colorway", "Colorway", ""]
    );
    assert_eq!(
        e.gltf_material_variant_names(&glb()).unwrap(),
        ["Colorway", "Colorway", ""]
    );
    assert_eq!(e.gltf_variant_dependency_names(DOC, 0).unwrap(), [URI]);
    assert!(
        e.glb_variant_dependency_names(&glb(), 2)
            .unwrap()
            .is_empty()
    );
    for (ordinal, expected) in [
        (0, [0, 255, 0, 255]),
        (1, [0, 0, 255, 255]),
        (2, [255, 0, 0, 255]),
    ] {
        let mut selected = engine();
        let reads = Cell::new(0);
        selected
            .gltf_bytes_from_variant(DOC.as_bytes(), "selected", false, ordinal, |uri| {
                reads.set(reads.get() + 1);
                assert_eq!(uri, URI);
                Some(bin())
            })
            .unwrap();
        assert_eq!(reads.get(), 1);
        assert_eq!(center(&selected.render_cpu().unwrap()), expected);
        let packed = selected.export_scene_glb(false).unwrap();
        let text_len = u32::from_le_bytes(packed[12..16].try_into().unwrap()) as usize;
        assert!(
            !std::str::from_utf8(&packed[20..20 + text_len])
                .unwrap()
                .contains("KHR_materials_variants")
        );
        let mut back = engine();
        back.load_glb(&packed, "flattened", false).unwrap();
        assert_eq!(back.render_cpu().unwrap(), selected.render_cpu().unwrap());
    }
}

#[test]
fn r57_invalid_ordinal_and_inactive_mapping_reject_before_resolver_or_scene_edits() {
    let mut e = engine();
    e.load_glb(&glb(), "default", false).unwrap();
    let initial = e.render_cpu().unwrap();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let counts = (
        e.models.len(),
        e.nodes.len(),
        e.geometries.len(),
        e.materials.len(),
        e.textures.len(),
    );
    let invalid = DOC.replace(
        r#""material":2,"variants":[1]"#,
        r#""material":99,"variants":[1]"#,
    );
    assert_ne!(invalid, DOC);
    let reads = Cell::new(0);
    for (wire, ordinal) in [(DOC, 3), (invalid.as_str(), 0)] {
        assert!(
            e.gltf_variant_dependency_names(wire, ordinal)
                .unwrap_err()
                .0
                .contains("material variant")
        );
        let failure = e
            .gltf_bytes_from_variant(wire.as_bytes(), "bad", false, ordinal, |_| {
                reads.set(reads.get() + 1);
                Some(bin())
            })
            .unwrap_err();
        assert!(failure.0.contains("material variant"));
    }
    assert!(e.glb_variant_dependency_names(&glb(), 3).is_err());
    assert!(
        e.glb_variant_dependency_names(DOC.as_bytes(), 0)
            .unwrap_err()
            .0
            .contains("GLB magic")
    );
    assert_eq!(reads.get(), 0);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(
        (
            e.models.len(),
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len()
        ),
        counts
    );
    assert_eq!(e.render_cpu().unwrap(), initial);
}
