use super::r80_texture_region_controls::*;
use super::*;

// The single intended missing-method diagnostic on the accepted old source.
fn edit(e: &mut TriaEngine, id: u32, rect: [u32; 4], data: &[u8], cap: u32) -> Result<()> {
    let [x, y, w, h] = rect;
    e.update_texture_region(id, x, y, w, h, data.to_vec(), cap)
}

#[test]
fn r80_texture_region_native_rectangular_owner() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let (id, clone, m) = views(&mut e);
    let initial = texture(&e, id);
    let peer = texture(&e, clone);
    let old_materials = m.map(|x| material(&e, x));
    let old_wire = e.texture_pixel_snapshot(id, 48).unwrap();
    let count = (e.textures.len(), e.materials.len(), e.stage.materials.len());
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    edit(&mut e, id, [1, 1, 2, 2], &EDIT, 48).unwrap();
    let now = texture(&e, id);
    assert!(!Arc::ptr_eq(&now, &initial));
    assert_eq!(now.constant_alpha_byte(), None);
    assert_eq!(initial.rgba(), OLD);
    assert_eq!(old_wire, packet(&OLD));
    check_views(&e, id, clone, m, &peer, &NEW);
    for x in [
        &old_materials[0].normal_texture,
        &old_materials[0].occlusion_texture,
        &old_materials[1].emissive_texture,
    ] {
        assert!(Arc::ptr_eq(x.as_ref().unwrap(), &initial));
    }
    assert!(Arc::ptr_eq(&old_materials[2], &material(&e, m[2])));
    assert_eq!(
        (e.textures.len(), e.materials.len(), e.stage.materials.len()),
        count
    );
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R80_TEXTURE_REGION_NATIVE rectangle=true exact48=true exact76_wire=true immutable_old=true live_slots3=true clone_isolated=true mixed_alpha=true samples12=true no_render=true"
    );
}

#[test]
fn r80_texture_region_native_noop_edge_restore() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let (id, clone, m) = views(&mut e);
    let peer = texture(&e, clone);
    edit(&mut e, id, [1, 1, 2, 2], &EDIT, 48).unwrap();
    let now = texture(&e, id);
    let bound = m.map(|x| material(&e, x));
    edit(&mut e, id, [1, 1, 2, 2], &EDIT, 48).unwrap();
    assert!(Arc::ptr_eq(&now, &texture(&e, id)));
    assert!(
        m.iter()
            .zip(&bound)
            .all(|(n, a)| Arc::ptr_eq(a, &material(&e, *n)))
    );
    assert!(edit(&mut e, id, [1, 1, 2, 2], &EDIT, 47).is_err());
    assert!(Arc::ptr_eq(&now, &texture(&e, id)));
    edit(&mut e, id, [1, 1, 2, 2], &RESTORE, 48).unwrap();
    check_views(&e, id, clone, m, &peer, &OLD);
    assert_eq!(texture(&e, id).constant_alpha_byte(), Some(255));
    edit(&mut e, id, [3, 0, 1, 1], &[255, 0, 0, 255], 48).unwrap();
    check_views(&e, id, clone, m, &peer, &EDGE);
    let final_view = texture(&e, id);
    let last = m.map(|x| material(&e, x));
    edit(&mut e, id, [0, 0, 4, 3], &EDGE, 48).unwrap();
    assert!(Arc::ptr_eq(&final_view, &texture(&e, id)));
    assert!(
        m.iter()
            .zip(&last)
            .all(|(n, a)| Arc::ptr_eq(a, &material(&e, *n)))
    );
    let next = e
        .create_texture(1, 1, vec![255; 4], "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!(next, clone + 1);
    println!(
        "R80_TEXTURE_REGION_NATIVE edge=true uniform_alpha_restore=true cap_before_noop=true noop_texture_material_arcs=true full_noop=true no_id_consumed=true"
    );
}

#[test]
fn r80_texture_region_native_denials() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let (id, clone, m) = views(&mut e);
    let peer = texture(&e, clone);
    let before = texture(&e, id);
    let mats = m.map(|x| material(&e, x));
    let unsupported_ids = unsupported().map(|t| e.textures.insert(Arc::new(t)));
    let unsupported_arcs = unsupported_ids.map(|n| texture(&e, n));
    let retired = e
        .create_texture(1, 1, vec![255; 4], "srgb", "repeat", "repeat")
        .unwrap();
    e.remove_texture(retired).unwrap();
    let count = (e.textures.len(), e.materials.len(), e.stage.materials.len());
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    for (rect, data, cap) in [
        ([0, 0, 0, 1], &[][..], 48),
        ([0, 0, 1, 0], &[][..], 48),
        ([4, 0, 1, 1], &[1; 4][..], 48),
        ([0, 3, 1, 1], &[1; 4][..], 48),
        ([3, 2, 2, 1], &[1; 8][..], 48),
        ([1, 2, 1, 2], &[1; 8][..], 48),
        ([u32::MAX, 0, 2, 1], &[1; 8][..], 48),
        ([0, u32::MAX, 1, 2], &[1; 8][..], 48),
        ([0, 0, 1, 1], &[1; 3][..], 48),
        ([0, 0, 1, 1], &[1; 5][..], 48),
        ([1, 1, 2, 2], &EDIT[..], 47),
        ([1, 1, 2, 2], &EDIT[..], CAP + 1),
    ] {
        assert!(edit(&mut e, id, rect, data, cap).is_err());
    }
    for n in unsupported_ids {
        assert!(edit(&mut e, n, [0, 0, 1, 1], &[255; 4], CAP).is_err());
    }
    for n in [retired, u32::MAX] {
        assert!(edit(&mut e, n, [0, 0, 1, 1], &[255; 4], 48).is_err());
    }
    assert!(Arc::ptr_eq(&before, &texture(&e, id)));
    assert!(
        m.iter()
            .zip(&mats)
            .all(|(n, a)| Arc::ptr_eq(a, &material(&e, *n)))
    );
    for (n, a) in unsupported_ids.iter().zip(&unsupported_arcs) {
        assert!(Arc::ptr_eq(&texture(&e, *n), a));
    }
    check_views(&e, id, clone, m, &peer, &OLD);
    assert_eq!(
        (e.textures.len(), e.materials.len(), e.stage.materials.len()),
        count
    );
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    let next = e
        .create_texture(1, 1, vec![255; 4], "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!(next, retired + 1);
    println!(
        "R80_TEXTURE_REGION_NATIVE denials=18 unsupported4=true stale2=true overflow=true cap=true payload=true atomic_texture_material_arcs=true state_exact=true no_id_consumed=true"
    );
}
