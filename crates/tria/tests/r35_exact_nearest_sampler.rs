//! An exact NEAREST/NEAREST glTF sampling view beside an ordinary linear
//! view of one authored 2x2 PNG. Test-only compatibility guard; no third-party asset.
#![cfg(feature = "assets")]

use std::sync::Arc;

use tria::{
    ImportError,
    assets::{AssetError, Limits, WrapMode, load_glb, load_gltf},
    export::GlbExport,
    prelude::*,
};

// 96 bytes of little-endian POSITION/NORMAL/TEXCOORD_0 and a 74-byte RGBA PNG.
// Every vertex uses UV (.4,.25): the red nearest texel differs from the
// linear interpolation of the red and blue columns.
const FIXTURE: &str = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":96,"uri":"data:application/octet-stream;base64,AAAAvwAAAL8AAAAAAAAAPwAAAL8AAAAAAAAAAAAAAD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/zczMPgAAgD7NzMw+AACAPs3MzD4AAIA+"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC2"}],"images":[{"uri":"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEUlEQVR4nGP4z8AAQv8ZYAwAQ84H+VjtZqAAAAAASUVORK5CYII="}],"samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071},{"magFilter":9729,"minFilter":9987,"wrapS":33071,"wrapT":33071}],"textures":[{"source":0,"sampler":0},{"source":0,"sampler":1}],"materials":[{"name":"Exact nearest","pbrMetallicRoughness":{"baseColorTexture":{"index":0}},"extensions":{"KHR_materials_unlit":{}}},{"name":"Default linear","pbrMetallicRoughness":{"baseColorTexture":{"index":1}},"extensions":{"KHR_materials_unlit":{}}}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":1}]}],"nodes":[{"name":"Nearest","mesh":0,"translation":[-1,0,0]},{"name":"Linear","mesh":1,"translation":[1,0,0]}],"scenes":[{"nodes":[0,1]}],"scene":0}"#;
const RGBA: [u8; 16] = [
    255, 0, 0, 255, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 255,
];
const UV: [f32; 2] = [0.4, 0.25];
const RED: [f32; 4] = [1.0, 0.0, 0.0, 1.0];
const LINEAR: [f32; 4] = [0.7, 0.0, 0.3, 1.0];
const NEAREST_PAIR: &str = r#""magFilter":9728,"minFilter":9728"#;
const LINEAR_PAIR: &str = r#""magFilter":9729,"minFilter":9987"#;
const WARNING: &str = "non-default sampler filter";

fn import(json: &str, budget: usize) -> Result<Imported, ImportError> {
    Imported::gltf_with_limits(json, Limits::default(), budget, |uri| {
        panic!("self-contained fixture must not resolve {uri}")
    })
}

fn bound_texture(model: &Imported, name: &str) -> Arc<Texture> {
    let matches: Vec<_> = model
        .nodes
        .iter()
        .flatten()
        .copied()
        .filter(|&id| model.stage.scene.node(id).unwrap().name() == name)
        .collect();
    assert_eq!(matches.len(), 1, "exactly one source node named {name}");
    let bindings = model.stage.node_bindings(matches[0]);
    assert_eq!(bindings.len(), 1, "one materialized primitive for {name}");
    let material = model.stage.materials.get(bindings[0].material).unwrap();
    assert!(material.unlit, "authored unlit material for {name}");
    let mesh = model.stage.meshes.get(bindings[0].mesh).unwrap();
    assert!(mesh.triangle_count() > 0, "nonempty triangle for {name}");
    let texture = material.texture.as_ref().unwrap().clone();
    assert_eq!((texture.width(), texture.height()), (2, 2));
    assert_eq!(texture.rgba(), RGBA.as_slice());
    assert_eq!(texture.address_modes(), [AddressMode::ClampToEdge; 2]);
    assert_eq!(texture.color_space(), ColorSpace::Srgb);
    texture
}

fn assert_sample(texture: &Texture, expected: [f32; 4]) {
    let actual = texture.sample(UV);
    for (got, want) in actual.into_iter().zip(expected) {
        assert!(
            (got - want).abs() < 1e-6,
            "unexpected sample {actual:?}, expected {expected:?}"
        );
    }
}

fn glb_json(bytes: &[u8]) -> &str {
    assert_eq!(&bytes[..4], b"glTF");
    assert_eq!(u32::from_le_bytes(bytes[4..8].try_into().unwrap()), 2);
    assert_eq!(
        u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize,
        bytes.len()
    );
    let len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    assert_eq!(&bytes[16..20], b"JSON");
    std::str::from_utf8(&bytes[20..20 + len]).unwrap()
}

// Author the same two sampling views natively, independently of glTF import.
fn native_stage() -> Stage {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::plane(1.0, 1.0).unwrap());
    let base = Texture::new(2, 2, RGBA.to_vec())
        .unwrap()
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    for (name, filter, expected) in [
        ("Nearest", TextureFilter::Nearest, RED),
        ("Linear", TextureFilter::Linear, LINEAR),
    ] {
        let texture = Arc::new(base.clone().with_filter(filter));
        assert_sample(&texture, expected);
        assert!(std::ptr::eq(base.rgba(), texture.rgba()));
        let material = stage.materials.insert(Material {
            unlit: true,
            texture: Some(texture),
            ..Default::default()
        });
        let node = stage.scene.add_root(Node::new(name)).unwrap();
        stage.attach(node, mesh, material).unwrap();
    }
    stage
}

fn assert_export_pair(bytes: &[u8]) {
    let json = glb_json(bytes);
    assert!(
        json.contains(NEAREST_PAIR),
        "GLB must retain exact NEAREST/NEAREST sampler"
    );
    assert!(
        json.contains(LINEAR_PAIR),
        "GLB must retain linear peer sampler"
    );
    let parsed = load_glb(bytes).expect("valid exported GLB");
    assert_eq!(parsed.textures.len(), 2);
    for material in &parsed.materials {
        let texture = material.base_color_texture.unwrap();
        let pixels = parsed.decode_texture(texture).unwrap();
        assert_eq!((pixels.width, pixels.height), (2, 2));
        assert_eq!(pixels.pixels, RGBA);
    }
    assert_ne!(
        parsed.materials[0].base_color_texture,
        parsed.materials[1].base_color_texture
    );
}

#[test]
fn r35_exact_nearest_fixture_decodes_with_legacy_literal_api() {
    assert_eq!(FIXTURE.len(), 1595);
    let parsed = load_gltf(FIXTURE.as_bytes()).expect("valid authored glTF fixture");
    assert_eq!(parsed.meshes.len(), 2);
    assert_eq!(parsed.materials.len(), 2);
    assert_eq!(parsed.images.len(), 1);
    assert_eq!(parsed.textures.len(), 2);
    // This public literal remains constructible; its wrapping-only semantics
    // cannot represent independent glTF filter metadata.
    let literal = tria::assets::Texture {
        image: 0,
        wrap_s: WrapMode::ClampToEdge,
        wrap_t: WrapMode::ClampToEdge,
    };
    for (index, texture) in parsed.textures.iter().enumerate() {
        assert_eq!(texture.image, literal.image);
        assert_eq!(texture.wrap_s, literal.wrap_s);
        assert_eq!(texture.wrap_t, literal.wrap_t);
        let pixels = parsed.decode_texture(index).unwrap();
        assert_eq!((pixels.width, pixels.height), (2, 2));
        assert_eq!(pixels.pixels, RGBA);
        assert_eq!(parsed.materials[index].base_color_texture, Some(index));
        let primitive = &parsed.meshes[index].primitives[0];
        assert_eq!(primitive.material, Some(index));
        assert_eq!(primitive.mesh.triangle_count(), 1);
        assert_eq!(primitive.mesh.vertices().len(), 3);
        for vertex in primitive.mesh.vertices() {
            assert_eq!(vertex.uv, UV);
        }
    }
    let legacy = Imported::from_asset(&parsed).expect("public wrapping-only asset route");
    for name in ["Nearest", "Linear"] {
        let texture = bound_texture(&legacy, name);
        assert_eq!(texture.filter(), TextureFilter::Linear);
        assert_sample(&texture, LINEAR);
    }
}

#[test]
fn r35_exact_nearest_fixture_preserves_linear_peer() {
    let model = import(FIXTURE, 32).expect("valid glTF within the logical view budget");
    let texture = bound_texture(&model, "Linear");
    assert_eq!(texture.filter(), TextureFilter::Linear);
    assert_sample(&texture, LINEAR);
    let _ = bound_texture(&model, "Nearest");
}

#[test]
fn r35_exact_nearest_native_export_already_encodes_both_pairs() {
    let stage = native_stage();
    let bytes = GlbExport::new(&stage).to_bytes().unwrap();
    assert_export_pair(&bytes);
}

#[test]
fn r35_exact_nearest_unsupported_mixed_mip_pairs_warn_and_stay_linear() {
    for pair in [
        r#""magFilter":9729,"minFilter":9728"#,
        r#""magFilter":9728,"minFilter":9984"#,
        r#""magFilter":9728"#,
        r#""minFilter":9728"#,
    ] {
        let source = FIXTURE.replace(NEAREST_PAIR, pair);
        let model = import(&source, 16).expect("unsupported pair retains linear fallback");
        assert_eq!(
            model
                .warnings
                .iter()
                .filter(|w| w.contains(WARNING))
                .count(),
            1,
            "unsupported pair {pair} retains its existing warning"
        );
        let a = bound_texture(&model, "Nearest");
        let b = bound_texture(&model, "Linear");
        assert_eq!(a.filter(), TextureFilter::Linear);
        assert_sample(&a, LINEAR);
        assert!(Arc::ptr_eq(&a, &b));
        assert_eq!(model.stage.textures.len(), 1);
    }
}

#[test]
fn r35_exact_nearest_equal_sampling_views_share_one_budget() {
    let same = FIXTURE.replace(LINEAR_PAIR, NEAREST_PAIR);
    let model = import(&same, 16).expect("equal sampling view counted once");
    let a = bound_texture(&model, "Nearest");
    let b = bound_texture(&model, "Linear");
    assert!(Arc::ptr_eq(&a, &b));
    assert_eq!(model.stage.textures.len(), 1);
    assert!(matches!(
        import(&same, 15),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
}

#[test]
fn r35_exact_nearest_import_preserves_authored_filter_and_sample() {
    let model = import(FIXTURE, 32).expect("valid authored glTF");
    let texture = bound_texture(&model, "Nearest");
    // Exact old observation expected: LINEAR [0.7,0,.3,1], not RED.
    assert_eq!(
        texture.filter(),
        TextureFilter::Nearest,
        "authored NEAREST/NEAREST missing; sampled {:?}",
        texture.sample(UV)
    );
    assert_sample(&texture, RED);
    assert_eq!(
        model
            .warnings
            .iter()
            .filter(|w| w.contains(WARNING))
            .count(),
        0,
        "supported exact pair should not warn as unsupported"
    );
}

#[test]
fn r35_exact_nearest_views_are_independent_but_share_texels() {
    let model = import(FIXTURE, 32).expect("valid authored glTF");
    let a = bound_texture(&model, "Nearest");
    let b = bound_texture(&model, "Linear");
    assert!(
        std::ptr::eq(a.rgba(), b.rgba()),
        "unchanged immutable decoded pixels should still share allocation"
    );
    assert!(
        !Arc::ptr_eq(&a, &b),
        "different filters require distinct sampling views, got shared view"
    );
    assert_eq!(model.stage.textures.len(), 2);
}

#[test]
fn r35_exact_nearest_budget_counts_both_logical_views() {
    let model = import(FIXTURE, 32).expect("two 16-byte logical views fit exactly");
    let _ = bound_texture(&model, "Nearest");
    let _ = bound_texture(&model, "Linear");
    match import(FIXTURE, 31) {
        Err(ImportError::Asset(AssetError::Limit("decoded stage textures"))) => {}
        Err(error) => panic!("unexpected budget error: {error}"),
        Ok(model) => panic!(
            "31-byte budget accepted both requested views; admitted {} logical views",
            model.stage.textures.len()
        ),
    }
}

#[test]
fn r35_exact_nearest_gltf_reexport_preserves_both_sampler_pairs() {
    let model = import(FIXTURE, 32).expect("valid authored glTF");
    let _ = bound_texture(&model, "Nearest");
    let _ = bound_texture(&model, "Linear");
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    assert_export_pair(&bytes);
    let back = Imported::glb(&bytes).expect("valid authored GLB roundtrip");
    assert_sample(&bound_texture(&back, "Nearest"), RED);
    assert_sample(&bound_texture(&back, "Linear"), LINEAR);
}

#[test]
fn r35_exact_nearest_glb_consumes_native_authored_sampler() {
    let native = native_stage();
    let bytes = GlbExport::new(&native).to_bytes().unwrap();
    assert_export_pair(&bytes);
    let model = Imported::glb(&bytes).expect("valid native-authored GLB");
    let a = bound_texture(&model, "Nearest");
    let b = bound_texture(&model, "Linear");
    assert_sample(&b, LINEAR);
    assert_eq!(
        a.filter(),
        TextureFilter::Nearest,
        "native-authored GLB NEAREST/NEAREST missing; sampled {:?}",
        a.sample(UV)
    );
    assert_sample(&a, RED);
}
