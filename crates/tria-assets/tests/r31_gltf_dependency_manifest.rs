//! R31 test-first contract proposal for native glTF dependency metadata admission.
//! Parent: 8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9 (final bound R30).
//! Deliberately references the proposed additive
//! `inspect_gltf_dependencies(&[u8], Limits) -> Result<Vec<String>, AssetError>`.
//! R30 does not expose this API. This test-only source has NOT been compiled or run.
//! Missing API is not a behavioral failure. No network, external files or large allocations.

use std::borrow::Cow;

use image::ImageEncoder;
use serde_json::{Value, json};
use tria_assets::{
    AssetError, Image, Limits, inspect_gltf_dependencies, load_gltf_from, load_gltf_with,
};

const FIRST: &str = "./Geometry%20Buffer.bin?rev=1#part";
const SECOND: &str = "Geometry%20Buffer.bin?rev=1#part";
const THIRD: &str = "https://example.invalid/Texture%2FBase.png?rev=2";
const UNKNOWN: &str = "TEST_manifest_unsupported";

fn json_bytes(document: &Value) -> Vec<u8> {
    serde_json::to_vec(document).unwrap()
}

fn source_limit(max_file_bytes: usize) -> Limits {
    Limits {
        max_file_bytes,
        ..Limits::default()
    }
}

fn buffer_limit(max_buffer_bytes: usize) -> Limits {
    Limits {
        max_buffer_bytes,
        ..Limits::default()
    }
}

fn triangle() -> (Value, Vec<u8>) {
    let positions = [0_f32, 0., 0., 1., 0., 0., 0., 1., 0.];
    let data = positions
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let doc = json!({
        "asset": {"version": "2.0"},
        "buffers": [{"uri": FIRST, "byteLength": data.len()}],
        "bufferViews": [{"buffer": 0, "byteLength": data.len()}],
        "accessors": [{
            "bufferView": 0, "componentType": 5126, "count": 3,
            "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]
        }],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "nodes": [{"mesh": 0}],
        "scenes": [{"nodes": [0]}],
        "scene": 0
    });
    (doc, data)
}

fn glb(document: &Value, bin: &[u8]) -> Vec<u8> {
    let mut json = json_bytes(document);
    while !json.len().is_multiple_of(4) {
        json.push(b' ');
    }
    assert!(bin.len().is_multiple_of(4));
    let total = u32::try_from(12 + 8 + json.len() + 8 + bin.len()).unwrap();
    let mut out = Vec::with_capacity(usize::try_from(total).unwrap());
    out.extend_from_slice(b"glTF");
    out.extend_from_slice(&2_u32.to_le_bytes());
    out.extend_from_slice(&total.to_le_bytes());
    out.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(&json);
    out.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    out.extend_from_slice(b"BIN\0");
    out.extend_from_slice(bin);
    out
}

#[test]
fn literal_unique_dependencies_follow_first_occurrence_without_path_normalization() {
    // Deliberately include equal URIs across both resource kinds, distinct literal
    // spellings that an HTTP resolver could normalize, and embedded resources.
    // This is a metadata fixture: no image or geometry payload is decoded here.
    let doc = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"uri": FIRST, "byteLength": 4},
            {"uri": FIRST, "byteLength": 4},
            {"uri": SECOND, "byteLength": 4},
            {"uri": "data:application/octet-stream;base64,AQIDBA==", "byteLength": 4}
        ],
        "bufferViews": [{"buffer": 3, "byteLength": 4}],
        "images": [
            {"uri": SECOND},
            {"uri": THIRD},
            {"uri": THIRD},
            {"uri": "data:image/png;base64,iVBORw0KGgo="},
            {"bufferView": 0, "mimeType": "image/png"}
        ]
    });
    let bytes = json_bytes(&doc);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, Limits::default()).unwrap(),
        vec![FIRST.to_owned(), SECOND.to_owned(), THIRD.to_owned()]
    );
    // The same metadata is also admitted by the existing low-level importer;
    // it does not decode any of these image payloads on import.
    let mut requested = Vec::new();
    let data = [1_u8, 2, 3, 4];
    let asset = load_gltf_with(&bytes, Limits::default(), |uri| {
        requested.push(uri.to_owned());
        Some(data.as_slice())
    })
    .unwrap();
    assert_eq!(asset.images.len(), 5);
    assert_eq!(
        requested,
        vec![
            FIRST.to_owned(),
            FIRST.to_owned(),
            SECOND.to_owned(),
            SECOND.to_owned(),
            THIRD.to_owned(),
            THIRD.to_owned()
        ]
    );
}

#[test]
fn unknown_required_rejects_before_dependencies_and_legacy_resolver_optional_keeps_core() {
    let (mut doc, data) = triangle();
    doc["extensionsUsed"] = json!([UNKNOWN]);
    doc["extensionsRequired"] = json!([UNKNOWN]);
    doc["extensions"] = json!({"TEST_manifest_unsupported": {}});
    let required = json_bytes(&doc);
    let expected = AssetError::Unsupported(format!("required extension {UNKNOWN}"));
    // Required-extension failure precedes even a zero-byte logical resource cap.
    assert_eq!(
        inspect_gltf_dependencies(&required, buffer_limit(0)).unwrap_err(),
        expected
    );
    let mut calls = 0;
    assert_eq!(
        load_gltf_with(&required, buffer_limit(0), |_| {
            calls += 1;
            Some(data.as_slice())
        })
        .unwrap_err(),
        expected
    );
    assert_eq!(calls, 0);

    doc.as_object_mut().unwrap().remove("extensionsRequired");
    let optional = json_bytes(&doc);
    assert_eq!(
        inspect_gltf_dependencies(&optional, Limits::default()).unwrap(),
        vec![FIRST.to_owned()]
    );
    let mut seen = Vec::new();
    let asset = load_gltf_with(&optional, Limits::default(), |uri| {
        seen.push(uri.to_owned());
        (uri == FIRST).then_some(data.as_slice())
    })
    .unwrap();
    assert_eq!(seen, vec![FIRST.to_owned()]);
    assert_eq!(
        asset.warnings,
        vec![format!("optional extension ignored: {UNKNOWN}")]
    );
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.vertices().len(), 3);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
}

#[test]
fn logical_declared_lower_bound_charges_each_buffer_even_when_transport_deduplicates() {
    let doc = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"uri": FIRST, "byteLength": 4},
            {"uri": FIRST, "byteLength": 8}
        ]
    });
    let bytes = json_bytes(&doc);
    // One transport request, but 12 logical declared native buffer bytes.
    assert_eq!(
        inspect_gltf_dependencies(&bytes, buffer_limit(12)).unwrap(),
        vec![FIRST.to_owned()]
    );
    assert!(matches!(
        inspect_gltf_dependencies(&bytes, buffer_limit(11)),
        Err(AssetError::Limit(_))
    ));

    // Borrowed input trims each view to the declared size; actual owned input
    // is charged in full. The preflight lower bound is not final admission.
    let data = [0_u8; 8];
    let mut borrowed = 0;
    load_gltf_with(&bytes, buffer_limit(12), |_| {
        borrowed += 1;
        Some(data.as_slice())
    })
    .unwrap();
    assert_eq!(borrowed, 2);
    let mut owned = 0;
    assert!(matches!(
        load_gltf_from(&bytes, buffer_limit(12), |_| {
            owned += 1;
            Some(Cow::Owned(data.to_vec()))
        }),
        Err(AssetError::Limit(_))
    ));
    assert_eq!(owned, 1);
    // Full actual logical owned charge 16 succeeds with the larger limit.
    load_gltf_from(&bytes, buffer_limit(16), |_| {
        Some(Cow::Owned(data.to_vec()))
    })
    .unwrap();
}

#[test]
fn declared_lower_bound_checked_without_allocating_the_declared_data() {
    // Tiny JSON only. Do not resolve or allocate either declared buffer.
    let doc = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"uri": FIRST, "byteLength": usize::MAX},
            {"uri": SECOND, "byteLength": 1}
        ]
    });
    assert!(matches!(
        inspect_gltf_dependencies(&json_bytes(&doc), buffer_limit(usize::MAX)),
        Err(AssetError::Limit(_))
    ));
}

#[test]
fn meshopt_no_uri_fallback_placeholder_is_not_an_external_dependency() {
    // Metadata-only control for the existing skip rule; no compressed stream.
    let doc = json!({
        "asset": {"version": "2.0"},
        "extensionsUsed": ["EXT_meshopt_compression"],
        "extensionsRequired": ["EXT_meshopt_compression"],
        "buffers": [
            {"byteLength": 4096, "extensions": {"EXT_meshopt_compression": {"fallback": true}}},
            {"uri": FIRST, "byteLength": 4}
        ]
    });
    let bytes = json_bytes(&doc);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, buffer_limit(4)).unwrap(),
        vec![FIRST.to_owned()]
    );
    let data = [0_u8; 4];
    let mut seen = Vec::new();
    load_gltf_with(&bytes, buffer_limit(4), |uri| {
        seen.push(uri.to_owned());
        Some(data.as_slice())
    })
    .unwrap();
    assert_eq!(seen, vec![FIRST.to_owned()]);
}

#[test]
fn feature_gated_required_extension_declarations_match_native_importer() {
    // Test declaration admission, not Draco/Basis decoding or complete glTF
    // extension conformance. The ordinary buffer stays the same in every case.
    let data = [0_u8; 4];
    for (extension, enabled) in [
        ("KHR_draco_mesh_compression", cfg!(feature = "draco")),
        ("KHR_texture_basisu", cfg!(feature = "ktx2")),
    ] {
        let doc = json!({
            "asset": {"version": "2.0"},
            "extensionsUsed": [extension],
            "extensionsRequired": [extension],
            "buffers": [{"uri": FIRST, "byteLength": 4}]
        });
        let bytes = json_bytes(&doc);
        let manifest = inspect_gltf_dependencies(&bytes, Limits::default());
        let mut calls = 0;
        let loaded = load_gltf_with(&bytes, Limits::default(), |_| {
            calls += 1;
            Some(data.as_slice())
        });
        if enabled {
            assert_eq!(manifest.unwrap(), vec![FIRST.to_owned()]);
            assert!(loaded.is_ok());
            assert_eq!(calls, 1);
        } else {
            let expected = AssetError::Unsupported(format!("required extension {extension}"));
            assert_eq!(manifest.unwrap_err(), expected);
            assert_eq!(loaded.unwrap_err(), expected);
            assert_eq!(calls, 0);
        }
    }

    // Even without the decoder, retain typed Draco wire validation rather than
    // silently accepting malformed optional metadata by dropping the fields.
    let (mut doc, data) = triangle();
    doc["extensionsUsed"] = json!(["KHR_draco_mesh_compression"]);
    doc["meshes"][0]["primitives"][0]["extensions"] = json!({
        "KHR_draco_mesh_compression": {
            "bufferView": "not an integer",
            "attributes": {"POSITION": 0}
        }
    });
    let bytes = json_bytes(&doc);
    assert!(matches!(
        inspect_gltf_dependencies(&bytes, Limits::default()),
        Err(AssetError::Decode(_))
    ));
    let mut calls = 0;
    assert!(matches!(
        load_gltf_with(&bytes, Limits::default(), |_| {
            calls += 1;
            Some(data.as_slice())
        }),
        Err(AssetError::Decode(_))
    ));
    assert_eq!(calls, 0);
}

#[test]
fn metadata_does_not_decode_images_or_replace_final_payload_validation() {
    let doc = json!({
        "asset": {"version": "2.0"},
        "images": [{"uri": THIRD}],
        "textures": [{"source": 0}]
    });
    let bytes = json_bytes(&doc);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, Limits::default()).unwrap(),
        vec![THIRD.to_owned()]
    );
    let bad = [0xff_u8, 0x00, 0x42];
    let unresolved = load_gltf_with(&bytes, Limits::default(), |_| None).unwrap();
    assert!(matches!(
        &unresolved.images[0],
        Image::External(uri) if uri == THIRD
    ));
    assert!(matches!(
        unresolved.decode_texture(0),
        Err(AssetError::MissingResource(uri)) if uri == THIRD
    ));
    let deferred = load_gltf_with(&bytes, Limits::default(), |_| Some(bad.as_slice())).unwrap();
    assert!(matches!(
        &deferred.images[0],
        Image::Encoded(encoded) if encoded.as_slice() == bad.as_slice()
    ));
    assert!(deferred.decode_texture(0).is_err());

    // Positive real encoded image, generated in-memory with the existing crate.
    let color = [17_u8, 41, 73, 255];
    let mut png = Vec::new();
    image::codecs::png::PngEncoder::new(&mut png)
        .write_image(&color, 1, 1, image::ExtendedColorType::Rgba8)
        .unwrap();
    let image_asset = load_gltf_with(&bytes, Limits::default(), |_| Some(png.as_slice())).unwrap();
    let rgba = image_asset.decode_texture(0).unwrap();
    assert_eq!((rgba.width, rgba.height), (1, 1));
    assert_eq!(rgba.pixels.as_slice(), &color);

    // An embedded payload with invalid base64 is not an external dependency;
    // metadata-only preflight must not consume/decode it. Final import rejects.
    let embedded = br#"{"asset":{"version":"2.0"},"buffers":[{"uri":"data:application/octet-stream;base64,%%%","byteLength":4}]}"#;
    assert!(
        inspect_gltf_dependencies(embedded, Limits::default())
            .unwrap()
            .is_empty()
    );
    assert!(
        load_gltf_with(embedded, Limits::default(), |_| {
            panic!("embedded data must not call the external resolver")
        })
        .is_err()
    );
}

#[test]
fn source_and_metadata_limits_precede_the_dependency_list() {
    // bound_json counts the two objects and two colon tokens, not string bytes.
    let doc = br#"{"asset":{"version":"2.0"}}"#;
    assert!(
        inspect_gltf_dependencies(doc, source_limit(doc.len()))
            .unwrap()
            .is_empty()
    );
    assert!(matches!(
        inspect_gltf_dependencies(doc, source_limit(doc.len() - 1)),
        Err(AssetError::Limit(_))
    ));
    for (max_entries, accepted) in [(4, true), (3, false)] {
        let limits = Limits {
            max_entries,
            ..Limits::default()
        };
        let result = inspect_gltf_dependencies(doc, limits);
        if accepted {
            assert!(result.unwrap().is_empty());
        } else {
            assert!(matches!(result, Err(AssetError::Limit(_))));
        }
    }
    let deep = format!(
        r#"{{"asset":{{"version":"2.0"}},"extras":{}0{}}}"#,
        "[".repeat(65),
        "]".repeat(65)
    );
    assert!(matches!(
        inspect_gltf_dependencies(deep.as_bytes(), Limits::default()),
        Err(AssetError::Limit(_))
    ));
    assert!(matches!(
        inspect_gltf_dependencies(br#"{"asset":{"version":"1.0"}}"#, Limits::default()),
        Err(AssetError::Unsupported(_))
    ));
    assert!(matches!(
        inspect_gltf_dependencies(
            br#"{"asset":{"version":"2.0","minVersion":"2.1"}}"#,
            Limits::default()
        ),
        Err(AssetError::Unsupported(_))
    ));
    assert!(inspect_gltf_dependencies(b"{", Limits::default()).is_err());
    let bad_uri = br#"{"asset":{"version":"2.0"},"buffers":[{"uri":42,"byteLength":4}]}"#;
    assert!(inspect_gltf_dependencies(bad_uri, Limits::default()).is_err());
    assert!(inspect_gltf_dependencies(b"\xff", Limits::default()).is_err());
}

#[test]
fn glb_embedded_bin_and_image_do_not_become_external_dependencies() {
    // Native metadata API can inspect a GLB; the existing Web GLB route still
    // expects a standalone file and does not gain automatic sidecar transport.
    let mut doc = json!({
        "asset": {"version": "2.0"},
        "buffers": [
            {"byteLength": 4},
            {"uri": FIRST, "byteLength": 4}
        ],
        "bufferViews": [{"buffer": 0, "byteLength": 4}],
        "images": [{"bufferView": 0, "mimeType": "image/png"}, {"uri": THIRD}]
    });
    let bytes = glb(&doc, &[1, 2, 3, 4]);
    assert_eq!(
        inspect_gltf_dependencies(&bytes, source_limit(bytes.len())).unwrap(),
        vec![FIRST.to_owned(), THIRD.to_owned()]
    );
    let external = [5_u8, 6, 7, 8];
    let mut calls = Vec::new();
    let asset = load_gltf_with(&bytes, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        Some(external.as_slice())
    })
    .unwrap();
    assert_eq!(calls, vec![FIRST.to_owned(), THIRD.to_owned()]);
    assert!(matches!(
        &asset.images[0],
        Image::Encoded(v) if v.as_slice() == [1, 2, 3, 4]
    ));
    assert!(matches!(
        inspect_gltf_dependencies(&bytes, source_limit(bytes.len() - 1)),
        Err(AssetError::Limit(_))
    ));
    assert!(inspect_gltf_dependencies(&bytes[..bytes.len() - 1], Limits::default()).is_err());
    let mut wrong_length = bytes.clone();
    wrong_length[8..12].copy_from_slice(&0_u32.to_le_bytes());
    assert!(inspect_gltf_dependencies(&wrong_length, Limits::default()).is_err());

    doc["extensionsUsed"] = json!([UNKNOWN]);
    doc["extensionsRequired"] = json!([UNKNOWN]);
    let required = glb(&doc, &[1, 2, 3, 4]);
    let expected = AssetError::Unsupported(format!("required extension {UNKNOWN}"));
    assert_eq!(
        inspect_gltf_dependencies(&required, Limits::default()).unwrap_err(),
        expected
    );
    let mut unexpected = 0;
    assert_eq!(
        load_gltf_with(&required, Limits::default(), |_| {
            unexpected += 1;
            Some(external.as_slice())
        })
        .unwrap_err(),
        expected
    );
    assert_eq!(unexpected, 0);
}

#[test]
fn malformed_resource_source_metadata_rejects_without_external_resolution() {
    // The manifest and importer share the nonempty buffer/image-source rules.
    // The full parser still validates actual byte spans and encoded data later.
    for (doc, expected) in [
        (
            json!({
                "asset": {"version": "2.0"},
                "buffers": [{"uri": FIRST, "byteLength": 0}]
            }),
            AssetError::Invalid("empty buffer"),
        ),
        (
            json!({
                "asset": {"version": "2.0"},
                "images": [{"uri": THIRD, "bufferView": 0, "mimeType": "image/png"}]
            }),
            AssetError::Invalid("image source or MIME type"),
        ),
        (
            json!({
                "asset": {"version": "2.0"},
                "images": [{"bufferView": 0}]
            }),
            AssetError::Invalid("image source or MIME type"),
        ),
        (
            json!({
                "asset": {"version": "2.0"},
                "images": [{}]
            }),
            AssetError::Invalid("image source or MIME type"),
        ),
    ] {
        let bytes = json_bytes(&doc);
        assert_eq!(
            inspect_gltf_dependencies(&bytes, Limits::default()).unwrap_err(),
            expected
        );
        let mut calls = 0;
        assert_eq!(
            load_gltf_with(&bytes, Limits::default(), |_| {
                calls += 1;
                None
            })
            .unwrap_err(),
            expected
        );
        assert_eq!(calls, 0);
    }
}
