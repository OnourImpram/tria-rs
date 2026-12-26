use super::r68_colorspace_controls::*;
use super::*;

// Exactly one deliberate missing-method compile diagnostic on the old source.
fn retag(e: &mut TriaEngine, id: u32, space: &str) -> Result<()> {
    e.set_texture_color_space(id, space)
}

#[test]
fn r68_texture_colorspace_native_same_id_shared_color_views() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(decoded(ColorSpace::Srgb)));
    let peer = e.clone_texture(id).unwrap();
    let old = view(&e, id);
    let other = view(&e, peer);
    assert!(!Arc::ptr_eq(&old, &other));
    same_storage(&old, &other);
    let a = e
        .set_material(
            None,
            "texture,emissiveTexture,matcapTexture",
            &[f64::from(id); 3],
        )
        .unwrap();
    let b = e
        .set_material(None, "texture,emissiveTexture", &[f64::from(id); 2])
        .unwrap();
    let c = e
        .set_material(
            None,
            "texture,emissiveTexture,matcapTexture",
            &[f64::from(peer); 3],
        )
        .unwrap();
    let ma = material(&e, a);
    let mb = material(&e, b);
    let mc = material(&e, c);
    let counts = (e.textures.len(), e.materials.len(), e.stage.materials.len());
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    retag(&mut e, id, "srgb").unwrap();
    assert!(Arc::ptr_eq(&old, &view(&e, id)));
    assert!(Arc::ptr_eq(&ma, &material(&e, a)) && Arc::ptr_eq(&mb, &material(&e, b)));
    retag(&mut e, id, "linear").unwrap();
    let now = view(&e, id);
    assert!(!Arc::ptr_eq(&old, &now));
    same_storage(&old, &now);
    literal_samples(&old, ColorSpace::Srgb);
    literal_samples(&now, ColorSpace::Linear);
    assert!(now.uses_secondary_uv() && now.linear_level_zero());
    assert_eq!(e.texture_pixel_snapshot(id, 8).unwrap(), packet(1, &PIXELS));
    assert_eq!(
        e.texture_pixel_snapshot(peer, 8).unwrap(),
        packet(0, &PIXELS)
    );
    let aa = material(&e, a);
    let bb = material(&e, b);
    for slot in [
        aa.texture.as_ref(),
        aa.emissive_texture.as_ref(),
        aa.matcap_texture.as_ref(),
        bb.texture.as_ref(),
        bb.emissive_texture.as_ref(),
    ] {
        assert!(Arc::ptr_eq(slot.unwrap(), &now));
    }
    for slot in [
        ma.texture.as_ref(),
        ma.emissive_texture.as_ref(),
        ma.matcap_texture.as_ref(),
        mb.texture.as_ref(),
        mb.emissive_texture.as_ref(),
    ] {
        assert!(Arc::ptr_eq(slot.unwrap(), &old));
    }
    assert!(Arc::ptr_eq(&mc, &material(&e, c)) && Arc::ptr_eq(&other, &view(&e, peer)));
    assert_eq!(
        e.material_values(a, "texture,emissiveTexture,matcapTexture")
            .unwrap(),
        [f64::from(id); 3]
    );
    assert_eq!(
        e.material_values(b, "texture,emissiveTexture").unwrap(),
        [f64::from(id); 2]
    );
    assert_eq!(
        e.material_values(c, "texture,emissiveTexture,matcapTexture")
            .unwrap(),
        [f64::from(peer); 3]
    );
    assert_eq!(
        (e.textures.len(), e.materials.len(), e.stage.materials.len()),
        counts
    );
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    retag(&mut e, id, "linear").unwrap();
    assert!(
        Arc::ptr_eq(&now, &view(&e, id))
            && Arc::ptr_eq(&aa, &material(&e, a))
            && Arc::ptr_eq(&bb, &material(&e, b))
    );
    retag(&mut e, id, "srgb").unwrap();
    let reverted = view(&e, id);
    same_storage(&old, &reverted);
    literal_samples(&reverted, ColorSpace::Srgb);
    literal_samples(&now, ColorSpace::Linear);
    assert_eq!(e.texture_pixel_snapshot(id, 8).unwrap(), packet(0, &PIXELS));
    assert_eq!(e.texture_users(id).unwrap(), 2);
    assert_eq!(e.texture_users(peer).unwrap(), 1);
    assert!(e.remove_texture(id).is_err());
    assert!(e.remove_texture(peer).is_err());
    e.remove_material(a).unwrap();
    assert!(e.remove_texture(id).is_err());
    e.remove_material(b).unwrap();
    e.remove_texture(id).unwrap();
    assert!(e.texture_size(id).is_err());
    literal_samples(&view(&e, peer), ColorSpace::Srgb);
    e.remove_material(c).unwrap();
    e.remove_texture(peer).unwrap();
    println!(
        "R68_RAW_TEXTURE_COLORSPACE same_id=true immutable_rgba=true hidden_uv_levelzero=true color_slots_rebound=5 no_op_outer_material_exact=true prior_arcs_exact=true peer_unchanged=true roundtrip_release=true"
    );
}

#[test]
fn r68_texture_colorspace_native_data_slot_admission() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(decoded(ColorSpace::Linear)));
    let peer = e.clone_texture(id).unwrap();
    let tex = view(&e, id);
    let other = view(&e, peer);
    let color = e
        .set_material(None, "texture,emissiveTexture", &[f64::from(id); 2])
        .unwrap();
    for slot in [
        "normalTexture",
        "metallicRoughnessTexture",
        "occlusionTexture",
    ] {
        // No nodes: the unbound material still owns the image.
        let data = e.set_material(None, slot, &[f64::from(id)]).unwrap();
        let before = material(&e, data);
        let old_color = material(&e, color);
        let counts = (e.textures.len(), e.materials.len());
        let scene = e.export_scene_json().unwrap();
        let telemetry = e.telemetry_json();
        assert_eq!(e.texture_users(id).unwrap(), 2);
        retag(&mut e, id, "linear").unwrap();
        assert!(Arc::ptr_eq(&tex, &view(&e, id)) && Arc::ptr_eq(&before, &material(&e, data)));
        assert!(retag(&mut e, id, "srgb").is_err());
        assert!(Arc::ptr_eq(&tex, &view(&e, id)) && Arc::ptr_eq(&before, &material(&e, data)));
        assert!(
            Arc::ptr_eq(&old_color, &material(&e, color)) && Arc::ptr_eq(&other, &view(&e, peer))
        );
        assert_eq!(e.material_values(data, slot).unwrap(), [f64::from(id)]);
        assert_eq!((e.textures.len(), e.materials.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), scene);
        assert_eq!(e.telemetry_json(), telemetry);
        e.set_material(Some(data), slot, &[f64::from(id)]).unwrap();
        e.remove_material(data).unwrap();
        assert_eq!(e.texture_users(id).unwrap(), 1);
    }
    retag(&mut e, id, "srgb").unwrap();
    literal_samples(&view(&e, id), ColorSpace::Srgb);
    literal_samples(&view(&e, peer), ColorSpace::Linear);
    for slot in [
        "normalTexture",
        "metallicRoughnessTexture",
        "occlusionTexture",
    ] {
        assert!(e.set_material(None, slot, &[f64::from(id)]).is_err());
    }
    assert_eq!(
        e.material_values(color, "texture,emissiveTexture").unwrap(),
        [f64::from(id); 2]
    );
    e.remove_material(color).unwrap();
    e.remove_texture(id).unwrap();
    e.remove_texture(peer).unwrap();
    println!(
        "R68_RAW_TEXTURE_COLORSPACE data_slots_individually_denied=3 unbound_materials_count=true linear_noop=true atomic=true prior_admission_retained=true color_retag_after_release=true"
    );
}

#[test]
fn r68_texture_colorspace_native_storage_denials_and_alpha() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(decoded(ColorSpace::Srgb)));
    let compressed = e.textures.insert(Arc::new(compressed()));
    let mipped = e
        .textures
        .insert(Arc::new(decoded(ColorSpace::Srgb).with_mipmaps()));
    let stale = e.clone_texture(id).unwrap();
    e.remove_texture(stale).unwrap();
    let before = [id, compressed, mipped].map(|id| view(&e, id));
    let mip = before[2].mip_level_data(1).unwrap().2.to_vec();
    let count = e.textures.len();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    for (bad, space) in [
        (id, ""),
        (id, "SRGB"),
        (compressed, "linear"),
        (compressed, "srgb"),
        (mipped, "srgb"),
        (mipped, "linear"),
        (stale, "linear"),
        (u32::MAX, "srgb"),
    ] {
        assert!(retag(&mut e, bad, space).is_err());
        assert_eq!(e.textures.len(), count);
        assert_eq!(e.export_scene_json().unwrap(), scene);
        assert_eq!(e.telemetry_json(), telemetry);
        for (id, old) in [id, compressed, mipped].into_iter().zip(before.iter()) {
            assert!(Arc::ptr_eq(old, &view(&e, id)));
        }
    }
    assert_eq!(before[1].compressed_data().unwrap().1[0].data, [0; 16]);
    assert_eq!(before[2].mip_level_data(1).unwrap().2, mip);
    retag(&mut e, id, "linear").unwrap();
    assert_eq!(e.textures.len(), count);
    let pixels = [128, 64, 192, 255, 32, 160, 96, 127];
    let alpha = e
        .create_texture_with_filter(2, 1, pixels.to_vec(), "srgb", "mirror", "clamp", "nearest")
        .unwrap();
    assert_eq!(alpha, stale + 1);
    let old = view(&e, alpha);
    assert_eq!(old.constant_alpha_byte(), None);
    retag(&mut e, alpha, "linear").unwrap();
    let new = view(&e, alpha);
    same_storage(&old, &new);
    assert_eq!(new.rgba(), pixels);
    assert_eq!(new.constant_alpha_byte(), None);
    for uv in [[0.25, 0.5], [0.75, 0.5]] {
        assert_eq!(old.sample(uv)[3], new.sample(uv)[3]);
    }
    assert_eq!(new.sample([0.75, 0.5])[3], 127. / 255.);
    assert_eq!(new.filter(), TextureFilter::Nearest);
    println!(
        "R68_RAW_TEXTURE_COLORSPACE storage_denials=8 compressed_both_tags=true mipped_both_tags=true stale_invalid_atomic=true no_id_consumption=true nonuniform_alpha_exact=true unbound_retag=true"
    );
}
