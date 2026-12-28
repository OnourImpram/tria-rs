//! Desired raw owned PCD writer; historical bridge method is absent.
use super::r82_pcd_import_controls::{allocation, bind, frame, owner, state};
use super::r89_pcd_export_controls::{PCD_CAP, gold, hex_bytes};
use super::*;
use std::sync::Arc;
fn install_mesh(e: &mut TriaEngine, m: MeshData) -> u32 {
    let h = e.stage.meshes.insert(m);
    e.geometries.insert(Geometry::imported(h))
}
fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_pcd(id, cap)
}
#[test]
fn r89_pcd_export_raw_local_owned_roundtrip() {
    let mut e = owner();
    let input = gold(true, false);
    let id = e.import_pcd(&input).unwrap();
    let plain = e.import_pcd(&gold(false, false)).unwrap();
    let _node = bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let old = allocation(&e, id);
    let packet = e.geometry_attributes_snapshot(id, 1024).unwrap();
    let a = export(&e, id, 297).unwrap();
    let mut b = export(&e, id, PCD_CAP).unwrap();
    let p = export(&e, plain, 271).unwrap();
    assert_eq!(a, input);
    assert_eq!(b, a);
    assert_eq!(p, gold(false, false));
    b.fill(0);
    assert_eq!(export(&e, id, PCD_CAP).unwrap(), a);
    assert!(Arc::ptr_eq(&old, &allocation(&e, id)));
    assert_eq!(e.geometry_attributes_snapshot(id, 1024).unwrap(), packet);
    assert_eq!(state(&e), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    let copy = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(id, 1, &[0.5, -0.5, 0.25], 1024)
        .unwrap();
    let updated = export(&e, id, PCD_CAP).unwrap();
    assert_eq!(updated, gold(true, true));
    assert_eq!(export(&e, copy, PCD_CAP).unwrap(), a);
    let reopened = e.import_pcd(&a).unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(reopened, 1024).unwrap(),
        packet
    );
    e.remove_geometry(reopened).unwrap();
    e.remove_geometry(copy).unwrap();
    drop(e);
    assert_eq!(a, input);
    assert!(b.iter().all(|&x| x == 0));
    println!(
        "R89_PCD_EXPORT_RAW case=owned colored={} plain={} edited={} local=true immutable=true copied=true reopened=true",
        hex_bytes(&a),
        hex_bytes(&p),
        hex_bytes(&updated)
    );
}
#[test]
fn r89_pcd_export_raw_typed_atomic_denials() {
    let mut e = owner();
    let id = e.import_pcd(&gold(true, false)).unwrap();
    let base = allocation(&e, id);
    let mut bad = (*base).clone();
    bad.set_colors(Some(vec![[0.5, 0., 1., 1.]; 4])).unwrap();
    let c = install_mesh(&mut e, bad);
    let bad = MeshData::from_points(base.vertices().to_vec(), vec![1, 0, 2, 3]).unwrap();
    let reordered = install_mesh(&mut e, bad);
    let mut verts = base.vertices().to_vec();
    verts[0].uv = [-0., 0.];
    let bad = MeshData::from_points(verts, vec![0, 1, 2, 3]).unwrap();
    let uv = install_mesh(&mut e, bad);
    let mut bad = (*base).clone();
    bad.set_source_uv0(Some(vec![[0.; 2]; 4])).unwrap();
    let extra = install_mesh(&mut e, bad);
    let stale = e.clone_geometry(id).unwrap();
    e.remove_geometry(stale).unwrap();
    let _node = bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    for (g, cap, want) in [
        (
            c,
            PCD_CAP,
            "PCD export requires opaque exactly representable sRGB8 colors",
        ),
        (
            reordered,
            PCD_CAP,
            "PCD export requires identity-indexed nonempty points",
        ),
        (uv, PCD_CAP, "PCD export requires bitwise zero primary UVs"),
        (
            extra,
            PCD_CAP,
            "PCD export would omit an extra vertex stream",
        ),
        (id, 0, "PCD export exceeds maxBytes (0)"),
        (id, 296, "PCD export exceeds maxBytes (296)"),
        (id, PCD_CAP + 1, "PCD export maxBytes exceeds 8 MiB"),
    ] {
        let retained = allocation(&e, g);
        let err = export(&e, g, cap).unwrap_err();
        assert_eq!(err.0, want);
        assert!(Arc::ptr_eq(&retained, &allocation(&e, g)));
        assert_eq!(state(&e), before);
    }
    for g in [stale, u32::MAX] {
        assert!(export(&e, g, PCD_CAP).is_err());
        assert_eq!(state(&e), before);
    }
    assert!(Arc::ptr_eq(&base, &allocation(&e, id)));
    assert_eq!(export(&e, id, 297).unwrap(), gold(true, false));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    assert_eq!(e.import_pcd(&gold(false, false)).unwrap(), stale + 1);
    println!(
        "R89_PCD_EXPORT_RAW case=denials lossy=4 caps=3 stale=2 exact_errors=true immutable=true no_id_consumed=true"
    );
}
