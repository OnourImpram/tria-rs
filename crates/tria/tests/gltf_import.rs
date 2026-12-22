//! JSON glTF through the facade: embedded, external and missing resources.
#![cfg(feature = "assets")]

use tria::{
    ImportError, Imported,
    assets::{AssetError, Limits},
};

/// One textured triangle. `buffer` and `image` are the URIs of its two resources.
fn model(buffer: &str, image: &str) -> String {
    format!(
        r#"{{"asset":{{"version":"2.0"}},"buffers":[{{"uri":"{buffer}","byteLength":36}}],
        "bufferViews":[{{"buffer":0,"byteLength":36}}],"accessors":[{{"bufferView":0,
        "componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}}],
        "images":[{{"uri":"{image}"}}],"textures":[{{"source":0}}],
        "materials":[{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":0}}}}}}],
        "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0}},"material":0}}]}}],
        "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#
    )
}

fn corners() -> Vec<u8> {
    let corners = [0.0_f32, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0];
    corners.iter().flat_map(|v| v.to_le_bytes()).collect()
}

fn picture() -> Vec<u8> {
    tria::render::encode_png(1, 1, &[10, 20, 30, 255]).unwrap()
}

#[test]
fn external_resources_come_from_the_callback() {
    let mut asked = Vec::new();
    let text = model("shape%20one.bin", "skin.png");
    let back = Imported::gltf(&text, |uri| {
        asked.push(uri.to_owned());
        match uri {
            "shape%20one.bin" => Some(corners()),
            "skin.png" => Some(picture()),
            _ => None,
        }
    })
    .unwrap();
    assert_eq!(asked, ["shape%20one.bin", "skin.png"]);
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let material = back.stage.materials.get(binding.material).unwrap();
    let pixel = material.texture.as_ref().unwrap().rgba();
    assert_eq!(pixel, [10, 20, 30, 255]);
}

#[test]
fn data_uris_never_reach_the_callback() {
    // Nine floats: 0 0 0, 1 0 0, 0 1 0.
    let buffer = "data:application/octet-stream;base64,\
                  AAAAAAAAAAAAAAAAAACAPwAAAAAAAAAAAAAAAAAAgD8AAAAA";
    let mut asked = Vec::new();
    let back = Imported::gltf(&model(buffer, "skin.png"), |uri| {
        asked.push(uri.to_owned());
        Some(picture())
    })
    .unwrap();
    assert_eq!(asked, ["skin.png"]);
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let mesh = back.stage.meshes.get(binding.mesh).unwrap();
    assert_eq!(mesh.vertices()[1].position, tria::math::Vec3::X);
}

#[test]
fn a_refused_resource_is_named_and_a_large_one_is_bounded() {
    let text = model("shape.bin", "../../skin.png");
    let error = Imported::gltf(&text, |uri| (uri == "shape.bin").then(corners));
    let Err(ImportError::Asset(AssetError::MissingResource(uri))) = error else {
        panic!("the image was not reported");
    };
    assert_eq!(uri, "../../skin.png");

    // The document asks for 36 bytes, but the callback hands over far more.
    let limits = Limits {
        max_buffer_bytes: 1000,
        ..Default::default()
    };
    let error = Imported::gltf_with_limits(&text, limits, 1 << 20, |_| Some(vec![0; 5000]));
    assert!(matches!(
        error,
        Err(ImportError::Asset(AssetError::Limit(_)))
    ));
}

/// A square with two UV sets, the second twice as large, and stripes on the maps in `slots`,
/// each with the set it reads.
fn striped(slots: &[(&str, usize)]) -> Imported {
    let corners = [[-1.0_f32, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]];
    let mut buffer: Vec<f32> = corners.iter().flat_map(|[x, y]| [*x, *y, 0.0]).collect();
    for size in [1.0, 2.0] {
        buffer.extend(corners.iter().flat_map(|[x, y]| [x * size, y * size]));
    }
    let maps = |names: [&str; 2]| {
        let used = slots.iter().filter(|(name, _)| names.contains(name));
        used.map(|(name, set)| format!(r#","{name}":{{"index":0,"texCoord":{set}}}"#))
            .collect::<String>()
    };
    let inner = maps(["baseColorTexture", "metallicRoughnessTexture"]);
    let outer = maps(["occlusionTexture", "emissiveTexture"]);
    let text = format!(
        r#"{{"asset":{{"version":"2.0"}},"buffers":[{{"uri":"b","byteLength":112}}],
        "bufferViews":[{{"buffer":0,"byteLength":48}},{{"buffer":0,"byteOffset":48,
        "byteLength":32}},{{"buffer":0,"byteOffset":80,"byteLength":32}}],
        "accessors":[{{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3",
        "min":[-1,-1,0],"max":[1,1,0]}},{{"bufferView":1,"componentType":5126,"count":4,
        "type":"VEC2"}},{{"bufferView":2,"componentType":5126,"count":4,"type":"VEC2"}}],
        "images":[{{"uri":"p"}}],"textures":[{{"source":0}}],"materials":[{{"name":"wall",
        "emissiveFactor":[1,1,1],"pbrMetallicRoughness":{{"metallicFactor":0{inner}}}{outer}}}],
        "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"TEXCOORD_0":1,"TEXCOORD_1":2}},
        "mode":6,"material":0}}]}}],
        "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0}}"#
    );
    let stripes = [255, 0, 0, 255, 0, 255, 0, 255];
    let image = tria::render::encode_png(2, 1, &stripes).unwrap();
    Imported::gltf(&text, |uri| {
        Some(match uri {
            "b" => buffer.iter().flat_map(|v| v.to_le_bytes()).collect(),
            _ => image.clone(),
        })
    })
    .unwrap()
}

#[test]
fn a_map_never_reads_the_wrong_uv_set() {
    // All maps on the second set.
    let back = striped(&[("baseColorTexture", 1), ("occlusionTexture", 1)]);
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let mesh = back.stage.meshes.get(binding.mesh).unwrap();
    assert_eq!(mesh.vertices()[1].uv, [2.0, -2.0]);
    assert!(back.warnings.is_empty(), "{:?}", back.warnings);

    // The first map decides, also without a base color.
    let back = striped(&[("emissiveTexture", 1)]);
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let mesh = back.stage.meshes.get(binding.mesh).unwrap();
    assert_eq!(mesh.vertices()[1].uv, [2.0, -2.0]);
    assert!(back.warnings.is_empty(), "{:?}", back.warnings);

    // Two sets in one material are more than the renderers can do.
    let slots = [
        ("baseColorTexture", 0),
        ("metallicRoughnessTexture", 0),
        ("occlusionTexture", 1),
        ("emissiveTexture", 1),
    ];
    let back = striped(&slots);
    let binding = back.stage.node_bindings(back.nodes[0].unwrap())[0];
    let material = back.stage.materials.get(binding.material).unwrap();
    assert!(material.texture.is_some() && material.metallic_roughness_texture.is_some());
    assert!(material.occlusion_texture.is_none() && material.emissive_texture.is_none());
    assert_eq!(material.emissive, [0.0; 3]);
    assert_eq!(back.warnings.len(), 2);
    assert_eq!(
        back.warnings[0],
        "material 0 (\"wall\"): the occlusion texture is ignored, it uses UV set 1 and the other \
         textures use set 0. A material can use one set"
    );
}
