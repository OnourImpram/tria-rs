//! Standalone format tests. No network or external models required.
use base64::{Engine, engine::general_purpose::STANDARD};
use serde_json::{Value, json};
use tria_assets::{
    AlphaMode, Asset, AssetError, Limits, WrapMode, load_glb, load_gltf, load_gltf_with,
};
use tria_math::Vec3;

fn push_f32(data: &mut Vec<u8>, values: &[f32]) {
    data.extend(values.iter().flat_map(|v| v.to_le_bytes()));
}

fn fixture() -> (Value, Vec<u8>) {
    let mut bytes = Vec::new();
    // Four records. Stride 32 with u16 UV and u8 color.
    for (u, v) in [(0u16, 0u16), (1, 0), (0, 1), (1, 1)] {
        push_f32(&mut bytes, &[f32::from(u), f32::from(v), 0., 0., 0., 1.]);
        bytes.extend((u * u16::MAX).to_le_bytes());
        bytes.extend((v * u16::MAX).to_le_bytes());
        bytes.extend([255, 0, 51, 255]);
    }
    bytes.extend([0, 1, 2, 3]);
    (
        json!({
            "asset": {"version":"2.0"},
            "buffers": [{"uri":"plane.bin","byteLength":bytes.len()}],
            "bufferViews": [{"buffer":0,"byteLength":128,"byteStride":32},{"buffer":0,"byteOffset":128,"byteLength":4}],
            "accessors":[
                {"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                {"bufferView":0,"byteOffset":12,"componentType":5126,"count":4,"type":"VEC3"},
                {"bufferView":0,"byteOffset":24,"componentType":5123,"count":4,"type":"VEC2","normalized":true},
                {"bufferView":0,"byteOffset":28,"componentType":5121,"count":4,"type":"VEC4","normalized":true},
                {"bufferView":1,"componentType":5121,"count":4,"type":"SCALAR"}
            ],
            "materials":[{"name":"Ochre","doubleSided":true,"alphaMode":"MASK","alphaCutoff":0.25,
              "emissiveFactor":[0.1,0.2,0.3],"pbrMetallicRoughness":{"baseColorFactor":[0.5,0.6,0.7,0.8],
              "metallicFactor":0.3,"roughnessFactor":0.45},"extensions":{"KHR_materials_unlit":{}}}],
            "meshes":[{"primitives":[{"mode":5,"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"COLOR_0":3},"indices":4,"material":0}]}],
            "nodes":[{"name":"Parent","children":[1],"matrix":[1,0,0,0, 0,1,0,0, 0,0,1,0, 2,3,4,1]},
                     {"mesh":0,"translation":[0,1,0],"rotation":[0,0,std::f32::consts::FRAC_1_SQRT_2,std::f32::consts::FRAC_1_SQRT_2],"scale":[2,2,2]},
                     {"mesh":0,"translation":[3,4,5]}],
            "scenes":[{"nodes":[2]},{"nodes":[0,2]}],"scene":1
        }),
        bytes,
    )
}

fn load(doc: &Value, data: &[u8]) -> Result<Asset, AssetError> {
    load_gltf_with(
        &serde_json::to_vec(doc).unwrap(),
        Limits::default(),
        |name| (name == "plane.bin").then_some(data),
    )
}

#[test]
fn triangle_strip_preserves_normalized_attributes_and_instancing() {
    let (doc, data) = fixture();
    let model = load(&doc, &data).unwrap();
    let p = &model.meshes[0].primitives[0];
    assert_eq!(p.mesh.indices(), &[0, 1, 2, 2, 1, 3]);
    assert_eq!(p.mesh.vertices()[3].uv, [1., 1.]);
    assert_eq!(p.colors.as_ref().unwrap()[2], [1., 0., 0.2, 1.]);
    let m = &model.materials[p.material.unwrap()];
    assert_eq!((m.metallic, m.roughness), (0.3, 0.45));
    assert_eq!(m.base_color, [0.5, 0.6, 0.7, 0.8]);
    assert_eq!(m.alpha_mode, AlphaMode::Mask);
    assert_eq!(m.alpha_cutoff, 0.25);
    assert!(m.unlit && m.double_sided);
    let instance = model.instantiate().unwrap();
    assert_eq!(instance.bindings.len(), 2);
    assert_eq!(model.instantiate_scene(0).unwrap().bindings.len(), 1);
    let id = instance.nodes[1].unwrap();
    let p = instance
        .scene
        .world_matrix(id)
        .unwrap()
        .transform_point(Vec3::X)
        .unwrap();
    assert!((p - Vec3::new(2., 6., 4.)).length() < 1e-5);
}

#[test]
fn data_uri_and_unindexed_fan_with_flat_shading() {
    let (mut doc, data) = fixture();
    doc["buffers"][0]["uri"] = json!(format!(
        "data:application/octet-stream;base64,{}",
        STANDARD.encode(data)
    ));
    let p = &mut doc["meshes"][0]["primitives"][0];
    p["mode"] = json!(6);
    p["attributes"].as_object_mut().unwrap().remove("NORMAL");
    p.as_object_mut().unwrap().remove("indices");
    let asset = load_gltf(doc.to_string().as_bytes()).unwrap();
    let p = &asset.meshes[0].primitives[0];
    let vertices = p.mesh.vertices();
    assert_eq!(p.mesh.indices(), &[0, 1, 2, 3, 4, 5]);
    assert_eq!(vertices[0].normal, Vec3::Z);
    // Fan order 0,2,3 in the source strip's order has the opposite winding.
    assert_eq!(vertices[3].normal, -Vec3::Z);
    assert_eq!(vertices[4].uv, [0., 1.]);
    assert_eq!(p.colors.as_ref().unwrap().len(), 6);
}

#[test]
fn required_uv_transform_uses_overridden_set_in_scale_rotate_translate_order() {
    let (mut doc, bytes) = fixture();
    doc["extensionsRequired"] = json!(["KHR_texture_transform"]);
    doc["images"] = json!([{"uri":"map.png"}]);
    doc["samplers"] = json!([{"wrapS":33071,"wrapT":33648}]);
    doc["textures"] = json!([{"source":0,"sampler":0}]);
    doc["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_1"] = json!(2);
    doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"] = json!({
        "index":0, "texCoord":8,
        "extensions":{"KHR_texture_transform":{"texCoord":1,"rotation":std::f32::consts::FRAC_PI_2,"scale":[0.5,0.25],"offset":[0.1,0.2]}}
    });
    let a = load(&doc, &bytes).unwrap();
    let tex = a.textures[0];
    assert_eq!(
        (tex.wrap_s, tex.wrap_t),
        (WrapMode::ClampToEdge, WrapMode::MirroredRepeat)
    );
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.uv_sets[&1][3], [1., 1.]);
    // The mesh holds the chosen set as it is, and the material the transform.
    assert_eq!(p.mesh.vertices()[3].uv, [1., 1.]);
    assert_eq!(a.materials[0].uv_set(), 1);
    let [x, y] = a.materials[0].uv.base_color.apply([1., 1.]);
    assert!((x + 0.15).abs() < 1e-6 && (y - 0.7).abs() < 1e-6);
    assert!(matches!(
        a.decode_texture(0),
        Err(AssetError::MissingResource(_))
    ));
}

#[test]
fn packed_instance_attributes_preserve_the_authored_parent() {
    let (mut doc, bytes) = fixture();
    doc["extensionsRequired"] = json!(["EXT_mesh_gpu_instancing"]);
    doc["nodes"][2]["extensions"] =
        json!({"EXT_mesh_gpu_instancing":{"attributes":{"TRANSLATION":0}}});
    let a = load(&doc, &bytes).unwrap();
    assert_eq!(a.nodes.len(), 7);
    assert_eq!(a.nodes[2].mesh, None);
    assert_eq!(a.meshes.len(), 1);
    let instance = a.instantiate_scene(0).unwrap();
    assert_eq!(instance.bindings.len(), 4);
    let p = instance.scene.world_matrix(instance.bindings[3].0).unwrap();
    assert_eq!(p.transform_point(Vec3::ZERO), Some(Vec3::new(4., 5., 5.)));
    doc["nodes"][2]["extensions"]["EXT_mesh_gpu_instancing"]["attributes"]["ROTATION"] = json!(4);
    assert!(load(&doc, &bytes).is_err());
}

#[test]
fn sparse_positions_override_a_zero_base_in_strict_order() {
    let mut bytes = vec![1, 2, 0, 0];
    push_f32(&mut bytes, &[1., 0., 0., 0., 1., 0.]);
    let mut doc = json!({"asset":{"version":"2.0"},"buffers":[{"uri":"plane.bin","byteLength":28}],
        "bufferViews":[{"buffer":0,"byteLength":2},{"buffer":0,"byteLength":24,"byteOffset":4}],
        "accessors":[{"type":"VEC3","count":3,"componentType":5126,"sparse":{"count":2,
            "indices":{"bufferView":0,"componentType":5121},"values":{"bufferView":1}}}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}]});
    let a = load(&doc, &bytes).unwrap();
    let vertices = a.meshes[0].primitives[0].mesh.vertices();
    assert_eq!(vertices[0].position, Vec3::ZERO);
    assert_eq!(vertices[1].position, Vec3::X);
    assert_eq!(vertices[2].normal, Vec3::Z);
    for bad in [[1, 1], [2, 1], [0, 3]] {
        bytes[..2].copy_from_slice(&bad);
        assert!(load(&doc, &bytes).is_err());
    }
    doc["accessors"][0]["sparse"]["count"] = json!(0);
    assert!(load(&doc, &bytes).is_err());
}

#[test]
fn signed_quantization_requires_a_declared_extension() {
    let data = [0, 0, 0, 0, 127, 0, 0, 0, 0, 127, 0, 0];
    let mut doc = json!({"asset":{"version":"2.0"},"buffers":[{"uri":"plane.bin","byteLength":12}],
        "bufferViews":[{"buffer":0,"byteLength":12,"byteStride":4}],
        "accessors":[{"bufferView":0,"type":"VEC3","count":3,"componentType":5120,"normalized":true}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}]});
    assert!(load(&doc, &data).is_err());
    doc["extensionsRequired"] = json!(["KHR_mesh_quantization"]);
    let a = load(&doc, &data).unwrap();
    assert_eq!(
        a.meshes[0].primitives[0].mesh.vertices()[1].position,
        Vec3::X
    );
}

fn glb(chunks: &[(&[u8; 4], &[u8])]) -> Vec<u8> {
    let mut data = b"glTF\x02\0\0\0\0\0\0\0".to_vec();
    for (tag, bytes) in chunks {
        data.extend((bytes.len() as u32).to_le_bytes());
        data.extend(**tag);
        data.extend_from_slice(bytes);
    }
    let size = data.len() as u32;
    data[8..12].copy_from_slice(&size.to_le_bytes());
    data
}

#[test]
fn glb_container_checks_order_padding_duplicates_and_extensions() {
    let mut json = br#"{"asset":{"version":"2.0"},"buffers":[{"byteLength":1}]}"#.to_vec();
    while !json.len().is_multiple_of(4) {
        json.push(b' ');
    }
    let j = (b"JSON", json.as_slice());
    let b = (b"BIN\0", &[1, 0, 0, 0][..]);
    let u = (b"EXT1", &[0; 4][..]);
    let valid = glb(&[j, b, u]);
    assert!(load_glb(&valid).is_ok());
    for size in 0..valid.len() {
        assert!(load_glb(&valid[..size]).is_err());
    }
    for bad in [
        glb(&[b, j]),
        glb(&[j, j]),
        glb(&[j, b, b]),
        glb(&[j, u, b]),
        glb(&[j, (b"BIN\0", &[1, 1, 1, 1])]),
        glb(&[j, (b"BIN\0", &[1])]),
        glb(&[j]),
    ] {
        assert!(load_glb(&bad).is_err());
    }
    let mut bad = valid;
    bad[12..16].copy_from_slice(&u32::MAX.to_le_bytes());
    assert!(load_glb(&bad).is_err());
    assert!(load_glb(&json).is_err());
}

#[test]
fn invalid_bounds_counts_strides_and_references_fail_closed() {
    let (source, bytes) = fixture();
    for (path, value) in [
        ("/bufferViews/0/byteStride", json!(7)),
        ("/bufferViews/0/byteLength", json!(127)),
        ("/bufferViews/1/byteOffset", json!(u64::MAX)),
        ("/accessors/0/count", json!(u64::MAX)),
        ("/accessors/2/count", json!(3)),
        ("/accessors/2/byteOffset", json!(25)),
        ("/accessors/2/normalized", json!(false)),
        ("/meshes/0/primitives/0/material", json!(9999)),
        ("/meshes/0/primitives/0/indices", json!(0)),
        ("/nodes/1/mesh", json!(10)),
        ("/nodes/1/rotation", json!([0, 0, 0, 0])),
        ("/nodes/0/children", json!([1, 1])),
        ("/scene", json!(500)),
        ("/scenes/0/nodes", json!([1])),
        ("/materials/0/alphaMode", json!("OTHER")),
        (
            "/materials/0/pbrMetallicRoughness/metallicFactor",
            json!(1.5),
        ),
    ] {
        let mut bad = source.clone();
        *bad.pointer_mut(path).unwrap() = value;
        assert!(load(&bad, &bytes).is_err(), "{path}");
    }
    for invalid in [4, 255] {
        let mut data = bytes.clone();
        data[130] = invalid;
        assert!(load(&source, &data).is_err());
    }
    let mut nan = bytes.clone();
    nan[0..4].copy_from_slice(&f32::NAN.to_le_bytes());
    assert!(load(&source, &nan).is_err());
    assert!(load(&source, &bytes[..128]).is_err());
    assert!(matches!(
        load_gltf(source.to_string().as_bytes()),
        Err(AssetError::MissingResource(_))
    ));
}

#[test]
fn hierarchy_rejects_detached_cycles_and_edited_duplicates() {
    let (mut doc, data) = fixture();
    doc["nodes"]
        .as_array_mut()
        .unwrap()
        .extend([json!({"children":[4]}), json!({"children":[3]})]);
    assert!(matches!(
        load(&doc, &data),
        Err(AssetError::Invalid("node cycle"))
    ));
    let (mut doc, data) = fixture();
    doc["nodes"][0]["translation"] = json!([0, 0, 0]);
    assert!(load(&doc, &data).is_err());
    let (doc, data) = fixture();
    let mut asset = load(&doc, &data).unwrap();
    asset.nodes[1].children.push(0);
    assert!(asset.instantiate().is_err());
    assert!(asset.instantiate_scene(17).is_err());
}

#[test]
fn limits_apply_before_sparse_expansion_base64_or_duplicate_primitive_allocation() {
    let (mut doc, data) = fixture();
    doc["buffers"][0]["uri"] = json!(format!(
        "data:application/octet-stream;base64,{}",
        STANDARD.encode(&data)
    ));
    let source = doc.to_string();
    for limits in [
        Limits {
            max_file_bytes: 1,
            ..Default::default()
        },
        Limits {
            max_buffer_bytes: data.len() - 1,
            ..Default::default()
        },
        Limits {
            max_vertices: 3,
            ..Default::default()
        },
        Limits {
            max_indices: 5,
            ..Default::default()
        },
        Limits {
            max_entries: 10,
            ..Default::default()
        },
    ] {
        assert!(matches!(
            load_gltf_with(source.as_bytes(), limits, |_| None),
            Err(AssetError::Limit(_))
        ));
    }
    let copy = doc["meshes"][0]["primitives"][0].clone();
    doc["meshes"][0]["primitives"]
        .as_array_mut()
        .unwrap()
        .push(copy);
    let limits = Limits {
        max_vertices: 7,
        ..Default::default()
    };
    assert!(matches!(
        load_gltf_with(doc.to_string().as_bytes(), limits, |_| None),
        Err(AssetError::Limit(_))
    ));
    let attack = br#"{"asset":{"version":"2.0"},"accessors":[{"count":4294967295,"componentType":5126,"type":"VEC3"}],"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}]}"#;
    assert!(matches!(load_gltf(attack), Err(AssetError::Limit(_))));
    let deep = format!("{}false{}", "[".repeat(100), "]".repeat(100));
    assert!(matches!(
        load_gltf(deep.as_bytes()),
        Err(AssetError::Limit(_))
    ));
}

#[test]
fn required_extensions_fail_before_uri_resolution_optional_extensions_warn() {
    let (mut doc, _) = fixture();
    doc["extensionsRequired"] = json!(["EXT_unsupported_required_test"]);
    let result = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |_| {
        panic!("resolver must not run")
    });
    assert!(matches!(result, Err(AssetError::Unsupported(_))));
    let minimal = br#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_unknown"]}"#;
    assert_eq!(load_gltf(minimal).unwrap().warnings.len(), 1);
    let avif_doc = br#"{"asset":{"version":"2.0"},"extensionsUsed":["EXT_texture_avif"],"extensionsRequired":["EXT_texture_avif"],"images":[{"uri":"data:image/png;base64,iVBORw0KGgo="}],"textures":[{"extensions":{"EXT_texture_avif":{"source":0}}}]}"#;
    let avif_asset = load_gltf(avif_doc).expect("EXT_texture_avif must resolve source");
    assert_eq!(avif_asset.textures.len(), 1);
    assert_eq!(avif_asset.textures[0].image, 0);
    for uri in [
        "data:application/octet-stream;base64,????",
        "data:,a",
        "data:;base64,==",
        "data:;base64,",
    ] {
        let doc = json!({"asset":{"version":"2.0"},"buffers":[{"uri":uri,"byteLength":1}]});
        assert!(load_gltf(doc.to_string().as_bytes()).is_err());
    }
}

#[test]
fn all_unsigned_index_widths_reject_the_reserved_restart_index() {
    for (size, component) in [(1, 5121), (2, 5123), (4, 5125)] {
        let (mut doc, mut data) = fixture();
        data.truncate(128);
        for i in 0u32..4 {
            data.extend(&i.to_le_bytes()[..size]);
        }
        doc["accessors"][4]["componentType"] = json!(component);
        doc["bufferViews"][1]["byteLength"] = json!(4 * size);
        doc["buffers"][0]["byteLength"] = json!(data.len());
        assert_eq!(
            load(&doc, &data).unwrap().meshes[0].primitives[0]
                .mesh
                .triangle_count(),
            2
        );
        data[128..128 + size].fill(0xff);
        assert!(matches!(
            load(&doc, &data),
            Err(AssetError::Invalid("reserved primitive restart index"))
        ));
    }
}

#[test]
fn deterministic_container_mutations_do_not_panic_or_create_broken_meshes() {
    let source = include_bytes!("../fixtures/ribbon.glb");
    let limits = Limits {
        max_buffer_bytes: 4096,
        max_vertices: 256,
        max_indices: 512,
        max_samples: 512,
        max_entries: 2000,
        ..Default::default()
    };
    let mut mutations = 0;
    for i in (0..source.len()).step_by(7) {
        let mut candidate = *source;
        candidate[i] ^= 0xa5;
        mutations += 1;
        if let Ok(asset) = load_gltf_with(&candidate, limits, |_| None) {
            let instance = asset.instantiate().unwrap();
            assert!(instance.scene.len() <= limits.max_entries);
            for p in asset.meshes.iter().flat_map(|m| &m.primitives) {
                assert!(
                    p.mesh
                        .indices()
                        .iter()
                        .all(|&j| (j as usize) < p.mesh.vertices().len())
                );
            }
        }
    }
    assert!(mutations > 300);
}
