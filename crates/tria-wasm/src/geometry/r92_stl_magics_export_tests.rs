//! Desired new raw bridge, existing colored STL import remains unchanged.
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use super::r92_stl_magics_export_controls::{CAP, bind, gold, hex};
use super::{Geometry, MeshData, Result, TriaEngine};
use std::sync::Arc;
fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_stl_magics(id, cap)
}
fn install(e: &mut TriaEngine, m: MeshData) -> u32 {
    let h = e.stage.meshes.insert(m);
    e.geometries.insert(Geometry::imported(h))
}
#[test]
fn r92_stl_magics_raw_owned_roundtrip() {
    let mut e = owner();
    let a = gold(false, false);
    let b = gold(true, false);
    let id = e.import_stl(&a).unwrap();
    let t = e.import_stl(&b).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    let arc = allocation(&e, id);
    let packet = e.geometry_attributes_snapshot(id, 2048).unwrap();
    let one = export(&e, id, 234).unwrap();
    let mut two = export(&e, id, CAP).unwrap();
    let tr = export(&e, t, 184).unwrap();
    assert_eq!(one, a);
    assert_eq!(two, one);
    assert_eq!(tr, b);
    two.fill(0);
    assert_eq!(export(&e, id, CAP).unwrap(), a);
    assert!(Arc::ptr_eq(&arc, &allocation(&e, id)));
    assert_eq!(state(&e), before);
    assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), packet);
    assert_eq!(e.export_scene_glb(false).unwrap(), bytes);
    assert_eq!(frame(&mut e), image);
    let copy = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(id, 7, &[3.25, 0., 0.], 2048)
        .unwrap();
    let edited = export(&e, id, CAP).unwrap();
    assert_eq!(edited, gold(false, true));
    assert_eq!(export(&e, copy, CAP).unwrap(), one);
    let reopened = e.import_stl(&one).unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(reopened, 2048).unwrap(),
        packet
    );
    e.remove_geometry(reopened).unwrap();
    e.remove_geometry(copy).unwrap();
    drop(e);
    assert_eq!(one, a);
    assert!(two.iter().all(|&x| x == 0));
    println!(
        "R92_STL_MAGICS_RAW case=owned colored={} transparent={} edited={} immutable=true owned=true reopened=true clone=true",
        hex(&one),
        hex(&tr),
        hex(&edited)
    );
}
#[test]
fn r92_stl_magics_raw_exact_atomic_denials() {
    let mut e = owner();
    let id = e.import_stl(&gold(false, false)).unwrap();
    let base = allocation(&e, id);
    let mut bad = (*base).clone();
    bad.set_colors(None).unwrap();
    let none = install(&mut e, bad);
    let mut bad = (*base).clone();
    let mut c = bad.colors().unwrap().to_vec();
    c[0][0] = 0.;
    bad.set_colors(Some(c)).unwrap();
    let gradient = install(&mut e, bad);
    let mut bad = (*base).clone();
    let mut c = bad.colors().unwrap().to_vec();
    for x in &mut c {
        x[3] = 0.5;
    }
    bad.set_colors(Some(c)).unwrap();
    let alpha = install(&mut e, bad);
    let mut bad = (*base).clone();
    let mut c = bad.colors().unwrap().to_vec();
    for &i in &bad.indices()[..3] {
        c[i as usize][0] = 0.5;
    }
    bad.set_colors(Some(c)).unwrap();
    let rgb = install(&mut e, bad);
    let mut bad = (*base).clone();
    bad.set_source_uv0(Some(vec![[0.; 2]; bad.vertices().len()]))
        .unwrap();
    let extra = install(&mut e, bad);
    let stale = e.clone_geometry(id).unwrap();
    e.remove_geometry(stale).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    for (g, cap, want) in [
        (none, CAP, "STL Magics export requires a color stream"),
        (
            gradient,
            CAP,
            "STL Magics export requires bit-identical facet colors",
        ),
        (
            alpha,
            CAP,
            "STL Magics export requires common exactly representable alpha8",
        ),
        (
            rgb,
            CAP,
            "STL Magics export requires exactly representable sRGB555 or one sRGB8 default",
        ),
        (
            extra,
            CAP,
            "STL Magics export would omit an extra vertex stream",
        ),
        (id, 0, "STL Magics export exceeds maxBytes (0)"),
        (id, 233, "STL Magics export exceeds maxBytes (233)"),
        (id, CAP + 1, "STL Magics export maxBytes exceeds 8 MiB"),
    ] {
        let hold = allocation(&e, g);
        assert_eq!(export(&e, g, cap).unwrap_err().0, want);
        assert!(Arc::ptr_eq(&hold, &allocation(&e, g)));
        assert_eq!(state(&e), before);
    }
    for g in [stale, u32::MAX] {
        assert!(export(&e, g, CAP).is_err());
        assert_eq!(state(&e), before);
    }
    assert!(Arc::ptr_eq(&base, &allocation(&e, id)));
    assert_eq!(export(&e, id, 234).unwrap(), gold(false, false));
    assert_eq!(e.export_scene_glb(false).unwrap(), bytes);
    assert_eq!(frame(&mut e), image);
    assert_eq!(e.import_stl(&gold(true, false)).unwrap(), stale + 1);
    println!(
        "R92_STL_MAGICS_RAW case=denials lossy=5 caps=3 stale=2 exact_errors=true unchanged=true no_id_consumed=true"
    );
}
