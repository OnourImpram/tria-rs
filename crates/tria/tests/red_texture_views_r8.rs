//! R8 memory witness: same encoded image, different glTF sampler views.
#![cfg(feature = "assets")]
use std::collections::HashSet;
use tria::{
    assets::{Limits, load_gltf_with},
    prelude::*,
    render::encode_png,
};

#[test]
fn independent_gltf_sampler_views_share_immutable_decoded_texels() {
    // Three independent wrapping views over the same small PNG.
    let png = encode_png(
        2,
        2,
        &[
            255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 240, 200, 100, 255,
        ],
    )
    .unwrap();
    let geo: Vec<_> = [
        0.0f32, 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    let doc = r#"{"asset":{"version":"2.0"},"nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"buffers":[{"uri":"geo","byteLength":60}],"bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC2"}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"TEXCOORD_0":1},"material":0},{"attributes":{"POSITION":0,"TEXCOORD_0":1},"material":1},{"attributes":{"POSITION":0,"TEXCOORD_0":1},"material":2}]}],"materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0}}},{"pbrMetallicRoughness":{"baseColorTexture":{"index":1}}},{"pbrMetallicRoughness":{"baseColorTexture":{"index":2}}}],"images":[{"uri":"atlas"}],"textures":[{"source":0,"sampler":0},{"source":0,"sampler":1},{"source":0,"sampler":2}],"samplers":[{"wrapS":10497,"wrapT":10497},{"wrapS":33071,"wrapT":33071},{"wrapS":33648,"wrapT":33648}]}"#;
    let asset = load_gltf_with(doc.as_bytes(), Limits::default(), |u| match u {
        "geo" => Some(geo.as_slice()),
        "atlas" => Some(png.as_slice()),
        _ => None,
    })
    .unwrap();
    let model = Imported::from_asset(&asset).unwrap();
    let views: Vec<_> = model.stage.node_bindings(model.nodes[0].unwrap())[0..3]
        .iter()
        .map(|binding| {
            model
                .stage
                .materials
                .get(binding.material)
                .unwrap()
                .texture
                .as_ref()
                .unwrap()
        })
        .collect();
    assert_eq!(
        views.iter().map(|t| t.address_modes()).collect::<Vec<_>>(),
        vec![
            [AddressMode::Repeat; 2],
            [AddressMode::ClampToEdge; 2],
            [AddressMode::MirrorRepeat; 2]
        ]
    );
    assert_ne!(
        views[0].sample([1.25, -0.25]),
        views[1].sample([1.25, -0.25])
    );
    assert!(views.iter().all(|t| t.rgba() == views[0].rgba()));
    let pointers = views
        .iter()
        .map(|t| t.rgba().as_ptr())
        .collect::<HashSet<_>>();
    eprintln!(
        "same-image independent wrapping views={} distinct texel allocations={}",
        views.len(),
        pointers.len()
    );
    assert_eq!(pointers.len(), 1);
}

fn policy_fixture(pixels: &[u8], order: &[usize]) -> (String, Vec<u8>, Vec<u8>) {
    let png = encode_png(2, 2, pixels).unwrap();
    let geo: Vec<_> = [
        0.0f32, 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    let primitives = order
        .iter()
        .map(|i| format!(r#"{{"attributes":{{"POSITION":0,"TEXCOORD_0":1}},"material":{i}}}"#))
        .collect::<Vec<_>>()
        .join(",");
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"buffers":[{{"uri":"geo","byteLength":60}}],"bufferViews":[{{"buffer":0,"byteLength":36}},{{"buffer":0,"byteOffset":36,"byteLength":24}}],"accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}},{{"bufferView":1,"componentType":5126,"count":3,"type":"VEC2"}}],"meshes":[{{"primitives":[{primitives}]}}],"materials":[{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":0}}}}}},{{"alphaMode":"BLEND","pbrMetallicRoughness":{{"baseColorTexture":{{"index":1}}}}}},{{"normalTexture":{{"index":2}}}},{{"pbrMetallicRoughness":{{"baseColorTexture":{{"index":3}}}}}},{{"emissiveTexture":{{"index":4}},"emissiveFactor":[1,1,1]}}],"images":[{{"uri":"atlas"}}],"textures":[{{"source":0,"sampler":0}},{{"source":0,"sampler":1}},{{"source":0,"sampler":2}},{{"source":0,"sampler":3}},{{"source":0,"sampler":4}}],"samplers":[{{"wrapS":10497,"wrapT":10497}},{{"wrapS":33071,"wrapT":33071}},{{"wrapS":33648,"wrapT":33648}},{{"wrapS":33648,"wrapT":33071}},{{"wrapS":10497,"wrapT":33071}}]}}"#
    );
    (doc, geo, png)
}
const VARIED_ALPHA: [u8; 16] = [
    128, 64, 32, 64, 240, 200, 100, 0, 5, 60, 170, 128, 17, 34, 51, 255,
];

fn check_policies(pixels: &[u8], order: &[usize], varying: bool) {
    use std::sync::Arc;
    let (doc, geo, png) = policy_fixture(pixels, order);
    let model = Imported::gltf_with_limits(&doc, Limits::default(), 5 * 16, |u| match u {
        "geo" => Some(geo.clone()),
        "atlas" => Some(png.clone()),
        _ => None,
    })
    .unwrap();
    let bindings = model.stage.node_bindings(model.nodes[0].unwrap());
    let mut views = Vec::new();
    for (i, binding) in bindings.iter().enumerate() {
        let mat = model.stage.materials.get(binding.material).unwrap();
        let tex = match order[i] {
            2 => mat.normal_texture.as_ref().unwrap(),
            4 => mat.emissive_texture.as_ref().unwrap(),
            _ => mat.texture.as_ref().unwrap(),
        };
        views.push((*tex).clone());
    }
    let by_id = |id| &views[order.iter().position(|&i| i == id).unwrap()];
    let raw = by_id(1);
    let opaque = by_id(0);
    let normal = by_id(2);
    let other_opaque = by_id(3);
    let emissive = by_id(4);
    assert!(Arc::ptr_eq(
        opaque,
        &views[order.iter().rposition(|&i| i == 0).unwrap()]
    ));
    assert_eq!(raw.rgba(), pixels);
    assert_eq!(normal.rgba(), pixels);
    assert_eq!(emissive.rgba(), pixels);
    let mut expected = pixels.to_vec();
    for a in expected[3..].iter_mut().step_by(4) {
        *a = 255;
    }
    assert_eq!(opaque.rgba(), expected);
    assert_eq!(other_opaque.rgba(), expected);
    assert_eq!(raw.rgba().as_ptr(), normal.rgba().as_ptr());
    assert_eq!(raw.rgba().as_ptr(), emissive.rgba().as_ptr());
    assert_eq!(opaque.rgba().as_ptr(), other_opaque.rgba().as_ptr());
    assert_eq!(raw.rgba().as_ptr() != opaque.rgba().as_ptr(), varying);
    assert_eq!(normal.color_space(), ColorSpace::Linear);
    assert_eq!(raw.color_space(), ColorSpace::Srgb);
    assert!(normal.sample([0.25, 0.25])[0] > raw.sample([0.25, 0.25])[0]);
    assert!((raw.sample([0.25, 0.25])[3] - pixels[3] as f32 / 255.).abs() < 1e-5);
    assert_eq!(opaque.sample([0.25, 0.25])[3], 1.);
    assert_eq!(normal.address_modes(), [AddressMode::MirrorRepeat; 2]);
    assert_eq!(raw.address_modes(), [AddressMode::ClampToEdge; 2]);
    // A sixth attachment repeats material #0 and costs nothing extra, but the
    // five distinct logical views still charge 80 bytes even with 16/32 unique.
    let pointers = views
        .iter()
        .map(|t| t.rgba().as_ptr())
        .collect::<HashSet<_>>();
    assert_eq!(pointers.len(), if varying { 2 } else { 1 });
    assert!(matches!(
        Imported::gltf_with_limits(&doc, Limits::default(), 79, |u| match u {
            "geo" => Some(geo.clone()),
            "atlas" => Some(png.clone()),
            _ => None,
        }),
        Err(tria::ImportError::Asset(tria::assets::AssetError::Limit(
            "decoded stage textures"
        )))
    ));
}

#[test]
fn alpha_policies_and_color_spaces_share_only_equivalent_bytes_in_either_order() {
    for order in [[0, 1, 2, 3, 4, 0], [1, 2, 0, 3, 4, 0]] {
        check_policies(&VARIED_ALPHA, &order, true);
    }
}
#[test]
fn fully_opaque_source_aliases_both_alpha_policies_without_color_or_wrap_coupling() {
    let mut pixels = VARIED_ALPHA;
    for alpha in pixels[3..].iter_mut().step_by(4) {
        *alpha = 255;
    }
    for order in [[0, 1, 2, 3, 4, 0], [1, 2, 0, 3, 4, 0]] {
        check_policies(&pixels, &order, false);
    }
}

#[test]
fn source_image_reuse_never_converts_a_missing_or_overlimit_image_into_success() {
    let (doc, geo, png) = policy_fixture(&VARIED_ALPHA, &[0, 1, 2, 3, 4, 0]);
    let missing = Imported::gltf_with_limits(&doc, Limits::default(), 80, |u| {
        (u == "geo").then(|| geo.clone())
    });
    assert!(
        matches!(missing,Err(tria::ImportError::Asset(tria::assets::AssetError::MissingResource(ref uri))) if uri=="atlas")
    );
    for limits in [
        Limits {
            max_image_dimension: 1,
            ..Limits::default()
        },
        Limits {
            max_image_pixels: 3,
            ..Limits::default()
        },
    ] {
        assert!(matches!(
            Imported::gltf_with_limits(&doc, limits, 80, |u| match u {
                "geo" => Some(geo.clone()),
                "atlas" => Some(png.clone()),
                _ => None,
            }),
            Err(tria::ImportError::Asset(tria::assets::AssetError::Limit(_)))
        ));
    }
}
