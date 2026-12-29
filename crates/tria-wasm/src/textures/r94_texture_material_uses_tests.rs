// Prospective desired API. One deliberate missing-method call on old source.
use super::r94_texture_material_uses_controls::*;
use super::*;
use tria::render::{CompressedFormat, CompressedMip};

fn snapshot(e: &TriaEngine, id: u32, max: u32) -> Result<Vec<u32>> {
    e.texture_material_uses(id, max)
}
const T0: [u32; 6] = [0, 63, 1, 63, 2, 1];
const T1: [u32; 2] = [3, 1];
const T2: [u32; 2] = [5, 1];
const REBOUND: [u32; 6] = [0, 63, 1, 52, 2, 1];
const T1_EDIT: [u32; 4] = [1, 1, 3, 1];
const AFTER_REMOVE: [u32; 4] = [1, 52, 2, 1];

#[test]
fn r94_texture_material_uses_native_ordered_owned_and_bounded() {
    let mut f = fixture();
    assert_existing(&f.e);
    let frame = super::r94_texture_material_uses_controls::image(&mut f, RED);
    let s = state(&f.e);
    let textures = [0, 1, 2, 3].map(|id| view(&f.e, id));
    let materials = [0, 1, 2, 3, 5].map(|id| material(&f.e, id));
    let mut first = snapshot(&f.e, 0, 5).unwrap();
    let held = snapshot(&f.e, 0, 65536).unwrap();
    assert_eq!(first, T0);
    assert_eq!(held, T0);
    assert_ne!(first.as_ptr(), held.as_ptr());
    assert_eq!(snapshot(&f.e, 1, 5).unwrap(), T1);
    assert_eq!(snapshot(&f.e, 2, 5).unwrap(), T2);
    assert!(snapshot(&f.e, 3, 5).unwrap().is_empty());
    first.fill(u32::MAX);
    assert_eq!(snapshot(&f.e, 0, 5).unwrap(), T0);
    assert_eq!(held, T0);
    assert_eq!(s, state(&f.e));
    for (id, a) in [0, 1, 2, 3].into_iter().zip(textures) {
        assert!(Arc::ptr_eq(&a, &view(&f.e, id)));
    }
    for (id, a) in [0, 1, 2, 3, 5].into_iter().zip(materials) {
        assert!(Arc::ptr_eq(&a, &material(&f.e, id)));
    }
    assert_eq!(
        super::r94_texture_material_uses_controls::image(&mut f, RED),
        frame
    );
    println!(
        "R94_TEXTURE_USES_NATIVE INITIAL_PACKET {:?}",
        [T0.to_vec(), T1.to_vec(), T2.to_vec(), vec![]]
    );
    println!(
        "R94_TEXTURE_USES_NATIVE ORDERED exact_rows=true all_live_budget=true distinct_material_handles=true independent_texture_view=true one_material_multiple_slots=true owned=true no_mutation=true"
    );
}
#[test]
fn r94_texture_material_uses_native_live_edits_and_retirement() {
    let mut f = fixture();
    let old = snapshot(&f.e, 0, 5).unwrap();
    let peer = view(&f.e, 1);
    rebind(&mut f.e);
    assert_eq!(snapshot(&f.e, 0, 5).unwrap(), REBOUND);
    assert_eq!(snapshot(&f.e, 1, 5).unwrap(), T1_EDIT);
    f.e.remove_material(0).unwrap();
    assert_eq!(snapshot(&f.e, 0, 4).unwrap(), AFTER_REMOVE);
    assert_eq!(snapshot(&f.e, 1, 4).unwrap(), T1_EDIT);
    f.e.set_texture_sampling(0, Some("repeat".into()), None, None)
        .unwrap();
    assert_eq!(snapshot(&f.e, 0, 4).unwrap(), AFTER_REMOVE);
    f.e.update_texture(0, 1, 1, GREEN.to_vec()).unwrap();
    assert_eq!(view(&f.e, 0).rgba(), GREEN);
    assert_eq!(snapshot(&f.e, 0, 4).unwrap(), AFTER_REMOVE);
    assert!(Arc::ptr_eq(&peer, &view(&f.e, 1)));
    assert_eq!(peer.rgba(), RED);
    assert_eq!(
        super::r94_texture_material_uses_controls::image(&mut f, GREEN),
        expected(GREEN)
    );
    release_data(&mut f.e);
    f.e.set_texture_color_space(0, "srgb").unwrap();
    assert_eq!(snapshot(&f.e, 0, 4).unwrap(), [2, 1]);
    assert_eq!(snapshot(&f.e, 1, 4).unwrap(), T1_EDIT);
    assert_eq!(old, T0);
    assert!(f.e.remove_texture(0).is_err());
    f.e.remove_node(f.a).unwrap();
    f.e.remove_node(f.b).unwrap();
    f.e.remove_material(2).unwrap();
    assert!(snapshot(&f.e, 0, 3).unwrap().is_empty());
    f.e.remove_texture(0).unwrap();
    assert!(snapshot(&f.e, 0, 3).is_err());
    f.e.remove_texture(3).unwrap();
    assert!(snapshot(&f.e, 3, 3).is_err());
    assert_eq!(image_id(&mut f.e), 4);
    assert!(snapshot(&f.e, 4, 3).unwrap().is_empty());
    assert_eq!(snapshot(&f.e, 1, 3).unwrap(), T1_EDIT);
    assert_eq!(old, T0);
    // Real stored compressed/mip images: reference observation is not decoding.
    let mut e = TriaEngine::new(16, 16).unwrap();
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![17; 16],
        }],
    )
    .unwrap();
    let c = e.textures.insert(Arc::new(compressed));
    let m = e.textures.insert(Arc::new(
        Texture::new(2, 2, RED.repeat(4)).unwrap().with_mipmaps(),
    ));
    let a = e.set_material(None, "texture", &[f64::from(c)]).unwrap();
    let b = e.set_material(None, "texture", &[f64::from(m)]).unwrap();
    assert_eq!([c, m, a, b], [0, 1, 0, 1]);
    assert_eq!(snapshot(&e, c, 2).unwrap(), [0, 1]);
    assert_eq!(snapshot(&e, m, 2).unwrap(), [1, 1]);
    assert!(e.texture_pixel_snapshot(c, 64).is_err());
    assert_eq!(view(&e, c).compressed_data().unwrap().1[0].data, [17; 16]);
    assert!(view(&e, m).mip_levels() > 1);
    println!(
        "R94_TEXTURE_USES_NATIVE EDIT_PACKET {:?}",
        [
            REBOUND.to_vec(),
            T1_EDIT.to_vec(),
            AFTER_REMOVE.to_vec(),
            vec![2, 1],
            vec![],
            T1_EDIT.to_vec(),
            vec![0, 1],
            vec![1, 1]
        ]
    );
    println!(
        "R94_TEXTURE_USES_NATIVE EDIT current_rebind=true same_id_sampling_pixels=true prior_owned=true real_remove=true retired_denied=true next_id=true compressed_and_mip_references=true no_decode=true"
    );
}
#[test]
fn r94_texture_material_uses_native_atomic_denials_and_sparse_limit() {
    let mut f = fixture();
    let before = state(&f.e);
    let current = view(&f.e, 0);
    let owner = material(&f.e, 1);
    // Full live table budget is required even for an unused image.
    for (id, cap) in [
        (0, 0),
        (0, 4),
        (3, 0),
        (3, 4),
        (0, 65537),
        (0, u32::MAX),
        (4, 5),
        (u32::MAX, 5),
    ] {
        assert!(snapshot(&f.e, id, cap).is_err());
    }
    assert_eq!(state(&f.e), before);
    assert!(Arc::ptr_eq(&current, &view(&f.e, 0)) && Arc::ptr_eq(&owner, &material(&f.e, 1)));
    // Corrupt only the private registry in the test. Neither failed query
    // may skip a malformed unrelated registered material or mutate it.
    let orphan = f.e.stage.materials.insert(Material::default());
    drop(f.e.stage.materials.remove(orphan).unwrap());
    let stale = f.e.materials.insert(orphan);
    assert_eq!(stale, 6);
    assert!(snapshot(&f.e, 3, 6).is_err());
    assert_eq!(f.e.materials.len(), 6);
    assert_eq!(*f.e.materials.get(stale).unwrap(), orphan);
    f.e.materials.remove(stale).unwrap();
    let handle = *f.e.materials.get(5).unwrap();
    let duplicate = f.e.materials.insert(handle);
    assert_eq!(duplicate, 7);
    assert!(snapshot(&f.e, 3, 6).is_err());
    assert_eq!(*f.e.materials.get(duplicate).unwrap(), handle);
    f.e.materials.remove(duplicate).unwrap();
    assert_eq!(snapshot(&f.e, 0, 5).unwrap(), T0);
    assert_eq!(state(&f.e).json, before.json);
    assert_eq!(f.e.set_material(None, "", &[]).unwrap(), 8);
    assert_eq!(image_id(&mut f.e), 4);
    let mut empty = TriaEngine::new(16, 16).unwrap();
    let id = image_id(&mut empty);
    assert!(snapshot(&empty, id, 0).unwrap().is_empty());
    assert!(snapshot(&empty, id, 65536).unwrap().is_empty());
    for i in 0..257 {
        assert_eq!(empty.set_material(None, "", &[]).unwrap(), i);
    }
    assert!(snapshot(&empty, id, 256).is_err());
    assert!(snapshot(&empty, id, 257).unwrap().is_empty());
    empty.set_material(Some(256), "texture", &[0.]).unwrap();
    assert_eq!(snapshot(&empty, id, 257).unwrap(), [256, 1]);
    assert!(snapshot(&empty, id, 256).is_err());
    assert_eq!(empty.set_material(None, "", &[]).unwrap(), 257);
    println!(
        "R94_TEXTURE_USES_NATIVE LIMIT_PACKET {:?}",
        [vec![], vec![256, 1]]
    );
    println!(
        "R94_TEXTURE_USES_NATIVE DENIALS typed=12 private_stale_and_duplicate=true unrelated_budget=true sparse_cap=true empty_zero=true next_ids_exact=true no_partial=true"
    );
}
