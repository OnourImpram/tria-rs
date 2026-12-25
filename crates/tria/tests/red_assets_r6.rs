//! R6 image-limit audit witnesses. All image/mesh data are synthetic and tiny.
#![cfg(feature = "assets")]
use std::sync::Arc;
use tria::{
    assets::{AssetError, Limits},
    export::GlbExport,
    prelude::*,
};

fn tiny_textured_glb() -> Vec<u8> {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::plane(1., 1.).unwrap());
    let texture = Arc::new(Texture::new(4, 4, vec![255; 4 * 4 * 4]).unwrap());
    let material = stage.materials.insert(Material {
        texture: Some(texture),
        ..Material::default()
    });
    let node = stage
        .scene
        .add_root(Node::new("synthetic textured plane"))
        .unwrap();
    stage.attach(node, mesh, material).unwrap();
    let other = stage
        .scene
        .add_root(Node::new("same image second draw"))
        .unwrap();
    stage.attach(other, mesh, material).unwrap();
    GlbExport::new(&stage).to_bytes().unwrap()
}

#[test]
fn explicit_glb_image_limits_reach_stage_decoder() {
    let bytes = tiny_textured_glb();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    let mut bypasses = 0;
    for limits in [
        Limits {
            max_image_dimension: 2,
            ..Limits::default()
        },
        Limits {
            max_image_pixels: 8,
            ..Limits::default()
        },
    ] {
        assert!(matches!(
            asset.decode_texture_with_limits(0, limits),
            Err(AssetError::Limit(_))
        ));
        let model = Imported::glb_with_limits(&bytes, limits, 1024);
        if let Ok(model) = &model {
            let binding = model.stage.node_bindings(model.nodes[0].unwrap())[0];
            let m = model.stage.materials.get(binding.material).unwrap();
            let t = m.texture.as_ref().unwrap();
            eprintln!(
                "GLB limit bypass: requested dimension={} pixels={}, actual={}x{}",
                limits.max_image_dimension,
                limits.max_image_pixels,
                t.width(),
                t.height()
            );
        }
        bypasses += usize::from(!matches!(
            model,
            Err(tria::ImportError::Asset(AssetError::Limit(_)))
        ));
    }
    assert_eq!(
        bypasses, 0,
        "caller-provided image dimensions/pixel limits must be enforced"
    );
}

fn tiny_textured_gltf() -> (&'static str, Vec<u8>) {
    let doc = r#"{"asset":{"version":"2.0"},"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"TEXCOORD_0":1},"material":0}]}],"buffers":[{"uri":"geo.bin","byteLength":60}],"bufferViews":[{"buffer":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"type":"VEC3","count":3,"min":[0,0,0],"max":[1,1,0]},{"bufferView":1,"componentType":5126,"type":"VEC2","count":3}],"materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0}}}],"images":[{"uri":"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAD0lEQVR4nGP4jwQYiOMAANuQL9FuRbCyAAAAAElFTkSuQmCC"}],"textures":[{"source":0}]}"#;
    let data: Vec<_> = [
        0.0f32, 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    (doc, data)
}

#[test]
fn explicit_gltf_image_limits_reach_stage_decoder() {
    let (doc, data) = tiny_textured_gltf();
    let asset =
        tria::assets::load_gltf_with(doc.as_bytes(), Limits::default(), |_| Some(&data)).unwrap();
    let mut bypasses = 0;
    for limits in [
        Limits {
            max_image_dimension: 2,
            ..Limits::default()
        },
        Limits {
            max_image_pixels: 8,
            ..Limits::default()
        },
    ] {
        assert!(matches!(
            asset.decode_texture_with_limits(0, limits),
            Err(AssetError::Limit(_))
        ));
        let model = Imported::gltf_with_limits(doc, limits, 1024, |_| Some(data.clone()));
        if let Ok(model) = &model {
            let binding = model.stage.node_bindings(model.nodes[0].unwrap())[0];
            let m = model.stage.materials.get(binding.material).unwrap();
            let t = m.texture.as_ref().unwrap();
            eprintln!(
                "glTF limit bypass: requested dimension={} pixels={}, actual={}x{}",
                limits.max_image_dimension,
                limits.max_image_pixels,
                t.width(),
                t.height()
            );
        }
        bypasses += usize::from(!matches!(
            model,
            Err(tria::ImportError::Asset(AssetError::Limit(_)))
        ));
    }
    assert_eq!(
        bypasses, 0,
        "caller-provided image dimensions/pixel limits must be enforced"
    );
}

#[test]
fn explicit_image_limits_accept_exact_cap_and_preserve_stage_byte_deduplication() {
    let limits = Limits {
        max_image_dimension: 4,
        max_image_pixels: 16,
        ..Limits::default()
    };
    let bytes = tiny_textured_glb();
    // Two draws borrow the same decoded texture. A single 64-byte RGBA8
    // allocation fits exactly; lowering just the aggregate byte cap rejects.
    let model = Imported::glb_with_limits(&bytes, limits, 64).unwrap();
    let first = model.stage.node_bindings(model.nodes[0].unwrap())[0];
    let second = model.stage.node_bindings(model.nodes[1].unwrap())[0];
    let a = model
        .stage
        .materials
        .get(first.material)
        .unwrap()
        .texture
        .as_ref()
        .unwrap();
    let b = model
        .stage
        .materials
        .get(second.material)
        .unwrap()
        .texture
        .as_ref()
        .unwrap();
    assert!(Arc::ptr_eq(a, b));
    assert_eq!((a.width(), a.height(), a.rgba().len()), (4, 4, 64));
    assert!(matches!(
        Imported::glb_with_limits(&bytes, limits, 63),
        Err(tria::ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    let (doc, data) = tiny_textured_gltf();
    assert!(Imported::gltf_with_limits(doc, limits, 64, |_| Some(data.clone())).is_ok());
    assert!(matches!(
        Imported::gltf_with_limits(doc, limits, 63, |_| Some(data.clone())),
        Err(tria::ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
}

#[test]
fn malformed_image_is_an_error_even_inside_an_accepted_container() {
    let limits = Limits {
        max_image_dimension: 4,
        max_image_pixels: 16,
        ..Limits::default()
    };
    let mut bytes = tiny_textured_glb();
    let png = bytes
        .windows(8)
        .position(|x| x == b"\x89PNG\r\n\x1a\n")
        .unwrap();
    bytes[png + 12] = b'Z'; // invalid IHDR tag; underlying GLB remains syntactically valid
    let source = tria::assets::load_glb(&bytes).unwrap();
    assert!(source.decode_texture_with_limits(0, limits).is_err());
    assert!(Imported::glb_with_limits(&bytes, limits, 64).is_err());

    let (doc, data) = tiny_textured_gltf();
    let doc=doc.replace(
        "iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAD0lEQVR4nGP4jwQYiOMAANuQL9FuRbCyAAAAAElFTkSuQmCC",
        "iVBORw0KGgo=", // truncated PNG signature only, valid base64
    );
    assert!(tria::assets::load_gltf_with(doc.as_bytes(), limits, |_| Some(&data)).is_ok());
    assert!(Imported::gltf_with_limits(&doc, limits, 64, |_| Some(data.clone())).is_err());
}

#[test]
fn image_limits_do_not_reject_untextured_geometry() {
    let limits = Limits {
        max_image_dimension: 0,
        max_image_pixels: 0,
        ..Limits::default()
    };
    let doc = r#"{"asset":{"version":"2.0"},"nodes":[],"scenes":[{}]}"#;
    assert!(Imported::gltf_with_limits(doc, limits, 0, |_| None).is_ok());
    let stage = Stage::default();
    let bytes = GlbExport::new(&stage).to_bytes().unwrap();
    assert!(Imported::glb_with_limits(&bytes, limits, 0).is_ok());
}
