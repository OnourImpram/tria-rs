//! R8 immutable base image sharing is independent from sampling and mipmaps.
use tria_render::{AddressMode, ColorSpace, Texture, TextureFilter};

#[test]
fn cloned_texture_shares_base_bytes_but_not_sampler_or_mip_derivation() {
    let bytes = vec![
        0, 0, 0, 0, 255, 255, 255, 64, 0, 0, 0, 128, 255, 255, 255, 255,
    ];
    let source = Texture::new(2, 2, bytes.clone()).unwrap().with_mipmaps();
    let linear = source.clone().with_color_space(ColorSpace::Linear);
    let nearest = linear
        .clone()
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat);
    assert_eq!(source.rgba(), bytes);
    assert_eq!(source.rgba().as_ptr(), linear.rgba().as_ptr());
    assert_eq!(linear.rgba().as_ptr(), nearest.rgba().as_ptr());
    assert_eq!(source.filter(), TextureFilter::Linear);
    assert_eq!(linear.filter(), TextureFilter::Linear);
    assert_eq!(nearest.filter(), TextureFilter::Nearest);
    assert_eq!(source.color_space(), ColorSpace::Srgb);
    assert_eq!(linear.color_space(), ColorSpace::Linear);
    assert_eq!(source.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(
        nearest.address_modes(),
        [AddressMode::ClampToEdge, AddressMode::MirrorRepeat]
    );
    assert_ne!(linear.sample([0.5, 0.25]), nearest.sample([0.5, 0.25]));
    let (w, h, srgb_mip) = source.mip_level_data(1).unwrap();
    let (_, _, linear_mip) = linear.mip_level_data(1).unwrap();
    assert_eq!((w, h), (1, 1));
    assert_eq!(srgb_mip, &[188, 188, 188, 112]);
    assert_eq!(linear_mip, &[128, 128, 128, 112]);
    assert_ne!(srgb_mip, linear_mip);
}
