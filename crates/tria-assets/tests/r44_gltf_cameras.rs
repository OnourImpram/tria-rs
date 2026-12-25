//! Self-authored camera-only glTF/GLB fixtures; no external media or codec.
use serde_json::{Value, json};
use tria_assets::{
    AssetError, GltfCameraBinding, GltfCameraProjection, Limits, ParsedGltf,
    inspect_gltf_dependencies, load_gltf, load_gltf_with_sampler_filters,
};

const CAMERA_SCENES: &str = r#"{
  "asset":{"version":"2.0"},
  "cameras":[
    {"name":"Shared Δ","type":"perspective","perspective":{"aspectRatio":1.5,"yfov":1,"znear":0.125,"zfar":64}},
    {"name":"Ortho","type":"orthographic","orthographic":{"xmag":2,"ymag":1,"znear":0,"zfar":20}},
    {"type":"perspective","perspective":{"yfov":0.8,"znear":0.05}},
    {"name":"Viewport","type":"perspective","perspective":{"yfov":1,"znear":0.25,"zfar":50}},
    {"name":"Unbound","type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":0,"zfar":1}}
  ],
  "nodes":[
    {"name":"Parent","translation":[3,4,5],"rotation":[0,0.70710678,0,0.70710678],"scale":[2,3,4],"children":[1]},
    {"name":"Nested","camera":0,"translation":[0,0,1],"scale":[0.5,1,0.5]},
    {"name":"Other scene","camera":0,"translation":[-3,1,2]},
    {"name":"Rolled","camera":1,"translation":[0,0,5],"rotation":[0,0,0.70710678,0.70710678]},
    {"name":"Infinite","camera":2},
    {"name":"Viewport","camera":3}
  ],
  "scenes":[{"nodes":[0,3,4,5]},{"nodes":[2]}],
  "scene":0
}"#;

fn load(bytes: &[u8], limits: Limits) -> Result<ParsedGltf, AssetError> {
    load_gltf_with_sampler_filters(bytes, limits, |uri| {
        panic!("unexpected external resource {uri}")
    })
}

fn glb(json: &[u8]) -> Vec<u8> {
    let length = json.len().next_multiple_of(4);
    let mut bytes = b"glTF".to_vec();
    bytes.extend(2_u32.to_le_bytes());
    bytes.extend(((20 + length) as u32).to_le_bytes());
    bytes.extend((length as u32).to_le_bytes());
    bytes.extend(b"JSON");
    bytes.extend(json);
    bytes.resize(20 + length, b' ');
    bytes
}

#[test]
fn json_and_glb_preserve_camera_resources_and_source_ordinals() {
    let source = CAMERA_SCENES.as_bytes();
    let parsed = load(source, Limits::default()).unwrap();
    let binary = load(&glb(source), Limits::default()).unwrap();
    assert_eq!(parsed.cameras(), binary.cameras());
    assert_eq!(parsed.camera_bindings(), binary.camera_bindings());
    assert_eq!(parsed.cameras().len(), 5);
    assert_eq!(parsed.cameras()[0].name.as_deref(), Some("Shared Δ"));
    assert_eq!(parsed.cameras()[2].name, None);
    use GltfCameraProjection::{Orthographic, Perspective};
    assert_eq!(
        parsed.cameras()[0].projection,
        Perspective {
            aspect_ratio: Some(1.5),
            yfov: 1.,
            znear: 0.125,
            zfar: Some(64.)
        }
    );
    assert_eq!(
        parsed.cameras()[1].projection,
        Orthographic {
            xmag: 2.,
            ymag: 1.,
            znear: 0.,
            zfar: 20.
        }
    );
    assert_eq!(
        parsed.cameras()[2].projection,
        Perspective {
            aspect_ratio: None,
            yfov: 0.8,
            znear: 0.05,
            zfar: None
        }
    );
    assert_eq!(
        parsed.cameras()[3].projection,
        Perspective {
            aspect_ratio: None,
            yfov: 1.,
            znear: 0.25,
            zfar: Some(50.)
        }
    );
    assert_eq!(
        parsed.camera_bindings(),
        &[
            GltfCameraBinding {
                source_node: 1,
                camera_index: 0
            },
            GltfCameraBinding {
                source_node: 2,
                camera_index: 0
            },
            GltfCameraBinding {
                source_node: 3,
                camera_index: 1
            },
            GltfCameraBinding {
                source_node: 4,
                camera_index: 2
            },
            GltfCameraBinding {
                source_node: 5,
                camera_index: 3
            }
        ]
    );
    assert!(parsed.asset().meshes.is_empty());
    assert!(parsed.texture_filters().is_empty());
    assert!(parsed.asset().warnings.is_empty());
    let legacy = load_gltf(source).unwrap();
    assert_eq!(legacy.nodes.len(), 6);
    assert_eq!(legacy.nodes[1].name, "Nested");
    assert!(legacy.nodes[1].mesh.is_none());
}

#[test]
fn selected_scene_keeps_exact_camera_node_mapping() {
    let parsed = load(CAMERA_SCENES.as_bytes(), Limits::default()).unwrap();
    let one = parsed.asset().instantiate().unwrap();
    assert_eq!(
        one.nodes.iter().map(Option::is_some).collect::<Vec<_>>(),
        [true, true, false, true, true, true]
    );
    assert_eq!(
        one.scene.node(one.nodes[1].unwrap()).unwrap().name(),
        "Nested"
    );
    let two = parsed.asset().instantiate_scene(1).unwrap();
    assert_eq!(
        two.nodes.iter().map(Option::is_some).collect::<Vec<_>>(),
        [false, false, true, false, false, false]
    );
    let mut implicit: Value = serde_json::from_str(CAMERA_SCENES).unwrap();
    implicit.as_object_mut().unwrap().remove("scene");
    let implicit = load(&serde_json::to_vec(&implicit).unwrap(), Limits::default()).unwrap();
    let first = implicit.asset().instantiate().unwrap();
    assert_eq!(
        first.nodes.iter().map(Option::is_some).collect::<Vec<_>>(),
        [true, true, false, true, true, true]
    );
}

#[test]
fn camera_free_and_unbound_legacy_shapes_are_unchanged() {
    let blank = br#"{"asset":{"version":"2.0"}}"#;
    let parsed = load(blank, Limits::default()).unwrap();
    assert!(parsed.camera_bindings().is_empty());
    assert!(parsed.cameras().is_empty());
    assert!(load_gltf(blank).unwrap().nodes.is_empty());
    let unbound = br#"{"asset":{"version":"2.0"},"cameras":[{"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":0,"zfar":10}}]}"#;
    let parsed = load(unbound, Limits::default()).unwrap();
    assert_eq!(parsed.cameras().len(), 1);
    assert!(parsed.camera_bindings().is_empty());
    assert!(parsed.asset().nodes.is_empty());
}

#[test]
fn semantic_camera_errors_precede_resource_resolution() {
    // Include a real external buffer declaration to prove resolver ordering, not
    // just the absence of a resolver on a camera-only document.
    let malformed = [
        json!({"type":"perspective"}),
        json!({"type":"orthographic","perspective":{"yfov":1,"znear":1}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":1},"orthographic":{"xmag":1,"ymag":1,"znear":0,"zfar":2}}),
        json!({"type":"perspective","perspective":{"yfov":0,"znear":1}}),
        json!({"type":"perspective","perspective":{"yfov":-1,"znear":1}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":0}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":1,"zfar":1}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":1,"zfar":0.5}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":1,"aspectRatio":0}}),
        json!({"type":"perspective","perspective":{"yfov":1,"znear":1,"aspectRatio":-1}}),
        json!({"type":"orthographic","orthographic":{"xmag":0,"ymag":1,"znear":0,"zfar":2}}),
        json!({"type":"orthographic","orthographic":{"xmag":1,"ymag":0,"znear":0,"zfar":2}}),
        json!({"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":-1,"zfar":2}}),
        json!({"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":0,"zfar":0}}),
        json!({"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":1,"zfar":0.5}}),
    ];
    for camera in malformed {
        let source = json!({"asset":{"version":"2.0"},"buffers":[{"uri":"external.bin","byteLength":4}],
                            "cameras":[camera], "nodes":[{"camera":0}]});
        let bytes = serde_json::to_vec(&source).unwrap();
        assert!(
            matches!(load(&bytes, Limits::default()), Err(AssetError::Invalid(_))),
            "{source}"
        );
        let mut calls = 0;
        let err = tria_assets::load_gltf_with(&bytes, Limits::default(), |_| {
            calls += 1;
            Some(&[0; 4])
        })
        .unwrap_err();
        assert!(matches!(err, AssetError::Invalid(_)));
        assert_eq!(calls, 0);
    }
    let invalid_index = br#"{"asset":{"version":"2.0"},"buffers":[{"byteLength":4,"uri":"external.bin"}],"nodes":[{"camera":0}]}"#;
    assert!(matches!(
        load(invalid_index, Limits::default()),
        Err(AssetError::Invalid("node camera index"))
    ));
    // Dependency inspection is not complete semantic validation.
    assert_eq!(
        inspect_gltf_dependencies(invalid_index, Limits::default()).unwrap(),
        ["external.bin"]
    );
    let unknown_required = br#"{"asset":{"version":"2.0"},"extensionsRequired":["NOT_tria"],"buffers":[{"byteLength":4,"uri":"external.bin"}],"nodes":[{"camera":0}]}"#;
    assert_eq!(
        load(unknown_required, Limits::default()).unwrap_err(),
        AssetError::Unsupported("required extension NOT_tria".into())
    );
}

#[test]
fn typed_camera_fields_reject_malformed_and_overflow() {
    for camera in [
        r#"{"type":"perspective","perspective":{"znear":1}}"#,
        r#"{"type":"perspective","perspective":{"yfov":"1","znear":1}}"#,
        r#"{"type":"orthographic","orthographic":{"xmag":1,"ymag":1,"znear":0}}"#,
        r#"{"type":"perspective","perspective":{"yfov":1,"yfov":2,"znear":1}}"#,
        r#"{"type":"perspective","perspective":{"yfov":1e100,"znear":1}}"#,
    ] {
        let bytes = format!(r#"{{"asset":{{"version":"2.0"}},"cameras":[{camera}]}}"#);
        let err = load(bytes.as_bytes(), Limits::default()).unwrap_err();
        assert!(
            matches!(err, AssetError::Decode(_) | AssetError::Invalid(_)),
            "{err}"
        );
    }
    let invalid_type = br#"{"asset":{"version":"2.0"},"cameras":[{"type":"panoramic"}]}"#;
    assert!(matches!(
        load(invalid_type, Limits::default()),
        Err(AssetError::Unsupported(_))
    ));
}

#[test]
fn signed_ortho_and_large_fov_metadata_are_not_silently_rewritten() {
    let source = br#"{"asset":{"version":"2.0"},"cameras":[
        {"type":"orthographic","orthographic":{"xmag":-2,"ymag":-1,"znear":0,"zfar":2}},
        {"type":"perspective","perspective":{"yfov":4,"znear":1}}
    ]}"#;
    let parsed = load(source, Limits::default()).unwrap();
    assert_eq!(
        parsed.cameras()[0].projection,
        GltfCameraProjection::Orthographic {
            xmag: -2.,
            ymag: -1.,
            znear: 0.,
            zfar: 2.
        }
    );
    assert_eq!(
        parsed.cameras()[1].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: None,
            yfov: 4.,
            znear: 1.,
            zfar: None
        }
    );
}

#[test]
fn camera_metadata_respects_existing_source_and_json_budgets() {
    let source = br#"{"asset":{"version":"2.0"},"cameras":[{"type":"perspective","perspective":{"yfov":1,"znear":0.1}}],"nodes":[{"camera":0}]}"#;
    // No punctuation inside string values of this fixture.
    let entries = source
        .iter()
        .filter(|b| matches!(b, b'{' | b'[' | b':' | b','))
        .count();
    let limits = Limits {
        max_file_bytes: source.len(),
        max_entries: entries,
        ..Limits::default()
    };
    assert_eq!(load(source, limits).unwrap().camera_bindings().len(), 1);
    assert_eq!(
        load(
            source,
            Limits {
                max_file_bytes: source.len() - 1,
                ..limits
            }
        )
        .unwrap_err(),
        AssetError::Limit("source bytes")
    );
    assert_eq!(
        load(
            source,
            Limits {
                max_entries: entries - 1,
                ..limits
            }
        )
        .unwrap_err(),
        AssetError::Limit("JSON entries")
    );
}

#[test]
fn generated_mesh_instances_do_not_duplicate_camera_bindings() {
    let source = br#"{
        "asset":{"version":"2.0"},
        "extensionsUsed":["EXT_mesh_gpu_instancing","VENDOR_ignored"],
        "extensionsRequired":["EXT_mesh_gpu_instancing"],
        "buffers":[{"uri":"mesh.bin","byteLength":60}],
        "bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":24}],
        "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3"},
                     {"bufferView":1,"componentType":5126,"count":2,"type":"VEC3"}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],
        "cameras":[{"type":"perspective","perspective":{"yfov":1,"znear":0.1,"zfar":10}}],
        "nodes":[{"name":"Instanced source","mesh":0,"camera":0,"extensions":{
                     "EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":1}}}},
                 {"name":"Camera only","camera":0}],
        "scenes":[{"nodes":[0,1]}]
    }"#;
    let wire = [
        0_f32, 0., 0., 1., 0., 0., 0., 1., 0., 1., 0., 0., 2., 0., 0.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect::<Vec<_>>();
    let parsed = load_gltf_with_sampler_filters(source, Limits::default(), |uri| {
        (uri == "mesh.bin").then_some(std::borrow::Cow::Borrowed(wire.as_slice()))
    })
    .unwrap();
    assert_eq!(parsed.cameras().len(), 1);
    assert_eq!(
        parsed.camera_bindings(),
        [
            GltfCameraBinding {
                source_node: 0,
                camera_index: 0
            },
            GltfCameraBinding {
                source_node: 1,
                camera_index: 0
            }
        ]
    );
    let asset = parsed.asset();
    assert_eq!(asset.nodes.len(), 4);
    assert_eq!(asset.nodes[0].children, [2, 3]);
    assert_eq!(asset.nodes[0].mesh, None);
    assert_eq!(asset.nodes[1].mesh, None);
    assert_eq!(asset.nodes[2].mesh, Some(0));
    assert_eq!(asset.nodes[3].mesh, Some(0));
    assert!(
        asset
            .warnings
            .iter()
            .any(|w| w == "optional extension ignored: VENDOR_ignored")
    );
    let instance = asset.instantiate().unwrap();
    assert_eq!(instance.bindings.len(), 2);
    assert!(instance.nodes.iter().all(Option::is_some));
}
