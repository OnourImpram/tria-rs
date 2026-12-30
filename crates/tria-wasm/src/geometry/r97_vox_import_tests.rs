//! Desired raw VOX importer; old base and assets have no method.
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use super::r97_vox_import_controls::*;
use super::{Result, TriaEngine};
use std::sync::Arc;
fn import(e: &mut TriaEngine, b: &[u8]) -> Result<u32> {
    e.import_vox(b)
}
#[test]
fn r97_vox_raw_owned_surface() {
    let mut e = owner();
    let mut r = owner();
    let mut rows = Vec::new();
    for (tag, vox, ply, gold) in CASES {
        let mut source = unhex(vox);
        let id = import(&mut e, &source).unwrap();
        let rid = r.import_ply(&unhex(ply)).unwrap();
        let p = check(&allocation(&e, id), &allocation(&r, rid), gold);
        source.fill(0);
        assert_eq!(e.geometry_attributes_snapshot(id, 65536).unwrap(), p);
        let clone = e.clone_geometry(id).unwrap();
        e.update_geometry_positions_range(clone, 0, &[-0.5, 0., 0.5], 65536)
            .unwrap();
        assert_eq!(e.geometry_attributes_snapshot(id, 65536).unwrap(), p);
        e.remove_geometry(clone).unwrap();
        e.remove_geometry(id).unwrap();
        r.remove_geometry(rid).unwrap();
        rows.push(format!("{tag}:{}", hex(&p)));
    }
    let (_, vox, ply, gold) = CASES
        .iter()
        .find(|r| r.0 == "different-adjacent")
        .copied()
        .unwrap();
    let mut e = owner();
    let mut r = owner();
    let id = import(&mut e, &unhex(vox)).unwrap();
    let rid = r.import_ply(&unhex(ply)).unwrap();
    attach(&mut e, id);
    attach(&mut r, rid);
    let image = frame(&mut e);
    assert_eq!(image, frame(&mut r));
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(glb, r.export_scene_glb(false).unwrap());
    let hold = allocation(&e, id);
    drop(e);
    assert_eq!(packet(&hold), unhex(gold.unwrap()));
    let dep = image
        .1
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect::<Vec<_>>();
    println!(
        "R97_VOX_RAW case=owned packets={} frame={} depth={} glb={} same_ply=true clone=true retired_copy=true",
        rows.join("|"),
        hex(&image.0),
        hex(&dep),
        hex(&glb)
    );
}
#[test]
fn r97_vox_raw_bounded() {
    let mut e = owner();
    let mut rows = Vec::new();
    for (tag, size, h, n, ni, gold, error) in LIMITS {
        let b = bound_input(tag);
        assert_eq!(b.len(), size);
        assert_eq!(fnv(&b), h);
        let before = state(&e);
        if let Some(want) = error {
            assert_eq!(import(&mut e, &b).unwrap_err().0, want);
        } else {
            let id = import(&mut e, &b).unwrap();
            assert_bound(&allocation(&e, id), n, ni, gold);
            e.remove_geometry(id).unwrap();
        }
        assert_eq!(state(&e), before);
        rows.push(format!(
            "{tag}:{size}:{h:016x}:{n}:{ni}:{gold:016x}:{}",
            hex(error.unwrap_or("").as_bytes())
        ));
    }
    println!(
        "R97_VOX_RAW case=limits rows={} count=8 exact=true",
        rows.join("|")
    );
}
#[test]
fn r97_vox_raw_exact_atomic_denials() {
    let (_, vox, _, gold) = CASES
        .iter()
        .find(|r| r.0 == "different-adjacent")
        .copied()
        .unwrap();
    let mut e = owner();
    let id = import(&mut e, &unhex(vox)).unwrap();
    let held = allocation(&e, id);
    attach(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let mut rows = Vec::new();
    for (tag, wire, want) in DENIALS {
        assert_eq!(import(&mut e, &unhex(wire)).unwrap_err().0, want);
        assert_eq!(state(&e), before);
        assert!(Arc::ptr_eq(&held, &allocation(&e, id)));
        rows.push(format!("{tag}:{wire}:{}", hex(want.as_bytes())));
    }
    assert_eq!(
        e.geometry_attributes_snapshot(id, 65536).unwrap(),
        unhex(gold.unwrap())
    );
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    assert_eq!(import(&mut e, &unhex(vox)).unwrap(), id + 1);
    println!(
        "R97_VOX_RAW case=denials rows={} count=43 exact=true unchanged=true no_id_consumed=true",
        rows.join("|")
    );
}
