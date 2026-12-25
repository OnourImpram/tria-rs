//! Genuine project-authored Blender Draco base streams with ordinary glTF morph accessors.
use serde_json::{Value, json};
use tria_assets::{Asset, AssetError, Limits, Primitive, load_glb, load_gltf_with};

const TRIANGLE: &[u8] = include_bytes!("../fixtures/blender_draco_triangle.glb");
#[cfg(feature = "draco")]
const QUAD: &[u8] = include_bytes!("../fixtures/blender_draco_quad.glb");

// Exact post-decode order independently measured by the existing R11 triangle
// fixture, not Blender pre-compression order or a new decoder implementation.
const BASE: [[f32; 3]; 3] = [[-1., 0., 1.], [1., 0., 1.], [1. / 16384., 0., -1.]];
const POSITION: [[f32; 3]; 3] = [[0.125, 0.25, 0.], [0., 0.5, -0.125], [-0.25, 0.125, 0.25]];
const NORMAL: [[f32; 3]; 3] = [[0.125, 0., 0.], [0., 0., 0.25], [-0.25, 0., -0.125]];
const TANGENT: [[f32; 3]; 3] = [[0., 0.25, 0.125], [0., -0.125, 0.], [0.25, 0., -0.25]];
const SPARSE: [[f32; 3]; 3] = [[0.; 3], [0.; 3], [-0.125, 0.25, 0.125]];
const BASE_TANGENT: [[f32; 4]; 3] = [[1., 0., 0., -1.]; 3];

fn unpack(source: &[u8]) -> (Value, Vec<u8>) {
    let len = u32::from_le_bytes(source[12..16].try_into().unwrap()) as usize;
    let mut doc: Value = serde_json::from_slice(&source[20..20 + len]).unwrap();
    doc["buffers"][0]["uri"] = json!("morph.bin");
    (doc, source[28 + len..].to_vec())
}

fn load(doc: &Value, bytes: &[u8], limits: Limits) -> Result<Asset, AssetError> {
    load_gltf_with(doc.to_string().as_bytes(), limits, |uri| {
        (uri == "morph.bin").then_some(bytes)
    })
}

fn view(doc: &mut Value, bytes: &mut Vec<u8>, payload: &[u8]) -> usize {
    bytes.resize(bytes.len().next_multiple_of(4), 0);
    let views = doc["bufferViews"].as_array_mut().unwrap();
    let id = views.len();
    views.push(json!({"buffer": 0, "byteOffset": bytes.len(), "byteLength": payload.len()}));
    bytes.extend_from_slice(payload);
    doc["buffers"][0]["byteLength"] = json!(bytes.len());
    id
}

fn floats<const N: usize>(values: &[[f32; N]]) -> Vec<u8> {
    values
        .iter()
        .flatten()
        .flat_map(|v| v.to_le_bytes())
        .collect()
}

fn accessor(
    doc: &mut Value,
    bytes: &mut Vec<u8>,
    shape: &str,
    count: usize,
    payload: &[u8],
) -> usize {
    let view = view(doc, bytes, payload);
    let accessors = doc["accessors"].as_array_mut().unwrap();
    let id = accessors.len();
    accessors
        .push(json!({"bufferView": view, "componentType": 5126, "count": count, "type": shape}));
    id
}

fn primitive(doc: &mut Value) -> &mut Value {
    &mut doc["meshes"][0]["primitives"][0]
}

fn ordinary(doc: &Value) -> Value {
    let mut core = doc.clone();
    core.as_object_mut().unwrap().remove("extensionsUsed");
    core.as_object_mut().unwrap().remove("extensionsRequired");
    primitive(&mut core)
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    core
}

fn triangle() -> (Value, Vec<u8>) {
    let (mut doc, mut bytes) = unpack(TRIANGLE);
    // Optional compression plus complete valid ordinary base fallback.
    doc.as_object_mut().unwrap().remove("extensionsRequired");
    let indices: Vec<u8> = [0_u16, 1, 2]
        .into_iter()
        .flat_map(u16::to_le_bytes)
        .collect();
    let fallback = [floats(&BASE), floats(&[[0., 1., 0.]; 3]), indices];
    for (id, values) in fallback.iter().enumerate() {
        let at = view(&mut doc, &mut bytes, values);
        doc["accessors"][id]["bufferView"] = json!(at);
    }
    let tangent = accessor(&mut doc, &mut bytes, "VEC4", 3, &floats(&BASE_TANGENT));
    primitive(&mut doc)["attributes"]["TANGENT"] = json!(tangent);
    let position = accessor(&mut doc, &mut bytes, "VEC3", 3, &floats(&POSITION));
    doc["accessors"][position]["normalized"] = json!(false);
    doc["accessors"][position]["min"] = json!([-0.25, 0.125, -0.125]);
    doc["accessors"][position]["max"] = json!([0.125, 0.5, 0.25]);
    let normal = accessor(&mut doc, &mut bytes, "VEC3", 3, &floats(&NORMAL));
    let tangent_delta = accessor(&mut doc, &mut bytes, "VEC3", 3, &floats(&TANGENT));
    let sparse_index = view(&mut doc, &mut bytes, &[2]);
    let sparse_value = view(&mut doc, &mut bytes, &floats(&[SPARSE[2]]));
    let accessors = doc["accessors"].as_array_mut().unwrap();
    let sparse = accessors.len();
    accessors.push(json!({
        "componentType":5126,"count":3,"type":"VEC3",
        "min":[-0.125,0.0,0.0],"max":[0.0,0.25,0.125],
        "sparse":{"count":1,"indices":{"bufferView":sparse_index,"componentType":5121},
            "values":{"bufferView":sparse_value}}
    }));
    primitive(&mut doc)["targets"] = json!([
        {"POSITION":position,"NORMAL":normal,"TANGENT":tangent_delta},
        {"POSITION":sparse}
    ]);
    doc["meshes"][0]["extras"] = json!({"targetNames":["Lift Δ","Corner"]});
    doc["meshes"][0]["weights"] = json!([0.25, 0.5]);
    doc["nodes"][0]["weights"] = json!([0.75, 0.125]);
    let times = accessor(&mut doc, &mut bytes, "SCALAR", 2, &floats(&[[0.], [1.]]));
    doc["accessors"][times]["min"] = json!([0.]);
    doc["accessors"][times]["max"] = json!([1.]);
    let keys = accessor(
        &mut doc,
        &mut bytes,
        "SCALAR",
        4,
        &floats(&[[0.], [0.25], [1.], [0.75]]),
    );
    doc["animations"] = json!([{"name":"Swing", "samplers":[
        {"input":times,"output":keys,"interpolation":"LINEAR"}
    ],"channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]);
    (doc, bytes)
}

fn as_glb(mut doc: Value, mut bytes: Vec<u8>) -> Vec<u8> {
    doc["buffers"][0].as_object_mut().unwrap().remove("uri");
    let mut json = serde_json::to_vec(&doc).unwrap();
    json.resize(json.len().next_multiple_of(4), b' ');
    bytes.resize(bytes.len().next_multiple_of(4), 0);
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(
        u32::try_from(28 + json.len() + bytes.len())
            .unwrap()
            .to_le_bytes(),
    );
    out.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend(*b"JSON");
    out.extend(json);
    out.extend(u32::try_from(bytes.len()).unwrap().to_le_bytes());
    out.extend(*b"BIN\0");
    out.extend(bytes);
    out
}

fn assert_pose(p: &Primitive) {
    assert_eq!(p.mesh.indices(), &[0, 1, 2]);
    assert!(!p.flat_normals);
    assert_eq!(p.mesh.tangents().unwrap(), &BASE_TANGENT);
    let targets = p.mesh.morph_targets();
    assert_eq!(targets.len(), 2);
    assert_eq!(targets[0].name.as_deref(), Some("Lift Δ"));
    assert_eq!(targets[1].name.as_deref(), Some("Corner"));
    assert_eq!(targets[0].position_deltas, POSITION);
    assert_eq!(targets[0].normal_deltas, NORMAL);
    assert_eq!(targets[0].tangent_deltas, TANGENT);
    assert_eq!(targets[1].position_deltas, SPARSE);
    assert!(targets[1].normal_deltas.is_empty());
    assert!(targets[1].tangent_deltas.is_empty());
    for (i, v) in p.mesh.vertices().iter().enumerate() {
        assert_eq!(v.position.to_array(), BASE[i]);
        assert_eq!(v.normal.to_array(), [0., 1., 0.]);
        assert_eq!(
            p.morph_targets[0].positions.as_ref().unwrap()[i].to_array(),
            POSITION[i]
        );
        assert_eq!(
            p.morph_targets[0].normals.as_ref().unwrap()[i].to_array(),
            NORMAL[i]
        );
        assert_eq!(
            p.morph_targets[1].positions.as_ref().unwrap()[i].to_array(),
            SPARSE[i]
        );
    }
    assert!(p.morph_targets[1].normals.is_none());
    let baked = p.morphed(&[0.5, 0.5]).unwrap();
    assert!(baked.morph_targets().is_empty());
    for (i, vertex) in baked.vertices().iter().enumerate() {
        let mut expected = BASE[i];
        let mut tangent = BASE_TANGENT[i];
        for k in 0..3 {
            expected[k] += 0.5 * POSITION[i][k];
            expected[k] += 0.5 * SPARSE[i][k];
            tangent[k] += 0.5 * TANGENT[i][k];
        }
        assert_eq!(vertex.position.to_array(), expected);
        assert_eq!(baked.tangents().unwrap()[i], tangent);
        let n = [
            0.5 * NORMAL[i][0],
            1. + 0.5 * NORMAL[i][1],
            0.5 * NORMAL[i][2],
        ];
        let norm = n.iter().map(|v| v * v).sum::<f32>().sqrt();
        for (actual, expected) in vertex
            .normal
            .to_array()
            .into_iter()
            .zip(n.map(|v| v / norm))
        {
            assert!((actual - expected).abs() < 1e-6);
        }
    }
}

fn assert_animation(a: &Asset) {
    assert_eq!(a.meshes[0].weights, [0.25, 0.5]);
    assert_eq!(a.nodes[0].weights.as_deref(), Some(&[0.75, 0.125][..]));
    let anim = &a.animations[0];
    assert_eq!(anim.name, "Swing");
    assert_eq!(anim.duration, 1.);
    let channel = anim.morph_channels().next().unwrap();
    assert_eq!(channel.node, 0);
    assert_eq!(channel.target_count, 2);
    assert_eq!(channel.times, [0., 1.]);
    assert_eq!(channel.values, [0., 0.25, 1., 0.75]);
    assert_eq!(anim.weights(0, 0.5).unwrap().unwrap(), [0.5, 0.5]);
}

#[test]
fn ordinary_core_target_reference_retains_analytic_offsets_and_animation() {
    let (doc, bytes) = triangle();
    let asset = load(&ordinary(&doc), &bytes, Limits::default()).unwrap();
    assert_pose(&asset.meshes[0].primitives[0]);
    assert_animation(&asset);
}

#[test]
fn optional_draco_core_morph_matches_fallback_and_analytic_pose() {
    let (doc, bytes) = triangle();
    let asset = load(&doc, &bytes, Limits::default()).unwrap();
    assert_pose(&asset.meshes[0].primitives[0]);
    assert_animation(&asset);
    let core = load(&ordinary(&doc), &bytes, Limits::default()).unwrap();
    let a = &asset.meshes[0].primitives[0];
    let b = &core.meshes[0].primitives[0];
    assert_eq!(a.mesh.vertices(), b.mesh.vertices());
    assert_eq!(a.mesh.morph_targets(), b.mesh.morph_targets());
    assert_eq!(
        a.morphed(&[0.5, 0.5]).unwrap().vertices(),
        b.morphed(&[0.5, 0.5]).unwrap().vertices()
    );
}

#[test]
fn optional_draco_glb_embedded_core_targets_preserve_the_same_pose() {
    let (doc, bytes) = triangle();
    let asset = load_glb(&as_glb(doc, bytes)).unwrap();
    assert_pose(&asset.meshes[0].primitives[0]);
    assert_animation(&asset);
}

#[test]
fn compressed_only_base_with_ordinary_targets_or_feature_rejection() {
    let (mut doc, bytes) = triangle();
    doc["extensionsRequired"] = json!(["KHR_draco_mesh_compression"]);
    // Only the base streams are compressed. Ordinary morph accessors and
    // supplemental tangent and animation streams remain separately stored.
    for a in doc["accessors"].as_array_mut().unwrap().iter_mut().take(3) {
        a.as_object_mut().unwrap().remove("bufferView");
    }
    let asset = load(&doc, &bytes, Limits::default());
    #[cfg(feature = "draco")]
    {
        let asset = asset.unwrap();
        assert_pose(&asset.meshes[0].primitives[0]);
        assert_animation(&asset);
    }
    #[cfg(not(feature = "draco"))]
    assert_eq!(
        asset.unwrap_err(),
        AssetError::Unsupported("required extension KHR_draco_mesh_compression".into())
    );
}

#[test]
fn optional_draco_does_not_hide_bad_compressed_stream_with_valid_core_fallback() {
    let (doc, mut bytes) = triangle();
    // Destroy the compressed stream magic while keeping the complete
    // ordinary fallback and all target accessors untouched.
    bytes[0] ^= 0xff;
    assert_pose(
        &load(&ordinary(&doc), &bytes, Limits::default())
            .unwrap()
            .meshes[0]
            .primitives[0],
    );
    let result = load(&doc, &bytes, Limits::default());
    #[cfg(feature = "draco")]
    assert!(
        matches!(result, Err(AssetError::Decode(ref message)) if message.starts_with("Draco decode failed: ")),
        "{result:?}"
    );
    #[cfg(not(feature = "draco"))]
    assert_pose(&result.unwrap().meshes[0].primitives[0]);
}

#[test]
fn target_samples_and_animation_keep_the_exact_combined_budget() {
    let (mut doc, bytes) = triangle();
    // Two targets × three source vertices, plus 2 input and 4 output samples.
    let limit = |max_samples| Limits {
        max_samples,
        ..Limits::default()
    };
    load(&doc, &bytes, limit(12)).unwrap();
    assert_eq!(
        load(&doc, &bytes, limit(11)).unwrap_err(),
        AssetError::Limit("animation samples")
    );
    doc.as_object_mut().unwrap().remove("animations");
    assert!(load(&doc, &bytes, limit(6)).is_ok());
    assert_eq!(
        load(&doc, &bytes, limit(5)).unwrap_err(),
        AssetError::Limit("morph samples")
    );
}

#[test]
fn malformed_target_accessor_metadata_span_sparse_and_finite_values_are_rejected() {
    let (doc, bytes) = triangle();
    let p = &doc["meshes"][0]["primitives"][0];
    let id = p["targets"][0]["POSITION"].as_u64().unwrap() as usize;
    let v = doc["accessors"][id]["bufferView"].as_u64().unwrap() as usize;
    for (path, value, expected) in [
        (
            format!("/accessors/{id}/count"),
            json!(2),
            "accessor shape or count",
        ),
        (
            format!("/accessors/{id}/type"),
            json!("VEC2"),
            "accessor shape or count",
        ),
        (
            format!("/accessors/{id}/normalized"),
            json!(true),
            "invalid attribute component or normalization",
        ),
        (
            format!("/bufferViews/{v}/byteLength"),
            json!(32),
            "accessor outside bufferView",
        ),
    ] {
        let mut malformed = doc.clone();
        *malformed.pointer_mut(&path).unwrap() = value;
        assert_eq!(
            load(&malformed, &bytes, Limits::default()).unwrap_err(),
            AssetError::Invalid(expected),
            "{path}"
        );
    }
    let off = doc["bufferViews"][v]["byteOffset"].as_u64().unwrap() as usize;
    let mut bad = bytes.clone();
    bad[off..off + 4].copy_from_slice(&f32::NAN.to_le_bytes());
    assert_eq!(
        load(&doc, &bad, Limits::default()).unwrap_err(),
        AssetError::Invalid("non-finite accessor data")
    );
    let sparse = p["targets"][1]["POSITION"].as_u64().unwrap() as usize;
    let index_view = doc["accessors"][sparse]["sparse"]["indices"]["bufferView"]
        .as_u64()
        .unwrap() as usize;
    let index_offset = doc["bufferViews"][index_view]["byteOffset"]
        .as_u64()
        .unwrap() as usize;
    let mut bad = bytes.clone();
    bad[index_offset] = 3;
    assert_eq!(
        load(&doc, &bad, Limits::default()).unwrap_err(),
        AssetError::Invalid("sparse indices out of range or not strictly increasing")
    );
    let mut bad = doc.clone();
    primitive(&mut bad)["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("TANGENT");
    assert_eq!(
        load(&bad, &bytes, Limits::default()).unwrap_err(),
        AssetError::Invalid("morph tangent without base tangent")
    );
}

#[cfg(feature = "draco")]
#[test]
fn flat_quad_duplicates_target_offsets_in_decoded_index_order_and_budgets_expansion() {
    let original = load_glb(QUAD).unwrap();
    let source = &original.meshes[0].primitives[0];
    assert_eq!(
        (source.mesh.vertices().len(), source.mesh.indices().len()),
        (4, 6)
    );
    let (mut doc, mut bytes) = unpack(QUAD);
    doc.as_object_mut().unwrap().remove("extensionsRequired");
    let positions = source
        .mesh
        .vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect::<Vec<_>>();
    let index_bytes = source
        .mesh
        .indices()
        .iter()
        .flat_map(|&v| u16::try_from(v).unwrap().to_le_bytes())
        .collect::<Vec<_>>();
    for (id, data) in [(0, floats(&positions)), (2, index_bytes)] {
        let view = view(&mut doc, &mut bytes, &data);
        doc["accessors"][id]["bufferView"] = json!(view);
    }
    primitive(&mut doc)["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("NORMAL");
    primitive(&mut doc)["extensions"]["KHR_draco_mesh_compression"]["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("NORMAL");
    let tangents = [[1., 0., 0., -1.]; 4];
    let tangent = accessor(&mut doc, &mut bytes, "VEC4", 4, &floats(&tangents));
    primitive(&mut doc)["attributes"]["TANGENT"] = json!(tangent);
    let offsets = [
        [0., 0.125, 0.],
        [0.125, 0.25, 0.],
        [0.25, 0.5, -0.25],
        [-0.25, 0., 0.125],
    ];
    let delta = accessor(&mut doc, &mut bytes, "VEC3", 4, &floats(&offsets));
    doc["accessors"][delta]["min"] = json!([-0.25, 0., -0.25]);
    doc["accessors"][delta]["max"] = json!([0.25, 0.5, 0.125]);
    let tangent_delta = accessor(
        &mut doc,
        &mut bytes,
        "VEC3",
        4,
        &floats(&[[0., 0.25, 0.]; 4]),
    );
    primitive(&mut doc)["targets"] = json!([{"POSITION":delta,"TANGENT":tangent_delta}]);
    doc["meshes"][0]["extras"] = json!({"targetNames":["Flat"]});
    let limits = Limits {
        max_samples: 6,
        ..Limits::default()
    };
    let actual = load(&doc, &bytes, limits).unwrap();
    let core = load(&ordinary(&doc), &bytes, limits).unwrap();
    let p = &actual.meshes[0].primitives[0];
    let q = &core.meshes[0].primitives[0];
    assert!(p.flat_normals);
    assert!(p.mesh.tangents().is_none());
    assert_eq!(p.mesh.morph_targets()[0].name.as_deref(), Some("Flat"));
    assert!(p.mesh.morph_targets()[0].tangent_deltas.is_empty());
    assert_eq!(p.mesh.vertices(), q.mesh.vertices());
    assert_eq!(p.mesh.morph_targets(), q.mesh.morph_targets());
    let morphed = p.morphed(&[0.5]).unwrap();
    for (i, &j) in source.mesh.indices().iter().enumerate() {
        let j = j as usize;
        assert_eq!(p.mesh.indices()[i], i as u32);
        assert_eq!(p.mesh.vertices()[i].position.to_array(), positions[j]);
        assert_eq!(p.mesh.morph_targets()[0].position_deltas[i], offsets[j]);
        let expected = std::array::from_fn::<_, 3, _>(|k| positions[j][k] + 0.5 * offsets[j][k]);
        assert_eq!(morphed.vertices()[i].position.to_array(), expected);
    }
    let short = Limits {
        max_samples: 5,
        ..Limits::default()
    };
    assert_eq!(
        load(&doc, &bytes, short).unwrap_err(),
        AssetError::Limit("morph samples")
    );
    let view = doc["accessors"][tangent_delta]["bufferView"]
        .as_u64()
        .unwrap() as usize;
    let offset = doc["bufferViews"][view]["byteOffset"].as_u64().unwrap() as usize;
    bytes[offset..offset + 4].copy_from_slice(&f32::NAN.to_le_bytes());
    assert_eq!(
        load(&doc, &bytes, limits).unwrap_err(),
        AssetError::Invalid("non-finite accessor data")
    );
}
