//! Legal glTF mesh.extras is arbitrary JSON, not a required object.
//! The de facto object targetNames convention must still retain real names.
//! Self-authored external buffer, no network or third-party model.
use std::borrow::Cow;

use tria_assets::{
    Asset, AssetError, Limits, inspect_gltf_dependencies, load_gltf_with,
    load_gltf_with_sampler_filters,
};
use tria_math::Vec3;

// Exact 108-byte little-endian POSITION, NORMAL and one POSITION morph delta.
const OMITTED: &str = r#"{"asset":{"version":"2.0"},"buffers":[{"uri":"mesh.bin","byteLength":108}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,1,0]}],"meshes":[{"name":"Lift","weights":[0.25],"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"targets":[{"POSITION":2}]}]}],"nodes":[{"name":"Lift","mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}"#;

fn wire() -> Vec<u8> {
    [
        -0.5_f32, -0.5, 0., 0.5, -0.5, 0., 0., 0.5, 0., 0., 0., 1., 0., 0., 1., 0., 0., 1., 0., 0.,
        0., 0., 0., 0., 0., 1., 0.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect()
}

fn with_extras(extras: &str) -> String {
    // Insert only the extras property, at the end of the single mesh object.
    let marker = r#"}],"nodes":"#;
    assert_eq!(OMITTED.matches(marker).count(), 1);
    let (head, tail) = OMITTED.split_at(OMITTED.find(marker).unwrap());
    format!(r#"{head},"extras":{extras}{tail}"#)
}

fn exact_limits(json: &str) -> Limits {
    Limits {
        max_file_bytes: json.len(),
        max_buffer_bytes: 108,
        ..Limits::default()
    }
}

fn assert_geometry(asset: &Asset, expected_name: Option<&str>, label: &str) {
    assert_eq!(asset.meshes.len(), 1, "{label}: one mesh");
    assert_eq!(
        asset.meshes[0].weights,
        [0.25],
        "{label}: authored default weight"
    );
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let primitive = &asset.meshes[0].primitives[0];
    assert_eq!(primitive.mesh.triangle_count(), 1);
    let vertices = primitive.mesh.vertices();
    assert_eq!(vertices.len(), 3);
    assert_eq!(vertices[0].position, Vec3::new(-0.5, -0.5, 0.));
    assert_eq!(vertices[1].position, Vec3::new(0.5, -0.5, 0.));
    assert_eq!(vertices[2].position, Vec3::new(0., 0.5, 0.));
    assert!(vertices.iter().all(|v| v.normal == Vec3::Z));
    assert_eq!(primitive.morph_targets.len(), 1);
    assert_eq!(
        primitive.morph_targets[0].positions.as_deref(),
        Some(&[Vec3::ZERO, Vec3::ZERO, Vec3::Y][..])
    );
    let targets = primitive.mesh.morph_targets();
    assert_eq!(targets.len(), 1);
    assert_eq!(
        targets[0].position_deltas,
        [[0., 0., 0.], [0., 0., 0.], [0., 1., 0.]]
    );
    assert_eq!(
        targets[0].name.as_deref(),
        expected_name,
        "{label}: unrelated array extras must not invent a morph target name"
    );
    assert_eq!(asset.nodes.len(), 1);
    assert_eq!(asset.nodes[0].mesh, Some(0));
    assert_eq!(asset.scenes[0].roots, [0]);
    assert_eq!(asset.default_scene, Some(0));
}

fn assert_admitted(json: &str, expected_name: Option<&str>, label: &str) {
    let bytes = wire();
    assert_eq!(bytes.len(), 108);
    let limits = exact_limits(json);

    // Actually attempt all three paths before asserting admission. A shared
    // parse error must not hide whether either full loader called the resolver.
    let manifest = inspect_gltf_dependencies(json.as_bytes(), limits);
    let mut legacy_calls = 0;
    let legacy = load_gltf_with(json.as_bytes(), limits, |uri| {
        assert_eq!(uri, "mesh.bin");
        legacy_calls += 1;
        Some(bytes.as_slice())
    });
    let mut typed_calls = 0;
    let typed = load_gltf_with_sampler_filters(json.as_bytes(), limits, |uri| {
        assert_eq!(uri, "mesh.bin");
        typed_calls += 1;
        Some(Cow::Borrowed(bytes.as_slice()))
    });
    assert!(
        manifest.is_ok() && legacy.is_ok() && typed.is_ok(),
        "{label}: legal mesh.extras blocked; manifest={:?}; legacy={:?}; typed={:?}; resolver calls legacy={legacy_calls} typed={typed_calls}",
        manifest.as_ref().err(),
        legacy.as_ref().err(),
        typed.as_ref().err()
    );

    assert_eq!(manifest.unwrap(), ["mesh.bin"]);
    assert_eq!((legacy_calls, typed_calls), (1, 1));
    assert_geometry(&legacy.unwrap(), expected_name, label);
    let parsed = typed.unwrap();
    assert!(parsed.texture_filters().is_empty());
    assert_geometry(parsed.asset(), expected_name, label);

    // Logical declared external byte cap must still apply before any resolve.
    let short = Limits {
        max_buffer_bytes: 107,
        ..limits
    };
    assert_eq!(
        inspect_gltf_dependencies(json.as_bytes(), short).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(
        load_gltf_with(json.as_bytes(), short, |uri| {
            panic!("over-budget dependency must not resolve {uri}")
        })
        .unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(
        load_gltf_with_sampler_filters(json.as_bytes(), short, |uri| {
            panic!("over-budget typed dependency must not resolve {uri}")
        })
        .unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
}

#[test]
fn r36_mesh_extras_omitted_and_unknown_object_preserve_geometry() {
    assert_eq!(OMITTED.len(), 688);
    assert_admitted(OMITTED, None, "omitted");
    let json = with_extras(r#"{"arbitrary":{"tags":["x",false]}}"#);
    assert_eq!(json.len(), 732);
    assert_admitted(&json, None, "unknown object");
}

#[test]
fn r36_mesh_extras_named_morph_object_preserves_unicode_name() {
    let json = with_extras(r#"{"arbitrary":{"tags":["x",false]},"targetNames":["Raise λ"]}"#);
    assert_eq!(json.len(), 759);
    assert_admitted(&json, Some("Raise λ"), "named object");
}

#[test]
fn r36_mesh_extras_nonobject_still_obeys_source_and_metadata_limits() {
    let json = with_extras(r#"["metadata", true, [1, 2]]"#);
    let limits = exact_limits(&json);
    for (budget, expected) in [
        (
            Limits {
                max_file_bytes: json.len() - 1,
                ..limits
            },
            AssetError::Limit("source bytes"),
        ),
        (
            Limits {
                max_entries: 1,
                ..limits
            },
            AssetError::Limit("JSON entries"),
        ),
    ] {
        assert_eq!(
            inspect_gltf_dependencies(json.as_bytes(), budget).unwrap_err(),
            expected
        );
        assert_eq!(
            load_gltf_with(json.as_bytes(), budget, |uri| panic!(
                "rejected JSON resolved {uri}"
            ))
            .unwrap_err(),
            expected
        );
        assert_eq!(
            load_gltf_with_sampler_filters(json.as_bytes(), budget, |uri| {
                panic!("rejected typed JSON resolved {uri}")
            })
            .unwrap_err(),
            expected
        );
    }
    let nested = with_extras(&format!("{}null{}", "[".repeat(70), "]".repeat(70)));
    let limits = exact_limits(&nested);
    assert_eq!(
        inspect_gltf_dependencies(nested.as_bytes(), limits).unwrap_err(),
        AssetError::Limit("JSON depth")
    );
    assert_eq!(
        load_gltf_with(nested.as_bytes(), limits, |uri| panic!(
            "deep JSON resolved {uri}"
        ))
        .unwrap_err(),
        AssetError::Limit("JSON depth")
    );
}

#[test]
fn r36_mesh_extras_unrelated_geometry_and_buffer_errors_stay_strict() {
    let bytes = wire();
    let limits = exact_limits(OMITTED);
    assert_eq!(
        inspect_gltf_dependencies(OMITTED.as_bytes(), limits).unwrap(),
        ["mesh.bin"]
    );
    assert_eq!(
        load_gltf_with(OMITTED.as_bytes(), limits, |_| Some(&bytes[..107])).unwrap_err(),
        AssetError::Invalid("short external buffer")
    );
    assert_eq!(
        load_gltf_with_sampler_filters(OMITTED.as_bytes(), limits, |_| None).unwrap_err(),
        AssetError::MissingResource("mesh.bin".into())
    );
    let invalid = OMITTED.replace(
        r#""count":3,"type":"VEC3","min":[0,0,0]"#,
        r#""count":2,"type":"VEC3","min":[0,0,0]"#,
    );
    assert_ne!(invalid, OMITTED);
    let limits = exact_limits(&invalid);
    // A manifest is not full accessor validation.
    assert_eq!(
        inspect_gltf_dependencies(invalid.as_bytes(), limits).unwrap(),
        ["mesh.bin"]
    );
    assert_eq!(
        load_gltf_with(invalid.as_bytes(), limits, |_| Some(bytes.as_slice())).unwrap_err(),
        AssetError::Invalid("accessor shape or count")
    );
}

#[test]
fn r36_mesh_extras_existing_malformed_object_target_names_policy_unchanged() {
    // This is the existing convention policy, not a requirement of core glTF:
    // only non-object extras admission is under test in this round.
    let json = with_extras(r#"{"targetNames":7}"#);
    let limits = exact_limits(&json);
    assert!(matches!(
        inspect_gltf_dependencies(json.as_bytes(), limits),
        Err(AssetError::Decode(_))
    ));
    assert!(matches!(
        load_gltf_with(json.as_bytes(), limits, |uri| {
            panic!("malformed object naming convention resolved {uri}")
        }),
        Err(AssetError::Decode(_))
    ));
}

#[test]
fn r36_mesh_extras_null_is_legal() {
    let json = with_extras("null");
    assert_eq!(json.len(), 702);
    assert_admitted(&json, None, "null");
}

#[test]
fn r36_mesh_extras_string_is_legal() {
    let json = with_extras(r#""asset metadata""#);
    assert_eq!(json.len(), 714);
    assert_admitted(&json, None, "string");
}

#[test]
fn r36_mesh_extras_boolean_is_legal() {
    let json = with_extras("true");
    assert_eq!(json.len(), 702);
    assert_admitted(&json, None, "boolean");
}

#[test]
fn r36_mesh_extras_number_is_legal() {
    let json = with_extras("7");
    assert_eq!(json.len(), 699);
    assert_admitted(&json, None, "integer");
}

#[test]
fn r36_mesh_extras_heterogeneous_array_is_legal() {
    let json = with_extras(r#"[123,{"source":"metadata"}]"#);
    assert_eq!(json.len(), 725);
    assert_admitted(&json, None, "heterogeneous array");
}

#[test]
fn r36_mesh_extras_array_does_not_invent_target_names() {
    let json = with_extras(r#"[["unrelated metadata"]]"#);
    assert_eq!(json.len(), 722);
    assert_admitted(&json, None, "positional-looking array");
}

#[test]
fn r36_mesh_extras_additional_scalar_and_array_shapes_are_ignored() {
    for extras in [
        "false",
        "-7",
        "1.25",
        r#""""#,
        "[]",
        r#"[null,{"targetNames":["not an authored morph name"]},[true,3]]"#,
    ] {
        let json = with_extras(extras);
        assert_admitted(&json, None, extras);
    }
}
