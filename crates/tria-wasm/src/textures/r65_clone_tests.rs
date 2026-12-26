use super::r65_clone_controls::{NEW, PIXELS, compressed, decoded, mipped};
use super::*;

// Exactly one deliberate missing-method compile diagnostic on the old source.
fn clone_target(e: &mut TriaEngine, id: u32) -> Result<u32> {
    e.clone_texture(id)
}

#[test]
fn r65_texture_clone_native_identity_and_views() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = e.textures.insert(Arc::new(decoded()));
    let a = Arc::clone(e.textures.get(source).unwrap());
    let material = e
        .set_material(
            None,
            "normalTexture,occlusionTexture",
            &[f64::from(source); 2],
        )
        .unwrap();
    let scene = e.export_scene_json().unwrap();
    let values = e
        .material_values(material, "normalTexture,occlusionTexture")
        .unwrap();
    let count = e.textures.len();
    let clone = clone_target(&mut e, source).unwrap();
    assert_eq!(clone, source + 1);
    assert_eq!(e.textures.len(), count + 1);
    let b = e.textures.get(clone).unwrap();
    assert!(!Arc::ptr_eq(&a, b));
    assert!(std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr()));
    assert_eq!(a.rgba(), b.rgba());
    assert_eq!(a.constant_alpha_byte(), b.constant_alpha_byte());
    assert_eq!(a.constant_alpha_byte(), Some(255));
    assert_eq!(a.address_modes(), b.address_modes());
    assert_eq!(a.color_space(), b.color_space());
    assert_eq!(a.filter(), b.filter());
    assert!(a.linear_level_zero() && b.linear_level_zero());
    assert!(a.uses_secondary_uv() && b.uses_secondary_uv());
    assert_eq!(a.cpu_mip_sampling(), b.cpu_mip_sampling());
    assert_eq!(a.cpu_nearest_mip_sampling(), b.cpu_nearest_mip_sampling());
    assert!(b.compressed_data().is_none());
    assert_eq!(b.mip_levels(), 1);
    assert_eq!(e.texture_size(clone).unwrap(), [2, 2]);
    assert_eq!(
        e.texture_pixel_snapshot(source, 16).unwrap(),
        e.texture_pixel_snapshot(clone, 16).unwrap()
    );
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(
        e.material_values(material, "normalTexture,occlusionTexture")
            .unwrap(),
        values
    );
    assert_eq!(e.texture_users(source).unwrap(), 1);
    assert_eq!(e.texture_users(clone).unwrap(), 0);
    assert!(e.remove_texture(source).is_err());
    e.remove_texture(clone).unwrap();
    assert!(Arc::ptr_eq(&a, e.textures.get(source).unwrap()));
    assert!(e.texture_size(clone).is_err());
    println!(
        "R65_RAW_TEXTURE_CLONE distinct_ids=true distinct_outer=true shared_rgba=true exact_hidden_metadata=true no_automatic_rebind=true release_unbound=true"
    );
}

#[test]
fn r65_texture_clone_native_independent_edits_and_release() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = e.textures.insert(Arc::new(decoded()));
    let clone = clone_target(&mut e, source).unwrap();
    let a = Arc::clone(e.textures.get(source).unwrap());
    let first = e
        .set_material(
            None,
            "normalTexture,occlusionTexture",
            &[f64::from(source); 2],
        )
        .unwrap();
    let second = e
        .set_material(
            None,
            "normalTexture,occlusionTexture",
            &[f64::from(clone); 2],
        )
        .unwrap();
    assert_eq!(e.texture_users(source).unwrap(), 1);
    assert_eq!(e.texture_users(clone).unwrap(), 1);
    assert!(e.remove_texture(source).is_err());
    assert!(e.remove_texture(clone).is_err());
    e.set_texture_sampling(clone, Some("clamp".into()), None, None)
        .unwrap();
    assert!(Arc::ptr_eq(&a, e.textures.get(source).unwrap()));
    let b = e.textures.get(clone).unwrap();
    assert!(b.linear_level_zero() && b.uses_secondary_uv());
    assert!(std::ptr::eq(a.rgba().as_ptr(), b.rgba().as_ptr()));
    assert_eq!(
        b.address_modes(),
        [AddressMode::ClampToEdge, AddressMode::MirrorRepeat]
    );
    e.update_texture(clone, 1, 2, NEW.to_vec()).unwrap();
    let b = e.textures.get(clone).unwrap();
    assert_eq!(b.rgba(), NEW);
    assert_eq!(b.constant_alpha_byte(), None);
    assert!(b.linear_level_zero() && b.uses_secondary_uv());
    assert_eq!(e.texture_size(clone).unwrap(), [1, 2]);
    assert_eq!(a.rgba(), PIXELS);
    assert_eq!(a.constant_alpha_byte(), Some(255));
    assert!(Arc::ptr_eq(&a, e.textures.get(source).unwrap()));
    e.set_texture_sampling(clone, None, None, Some("linear".into()))
        .unwrap();
    let b = e.textures.get(clone).unwrap();
    assert!(!b.linear_level_zero() && b.uses_secondary_uv());
    assert!(a.linear_level_zero());
    assert_eq!(
        e.material_values(first, "normalTexture,occlusionTexture")
            .unwrap(),
        [f64::from(source); 2]
    );
    assert_eq!(
        e.material_values(second, "normalTexture,occlusionTexture")
            .unwrap(),
        [f64::from(clone); 2]
    );
    e.remove_material(first).unwrap();
    e.remove_texture(source).unwrap();
    assert!(e.texture_size(source).is_err());
    assert_eq!(e.textures.get(clone).unwrap().rgba(), NEW);
    assert!(e.remove_texture(clone).is_err());
    e.remove_material(second).unwrap();
    e.remove_texture(clone).unwrap();
    assert_eq!(e.textures.len(), 0);
    println!(
        "R65_RAW_TEXTURE_CLONE isolated_sampler=true isolated_pixels=true preserved_selector=true explicit_override_local=true two_slot_ids=true release_after_own_users=true"
    );
}

#[test]
fn r65_texture_clone_native_admission_and_no_id_consumption() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = e.textures.insert(Arc::new(decoded()));
    let compressed = e.textures.insert(Arc::new(compressed()));
    let mipped = e.textures.insert(Arc::new(mipped()));
    let stale = e.textures.insert(Arc::new(decoded()));
    e.remove_texture(stale).unwrap();
    let a = Arc::clone(e.textures.get(source).unwrap());
    let c = Arc::clone(e.textures.get(compressed).unwrap());
    let m = Arc::clone(e.textures.get(mipped).unwrap());
    let scene = e.export_scene_json().unwrap();
    let count = e.textures.len();
    assert!(
        clone_target(&mut e, stale)
            .unwrap_err()
            .0
            .contains("textureId")
    );
    assert!(
        clone_target(&mut e, u32::MAX)
            .unwrap_err()
            .0
            .contains("textureId")
    );
    assert!(
        clone_target(&mut e, compressed)
            .unwrap_err()
            .0
            .contains("compressed")
    );
    let err = clone_target(&mut e, mipped).unwrap_err();
    assert!(err.0.contains("mip"));
    assert_eq!(e.textures.len(), count);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    for (id, arc) in [(source, &a), (compressed, &c), (mipped, &m)] {
        assert!(Arc::ptr_eq(arc, e.textures.get(id).unwrap()));
    }
    assert_eq!(c.compressed_data().unwrap().1[0].data, [0; 16]);
    assert_eq!(m.mip_levels(), 2);
    assert_eq!(m.rgba(), PIXELS);
    let clone = clone_target(&mut e, source).unwrap();
    assert_eq!(clone, stale + 1);
    assert_eq!(e.textures.get(clone).unwrap().rgba(), PIXELS);
    println!(
        "R65_RAW_TEXTURE_CLONE stale_rejections=2 compressed_denied=true stored_mip_denied=true atomic=true no_id_consumption=true owner_healthy=true"
    );
}
