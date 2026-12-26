//! R32 GLB manifest admission: tiny, self-authored metadata and bytes.
//! No external I/O, image decode, or allocation proportional to declared sizes.

use std::borrow::Cow;

use serde_json::{Value, json};
use tria_assets::{AssetError, Limits, inspect_gltf_dependencies, load_gltf_from, load_gltf_with};

const URI: &str = "./resource%20bytes.bin";

fn limits(max_buffer_bytes: usize) -> Limits {
    Limits {
        max_buffer_bytes,
        ..Limits::default()
    }
}

fn glb(document: &Value, bin: Option<&[u8]>) -> Vec<u8> {
    let mut json = serde_json::to_vec(document).unwrap();
    while !json.len().is_multiple_of(4) {
        json.push(b' ');
    }
    let mut bytes = Vec::from(*b"glTF");
    bytes.extend_from_slice(&2_u32.to_le_bytes());
    bytes.extend_from_slice(&0_u32.to_le_bytes());
    bytes.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    bytes.extend_from_slice(b"JSON");
    bytes.extend_from_slice(&json);
    if let Some(bin) = bin {
        assert!(bin.len().is_multiple_of(4));
        bytes.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
        bytes.extend_from_slice(b"BIN\0");
        bytes.extend_from_slice(bin);
    }
    let length = u32::try_from(bytes.len()).unwrap();
    bytes[8..12].copy_from_slice(&length.to_le_bytes());
    bytes
}

#[test]
fn glb_logical_lower_bound_includes_bin_and_repeated_declarations() {
    let document = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"byteLength": 4},
            {"uri": URI, "byteLength": 8},
            {"uri": URI, "byteLength": 8}
        ]
    });
    let bytes = glb(&document, Some(&[1, 2, 3, 4]));
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(20)).unwrap(),
        vec![URI.to_owned()]
    );
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(19)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(3)).unwrap_err(),
        AssetError::Limit("GLB buffer bytes")
    );

    // Transport needs only one resource, but the importer charges two logical
    // buffer references, as well as the embedded BIN. Owned bytes are charged
    // in full; borrowed views can be truncated without owning the extra bytes.
    let data = [0_u8; 9];
    let mut calls = Vec::new();
    load_gltf_with(&bytes, limits(20), |uri| {
        calls.push(uri.to_owned());
        Some(data.as_slice())
    })
    .unwrap();
    assert_eq!(calls, vec![URI.to_owned(), URI.to_owned()]);
    let mut owned_calls = 0;
    assert_eq!(
        load_gltf_from(&bytes, limits(20), |_| {
            owned_calls += 1;
            Some(Cow::Owned(data.to_vec()))
        })
        .unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(owned_calls, 1);
    load_gltf_from(&bytes, limits(22), |_| Some(Cow::Owned(data.to_vec()))).unwrap();

    let overflow = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"byteLength": 4},
            {"uri": URI, "byteLength": usize::MAX}
        ]
    });
    assert_eq!(
        inspect_gltf_dependencies(&glb(&overflow, Some(&[0; 4])), limits(usize::MAX)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
}

#[test]
fn glb_bin_validation_checks_short_long_nonzero_and_missing_padding() {
    let mut document = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"byteLength": 1},
            {"uri": URI, "byteLength": 1}
        ]
    });
    // Three permitted zero alignment bytes are not part of the logical budget.
    let valid = glb(&document, Some(&[9, 0, 0, 0]));
    assert_eq!(
        inspect_gltf_dependencies(&valid, limits(2)).unwrap(),
        vec![URI.to_owned()]
    );
    load_gltf_with(&valid, limits(2), |_| Some(&[1_u8][..])).unwrap();

    let long = glb(&document, Some(&[0; 8]));
    let nonzero = glb(&document, Some(&[9, 0, 0, 7]));
    let missing = glb(&document, None);
    document["buffers"][0]["byteLength"] = json!(5);
    let short = glb(&document, Some(&[0; 4]));
    for (bytes, expected) in [
        (
            long,
            AssetError::Invalid("GLB buffer index, length or padding"),
        ),
        (
            nonzero,
            AssetError::Invalid("GLB buffer index, length or padding"),
        ),
        (missing, AssetError::Invalid("missing GLB BIN chunk")),
        (
            short,
            AssetError::Invalid("GLB buffer index, length or padding"),
        ),
    ] {
        assert_eq!(
            inspect_gltf_dependencies(&bytes, Limits::default()).unwrap_err(),
            expected
        );
        assert_eq!(
            load_gltf_with(&bytes, Limits::default(), |_| {
                panic!("malformed first BIN must fail before the resolver")
            })
            .unwrap_err(),
            expected
        );
    }
}

#[test]
fn glb_without_bin_external_buffers_work_and_nonfirst_embedded_buffer_rejects() {
    let mut document = json!({
        "asset": {"version": "2.0"},
        "buffers": [{"uri": URI, "byteLength": 4}]
    });
    let external = glb(&document, None);
    assert_eq!(
        inspect_gltf_dependencies(&external, limits(4)).unwrap(),
        vec![URI.to_owned()]
    );
    let mut count = 0;
    load_gltf_with(&external, limits(4), |uri| {
        assert_eq!(uri, URI);
        count += 1;
        Some(&[0_u8; 4][..])
    })
    .unwrap();
    assert_eq!(count, 1);

    // The no-URI buffer must be first, even when earlier entries have URIs.
    document["buffers"]
        .as_array_mut()
        .unwrap()
        .push(json!({"byteLength": 4}));
    let misordered = glb(&document, Some(&[0; 4]));
    let expected = AssetError::Invalid("GLB buffer index, length or padding");
    assert_eq!(
        inspect_gltf_dependencies(&misordered, Limits::default()).unwrap_err(),
        expected
    );
    assert_eq!(
        load_gltf_with(&misordered, Limits::default(), |_| Some(&[0_u8; 4][..])).unwrap_err(),
        expected
    );
}

#[test]
fn glb_meshopt_fallback_placeholder_is_not_charged_as_bin() {
    let mut document = json!({
        "asset": {"version": "2.0"},
        "extensionsUsed": ["EXT_meshopt_compression"],
        "extensionsRequired": ["EXT_meshopt_compression"],
        "buffers": [
            {"byteLength": 4096, "extensions": {"EXT_meshopt_compression": {"fallback": true}}},
            {"uri": URI, "byteLength": 4}
        ]
    });
    // A placeholder without an actual buffer payload is skipped just as in
    // the importer. This is not a test of the compressed decoder.
    let bytes = glb(&document, None);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(4)).unwrap(),
        vec![URI.to_owned()]
    );
    load_gltf_with(&bytes, limits(4), |_| Some(&[0_u8; 4][..])).unwrap();

    // When a real BIN precedes the placeholder, only actual BIN and external
    // declared lengths contribute to the lower bound.
    document["buffers"]
        .as_array_mut()
        .unwrap()
        .insert(0, json!({"byteLength": 4}));
    let bytes = glb(&document, Some(&[0; 4]));
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(8)).unwrap(),
        vec![URI.to_owned()]
    );
    load_gltf_with(&bytes, limits(8), |_| Some(&[0_u8; 4][..])).unwrap();
    assert!(matches!(
        inspect_gltf_dependencies(&bytes, limits(7)),
        Err(AssetError::Limit(_))
    ));

    // A fallback marker does not waive an actual URI's charge or resolution.
    document["buffers"][1]["uri"] = json!(URI);
    assert_eq!(
        inspect_gltf_dependencies(&glb(&document, Some(&[0; 4])), limits(8)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
}

#[test]
fn required_extension_rejection_precedes_bin_checks_and_json_metadata_stays_deferred() {
    let document = json!({
        "asset": {"version": "2.0"},
        "extensionsUsed": ["TEST_unsupported"],
        "extensionsRequired": ["TEST_unsupported"],
        "buffers": [{"byteLength": 4096}, {"uri": URI, "byteLength": 4}]
    });
    assert_eq!(
        inspect_gltf_dependencies(&glb(&document, None), limits(0)).unwrap_err(),
        AssetError::Unsupported("required extension TEST_unsupported".into())
    );
    // For plain JSON glTF, metadata inspection retains its existing deferred
    // no-URI and embedded data validation (no GLB BIN checks or data decode).
    let document = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"byteLength": 4096},
            {"uri": "data:application/octet-stream;base64,%%%", "byteLength": 4},
            {"uri": URI, "byteLength": 4}
        ]
    });
    assert_eq!(
        inspect_gltf_dependencies(&serde_json::to_vec(&document).unwrap(), limits(4)).unwrap(),
        vec![URI.to_owned()]
    );
}

#[test]
fn buffer_only_dependencies_reject_external_images_even_when_the_uri_aliases_a_buffer() {
    use tria_assets::inspect_gltf_buffer_dependencies;

    let valid = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"uri": "Geometry.bin", "byteLength": 4},
            {"uri": "Geometry.bin", "byteLength": 4}
        ],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 4}],
        "images": [
            {"uri": "data:image/png;base64,AAAA"},
            {"bufferView": 0, "mimeType": "image/png"}
        ]
    });
    let bytes = serde_json::to_vec(&valid).unwrap();
    assert_eq!(
        inspect_gltf_buffer_dependencies(&bytes, limits(8)).unwrap(),
        ["Geometry.bin"]
    );
    assert_eq!(
        inspect_gltf_dependencies(&bytes, limits(8)).unwrap(),
        ["Geometry.bin"]
    );
    assert_eq!(
        inspect_gltf_buffer_dependencies(&bytes, limits(7)).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );

    // An image URI alone and an image sharing the same URI as a buffer are
    // indistinguishable in the legacy flattened list, but not in this policy.
    let image_only = json!({
        "asset": {"version": "2.0"},
        "buffers": [{"uri": "data:application/octet-stream;base64,AAAAAA==", "byteLength": 4}],
        "images": [{"uri": "Geometry.bin"}]
    });
    let mut alias = valid.clone();
    alias["images"] = json!([{"uri": "Geometry.bin"}]);
    let mut distinct = valid;
    distinct["images"] = json!([{"uri": "texture.png"}]);

    for (document, legacy) in [
        (image_only, vec!["Geometry.bin"]),
        (alias, vec!["Geometry.bin"]),
        (distinct, vec!["Geometry.bin", "texture.png"]),
    ] {
        let bytes = serde_json::to_vec(&document).unwrap();
        assert_eq!(
            inspect_gltf_dependencies(&bytes, limits(8)).unwrap(),
            legacy
        );
        assert_eq!(
            inspect_gltf_buffer_dependencies(&bytes, limits(8)).unwrap_err(),
            AssetError::Unsupported(
                "external image dependencies in buffer-only glTF inspection".into()
            )
        );
    }
}
