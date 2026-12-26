//! R60 supplemental admission controls. The original guarded 18 tests and
//! their independent CC0 fixtures remain unchanged (official oracle v2).
use serde_json::{Value, json};
use tria_assets::{Asset, AssetError, Limits, inspect_gltf_dependencies, load_gltf_with};

const KHR: &str = "KHR_meshopt_compression";
const EXT: &str = "EXT_meshopt_compression";
const WIRE: &str = "./meshopt%20wire.bin";
const FALLBACK: &str = "./meshopt%20fallback.bin";
const DATA: &str = include_str!("../fixtures/r60-khr-meshopt-rc/authored.json");

fn fixture() -> Value {
    serde_json::from_str(DATA).unwrap()
}

fn document(name: &str) -> Value {
    fixture()["cases"][name].clone()
}

fn wire(name: &str) -> Vec<u8> {
    let f = fixture();
    let (pairs, tail) = f["binaryHex"][name]
        .as_str()
        .unwrap()
        .as_bytes()
        .as_chunks::<2>();
    assert!(tail.is_empty());
    pairs
        .iter()
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}

fn budget(max_buffer_bytes: usize) -> Limits {
    Limits {
        max_buffer_bytes,
        ..Limits::default()
    }
}

type Probe = (
    Result<Vec<String>, AssetError>,
    Result<Asset, AssetError>,
    Vec<String>,
);

fn probe(bytes: &[u8], source: &[u8], fallback: &[u8], limit: usize) -> Probe {
    let mut calls = Vec::new();
    let names = inspect_gltf_dependencies(bytes, budget(limit));
    let asset = load_gltf_with(bytes, budget(limit), |uri| {
        calls.push(uri.to_owned());
        match uri {
            WIRE => Some(source),
            FALLBACK => Some(fallback),
            _ => None,
        }
    });
    (names, asset, calls)
}

fn probe_json(d: &Value, limit: usize) -> Probe {
    probe(
        &serde_json::to_vec(d).unwrap(),
        &wire("source"),
        &wire("fallback"),
        limit,
    )
}

fn exact(asset: &Asset) {
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.indices(), [0, 1, 2]);
    let pos: Vec<_> = mesh
        .vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect();
    assert_eq!(
        pos,
        [[-0.5, -0.5, 0.25], [0.5, -0.5, 0.25], [0., 0.5, 0.25]]
    );
    let colors = [
        [200_u8, 100, 40, 255],
        [40, 160, 200, 128],
        [120, 100, 200, 67],
    ]
    .map(|rgba| rgba.map(|x| f32::from(x) / 255.));
    assert_eq!(mesh.colors().unwrap(), &colors);
    assert!(!asset.warnings.iter().any(|w| w.contains(KHR)));
}

fn invalid(d: &Value, label: &str, expected: &AssetError) {
    let (names, asset, calls) = probe_json(d, 220);
    assert_eq!(&names.unwrap_err(), expected, "{label}: manifest");
    assert_eq!(&asset.unwrap_err(), expected, "{label}: import");
    assert!(calls.is_empty(), "{label}: rejected before resolver");
    println!("R60 asset supplemental {label}: {expected:?}; calls=0");
}

#[test]
fn r60_untagged_physical_optional_fallback_not_skipped() {
    let mut d = document("optional");
    d["buffers"][1]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    let (names, asset, calls) = probe_json(&d, 220);
    exact(&asset.unwrap());
    assert_eq!(names.unwrap(), [WIRE, FALLBACK]);
    assert_eq!(calls, [WIRE, FALLBACK]);
    let (_, asset, calls) = probe_json(&d, 219);
    assert_eq!(
        asset.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, [WIRE, FALLBACK]);
    println!(
        "R60 asset supplemental untagged-optional: exact triangle; both resources; logical220/219"
    );
}

fn glb(d: Value, bin: &[u8]) -> Vec<u8> {
    let mut json = serde_json::to_vec(&d).unwrap();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut bin = bin.to_vec();
    bin.resize(bin.len().next_multiple_of(4), 0);
    let mut out = b"glTF".to_vec();
    out.extend_from_slice(&2_u32.to_le_bytes());
    out.extend_from_slice(
        &u32::try_from(28 + json.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    out.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(&json);
    out.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"BIN\0");
    out.extend_from_slice(&bin);
    out
}

#[test]
fn r60_real_tagged_khr_bin_is_validated_and_charged() {
    let mut d = document("optional");
    let mut fallback = d["buffers"][1].clone();
    fallback.as_object_mut().unwrap().remove("uri");
    let source = d["buffers"][0].clone();
    d["buffers"] = json!([fallback, source]);
    for view in d["bufferViews"].as_array_mut().unwrap() {
        view["buffer"] = json!(0);
        view["extensions"][KHR]["buffer"] = json!(1);
    }
    let source = wire("source");
    let fallback = wire("fallback");
    let bytes = glb(d, &fallback);
    let (names, asset, calls) = probe(&bytes, &source, &fallback, 220);
    exact(&asset.unwrap());
    assert_eq!(names.unwrap(), [WIRE]);
    assert_eq!(calls, [WIRE]);
    let (names, asset, calls) = probe(&bytes, &source, &fallback, 219);
    assert_eq!(names.unwrap(), [WIRE]);
    assert_eq!(
        asset.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, [WIRE]);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, budget(166)).unwrap(),
        [WIRE]
    );
    assert_eq!(
        inspect_gltf_dependencies(&bytes, budget(165)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    let mut bad_padding = bytes;
    *bad_padding.last_mut().unwrap() = 1;
    let (m, a, calls) = probe(&bad_padding, &source, &fallback, 220);
    let error = AssetError::Invalid("GLB buffer index, length or padding");
    assert_eq!(m.unwrap_err(), error);
    assert_eq!(a.unwrap_err(), error);
    assert!(calls.is_empty());
    println!(
        "R60 asset supplemental real-bin: exact triangle; BIN54+source112+decoded54; padding rejected"
    );
}

#[test]
fn r60_cross_namespace_and_missing_fallback_fail_before_resolver() {
    let mut d = document("optional");
    d["buffers"][1].as_object_mut().unwrap().remove("uri");
    d["buffers"][1]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    invalid(
        &d,
        "optional-untagged-absent",
        &AssetError::Invalid("meshopt KHR fallback absent or shared"),
    );
    let mut d = document("mixedUntagged");
    d["extensionsRequired"] = json!([EXT]);
    invalid(
        &d,
        "mixed-only-ext-required",
        &AssetError::Invalid("meshopt KHR fallback absent or shared"),
    );
    let mut d = document("mixedTagged");
    d["buffers"][1]["extensions"] = json!({(KHR): {"fallback": true}});
    invalid(
        &d,
        "khr-tag-on-ext-parent",
        &AssetError::Invalid("meshopt KHR fallback buffer ownership"),
    );
}

#[test]
fn r60_compressed_source_cannot_be_absent_or_tagged_fallback() {
    let mut d = document("required");
    d["buffers"][0].as_object_mut().unwrap().remove("uri");
    invalid(
        &d,
        "source-no-physical",
        &AssetError::Invalid("meshopt KHR compressed source absent"),
    );
    let mut d = document("required");
    d["buffers"][0]["extensions"] = json!({(EXT): {"fallback": true}});
    invalid(
        &d,
        "source-ext-tag",
        &AssetError::Invalid("meshopt source is fallback buffer"),
    );
}

#[test]
fn r60_descriptor_overflow_empty_and_mode_filter_limits() {
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["count"] = json!(usize::MAX);
    invalid(
        &d,
        "layout-overflow",
        &AssetError::Limit("meshopt output size overflow"),
    );
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["count"] = json!(0);
    invalid(
        &d,
        "zero-count",
        &AssetError::Invalid("meshopt count or parent stride"),
    );
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["byteLength"] = json!(0);
    invalid(
        &d,
        "empty-wire",
        &AssetError::Invalid("meshopt source span"),
    );
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["mode"] = json!("UNKNOWN");
    invalid(&d, "unknown-mode", &AssetError::Invalid("meshopt mode"));
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["filter"] = json!("QUATERNION");
    invalid(
        &d,
        "bad-filter-stride",
        &AssetError::Invalid("meshopt filter stride"),
    );
    let mut d = document("required");
    d["bufferViews"][2]["extensions"][KHR]["mode"] = json!("TRIANGLES");
    d["bufferViews"][2]["extensions"][KHR]["count"] = json!(2);
    d["bufferViews"][2]["byteLength"] = json!(4);
    invalid(
        &d,
        "triangles-count",
        &AssetError::Invalid("meshopt mode, count or stride"),
    );
}

#[test]
fn r60_present_khr_objects_are_not_nullable_and_conflicts_include_false_tags() {
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR] = Value::Null;
    let (m, a, calls) = probe_json(&d, 220);
    let error = m.unwrap_err();
    assert!(matches!(&error, AssetError::Decode(_)));
    assert_eq!(a.unwrap_err(), error);
    assert!(calls.is_empty());
    let mut d = document("required");
    d["buffers"][1]["extensions"][KHR] = Value::Null;
    let (m, a, calls) = probe_json(&d, 220);
    let error = m.unwrap_err();
    assert!(matches!(&error, AssetError::Decode(_)));
    assert_eq!(a.unwrap_err(), error);
    assert!(calls.is_empty());
    println!("R60 asset supplemental null objects: manifest and importer Decode; calls=0");
    let mut d = document("dualBuffer");
    d["buffers"][1]["extensions"][KHR]["fallback"] = json!(false);
    invalid(
        &d,
        "dual-false-tag",
        &AssetError::Invalid("meshopt buffer extension conflict"),
    );
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][EXT] = Value::Null;
    invalid(
        &d,
        "dual-null-ext-view",
        &AssetError::Invalid("meshopt bufferView extension conflict"),
    );
    let mut d = document("required");
    d["buffers"][1]["extensions"][EXT] = Value::Null;
    invalid(
        &d,
        "dual-null-ext-buffer",
        &AssetError::Invalid("meshopt buffer extension conflict"),
    );

    // Retain legacy EXT-only nullable metadata as absent compression.
    let mut d = document("plain");
    d["extensionsUsed"].as_array_mut().unwrap().push(json!(EXT));
    d["buffers"][0]["extensions"] = json!({(EXT): null});
    d["bufferViews"][0]["extensions"] = json!({(EXT): null});
    let (names, asset, calls) = probe_json(&d, 54);
    exact(&asset.unwrap());
    assert_eq!(names.unwrap(), [FALLBACK]);
    assert_eq!(calls, [FALLBACK]);
}
