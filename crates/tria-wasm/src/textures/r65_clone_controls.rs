// Native old healthy controls. This entire module compiles without clone_texture.
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

pub(super) const PIXELS: [u8; 16] = [
    17, 83, 193, 255, 71, 39, 113, 255, 207, 43, 99, 255, 5, 149, 223, 255,
];
pub(super) const NEW: [u8; 8] = [255, 255, 0, 255, 0, 255, 255, 127];

pub(super) fn decoded() -> Texture {
    Texture::new(2, 2, PIXELS.to_vec())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_address_modes(AddressMode::Repeat, AddressMode::MirrorRepeat)
        .with_linear_level_zero(true)
        .with_secondary_uv(true)
}

pub(super) fn compressed() -> Texture {
    Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap()
}

pub(super) fn mipped() -> Texture {
    let mut t = decoded();
    t.generate_mipmaps();
    assert_eq!(t.mip_levels(), 2);
    t
}

#[test]
fn r65_texture_clone_legacy_controls() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let t = decoded();
    let source = e.textures.insert(Arc::new(t.clone()));
    // Independent manual native resource is a real old control, not the new bridge.
    let peer = e.textures.insert(Arc::new(t));
    let a = Arc::clone(e.textures.get(source).unwrap());
    let b = Arc::clone(e.textures.get(peer).unwrap());
    assert!(!Arc::ptr_eq(&a, &b));
    assert_eq!(a.rgba(), PIXELS);
    assert_eq!(b.rgba(), PIXELS);
    assert!(std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr()));
    assert_eq!(a.address_modes(), b.address_modes());
    assert!(a.linear_level_zero() && b.linear_level_zero());
    assert!(a.uses_secondary_uv() && b.uses_secondary_uv());
    let m = e
        .set_material(
            None,
            "normalTexture,occlusionTexture",
            &[f64::from(source); 2],
        )
        .unwrap();
    assert_eq!(e.texture_users(source).unwrap(), 1);
    assert_eq!(e.texture_users(peer).unwrap(), 0);
    e.set_texture_sampling(peer, Some("clamp".into()), None, None)
        .unwrap();
    assert!(Arc::ptr_eq(&a, e.textures.get(source).unwrap()));
    e.update_texture(peer, 1, 2, NEW.to_vec()).unwrap();
    assert_eq!(a.rgba(), PIXELS);
    assert_eq!(e.textures.get(peer).unwrap().rgba(), NEW);
    assert!(e.remove_texture(source).is_err());
    e.remove_texture(peer).unwrap();
    e.remove_material(m).unwrap();
    e.remove_texture(source).unwrap();

    let storage = compressed();
    assert!(storage.compressed_data().is_some());
    let id = e.textures.insert(Arc::new(storage));
    assert_eq!(e.texture_size(id).unwrap(), [4, 4]);
    assert!(
        e.texture_pixel_snapshot(id, 64)
            .unwrap_err()
            .0
            .contains("compressed")
    );
    let d = mipped();
    assert_eq!(d.rgba(), PIXELS);
    assert_eq!(d.mip_level_data(1).unwrap().0, 1);
    assert_eq!(d.mip_level_data(1).unwrap().1, 1);
    println!(
        "R65_RAW_TEXTURE_CLONE_CONTROL independent_outer=true shared_rgba=true isolated_sampler_update=true compressed_placeholder_denied=true stored_mip_healthy=true"
    );
}
