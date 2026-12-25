//! Self-authored KHR_materials_variants metadata and literal-resource guard.
//! R55 is additive load-time selection, not a failing core-preview claim.
use serde_json::{Value, json};
use tria_assets::{
    AssetError, Limits, inspect_gltf_dependencies, load_gltf_from, load_gltf_with_sampler_filters,
};

const EXT: &str = "KHR_materials_variants";
const URI: &str = "./Mesh%20Position.bin?rev=1";

fn fixture() -> (Value, Vec<u8>) {
    let wire = [0_f32, 0., 0., 1., 0., 0., 0., 1., 0.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let doc = json!({
        "asset":{"version":"2.0"},
        "extensionsUsed":[EXT],
        "extensions":{EXT:{"variants":[{"name":"repeat"},{"name":"repeat"},{"name":""},{"name":"çınar"}]}},
        "buffers":[{"uri":URI,"byteLength":wire.len()}, {"uri":URI,"byteLength":wire.len()}],
        "bufferViews":[{"buffer":0,"byteLength":wire.len()}],
        "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}],
        "materials":[{"name":"Core"},{"name":"Blue"},{"name":"Green"}],
        "meshes":[{"primitives":[
            {"attributes":{"POSITION":0},"material":0,
                "extensions":{EXT:{"mappings":[{"material":1,"variants":[0],"name":"same"},{"material":2,"variants":[1],"name":"same"},{"material":2,"variants":[2]}]}}},
            {"attributes":{"POSITION":0},
                "extensions":{EXT:{"mappings":[{"material":2,"variants":[0,2]}]}}}
        ]}],
        "nodes":[{"mesh":0},{"mesh":0,"translation":[2,0,0]}],
        "scenes":[{"nodes":[0,1]}],"scene":0
    });
    (doc, wire)
}

fn bytes(doc: &Value) -> Vec<u8> {
    serde_json::to_vec(doc).unwrap()
}

fn assignments(asset: &tria_assets::Asset) -> Vec<usize> {
    asset.meshes[0]
        .primitives
        .iter()
        .map(|p| p.material.unwrap())
        .collect()
}

fn no_payload(mut doc: Value) -> Value {
    doc.as_object_mut().unwrap().remove("extensions");
    for primitive in doc["meshes"][0]["primitives"].as_array_mut().unwrap() {
        primitive.as_object_mut().unwrap().remove("extensions");
    }
    doc
}

#[test]
fn core_defaults_and_optional_variants_keep_original_geometry_and_literal_resources() {
    let (doc, wire) = fixture();
    let mut plain = no_payload(doc.clone());
    plain.as_object_mut().unwrap().remove("extensionsUsed");
    for (label, document) in [("ordinary", plain), ("optional", doc)] {
        let data = bytes(&document);
        assert_eq!(
            inspect_gltf_dependencies(&data, Limits::default()).unwrap(),
            [URI]
        );
        let mut calls = Vec::new();
        let parsed = load_gltf_with_sampler_filters(&data, Limits::default(), |uri| {
            calls.push(uri.to_owned());
            (uri == URI).then_some(wire.as_slice().into())
        })
        .unwrap();
        assert_eq!(calls, [URI, URI]);
        let asset = parsed.asset();
        assert_eq!(assignments(asset), [0, 3]);
        assert_eq!(asset.materials.len(), 4);
        assert_eq!(asset.materials[3].base_color, [1.; 4]);
        assert_eq!(asset.meshes[0].primitives[0].mesh.triangle_count(), 1);
        assert_eq!(asset.nodes.len(), 2);
        println!(
            "R55 default {label}: assignments={:?} calls={calls:?} warnings={:?}",
            assignments(asset),
            asset.warnings
        );
    }
}

#[test]
fn valid_required_variant_metadata_admitted_by_shared_manifest_and_default_loads() {
    let (mut doc, wire) = fixture();
    doc["extensionsRequired"] = json!([EXT]);
    let data = bytes(&doc);
    let manifest = inspect_gltf_dependencies(&data, Limits::default());
    println!("R55 required manifest={manifest:?}");
    let mut calls = 0;
    let loaded = load_gltf_from(&data, Limits::default(), |uri| {
        calls += 1;
        (uri == URI).then_some(wire.as_slice().into())
    });
    println!(
        "R55 required load assign={:?} calls={calls}",
        loaded.as_ref().map(assignments)
    );
    assert_eq!(manifest.unwrap(), [URI]);
    assert_eq!(assignments(&loaded.unwrap()), [0, 3]);
    assert_eq!(calls, 2);
}

#[test]
fn unrelated_required_extension_and_old_external_budget_still_reject_before_load() {
    let (mut doc, wire) = fixture();
    doc["extensionsUsed"] = json!([EXT, "TEST_unsupported"]);
    doc["extensionsRequired"] = json!(["TEST_unsupported"]);
    let data = bytes(&doc);
    let expected = AssetError::Unsupported("required extension TEST_unsupported".into());
    assert_eq!(
        inspect_gltf_dependencies(&data, Limits::default()).unwrap_err(),
        expected
    );
    let mut calls = 0;
    assert_eq!(
        load_gltf_from(&data, Limits::default(), |_| {
            calls += 1;
            Some(wire.as_slice().into())
        })
        .unwrap_err(),
        expected
    );
    assert_eq!(calls, 0);
    doc.as_object_mut().unwrap().remove("extensionsRequired");
    let data = bytes(&doc);
    let limits = Limits {
        max_buffer_bytes: wire.len() * 2 - 1,
        ..Limits::default()
    };
    assert_eq!(
        inspect_gltf_dependencies(&data, limits).unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    let limits = Limits {
        max_buffer_bytes: wire.len() * 2,
        ..Limits::default()
    };
    assert_eq!(inspect_gltf_dependencies(&data, limits).unwrap(), [URI]);
}

#[derive(Clone, Copy, Debug)]
enum ErrorKind {
    Decode,
    Invalid,
}

fn malformed_cases() -> Vec<(&'static str, Value, ErrorKind)> {
    let (doc, _) = fixture();
    let mut out = Vec::new();
    let mut edit = |name, kind, change: &dyn Fn(&mut Value)| {
        let mut d = doc.clone();
        change(&mut d);
        out.push((name, d, kind));
    };
    use ErrorKind::{Decode, Invalid};
    edit("root null", Decode, &|d| d["extensions"][EXT] = Value::Null);
    edit("root array", Decode, &|d| d["extensions"][EXT] = json!([]));
    edit(
        "root positional array",
        Decode,
        &|d| {
            d["extensions"][EXT] =
                json!([[{"name":"repeat"},{"name":"repeat"},{"name":""},{"name":"çınar"}]])
        },
    );
    edit("variant positional array", Decode, &|d| {
        d["extensions"][EXT]["variants"][0] = json!(["repeat"])
    });
    edit("root absent names", Decode, &|d| {
        d["extensions"][EXT] = json!({})
    });
    edit("root empty variants", Invalid, &|d| {
        d["extensions"][EXT]["variants"] = json!([])
    });
    edit("missing name", Decode, &|d| {
        d["extensions"][EXT]["variants"][3] = json!({})
    });
    edit("numeric name", Decode, &|d| {
        d["extensions"][EXT]["variants"][3]["name"] = json!(5)
    });
    edit("primitive null", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT] = Value::Null
    });
    edit("primitive missing mappings", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT] = json!({})
    });
    edit("primitive positional array", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT] =
            json!([[{"material":1,"variants":[0]}]])
    });
    edit("mapping positional array", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][0] = json!([1, [0]])
    });
    edit("empty mappings", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"] = json!([])
    });
    edit("missing material", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1] = json!({"variants":[1]})
    });
    edit("missing indices", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1] = json!({"material":1})
    });
    edit("empty indices", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["variants"] = json!([])
    });
    edit("duplicate inside one mapping", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["variants"] =
            json!([1, 1])
    });
    edit("duplicate across mappings", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["variants"] = json!([0])
    });
    edit("out-of-range variant", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["variants"] = json!([4])
    });
    edit("out-of-range material", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["material"] = json!(3)
    });
    edit("fractional material", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["material"] = json!(1.5)
    });
    edit("negative variant", Decode, &|d| {
        d["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"][1]["variants"] = json!([-1])
    });
    edit("mapping without root", Invalid, &|d| {
        d.as_object_mut().unwrap().remove("extensions");
    });
    edit("payload undeclared", Invalid, &|d| {
        d.as_object_mut().unwrap().remove("extensionsUsed");
    });
    edit("duplicate used declaration", Invalid, &|d| {
        d["extensionsUsed"] = json!([EXT, EXT])
    });
    edit("duplicate required declaration", Invalid, &|d| {
        d["extensionsRequired"] = json!([EXT, EXT])
    });
    edit("required without used", Invalid, &|d| {
        d["extensionsRequired"] = json!([EXT]);
        d.as_object_mut().unwrap().remove("extensionsUsed");
    });
    edit("required without root", Invalid, &|d| {
        d["extensionsRequired"] = json!([EXT]);
        d.as_object_mut().unwrap().remove("extensions");
    });
    edit("invalid original fallback", Invalid, &|d| {
        d["meshes"][0]["primitives"][0]["material"] = json!(3)
    });
    out
}

fn correct_class(error: Option<AssetError>, kind: ErrorKind) -> bool {
    matches!(
        (error, kind),
        (Some(AssetError::Decode(_)), ErrorKind::Decode)
            | (Some(AssetError::Invalid(_)), ErrorKind::Invalid)
    )
}

#[test]
fn malformed_variant_metadata_is_rejected_before_any_resource_resolution() {
    let (_, wire) = fixture();
    let mut bad = Vec::new();
    for (label, doc, kind) in malformed_cases() {
        let data = bytes(&doc);
        let manifest = inspect_gltf_dependencies(&data, Limits::default()).err();
        let mut calls = 0;
        let load = load_gltf_with_sampler_filters(&data, Limits::default(), |uri| {
            calls += 1;
            (uri == URI).then_some(wire.as_slice().into())
        })
        .err();
        println!(
            "R55 malformed {label}: expected {kind:?} manifest={manifest:?} load={load:?} calls={calls}"
        );
        if !correct_class(manifest, kind) || !correct_class(load, kind) || calls != 0 {
            bad.push(label);
        }
    }
    assert!(bad.is_empty(), "variant preflight gaps: {bad:?}");
}

#[test]
fn ordered_names_ordinal_selection_and_implicit_default_are_owned_and_exact() {
    use tria_assets::{inspect_gltf_material_variants, load_gltf_with_material_variant};
    let (mut doc, wire) = fixture();
    let names = ["repeat", "repeat", "", "çınar"];
    for required in [false, true] {
        if required {
            doc["extensionsRequired"] = json!([EXT]);
        }
        let data = bytes(&doc);
        assert_eq!(
            inspect_gltf_material_variants(&data, Limits::default()).unwrap(),
            names
        );
        let default = load_gltf_with_sampler_filters(&data, Limits::default(), |uri| {
            (uri == URI).then_some(wire.as_slice().into())
        })
        .unwrap();
        assert_eq!(default.material_variant_names(), names);
        assert_eq!(default.active_material_variant(), None);
        assert_eq!(assignments(default.asset()), [0, 3]);
        assert!(!default.asset().warnings.iter().any(|w| w.contains(EXT)));
        let legacy = load_gltf_from(&data, Limits::default(), |uri| {
            (uri == URI).then_some(wire.as_slice().into())
        })
        .unwrap();
        assert_eq!(assignments(&legacy), [0, 3]);
        assert!(
            legacy
                .warnings
                .iter()
                .any(|w| w.contains("material variant") && w.contains("not retained"))
        );
        for (ordinal, expected) in [[1, 2], [2, 3], [2, 2], [0, 3]].into_iter().enumerate() {
            let mut calls = Vec::new();
            let selected =
                load_gltf_with_material_variant(&data, Limits::default(), ordinal, |uri| {
                    calls.push(uri.to_owned());
                    (uri == URI).then_some(wire.as_slice().into())
                })
                .unwrap();
            assert_eq!(calls, [URI, URI]);
            assert_eq!(selected.material_variant_names(), names);
            assert_eq!(selected.active_material_variant(), Some(ordinal));
            assert_eq!(assignments(selected.asset()), expected);
            assert_eq!(
                selected.asset().materials.len(),
                if expected.contains(&3) { 4 } else { 3 }
            );
            assert_eq!(selected.asset().nodes.len(), 2);
            println!("R55 selection required={required} ordinal={ordinal} assignment={expected:?}");
        }
    }
}

#[test]
fn root_names_without_mappings_and_optional_declaration_only_keep_core() {
    use tria_assets::{inspect_gltf_material_variants, load_gltf_with_material_variant};
    let (mut doc, wire) = fixture();
    for p in doc["meshes"][0]["primitives"].as_array_mut().unwrap() {
        p.as_object_mut().unwrap().remove("extensions");
    }
    let data = bytes(&doc);
    let selected = load_gltf_with_material_variant(&data, Limits::default(), 3, |uri| {
        (uri == URI).then_some(wire.as_slice().into())
    })
    .unwrap();
    assert_eq!(selected.active_material_variant(), Some(3));
    assert_eq!(assignments(selected.asset()), [0, 3]);
    let declared_only = no_payload(doc.clone());
    let mut plain = declared_only.clone();
    plain.as_object_mut().unwrap().remove("extensionsUsed");
    for doc in [declared_only, plain] {
        let data = bytes(&doc);
        assert!(
            inspect_gltf_material_variants(&data, Limits::default())
                .unwrap()
                .is_empty()
        );
        let parsed = load_gltf_with_sampler_filters(&data, Limits::default(), |uri| {
            (uri == URI).then_some(wire.as_slice().into())
        })
        .unwrap();
        assert!(parsed.material_variant_names().is_empty());
        assert_eq!(parsed.active_material_variant(), None);
        assert_eq!(assignments(parsed.asset()), [0, 3]);
        assert!(matches!(
            load_gltf_with_material_variant(&data, Limits::default(), 0, |_| panic!(
                "invalid ordinal called resolver"
            )),
            Err(AssetError::Invalid(_))
        ));
    }
}

#[test]
fn every_selected_metadata_error_and_out_of_bounds_ordinal_stop_before_resolver() {
    use tria_assets::{inspect_gltf_material_variants, load_gltf_with_material_variant};
    for (label, doc, kind) in malformed_cases() {
        let data = bytes(&doc);
        let inspection = inspect_gltf_material_variants(&data, Limits::default()).err();
        let selection = load_gltf_with_material_variant(&data, Limits::default(), 0, |_| {
            panic!("invalid metadata called resolver: {label}")
        })
        .err();
        assert!(
            correct_class(inspection, kind),
            "metadata inspector {label}"
        );
        assert!(correct_class(selection, kind), "selector {label}");
    }
    let (doc, _) = fixture();
    let data = bytes(&doc);
    for bad in [4, usize::MAX] {
        assert!(matches!(
            load_gltf_with_material_variant(&data, Limits::default(), bad, |_| panic!(
                "invalid ordinal called resolver"
            )),
            Err(AssetError::Invalid(_))
        ));
    }
}
