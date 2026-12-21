//! glTF animation timing and source-to-instance binding.
use serde_json::{Value, json};
use tria_animation::Playback;
use tria_assets::{Asset, AssetError, Limits, load_gltf_with};
use tria_math::Vec3;

// Use the ribbon's exact source as a base, then vary the metadata or key buffer.
fn ribbon() -> (Value, Vec<u8>) {
    let source = include_bytes!("../fixtures/ribbon.glb");
    let len = u32::from_le_bytes(source[12..16].try_into().unwrap()) as usize;
    let mut doc: Value = serde_json::from_slice(&source[20..20 + len]).unwrap();
    doc["buffers"][0]["uri"] = json!("ribbon.bin");
    (doc, source[28 + len..].to_vec())
}

fn load(doc: &Value, bytes: &[u8]) -> Result<Asset, AssetError> {
    load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |uri| {
        (uri == "ribbon.bin").then_some(bytes)
    })
}

fn floats(doc: &mut Value, bytes: &mut Vec<u8>, values: &[f32]) -> usize {
    let n = doc["bufferViews"].as_array().unwrap().len();
    let view =
        json!({"buffer":0,"byteOffset":bytes.len(),"byteLength":values.len()*4,"byteStride":4});
    doc["bufferViews"].as_array_mut().unwrap().push(view);
    let id = doc["accessors"].as_array().unwrap().len();
    doc["accessors"]
        .as_array_mut()
        .unwrap()
        .push(json!({"bufferView":n,"count":values.len(),"componentType":5126,"type":"SCALAR"}));
    bytes.extend(values.iter().flat_map(|x| x.to_le_bytes()));
    doc["buffers"][0]["byteLength"] = json!(bytes.len());
    id
}

#[test]
fn longer_cubic_morph_controls_clip_duration_and_repeat_time() {
    let (mut doc, mut bytes) = ribbon();
    let time = floats(&mut doc, &mut bytes, &[0., 2.]);
    let weight = floats(&mut doc, &mut bytes, &[0., 0., 1., 0., 1., 0.]);
    doc["animations"][0]["samplers"][1] =
        json!({"input":time,"output":weight,"interpolation":"CUBICSPLINE"});
    let asset = load(&doc, &bytes).unwrap();
    let mut instance = asset.instantiate().unwrap();
    let anim = &asset.animations[0];
    let clip = anim.clip(&instance).unwrap().unwrap();
    assert_eq!(clip.duration(), 2.);
    // Hermite at s=.5, dt=2. Start outgoing tangent is +1 unit per second.
    assert_eq!(anim.weights(1, 1.).unwrap(), Some(vec![0.75]));
    assert_eq!(
        anim.weights_at(1, 3., Playback::Repeat).unwrap(),
        Some(vec![0.75])
    );
    assert_eq!(
        anim.weights_at(1, 3., Playback::PingPong).unwrap(),
        Some(vec![0.75])
    );
    assert_eq!(anim.weights(1, -1.).unwrap(), Some(vec![0.]));
    assert_eq!(anim.weights(1, 4.).unwrap(), Some(vec![1.]));
    clip.apply(&mut instance.scene, 1.5, Playback::Repeat)
        .unwrap();
    assert_eq!(
        instance
            .scene
            .node(instance.nodes[3].unwrap())
            .unwrap()
            .transform()
            .translation(),
        Vec3::Y
    );
}

#[test]
fn step_only_morph_has_no_spurious_transform_tracks() {
    let (mut doc, bytes) = ribbon();
    doc["animations"][0]["samplers"][1]["interpolation"] = json!("STEP");
    doc["animations"][0]["channels"]
        .as_array_mut()
        .unwrap()
        .remove(0);
    let asset = load(&doc, &bytes).unwrap();
    let anim = &asset.animations[0];
    assert!(anim.clip(&asset.instantiate().unwrap()).unwrap().is_none());
    assert_eq!(anim.weights(1, 0.99).unwrap(), Some(vec![0.]));
    assert_eq!(anim.weights(1, 1.).unwrap(), Some(vec![1.]));
    assert_eq!(anim.weights(2, 1.).unwrap(), None);
}

#[test]
fn shared_timestamps_are_valid_across_tracks_but_not_within_a_track() {
    let (mut doc, mut bytes) = ribbon();
    let time = floats(&mut doc, &mut bytes, &[0.05, 0.05]);
    doc["animations"][0]["samplers"][0]["input"] = json!(time);
    assert!(matches!(
        load(&doc, &bytes),
        Err(AssetError::Invalid("animation key times"))
    ));
}

#[test]
fn joint_references_key_lengths_and_skin_bindings_are_checked() {
    for (path, value) in [
        ("/skins/0/joints", json!([2, 2])),
        ("/nodes/1/skin", json!(999)),
        ("/nodes/1/mesh", json!(999)),
        (
            "/animations/0/samplers/1/interpolation",
            json!("CUBICSPLINE"),
        ),
        ("/animations/0/channels/1/target/node", json!(99)),
        ("/animations/0/channels/1/target/path", json!("unexpected")),
    ] {
        let (mut doc, bytes) = ribbon();
        *doc.pointer_mut(path).unwrap() = value;
        assert!(load(&doc, &bytes).is_err(), "{path}");
    }
    let (doc, bytes) = ribbon();
    let asset = load(&doc, &bytes).unwrap();
    assert!(asset.skins[0].bind_nodes(&[]).is_err());
    let limits = Limits {
        max_samples: 1,
        ..Default::default()
    };
    assert!(matches!(
        load_gltf_with(doc.to_string().as_bytes(), limits, |_| Some(&bytes)),
        Err(AssetError::Limit(_))
    ));
}
