// Genuine old native controls; independent of the prospective raw bridge.
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

pub(super) const PIXELS: [u8; 8] = [128, 64, 192, 255, 32, 160, 96, 255];
const SRGB: [[f32; 3]; 2] = [
    [0.2158605, 0.05126946, 0.5271151],
    [0.014443844, 0.3515326, 0.11697067],
];

pub(super) fn decoded(space: ColorSpace) -> Texture {
    Texture::new(2, 1, PIXELS.to_vec())
        .unwrap()
        .with_color_space(space)
        .with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge)
        .with_linear_level_zero(true)
        .with_secondary_uv(true)
}
pub(super) fn view(e: &TriaEngine, id: u32) -> Arc<Texture> {
    Arc::clone(e.textures.get(id).unwrap())
}
pub(super) fn material(e: &TriaEngine, id: u32) -> Arc<Material> {
    Arc::clone(
        e.stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap(),
    )
}
pub(super) fn same_storage(old: &Texture, new: &Texture) {
    assert_eq!((old.width(), old.height()), (new.width(), new.height()));
    assert_eq!(old.rgba(), new.rgba());
    assert!(std::ptr::eq(old.rgba().as_ptr(), new.rgba().as_ptr()));
    assert_eq!(old.constant_alpha_byte(), new.constant_alpha_byte());
    assert_eq!(old.address_modes(), new.address_modes());
    assert_eq!(old.filter(), new.filter());
    assert_eq!(old.linear_level_zero(), new.linear_level_zero());
    assert_eq!(old.uses_secondary_uv(), new.uses_secondary_uv());
    assert_eq!(old.cpu_mip_sampling(), new.cpu_mip_sampling());
    assert_eq!(
        old.cpu_nearest_mip_sampling(),
        new.cpu_nearest_mip_sampling()
    );
    assert_eq!(old.mip_levels(), 1);
    assert_eq!(new.mip_levels(), 1);
    assert!(new.compressed_data().is_none());
}
pub(super) fn literal_samples(t: &Texture, space: ColorSpace) {
    assert_eq!(t.color_space(), space);
    for (i, u) in [0.25, 0.75].into_iter().enumerate() {
        let actual = t.sample([u, 0.5]);
        let rgb = match space {
            ColorSpace::Srgb => SRGB[i],
            ColorSpace::Linear => std::array::from_fn(|k| f32::from(PIXELS[i * 4 + k]) / 255.0),
        };
        for k in 0..3 {
            assert!((actual[k] - rgb[k]).abs() < 2e-6, "{actual:?} vs {rgb:?}");
        }
        assert_eq!(actual[3], 1.);
    }
}
pub(super) fn packet(space: u32, rgba: &[u8]) -> Vec<u8> {
    [2u32, 1, space, 1, 2, 0, 1]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .chain(rgba.iter().copied())
        .collect()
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

#[test]
fn r68_texture_colorspace_legacy_controls() {
    let old = decoded(ColorSpace::Srgb);
    let linear = old.clone().with_color_space(ColorSpace::Linear);
    same_storage(&old, &linear);
    assert!(old.linear_level_zero() && old.uses_secondary_uv());
    literal_samples(&old, ColorSpace::Srgb);
    literal_samples(&linear, ColorSpace::Linear);
    assert_eq!(old.constant_alpha_byte(), Some(255));
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = e.textures.insert(Arc::new(old));
    let independent = e.clone_texture(source).unwrap();
    let before = view(&e, source);
    let peer = view(&e, independent);
    same_storage(&before, &peer);
    assert!(!Arc::ptr_eq(&before, &peer));
    assert_eq!(
        e.texture_pixel_snapshot(source, 8).unwrap(),
        packet(0, &PIXELS)
    );
    let m = e
        .set_material(None, "texture,emissiveTexture", &[f64::from(source); 2])
        .unwrap();
    assert_eq!(e.texture_users(source).unwrap(), 1);
    assert!(e.remove_texture(source).is_err());
    let ordinary = e
        .create_texture_with_filter(2, 1, PIXELS.to_vec(), "linear", "mirror", "clamp", "linear")
        .unwrap();
    literal_samples(&view(&e, ordinary), ColorSpace::Linear);
    for slot in [
        "normalTexture",
        "metallicRoughnessTexture",
        "occlusionTexture",
    ] {
        let err = e
            .set_material(None, slot, &[f64::from(source)])
            .unwrap_err();
        assert!(err.0.contains("holds numbers"));
        let data = e.set_material(None, slot, &[f64::from(ordinary)]).unwrap();
        e.remove_material(data).unwrap();
    }
    e.set_texture_sampling(independent, None, None, None)
        .unwrap();
    assert!(Arc::ptr_eq(&peer, &view(&e, independent)));
    e.update_texture(independent, 2, 1, PIXELS.to_vec())
        .unwrap();
    literal_samples(&view(&e, independent), ColorSpace::Srgb);
    assert!(Arc::ptr_eq(&before, &view(&e, source)));
    let pyramid = decoded(ColorSpace::Srgb).with_mipmaps();
    assert_eq!(pyramid.mip_levels(), 2);
    let gpu = compressed();
    assert!(gpu.compressed_data().is_some());
    e.remove_material(m).unwrap();
    e.remove_texture(source).unwrap();
    e.remove_texture(independent).unwrap();
    e.remove_texture(ordinary).unwrap();
    println!(
        "R68_RAW_TEXTURE_COLORSPACE_CONTROL native_reinterpret=true analytic_srgb_linear=true shared_rgba=true legacy_clone_update=true data_slot_admission=true compressed_mips_healthy=true"
    );
}
