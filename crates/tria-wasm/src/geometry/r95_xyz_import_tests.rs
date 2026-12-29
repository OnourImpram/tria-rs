//! Desired raw native XYZ importer; old base and assets have no method.
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use super::r95_xyz_import_controls::*;
use super::{Result, TriaEngine};
use std::sync::Arc;
fn import(e: &mut TriaEngine, b: &[u8]) -> Result<u32> {
    e.import_xyz(b)
}
#[test]
fn r95_xyz_raw_owned_exact_clouds() {
    let mut packets = Vec::new();
    let mut e = owner();
    let mut r = owner();
    for (tag, xyz, pcd) in CASES {
        let mut source = unhex(xyz);
        let id = import(&mut e, &source).unwrap();
        let rid = reference(&mut r, tag, pcd);
        let p = check(&allocation(&e, id), &allocation(&r, rid), tag, &unhex(pcd));
        assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), p);
        assert_eq!(e.export_geometry_pcd(id, CAP as u32).unwrap(), unhex(pcd));
        source.fill(0);
        assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), p);
        let clone = e.clone_geometry(id).unwrap();
        e.update_geometry_positions_range(clone, 0, &[-0.5, 0., 0.5], 2048)
            .unwrap();
        assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), p);
        e.remove_geometry(clone).unwrap();
        packets.push(format!("{tag}:{}", hex(&p)));
        e.remove_geometry(id).unwrap();
        r.remove_geometry(rid).unwrap();
    }
    // Fresh equivalent scenes so IDs, node/material state, frame/depth and GLB all compare literally.
    let mut e = owner();
    let mut r = owner();
    let id = import(&mut e, &unhex(CASES[1].1)).unwrap();
    let rid = reference(&mut r, "endpoints", CASES[1].2);
    bind(&mut e, id);
    bind(&mut r, rid);
    let image = frame(&mut e);
    let expected = frame(&mut r);
    assert_eq!(image, expected);
    let bytes = e.export_scene_glb(false).unwrap();
    assert_eq!(bytes, r.export_scene_glb(false).unwrap());
    let depth = image
        .1
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect::<Vec<_>>();
    let hold = allocation(&e, id);
    drop(e);
    assert_eq!(packet(&hold), unhex(END_PACKET));
    println!(
        "R95_XYZ_RAW case=owned packets={} frame={} depth={} glb={} same_pcd=true clone=true retired_copy=true",
        packets.join("|"),
        hex(&image.0),
        hex(&depth),
        hex(&bytes)
    );
}
#[test]
fn r95_xyz_raw_complete_byte_row_and_line_caps() {
    let mut e = owner();
    let mut rows = Vec::new();
    for (tag, size, h) in LIMITS {
        let (b, n, error) = bound_input(tag);
        assert_eq!((b.len(), fnv(&b)), (size, h));
        let before = state(&e);
        if let Some(want) = error {
            assert_eq!(import(&mut e, &b).unwrap_err().0, want);
            assert_eq!(state(&e), before);
        } else {
            let id = import(&mut e, &b).unwrap();
            point_bound(&allocation(&e, id), n);
            e.remove_geometry(id).unwrap();
        }
        rows.push(format!(
            "{tag}:{size}:{h:016x}:{n}:{}",
            hex(error.unwrap_or("").as_bytes())
        ));
    }
    println!(
        "R95_XYZ_RAW case=limits rows={} count=10 exact=true",
        rows.join("|")
    );
}
#[test]
fn r95_xyz_raw_typed_atomic_denials() {
    let mut e = owner();
    let id = import(&mut e, &unhex(CASES[1].1)).unwrap();
    let held = allocation(&e, id);
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    let mut rows = Vec::new();
    for (tag, wire, want) in DENIALS {
        assert_eq!(import(&mut e, &unhex(wire)).unwrap_err().0, want);
        assert_eq!(state(&e), before);
        assert!(Arc::ptr_eq(&held, &allocation(&e, id)));
        rows.push(format!("{tag}:{wire}:{}", hex(want.as_bytes())));
    }
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        unhex(END_PACKET)
    );
    assert_eq!(e.export_scene_glb(false).unwrap(), bytes);
    assert_eq!(frame(&mut e), image);
    assert_eq!(import(&mut e, ONE).unwrap(), id + 1);
    println!(
        "R95_XYZ_RAW case=denials rows={} count=36 exact=true unchanged=true no_id_consumed=true",
        rows.join("|")
    );
}
