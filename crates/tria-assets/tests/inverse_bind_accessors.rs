//! A glTF skin may address a prefix of its inverse-bind accessor.
use serde_json::{Value, json};
use tria_animation::Playback;
use tria_assets::{Asset, AssetError, Limits, load_gltf_with};
use tria_math::{Mat4, Vec3};

fn ribbon() -> (Value, Vec<u8>) {
    let source = include_bytes!("../fixtures/ribbon.glb");
    let len = u32::from_le_bytes(source[12..16].try_into().unwrap()) as usize;
    let mut doc: Value = serde_json::from_slice(&source[20..20 + len]).unwrap();
    doc["buffers"][0]["uri"] = json!("ribbon.bin");
    (doc, source[28 + len..].to_vec())
}

fn load(doc: &Value, bytes: &[u8], limits: Limits) -> Result<Asset, AssetError> {
    load_gltf_with(doc.to_string().as_bytes(), limits, |uri| {
        (uri == "ribbon.bin").then_some(bytes)
    })
}

fn matrices(doc: &Value, bytes: &[u8]) -> Vec<u8> {
    let index = doc["skins"][0]["inverseBindMatrices"].as_u64().unwrap() as usize;
    let view = doc["accessors"][index]["bufferView"].as_u64().unwrap() as usize;
    let start = doc["bufferViews"][view]["byteOffset"].as_u64().unwrap() as usize;
    let len = doc["bufferViews"][view]["byteLength"].as_u64().unwrap() as usize;
    bytes[start..start + len].to_vec()
}

fn view(doc: &mut Value, bytes: &mut Vec<u8>, data: &[u8]) -> usize {
    bytes.resize(bytes.len().next_multiple_of(4), 0);
    let all = doc["bufferViews"].as_array_mut().unwrap();
    let at = all.len();
    all.push(json!({"buffer":0,"byteOffset":bytes.len(),"byteLength":data.len()}));
    bytes.extend_from_slice(data);
    doc["buffers"][0]["byteLength"] = json!(bytes.len());
    at
}

fn bind_accessor(doc: &mut Value, accessor: Value) {
    let all = doc["accessors"].as_array_mut().unwrap();
    let id = all.len();
    all.push(accessor);
    doc["skins"][0]["inverseBindMatrices"] = json!(id);
}

fn padded() -> (Value, Vec<u8>) {
    let (mut doc, mut bytes) = ribbon();
    let mut data = matrices(&doc, &bytes);
    data.extend(Mat4::IDENTITY.elements.iter().flat_map(|v| v.to_le_bytes()));
    let at = view(&mut doc, &mut bytes, &data);
    bind_accessor(
        &mut doc,
        json!({"bufferView":at,"count":3,"componentType":5126,"type":"MAT4"}),
    );
    (doc, bytes)
}

fn posed(asset: &Asset, time: f32) -> Vec<Vec3> {
    let mut instance = asset.instantiate().unwrap();
    let anim = &asset.animations[0];
    anim.clip(&instance)
        .unwrap()
        .unwrap()
        .apply(&mut instance.scene, time, Playback::Once)
        .unwrap();
    let skin = asset.skins[0].bind(&instance).unwrap();
    let p = &asset.meshes[0].primitives[0];
    let morphed = p.morphed(&anim.weights(1, time).unwrap().unwrap()).unwrap();
    let deformed = skin
        .deform(
            &instance.scene,
            instance.nodes[1].unwrap(),
            &morphed,
            p.influences.as_ref().unwrap(),
        )
        .unwrap();
    deformed.vertices().iter().map(|v| v.position).collect()
}

#[test]
fn longer_dense_accessor_retains_joint_prefix_and_same_animation() {
    let (doc, bytes) = ribbon();
    let original = load(&doc, &bytes, Limits::default()).unwrap();
    let (doc, bytes) = padded();
    let imported = load(&doc, &bytes, Limits::default()).unwrap();
    assert_eq!(imported.skins[0].joints, original.skins[0].joints);
    assert_eq!(imported.skins[0].inverse_bind_matrices.len(), 2);
    assert_eq!(
        imported.skins[0].inverse_bind_matrices,
        original.skins[0].inverse_bind_matrices
    );
    for time in [0., 0.25, 0.5, 0.75, 1.] {
        assert_eq!(posed(&original, time), posed(&imported, time));
    }
}

#[test]
fn shared_accessor_resolves_each_prefix_and_absent_binds_still_use_identity() {
    let (mut doc, bytes) = padded();
    let id = doc["skins"][0]["inverseBindMatrices"].clone();
    doc["skins"]
        .as_array_mut()
        .unwrap()
        .push(json!({"joints":[2],"skeleton":2,"inverseBindMatrices":id}));
    doc["skins"]
        .as_array_mut()
        .unwrap()
        .push(json!({"joints":[2,3],"skeleton":2}));
    let asset = load(&doc, &bytes, Limits::default()).unwrap();
    assert_eq!(asset.skins[0].inverse_bind_matrices.len(), 2);
    assert_eq!(
        asset.skins[1].inverse_bind_matrices,
        asset.skins[0].inverse_bind_matrices[..1]
    );
    assert_eq!(
        asset.skins[2].inverse_bind_matrices,
        vec![Mat4::IDENTITY; 2]
    );
}

#[test]
fn declared_count_charged_to_cumulative_sample_budget() {
    // Six morph vertices + (two input and two output samples) * two
    // animation channels + three declared inverse bind matrices = 17.
    let (doc, bytes) = padded();
    let limits = |n| Limits {
        max_samples: n,
        ..Limits::default()
    };
    assert!(load(&doc, &bytes, limits(17)).is_ok());
    assert!(matches!(
        load(&doc, &bytes, limits(16)),
        Err(AssetError::Limit(_))
    ));
    assert!(matches!(
        load(&doc, &bytes, limits(8)),
        Err(AssetError::Limit("joint matrices"))
    ));

    // A declared zero-filled suffix cannot bypass the sample budget.
    let (mut doc, bytes) = ribbon();
    bind_accessor(
        &mut doc,
        json!({"count":3_000_001,"componentType":5126,"type":"MAT4"}),
    );
    assert!(matches!(
        load(&doc, &bytes, Limits::default()),
        Err(AssetError::Limit("joint matrices"))
    ));
}

#[test]
fn short_truncated_or_nonfinite_dense_accessors_still_fail() {
    let (mut doc, mut bytes) = ribbon();
    let data = matrices(&doc, &bytes);
    let at = view(&mut doc, &mut bytes, &data[..64]);
    bind_accessor(
        &mut doc,
        json!({"bufferView":at,"count":1,"componentType":5126,"type":"MAT4"}),
    );
    assert!(matches!(
        load(&doc, &bytes, Limits::default()),
        Err(AssetError::Invalid("inverse bind matrix count"))
    ));

    let (mut doc, bytes) = padded();
    let at = doc["bufferViews"].as_array().unwrap().len() - 1;
    doc["bufferViews"][at]["byteLength"] = json!(128);
    assert!(matches!(
        load(&doc, &bytes, Limits::default()),
        Err(AssetError::Invalid("accessor outside bufferView"))
    ));

    let (doc, mut bytes) = padded();
    let len = bytes.len();
    bytes[len - 4..].copy_from_slice(&f32::NAN.to_le_bytes());
    assert!(matches!(
        load(&doc, &bytes, Limits::default()),
        Err(AssetError::Invalid("non-finite accessor data"))
    ));
}

fn sparse(indices: &[u8]) -> (Value, Vec<u8>) {
    let (mut doc, mut bytes) = ribbon();
    let mut data = matrices(&doc, &bytes);
    data.extend(Mat4::IDENTITY.elements.iter().flat_map(|v| v.to_le_bytes()));
    let iv = view(&mut doc, &mut bytes, indices);
    let vv = view(&mut doc, &mut bytes, &data);
    bind_accessor(
        &mut doc,
        json!({"count":3,"componentType":5126,"type":"MAT4",
            "sparse":{"count":3,"indices":{"bufferView":iv,"componentType":5121},
                "values":{"bufferView":vv}}}),
    );
    (doc, bytes)
}

#[test]
fn sparse_suffix_is_valid_but_all_indices_and_values_are_checked() {
    let (doc, bytes) = ribbon();
    let original = load(&doc, &bytes, Limits::default()).unwrap();
    let (doc, bytes) = sparse(&[0, 1, 2]);
    let imported = load(&doc, &bytes, Limits::default()).unwrap();
    assert_eq!(
        imported.skins[0].inverse_bind_matrices,
        original.skins[0].inverse_bind_matrices
    );
    assert_eq!(posed(&original, 0.5), posed(&imported, 0.5));
    for indices in [[0, 1, 3], [0, 1, 1], [0, 2, 1]] {
        let (doc, bytes) = sparse(&indices);
        assert!(matches!(
            load(&doc, &bytes, Limits::default()),
            Err(AssetError::Invalid(
                "sparse indices out of range or not strictly increasing"
            ))
        ));
    }
    let (mut doc, bytes) = sparse(&[0, 1, 2]);
    let at = doc["bufferViews"].as_array().unwrap().len() - 1;
    doc["bufferViews"][at]["byteLength"] = json!(128);
    assert!(matches!(
        load(&doc, &bytes, Limits::default()),
        Err(AssetError::Invalid("accessor outside bufferView"))
    ));
}
