//! Public raw native host boundary only: required variants default to ordinary
//! core materials; no JavaScript selection API added.
#![cfg(feature = "assets")]

use tria_wasm::TriaEngine;
const EXT: &str = "KHR_materials_variants";

fn fixture(required: bool, malformed: bool) -> Vec<u8> {
    let mut bin: Vec<u8> = [-1_f32, -1., 0., 1., -1., 0., 1., 1., 0., -1., 1., 0.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect();
    bin.extend(
        [0_u16, 1, 2, 0, 2, 3]
            .into_iter()
            .flat_map(u16::to_le_bytes),
    );
    assert_eq!(bin.len(), 60);
    let required = if required {
        r#","extensionsRequired":["KHR_materials_variants"]"#
    } else {
        ""
    };
    let variants = if malformed { "0,0" } else { "0" };
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_variants","KHR_materials_unlit"]{required},
        "extensions":{{"KHR_materials_variants":{{"variants":[{{"name":"blue"}}]}}}},
        "buffers":[{{"byteLength":60}}],
        "bufferViews":[{{"buffer":0,"byteLength":48}},{{"buffer":0,"byteOffset":48,"byteLength":12}}],
        "accessors":[{{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[-1,-1,0],"max":[1,1,0]}},
        {{"bufferView":1,"componentType":5123,"count":6,"type":"SCALAR"}}],
        "materials":[{{"pbrMetallicRoughness":{{"baseColorFactor":[1,0,0,1]}},"extensions":{{"KHR_materials_unlit":{{}}}}}},
        {{"pbrMetallicRoughness":{{"baseColorFactor":[0,0,1,1]}},"extensions":{{"KHR_materials_unlit":{{}}}}}}],
        "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}},"indices":1,"material":0,
        "extensions":{{"KHR_materials_variants":{{"mappings":[{{"material":1,"variants":[{variants}]}}]}}}}}}]}}],
        "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#
    );
    let mut json = doc.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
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

fn assert_red(pixels: &[u8]) {
    assert_eq!(pixels.len(), 64 * 64 * 4);
    let center = &pixels[(32 * 64 + 32) * 4..(32 * 64 + 32) * 4 + 4];
    let coverage = pixels
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[0] == 255 && p[1] == 0 && p[2] == 0)
        .count();
    println!("R55 raw CPU center={center:?} red_pixels={coverage}");
    assert_eq!(&center[..3], &[255, 0, 0]);
    assert!(coverage > 500);
}

#[test]
fn raw_optional_and_required_default_flatten_without_selecting_variant_zero() {
    for required in [false, true] {
        let mut e = engine();
        let wire = fixture(required, false);
        let manifest = e.glb_dependency_names(&wire);
        let model = e.load_glb(&wire, "original", false);
        println!("R55 raw required={required} manifest={manifest:?} load={model:?}");
        assert!(manifest.unwrap().is_empty());
        assert!(model.is_ok());
        let pixels = e.render_cpu().unwrap();
        assert_red(&pixels);
        let flattened = e.export_scene_glb(false).unwrap();
        let len = u32::from_le_bytes(flattened[12..16].try_into().unwrap()) as usize;
        assert!(
            !std::str::from_utf8(&flattened[20..20 + len])
                .unwrap()
                .contains(EXT)
        );
        let mut back = engine();
        back.load_glb(&flattened, "back", false).unwrap();
        assert_eq!(back.render_cpu().unwrap(), pixels);
        println!(
            "R55 raw required={required} flattened={} exact pixels",
            flattened.len()
        );
    }
}

#[test]
fn malformed_optional_variants_leave_existing_raw_model_and_pixels_unchanged() {
    let mut e = engine();
    let model = e
        .load_glb(&fixture(false, false), "original", false)
        .unwrap();
    let root = e.model_root(model).unwrap();
    let before = e.render_cpu().unwrap();
    assert_red(&before);
    let exported = e.export_scene_glb(false).unwrap();
    let malformed = fixture(false, true);
    let manifest = e.glb_dependency_names(&malformed);
    let load = e.load_glb(&malformed, "rejected", false);
    println!("R55 raw malformed manifest={manifest:?} load={load:?}");
    assert!(manifest.is_err() && load.is_err());
    assert_eq!(e.model_root(model).unwrap(), root);
    assert_eq!(e.render_cpu().unwrap(), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), exported);
}
