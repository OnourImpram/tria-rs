// Desired-only additive fixed-size metadata observation.
use super::r90_texture_metadata_controls::*;
use super::*;
use tria::render::CompressedFormat;

fn snapshot(e: &TriaEngine, id: u32) -> Result<Vec<u32>> {
    e.texture_metadata_snapshot(id)
}

fn exact(e: &TriaEngine, id: u32, name: &str, want: [u32; 12]) -> Vec<u32> {
    let view_before = view(e, id);
    let n = snapshot(e, id).unwrap();
    assert_eq!(n, want);
    assert!(Arc::ptr_eq(&view_before, &view(e, id)));
    println!("R90_TEXTURE_META_NATIVE PACKET {name} words={n:?}");
    n
}

#[test]
fn r90_texture_metadata_native_decoded_current() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(decoded(&PIXELS)));
    let clone = e.clone_texture(id).unwrap();
    let m = e.set_material(None, "texture", &[f64::from(id)]).unwrap();
    let initial = view(&e, id);
    let peer = view(&e, clone);
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let mut a = exact(&e, id, "initial", [2, 2, 1, 1, 2, 0, 1, 1, 2, 0, 1, 255]);
    let b = exact(&e, clone, "clone", [2, 2, 1, 1, 2, 0, 1, 1, 2, 0, 1, 255]);
    a.fill(u32::MAX);
    assert_eq!(
        snapshot(&e, id).unwrap(),
        [2, 2, 1, 1, 2, 0, 1, 1, 2, 0, 1, 255]
    );
    assert!(Arc::ptr_eq(&initial, &view(&e, id)));
    e.set_texture_sampling(id, Some("repeat".into()), None, None)
        .unwrap();
    exact(&e, id, "wrap", [2, 2, 1, 0, 2, 0, 1, 1, 2, 0, 1, 255]);
    e.update_texture(id, 2, 2, VARY.to_vec()).unwrap();
    exact(&e, id, "vary", [2, 2, 1, 0, 2, 0, 1, 1, 2, 0, 0, 0]);
    e.set_texture_sampling(id, None, None, Some("nearest".into()))
        .unwrap();
    exact(&e, id, "nearest", [2, 2, 1, 0, 2, 1, 0, 1, 2, 0, 0, 0]);
    e.update_texture(id, 2, 1, ZERO.to_vec()).unwrap();
    exact(&e, id, "uniform-zero", [2, 1, 1, 0, 2, 1, 0, 1, 2, 0, 1, 0]);
    e.set_texture_color_space(id, "srgb").unwrap();
    exact(&e, id, "srgb", [2, 1, 0, 0, 2, 1, 0, 1, 2, 0, 1, 0]);
    assert_eq!(snapshot(&e, clone).unwrap(), b);
    assert_eq!(b, [2, 2, 1, 1, 2, 0, 1, 1, 2, 0, 1, 255]);
    assert_eq!(
        e.texture_pixel_snapshot(id, 8).unwrap(),
        packet([2, 1, 0, 0, 2, 1, 0], &ZERO)
    );
    assert_eq!(
        e.texture_pixel_snapshot(clone, 16).unwrap(),
        packet([2, 2, 1, 1, 2, 0, 1], &PIXELS)
    );
    assert!(Arc::ptr_eq(&peer, &view(&e, clone)));
    assert!(Arc::ptr_eq(
        held_material(&e, m).texture.as_ref().unwrap(),
        &view(&e, id)
    ));
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.textures.len(), 2);
    println!(
        "R90_TEXTURE_META_NATIVE decoded=true owned_words=true old_pixel_wire=true independent_clone=true current_alpha=true current_sampler=true current_size=true material_identity=true no_render=true"
    );
}

#[test]
fn r90_texture_metadata_native_storage_families() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e.textures.insert(Arc::new(pyramid()));
    let owned = exact(
        &e,
        id,
        "decoded-mips",
        [3, 5, 0, 0, 0, 1, 0, 3, 3, 0, 1, 37],
    );
    assert_eq!(
        e.texture_pixel_snapshot(id, 60).unwrap(),
        packet([3, 5, 0, 0, 0, 1, 0], &[7, 11, 19, 37].repeat(15))
    );
    for (format, family, color, levels, name) in [
        (CompressedFormat::Bc7RgbaUnorm, 1, 1, 2, "bc7-linear"),
        (CompressedFormat::Bc7RgbaUnormSrgb, 1, 0, 4, "bc7-srgb"),
        (CompressedFormat::Etc2Rgba8Unorm, 2, 1, 1, "etc2-linear"),
        (CompressedFormat::Etc2Rgba8UnormSrgb, 2, 0, 3, "etc2-srgb"),
        (CompressedFormat::Astc4x4RgbaUnorm, 3, 1, 4, "astc-linear"),
        (CompressedFormat::Astc4x4RgbaUnormSrgb, 3, 0, 2, "astc-srgb"),
    ] {
        let id = e.textures.insert(Arc::new(compressed(format, levels)));
        let t = view(&e, id);
        let (stored, mips) = t.compressed_data().unwrap();
        assert_eq!(stored, format);
        let original = mips.iter().map(|m| m.data.clone()).collect::<Vec<_>>();
        exact(
            &e,
            id,
            name,
            [8, 4, color, 2, 1, 0, 1, levels, 4, family, 0, 0],
        );
        assert_eq!(e.texture_size(id).unwrap(), [8, 4]);
        assert!(
            e.texture_pixel_snapshot(id, CAP)
                .unwrap_err()
                .0
                .contains("compressed")
        );
        assert_eq!(t.rgba(), [255; 4]);
        assert_eq!(t.constant_alpha_byte(), None);
        assert_eq!(
            original,
            view(&e, id)
                .compressed_data()
                .unwrap()
                .1
                .iter()
                .map(|m| m.data.clone())
                .collect::<Vec<_>>()
        );
        assert!(Arc::ptr_eq(&t, &view(&e, id)));
    }
    assert_eq!(owned, [3, 5, 0, 0, 0, 1, 0, 3, 3, 0, 1, 37]);
    println!(
        "R90_TEXTURE_META_NATIVE stored_decoded_mips=true compressed_families6=true partial_full_mips=true encoding_exact=true no_placeholder_alpha=true no_decode=true no_render=true"
    );
}

#[test]
fn r90_texture_metadata_native_denials_and_ownership() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let id = e
        .create_texture(2, 1, ZERO.to_vec(), "srgb", "repeat", "repeat")
        .unwrap();
    let state = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let held = view(&e, id);
    let a = exact(&e, id, "zero-alpha", [2, 1, 0, 0, 0, 0, 0, 1, 2, 0, 1, 0]);
    for x in [id + 1, u32::MAX] {
        assert!(snapshot(&e, x).unwrap_err().0.contains("textureId"));
        assert!(Arc::ptr_eq(&held, &view(&e, id)));
    }
    assert_eq!(e.export_scene_json().unwrap(), state);
    assert_eq!(e.telemetry_json(), telemetry);
    e.remove_texture(id).unwrap();
    assert!(snapshot(&e, id).unwrap_err().0.contains("textureId"));
    let next = e
        .create_texture(2, 1, ZERO.to_vec(), "srgb", "repeat", "repeat")
        .unwrap();
    assert_eq!(next, id + 1);
    exact(&e, next, "fresh", [2, 1, 0, 0, 0, 0, 0, 1, 2, 0, 1, 0]);
    assert_eq!(a, [2, 1, 0, 0, 0, 0, 0, 1, 2, 0, 1, 0]);
    drop(e);
    assert_eq!(a[11], 0);
    println!(
        "R90_TEXTURE_META_NATIVE stale_denied=true missing_denied=true max_id_denied=true atomic=true next_id=true owned_after_remove_and_drop=true"
    );
}
