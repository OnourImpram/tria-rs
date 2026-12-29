// Genuine existing texture-state controls; no prospective raw API.
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

pub(super) const PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 0, 255, 255, 0, 255, 0, 255, 255, 255, 255, 255,
];
pub(super) const VARY: [u8; 16] = [
    17, 83, 193, 19, 71, 39, 113, 87, 207, 43, 99, 161, 5, 149, 223, 239,
];
pub(super) const ZERO: [u8; 8] = [1, 2, 3, 0, 4, 5, 6, 0];
pub(super) const CAP: u32 = 64 * 1024 * 1024;

pub(super) fn view(e: &TriaEngine, id: u32) -> Arc<Texture> {
    Arc::clone(e.textures.get(id).unwrap())
}
pub(super) fn packet(words: [u32; 7], pixels: &[u8]) -> Vec<u8> {
    words
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .chain(pixels.iter().copied())
        .collect()
}
pub(super) fn decoded(pixels: &[u8]) -> Texture {
    Texture::new(2, 2, pixels.to_vec())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge)
        .with_linear_level_zero(true)
}
pub(super) fn pyramid() -> Texture {
    Texture::new(3, 5, [7, 11, 19, 37].repeat(15))
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_mipmaps()
}
pub(super) fn compressed(format: CompressedFormat, levels: u32) -> Texture {
    let (mut width, mut height) = (8u32, 4u32);
    let mut mips = Vec::new();
    for i in 0..levels {
        let bytes = (width.div_ceil(4) * height.div_ceil(4) * 16) as usize;
        mips.push(CompressedMip {
            width,
            height,
            data: vec![i as u8 + 17; bytes],
        });
        width = (width / 2).max(1);
        height = (height / 2).max(1);
    }
    Texture::from_compressed(8, 4, format, mips)
        .unwrap()
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat)
        .with_linear_level_zero(true)
}
pub(super) fn held_material(e: &TriaEngine, id: u32) -> Arc<Material> {
    Arc::clone(
        e.stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap(),
    )
}
#[test]
fn r90_texture_metadata_native_existing_controls() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(decoded(&PIXELS)));
    let clone = e.clone_texture(id).unwrap();
    assert_eq!((id, clone), (0, 1));
    let first = view(&e, id);
    let peer = view(&e, clone);
    assert!(!Arc::ptr_eq(&first, &peer));
    assert!(std::ptr::eq(first.rgba().as_ptr(), peer.rgba().as_ptr()));
    let m = e.set_material(None, "texture", &[f64::from(id)]).unwrap();
    assert!(Arc::ptr_eq(
        held_material(&e, m).texture.as_ref().unwrap(),
        &first
    ));
    assert_eq!(e.texture_users(id).unwrap(), 1);
    assert_eq!(e.texture_size(id).unwrap(), [2, 2]);
    let raw = packet([2, 2, 1, 1, 2, 0, 1], &PIXELS);
    let actual = e.texture_pixel_snapshot(id, 16).unwrap();
    assert_eq!(actual, raw);
    println!("R90_TEXTURE_META_NATIVE CONTROL_PACKET initial bytes={actual:?}");
    assert!(e.texture_pixel_snapshot(id, 15).is_err());
    assert_eq!(first.constant_alpha_byte(), Some(255));
    assert_eq!((first.mip_levels(), first.max_mip_levels()), (1, 2));
    assert!(first.linear_level_zero());
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    e.set_texture_sampling(id, Some("repeat".into()), None, None)
        .unwrap();
    assert!(view(&e, id).linear_level_zero());
    assert_eq!(
        e.texture_pixel_snapshot(id, 16).unwrap(),
        packet([2, 2, 1, 0, 2, 0, 1], &PIXELS)
    );
    e.update_texture(id, 2, 2, VARY.to_vec()).unwrap();
    assert_eq!(view(&e, id).constant_alpha_byte(), None);
    assert_eq!(
        e.texture_pixel_snapshot(id, 16).unwrap(),
        packet([2, 2, 1, 0, 2, 0, 1], &VARY)
    );
    println!(
        "R90_TEXTURE_META_NATIVE CONTROL_PACKET varying bytes={:?}",
        e.texture_pixel_snapshot(id, 16).unwrap()
    );
    e.set_texture_sampling(id, None, None, Some("nearest".into()))
        .unwrap();
    assert!(!view(&e, id).linear_level_zero());
    assert_eq!(
        e.texture_pixel_snapshot(id, 16).unwrap(),
        packet([2, 2, 1, 0, 2, 1, 0], &VARY)
    );
    e.update_texture(id, 2, 1, ZERO.to_vec()).unwrap();
    assert_eq!(view(&e, id).constant_alpha_byte(), Some(0));
    assert_eq!(e.texture_size(id).unwrap(), [2, 1]);
    assert_eq!(
        e.texture_pixel_snapshot(id, 8).unwrap(),
        packet([2, 1, 1, 0, 2, 1, 0], &ZERO)
    );
    println!(
        "R90_TEXTURE_META_NATIVE CONTROL_PACKET zero bytes={:?}",
        e.texture_pixel_snapshot(id, 8).unwrap()
    );
    assert!(Arc::ptr_eq(
        held_material(&e, m).texture.as_ref().unwrap(),
        &view(&e, id)
    ));
    assert_eq!(e.texture_users(id).unwrap(), 1);
    assert_eq!(e.texture_pixel_snapshot(clone, 16).unwrap(), raw);
    assert!(Arc::ptr_eq(&peer, &view(&e, clone)));
    assert_eq!(first.rgba(), PIXELS);
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    let levels = e.textures.insert(Arc::new(pyramid()));
    let image = view(&e, levels);
    assert_eq!((image.mip_levels(), image.max_mip_levels()), (3, 3));
    assert_eq!(image.constant_alpha_byte(), Some(37));
    assert_eq!(e.texture_size(levels).unwrap(), [3, 5]);
    assert_eq!(
        e.texture_pixel_snapshot(levels, 60).unwrap(),
        packet([3, 5, 0, 0, 0, 1, 0], &[7, 11, 19, 37].repeat(15))
    );
    println!(
        "R90_TEXTURE_META_NATIVE CONTROL_PACKET mip bytes={:?}",
        e.texture_pixel_snapshot(levels, 60).unwrap()
    );
    let compressed_id = e
        .textures
        .insert(Arc::new(compressed(CompressedFormat::Bc7RgbaUnorm, 2)));
    let gpu = view(&e, compressed_id);
    assert_eq!(e.texture_size(compressed_id).unwrap(), [8, 4]);
    assert_eq!(gpu.rgba(), [255; 4]);
    assert_eq!(gpu.constant_alpha_byte(), None);
    assert_eq!((gpu.mip_levels(), gpu.max_mip_levels()), (2, 4));
    assert_eq!(gpu.compressed_data().unwrap().1[0].data, [17; 32]);
    assert_eq!(gpu.compressed_data().unwrap().1[1].data, [18; 16]);
    assert!(
        e.texture_pixel_snapshot(compressed_id, CAP)
            .unwrap_err()
            .0
            .contains("compressed")
    );
    assert!(Arc::ptr_eq(&gpu, &view(&e, compressed_id)));
    assert!(e.remove_texture(id).is_err());
    e.remove_texture(clone).unwrap();
    assert!(e.texture_size(clone).is_err());
    let next = e
        .create_texture(2, 1, ZERO.to_vec(), "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!((levels, compressed_id, next), (2, 3, 4));
    println!(
        "R90_TEXTURE_META_NATIVE CONTROL old_pixels=true owned_clone=true live_material=true alpha255_none_zero=true explicit_linear_zero=true stored_mips3=true compressed2_of4=true placeholder_denied=true monotone_ids=true no_render=true"
    );
}
