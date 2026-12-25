//! R33 test-first native EXT_meshopt_compression descriptor admission.
//! Source pin: final bound R32 192e8e306df2a4d963b7bf609ad126c648b54b9c.
//! The original seven groups produced two controls and five exact guarded
//! failures on native R32 (run 51644291908). Additional budget and preflight
//! controls strengthen the correction. All bytes are self-authored and small.
//! Normative source: Khronos EXT_meshopt_compression, JSON schema updates and
//! Fallback buffers (ratified), README blob 0595ea72921fef2d1c91b87eccf71615f3baa813.

use serde_json::{Value, json};
use tria_assets::{Asset, AssetError, Limits, inspect_gltf_dependencies, load_gltf_with};

const URI: &str = "./compressed%20mesh.bin";
const EXT: &str = "EXT_meshopt_compression";
const POSITIONS: [[f32; 3]; 3] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]];
const RECORDS: [[f32; 4]; 3] = [[0., 0., 0., 2.], [1., 0., 0., 3.], [0., 1., 0., 4.]];
const DECODED_LEN: usize = 48;

// Self-authored ATTRIBUTES v0 wire: one block containing 3 records,
// stride16. Per byte lane: use zero-delta headers or a literal-8-bit group
// of 16 zigzag deltas (three real values and thirteen padding zeros).
// Tail is 16 zero padding bytes followed by the first 16-byte record.
// Compressed SHA-256 e1ddb23226fa23720e923557ad7cebcf71309bbaf4063737780a3ad32f51ca9b,
// decoded SHA-256 e22f830789743d3b6c15541db65533cc661895ae882ce5702acdb8916e495011.
// An independent wire arithmetic check reconstructed all 48 decoded bytes.
// The native tagged and uncompressed tests below are mandatory controls.
const COMPRESSED: [u8; 129] = [
    0xa0, 0x00, 0x00, 0x03, 0x00, 0xff, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x03, 0x00, 0x7e, 0x7d, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03, 0x00, 0x00, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03, 0x00, 0x00, 0x7e, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03,
    0x00, 0x80, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x40,
];
const LOGICAL_BYTES: usize = COMPRESSED.len() + DECODED_LEN;

fn budget(max_buffer_bytes: usize) -> Limits {
    Limits {
        max_buffer_bytes,
        ..Limits::default()
    }
}

fn decoded() -> Vec<u8> {
    RECORDS
        .into_iter()
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect()
}

fn doc() -> Value {
    json!({
        "asset": {"version": "2.0"},
        "extensionsUsed": [EXT],
        "extensionsRequired": [EXT],
        "buffers": [
            {"uri": URI, "byteLength": COMPRESSED.len()},
            {"byteLength": DECODED_LEN, "extensions": {"EXT_meshopt_compression": {"fallback": true}}}
        ],
        "bufferViews": [{
            "buffer": 1, "byteLength": DECODED_LEN, "byteStride": 16, "target": 34962,
            "extensions": {"EXT_meshopt_compression": {
                "buffer": 0, "byteOffset": 0, "byteLength": COMPRESSED.len(),
                "byteStride": 16, "mode": "ATTRIBUTES", "count": 3
            }}
        }],
        "accessors": [{
            "bufferView": 0, "componentType": 5126, "count": 3,
            "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]
        }],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": 4}]}],
        "nodes": [{"mesh": 0}],
        "scenes": [{"nodes": [0]}],
        "scene": 0
    })
}

fn untag(document: &mut Value) {
    document["buffers"][1]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
}

fn as_json(document: &Value) -> Vec<u8> {
    serde_json::to_vec(document).unwrap()
}

fn glb_with_bin(mut document: Value, data: &[u8]) -> Vec<u8> {
    document["buffers"][0]
        .as_object_mut()
        .unwrap()
        .remove("uri");
    let mut json = as_json(&document);
    while !json.len().is_multiple_of(4) {
        json.push(b' ');
    }
    let mut bin = data.to_vec();
    while !bin.len().is_multiple_of(4) {
        bin.push(0);
    }
    let length = u32::try_from(28 + json.len() + bin.len()).unwrap();
    let mut bytes = Vec::from(*b"glTF");
    bytes.extend_from_slice(&2_u32.to_le_bytes());
    bytes.extend_from_slice(&length.to_le_bytes());
    bytes.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    bytes.extend_from_slice(b"JSON");
    bytes.extend_from_slice(&json);
    bytes.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    bytes.extend_from_slice(b"BIN\0");
    bytes.extend_from_slice(&bin);
    assert_eq!(bytes.len(), length as usize);
    bytes
}

fn as_glb(document: Value) -> Vec<u8> {
    glb_with_bin(document, &COMPRESSED)
}

fn load_sidecar(
    document: &Value,
    data: &[u8],
    max_buffer_bytes: usize,
) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut calls = Vec::new();
    let bytes = as_json(document);
    let asset = load_gltf_with(&bytes, budget(max_buffer_bytes), |uri| {
        calls.push(uri.to_owned());
        (uri == URI).then_some(data)
    });
    (asset, calls)
}

fn load_embedded(bytes: &[u8], max_buffer_bytes: usize) -> Result<Asset, AssetError> {
    load_gltf_with(bytes, budget(max_buffer_bytes), |uri| {
        panic!("embedded meshopt unexpectedly called resolver: {uri}")
    })
}

fn positions(asset: &Asset) -> Vec<[f32; 3]> {
    asset.meshes[0].primitives[0]
        .mesh
        .vertices()
        .iter()
        .map(|vertex| vertex.position.to_array())
        .collect()
}

fn exact_triangle(asset: &Asset) {
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.triangle_count(), 1);
    assert_eq!(positions(asset), POSITIONS);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    assert!(
        mesh.vertices()
            .iter()
            .all(|vertex| vertex.normal.to_array() == [0., 0., 1.])
    );
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
}

fn tagged_control() {
    let (loaded, calls) = load_sidecar(&doc(), &COMPRESSED, LOGICAL_BYTES);
    exact_triangle(&loaded.expect("tagged required meshopt positive must decode exact triangle"));
    assert_eq!(calls, vec![URI.to_owned()]);
}

#[test]
fn r32_controls_plain_tagged_meshopt_triangle_and_exact_budget() {
    let mut plain = doc();
    let bytes = decoded();
    assert_eq!(bytes.len(), DECODED_LEN);
    plain.as_object_mut().unwrap().remove("extensionsUsed");
    plain.as_object_mut().unwrap().remove("extensionsRequired");
    plain["buffers"] = json!([{"uri": URI, "byteLength": DECODED_LEN}]);
    plain["bufferViews"][0]["buffer"] = json!(0);
    plain["bufferViews"][0]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    let (control, calls) = load_sidecar(&plain, &bytes, DECODED_LEN);
    exact_triangle(&control.expect("plain positive must decode exact triangle"));
    assert_eq!(calls, vec![URI.to_owned()]);

    assert_eq!(LOGICAL_BYTES, 177);
    tagged_control();
    let document = doc();
    let (rejected, calls) = load_sidecar(&document, &COMPRESSED, LOGICAL_BYTES - 1);
    assert_eq!(
        rejected.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, vec![URI.to_owned()]);
    assert_eq!(
        inspect_gltf_dependencies(&as_json(&document), budget(LOGICAL_BYTES)).unwrap(),
        vec![URI.to_owned()]
    );

    let tagged_glb = as_glb(document);
    assert!(
        inspect_gltf_dependencies(&tagged_glb, budget(LOGICAL_BYTES))
            .unwrap()
            .is_empty()
    );
    exact_triangle(&load_embedded(&tagged_glb, LOGICAL_BYTES).unwrap());
    assert_eq!(
        load_embedded(&tagged_glb, LOGICAL_BYTES - 1).unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );

    // Even if BIN0 is used only as the parent of a compressed view, it is
    // actual embedded fallback data, not an absent placeholder. Both its
    // logical bytes and the decoded view bytes must still be charged.
    let mut with_actual_bin = doc();
    with_actual_bin["buffers"] = json!([
        {"byteLength": DECODED_LEN},
        {"uri": URI, "byteLength": COMPRESSED.len()}
    ]);
    with_actual_bin["bufferViews"][0]["buffer"] = json!(0);
    with_actual_bin["bufferViews"][0]["extensions"][EXT]["buffer"] = json!(1);
    let bytes = glb_with_bin(with_actual_bin, &decoded());
    assert_eq!(
        inspect_gltf_dependencies(&bytes, budget(LOGICAL_BYTES)).unwrap(),
        vec![URI.to_owned()]
    );
    assert_eq!(
        inspect_gltf_dependencies(&bytes, budget(LOGICAL_BYTES - 1)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    let exact = LOGICAL_BYTES + DECODED_LEN;
    let compressed = &COMPRESSED;
    for n in [exact, exact - 1] {
        let mut calls = Vec::new();
        let loaded = load_gltf_with(&bytes, budget(n), |uri| {
            calls.push(uri.to_owned());
            (uri == URI).then_some(compressed.as_slice())
        });
        assert_eq!(calls, vec![URI.to_owned()]);
        if n == exact {
            exact_triangle(&loaded.unwrap());
        } else {
            assert_eq!(
                loaded.unwrap_err(),
                AssetError::Limit("meshopt decoded bytes")
            );
        }
    }
}

#[test]
fn r33_desired_untagged_required_meshopt_json_matches_tagged() {
    tagged_control();
    let mut document = doc();
    untag(&mut document);
    assert_eq!(
        inspect_gltf_dependencies(&as_json(&document), budget(LOGICAL_BYTES)).unwrap(),
        vec![URI.to_owned()]
    );
    let (loaded, calls) = load_sidecar(&document, &COMPRESSED, LOGICAL_BYTES);
    assert!(
        loaded.is_ok(),
        "valid untagged required EXT JSON rejected: {:?}; resolver calls: {calls:?}",
        loaded.as_ref().err()
    );
    exact_triangle(&loaded.unwrap());
    assert_eq!(calls, vec![URI.to_owned()]);
    let (rejected, calls) = load_sidecar(&document, &COMPRESSED, LOGICAL_BYTES - 1);
    assert_eq!(
        rejected.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, vec![URI.to_owned()]);

    // Multiple parent views can share the same absent fallback and the same
    // compressed byte range. Decode and charge each logical view separately.
    document["buffers"][1]["byteLength"] = json!(2 * DECODED_LEN);
    let mut second = document["bufferViews"][0].clone();
    second["byteOffset"] = json!(DECODED_LEN);
    document["bufferViews"].as_array_mut().unwrap().push(second);
    let exact = LOGICAL_BYTES + DECODED_LEN;
    assert_eq!(
        inspect_gltf_dependencies(&as_json(&document), budget(LOGICAL_BYTES)).unwrap(),
        vec![URI.to_owned()]
    );
    let (loaded, calls) = load_sidecar(&document, &COMPRESSED, exact);
    exact_triangle(&loaded.unwrap());
    assert_eq!(calls, vec![URI.to_owned()]);
    let (rejected, calls) = load_sidecar(&document, &COMPRESSED, exact - 1);
    assert_eq!(
        rejected.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, vec![URI.to_owned()]);
}

#[test]
fn r33_desired_untagged_required_meshopt_glb_manifest_and_import_match_tagged() {
    let mut document = doc();
    let tagged = as_glb(document.clone());
    assert!(
        inspect_gltf_dependencies(&tagged, budget(LOGICAL_BYTES))
            .unwrap()
            .is_empty()
    );
    exact_triangle(&load_embedded(&tagged, LOGICAL_BYTES).unwrap());

    untag(&mut document);
    let bytes = as_glb(document);
    let manifest = inspect_gltf_dependencies(&bytes, budget(LOGICAL_BYTES));
    let loaded = load_embedded(&bytes, LOGICAL_BYTES);
    assert!(
        manifest.is_ok() && loaded.is_ok(),
        "valid untagged required EXT GLB rejected: manifest={:?}, import={:?}",
        manifest.as_ref().err(),
        loaded.as_ref().err()
    );
    assert!(manifest.unwrap().is_empty());
    exact_triangle(&loaded.unwrap());
    assert_eq!(
        load_embedded(&bytes, LOGICAL_BYTES - 1).unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
}

fn reject_descriptor(document: &Value, expected: AssetError, label: &str) {
    let (loaded, calls) = load_sidecar(document, &COMPRESSED, LOGICAL_BYTES);
    match loaded {
        Ok(asset) => panic!(
            "{label} accepted invalid descriptor: positions={:?}; resolver calls={calls:?}",
            positions(&asset)
        ),
        Err(error) => {
            assert_eq!(error, expected, "{label}: wrong rejection");
            assert!(
                calls.is_empty(),
                "{label}: descriptor must fail before resolution"
            );
            assert_eq!(
                inspect_gltf_dependencies(&as_json(document), budget(LOGICAL_BYTES)).unwrap_err(),
                expected,
                "{label}: manifest must share the same rejection"
            );
        }
    }
}

#[test]
fn r33_desired_meshopt_parent_stride_mismatch_rejects_not_wrong_geometry() {
    tagged_control();
    let mut document = doc();
    document["bufferViews"][0]["byteStride"] = json!(12);
    reject_descriptor(
        &document,
        AssetError::Invalid("meshopt parent byteStride mismatch"),
        "parent stride12/ext stride16",
    );
}

#[test]
fn r33_desired_meshopt_declared_parent_span_is_checked() {
    tagged_control();
    let mut document = doc();
    // Parent offset does not change the decompressed bufferView bytes, but
    // its whole declared range must fit in the placeholder's virtual length.
    document["buffers"][1]["byteLength"] = json!(DECODED_LEN + 4);
    document["bufferViews"][0]["byteOffset"] = json!(4);
    let (control, calls) = load_sidecar(&document, &COMPRESSED, LOGICAL_BYTES);
    exact_triangle(&control.expect("valid virtual span with offset must decode"));
    assert_eq!(calls, vec![URI.to_owned()]);

    document["buffers"][1]["byteLength"] = json!(DECODED_LEN);
    reject_descriptor(
        &document,
        AssetError::Invalid("meshopt parent bufferView outside buffer"),
        "parent offset4+length48/declared48",
    );
    document["bufferViews"][0]["byteOffset"] = json!(usize::MAX - 3);
    reject_descriptor(
        &document,
        AssetError::Invalid("meshopt parent bufferView outside buffer"),
        "parent span overflow",
    );
}

#[test]
fn r33_desired_meshopt_parent_buffer_index_is_checked() {
    tagged_control();
    let mut document = doc();
    document["bufferViews"][0]["buffer"] = json!(99);
    reject_descriptor(
        &document,
        AssetError::Invalid("meshopt parent buffer index"),
        "parent buffer index99",
    );
}

#[test]
fn r32_controls_unusable_uri_less_buffers_must_not_be_inferred_as_fallback() {
    tagged_control();
    let mut required = doc();
    untag(&mut required);
    let mut optional = required.clone();
    optional
        .as_object_mut()
        .unwrap()
        .remove("extensionsRequired");
    let mut core_ref = required.clone();
    core_ref["bufferViews"]
        .as_array_mut()
        .unwrap()
        .push(json!({"buffer": 1, "byteLength": DECODED_LEN}));
    let mut source_ref = required.clone();
    source_ref["bufferViews"][0]["extensions"][EXT]["buffer"] = json!(1);
    let mut unreferenced = required;
    for key in [
        "bufferViews",
        "accessors",
        "meshes",
        "nodes",
        "scenes",
        "scene",
    ] {
        unreferenced.as_object_mut().unwrap().remove(key);
    }
    for document in [optional, core_ref, source_ref, unreferenced] {
        let (rejected, calls) = load_sidecar(&document, &COMPRESSED, LOGICAL_BYTES);
        assert!(
            matches!(rejected, Err(AssetError::Invalid(_))),
            "unusable URI-less buffer must remain a native invalid asset"
        );
        // Existing parser may resolve the first (real) buffer before
        // rejecting the second; do not require an early resolver bypass for
        // these legacy malformed controls.
        assert!(calls.is_empty() || calls == vec![URI.to_owned()]);
    }
}
