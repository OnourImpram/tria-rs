//! Supplemental checks of R47's additive metadata and explicit filter
//! override, separate from the frozen old/new behavior fixtures.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, GltfTextureFilter, Limits},
    prelude::*,
};

#[test]
fn r47_linear_level_zero_metadata_is_aligned_without_new_filter_variant() {
    let doc = br#"{"asset":{"version":"2.0"},
        "images":[{"uri":"stripe.png"}],
        "samplers":[{"magFilter":9729,"minFilter":9729},{"magFilter":9729,"minFilter":9987},
          {"magFilter":9728,"minFilter":9728},{"minFilter":9729},{}],
        "textures":[{"source":0,"sampler":0},{"source":0,"sampler":1},{"source":0,"sampler":2},
          {"source":0,"sampler":3},{"source":0,"sampler":4},{"source":0}]}"#;
    let parsed = assets::load_gltf_with_sampler_filters(doc, Limits::default(), |_| None).unwrap();
    assert_eq!(
        parsed.texture_filters(),
        &[
            GltfTextureFilter::Linear,
            GltfTextureFilter::Linear,
            GltfTextureFilter::Nearest,
            GltfTextureFilter::Linear,
            GltfTextureFilter::Linear,
            GltfTextureFilter::Linear,
        ]
    );
    assert_eq!(
        parsed.texture_linear_level_zero(),
        &[true, false, false, false, false, false]
    );
    assert_eq!(parsed.asset().textures.len(), 6);
    assert_eq!(
        parsed
            .asset()
            .warnings
            .iter()
            .filter(|w| w.contains("non-default sampler filter"))
            .count(),
        1
    );
    let legacy = assets::load_gltf(doc).unwrap();
    assert_eq!(legacy.textures.len(), 6);
    assert_eq!(
        legacy
            .warnings
            .iter()
            .filter(|w| w.contains("non-default sampler filter"))
            .count(),
        3
    );
}

#[test]
fn r47_linear_level_zero_texture_view_override_is_independent() {
    let base = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 0, 255, 255]).unwrap();
    assert!(!base.linear_level_zero());
    let explicit = base.clone().with_linear_level_zero(true);
    assert!(explicit.linear_level_zero());
    assert_eq!(explicit.filter(), TextureFilter::Linear);
    assert!(!explicit.cpu_mip_sampling());
    let changed = explicit
        .clone()
        .with_color_space(ColorSpace::Linear)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat);
    assert!(changed.linear_level_zero());
    assert!(std::ptr::eq(base.rgba().as_ptr(), changed.rgba().as_ptr()));
    let ordinary = changed.clone().with_filter(TextureFilter::Linear);
    assert!(!ordinary.linear_level_zero());
    assert!(changed.linear_level_zero());
    let nearest = changed.clone().with_filter(TextureFilter::Nearest);
    assert!(!nearest.linear_level_zero());
    assert!(!nearest.with_linear_level_zero(true).linear_level_zero());
}
