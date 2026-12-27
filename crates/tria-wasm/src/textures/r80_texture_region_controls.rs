// Old healthy controls use only the existing complete-image replacement path.
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const OLD: [u8; 48] = [
    16, 17, 18, 255, 32, 33, 34, 255, 48, 49, 50, 255, 64, 65, 66, 255, 80, 81, 82, 255, 96, 97,
    98, 255, 112, 113, 114, 255, 128, 129, 130, 255, 144, 145, 146, 255, 160, 161, 162, 255, 176,
    177, 178, 255, 192, 193, 194, 255,
];
pub(super) const EDIT: [u8; 16] = [1, 2, 3, 128, 4, 5, 6, 255, 7, 8, 9, 0, 10, 11, 12, 255];
pub(super) const NEW: [u8; 48] = [
    16, 17, 18, 255, 32, 33, 34, 255, 48, 49, 50, 255, 64, 65, 66, 255, 80, 81, 82, 255, 1, 2, 3,
    128, 4, 5, 6, 255, 128, 129, 130, 255, 144, 145, 146, 255, 7, 8, 9, 0, 10, 11, 12, 255, 192,
    193, 194, 255,
];
pub(super) const RESTORE: [u8; 16] = [
    96, 97, 98, 255, 112, 113, 114, 255, 160, 161, 162, 255, 176, 177, 178, 255,
];
pub(super) const EDGE: [u8; 48] = [
    16, 17, 18, 255, 32, 33, 34, 255, 48, 49, 50, 255, 255, 0, 0, 255, 80, 81, 82, 255, 96, 97, 98,
    255, 112, 113, 114, 255, 128, 129, 130, 255, 144, 145, 146, 255, 160, 161, 162, 255, 176, 177,
    178, 255, 192, 193, 194, 255,
];

pub(super) fn decoded(pixels: &[u8]) -> Texture {
    Texture::new(4, 3, pixels.to_vec())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_address_modes(AddressMode::MirrorRepeat, AddressMode::ClampToEdge)
        .with_linear_level_zero(true)
        .with_secondary_uv(true)
}
pub(super) fn texture(e: &TriaEngine, id: u32) -> Arc<Texture> {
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
pub(super) fn packet(pixels: &[u8]) -> Vec<u8> {
    [4u32, 3, 1, 1, 2, 0, 1]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .chain(pixels.iter().copied())
        .collect()
}
pub(super) fn views(e: &mut TriaEngine) -> (u32, u32, [u32; 3]) {
    let id = e.textures.insert(Arc::new(decoded(&OLD)));
    let clone = e.clone_texture(id).unwrap();
    let a = e
        .set_material(None, "normalTexture,occlusionTexture", &[f64::from(id); 2])
        .unwrap();
    let b = e
        .set_material(None, "emissiveTexture", &[f64::from(id)])
        .unwrap();
    let c = e
        .set_material(
            None,
            "normalTexture,occlusionTexture",
            &[f64::from(clone); 2],
        )
        .unwrap();
    (id, clone, [a, b, c])
}
pub(super) fn check_views(
    e: &TriaEngine,
    id: u32,
    clone: u32,
    m: [u32; 3],
    peer: &Arc<Texture>,
    pixels: &[u8],
) {
    let t = texture(e, id);
    assert_eq!((t.width(), t.height()), (4, 3));
    assert_eq!(t.rgba(), pixels);
    assert_eq!(t.color_space(), ColorSpace::Linear);
    assert_eq!(
        t.address_modes(),
        [AddressMode::MirrorRepeat, AddressMode::ClampToEdge]
    );
    assert_eq!(t.filter(), TextureFilter::Linear);
    assert!(t.linear_level_zero() && t.uses_secondary_uv());
    assert_eq!(t.mip_levels(), 1);
    assert!(!t.cpu_mip_sampling() && !t.cpu_nearest_mip_sampling());
    assert!(t.compressed_data().is_none());
    assert_eq!(e.texture_pixel_snapshot(id, 48).unwrap(), packet(pixels));
    assert_eq!(e.texture_pixel_snapshot(clone, 48).unwrap(), packet(&OLD));
    assert!(Arc::ptr_eq(&texture(e, clone), peer));
    let a = material(e, m[0]);
    let b = material(e, m[1]);
    let c = material(e, m[2]);
    for x in [&a.normal_texture, &a.occlusion_texture, &b.emissive_texture] {
        assert!(Arc::ptr_eq(x.as_ref().unwrap(), &t));
    }
    for x in [&c.normal_texture, &c.occlusion_texture] {
        assert!(Arc::ptr_eq(x.as_ref().unwrap(), peer));
    }
    assert_eq!(
        e.material_values(m[0], "normalTexture,occlusionTexture")
            .unwrap(),
        [f64::from(id); 2]
    );
    assert_eq!(
        e.material_values(m[1], "emissiveTexture").unwrap(),
        [f64::from(id)]
    );
    assert_eq!(e.texture_users(id).unwrap(), 2);
    assert_eq!(e.texture_users(clone).unwrap(), 1);
    for (i, rgba) in pixels.as_chunks::<4>().0.iter().enumerate() {
        let uv = [(i % 4) as f32 / 4. + 0.125, ((i / 4) as f32 + 0.5) / 3.];
        let sample = t.sample(uv);
        assert!(
            sample
                .iter()
                .zip(rgba)
                .all(|(x, v)| (*x - f32::from(*v) / 255.).abs() < 2e-6)
        );
    }
}
pub(super) fn unsupported() -> [Texture; 4] {
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap();
    let mut mipped = decoded(&OLD);
    mipped.generate_mipmaps();
    let cpu = Texture::new(2, 2, vec![255; 16])
        .unwrap()
        .with_cpu_mip_sampling(true);
    let nearest = Texture::new(2, 2, vec![255; 16])
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_cpu_nearest_mip_sampling(true);
    assert!(compressed.compressed_data().is_some());
    assert!(mipped.mip_levels() > 1);
    assert_eq!(cpu.mip_levels(), 2);
    assert!(cpu.cpu_mip_sampling());
    assert_eq!(nearest.mip_levels(), 2);
    assert!(nearest.cpu_nearest_mip_sampling());
    [compressed, mipped, cpu, nearest]
}
#[test]
fn r80_texture_region_native_existing_whole_update() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let (id, clone, m) = views(&mut e);
    let initial = texture(&e, id);
    let peer = texture(&e, clone);
    assert!(!Arc::ptr_eq(&initial, &peer));
    assert!(std::ptr::eq(initial.rgba().as_ptr(), peer.rgba().as_ptr()));
    assert_eq!(initial.constant_alpha_byte(), Some(255));
    check_views(&e, id, clone, m, &peer, &OLD);
    let retained = material(&e, m[2]);
    let counts = (e.textures.len(), e.materials.len());
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    e.update_texture(id, 4, 3, NEW.to_vec()).unwrap();
    check_views(&e, id, clone, m, &peer, &NEW);
    assert_eq!(texture(&e, id).constant_alpha_byte(), None);
    assert_eq!(initial.rgba(), OLD);
    assert!(Arc::ptr_eq(&retained, &material(&e, m[2])));
    e.update_texture(id, 4, 3, OLD.to_vec()).unwrap();
    check_views(&e, id, clone, m, &peer, &OLD);
    assert_eq!(texture(&e, id).constant_alpha_byte(), Some(255));
    assert_eq!((e.textures.len(), e.materials.len()), counts);
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    for t in unsupported() {
        e.textures.insert(Arc::new(t));
    }
    assert!(e.remove_texture(id).is_err());
    assert!(e.remove_texture(clone).is_err());
    println!(
        "R80_TEXTURE_REGION_NATIVE legacy_full=true old76=true new76=true samples12=true hidden_metadata=true independent_clone=true uniform_alpha_recomputed=true live_slots=true no_render=true"
    );
}
