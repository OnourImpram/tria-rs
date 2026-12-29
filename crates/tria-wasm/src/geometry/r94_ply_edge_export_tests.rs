//! Desired explicit raw edge exporter, no prior API existed.
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use super::r94_ply_edge_export_controls::{CAP, COLOR, bind, gold, hex, packet};
use super::{Geometry, MeshData, Result, Topology, TriaEngine};
use std::sync::Arc;
fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_ply_edges(id, cap)
}
fn install(e: &mut TriaEngine, m: MeshData) -> u32 {
    let h = e.stage.meshes.insert(m);
    e.geometries.insert(Geometry::imported(h))
}
#[test]
fn r94_ply_edges_raw_owned_roundtrip() {
    let mut e = owner();
    let color = gold(true, false);
    let plain = gold(false, false);
    let id = e.import_ply(&color).unwrap();
    let p = e.import_ply(&plain).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    let held = allocation(&e, id);
    let a = export(&e, id, 639).unwrap();
    let mut b = export(&e, id, CAP).unwrap();
    let c = export(&e, p, 478).unwrap();
    assert_eq!(a, color);
    assert_eq!(b, a);
    assert_eq!(c, plain);
    b.fill(0);
    assert_eq!(export(&e, id, CAP).unwrap(), a);
    assert!(Arc::ptr_eq(&held, &allocation(&e, id)));
    assert_eq!(state(&e), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), bytes);
    assert_eq!(frame(&mut e), image);
    let clone = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(id, 3, &[1.125, 0.5, 0.25], 2048)
        .unwrap();
    let edited = export(&e, id, CAP).unwrap();
    assert_eq!(edited, gold(true, true));
    assert_eq!(export(&e, clone, CAP).unwrap(), a);
    let reopened = e.import_ply(&a).unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(reopened, 2048).unwrap(),
        packet(true, false)
    );
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        packet(true, true)
    );
    drop(e);
    assert_eq!(a, color);
    assert!(b.iter().all(|&x| x == 0));
    println!(
        "R94_PLY_EDGES_RAW case=owned plain={} colored={} edited={} owned=true immutable=true reopened=true clone=true",
        hex(&c),
        hex(&a),
        hex(&edited)
    );
}
#[test]
fn r94_ply_edges_raw_exact_atomic_denials() {
    let mut e = owner();
    let id = e.import_ply(&gold(true, false)).unwrap();
    let base = allocation(&e, id);
    let mut cases = Vec::new();
    let mut bad = (*base).clone();
    bad.set_source_uv0(Some(vec![[0.; 2]; 5])).unwrap();
    cases.push((
        install(&mut e, bad),
        "PLY edge export would omit an extra vertex stream",
    ));
    let mut bad = (*base).clone();
    let mut c = COLOR;
    c[0][3] = 1.125;
    bad.set_colors(Some(c.to_vec())).unwrap();
    cases.push((
        install(&mut e, bad),
        "PLY edge export requires linear RGBA in [0, 1]",
    ));
    for (topo, indices) in [
        (Topology::TriangleList, vec![0, 1, 2]),
        (Topology::PointList, vec![0]),
        (Topology::LineList, vec![]),
    ] {
        let bad =
            MeshData::from_vertices_with_topology(base.vertices().to_vec(), indices, topo).unwrap();
        cases.push((
            install(&mut e, bad),
            "PLY edge export requires nonempty lines",
        ));
    }
    let p = e.import_ply(&gold(false, false)).unwrap();
    let stale = e.clone_geometry(id).unwrap();
    e.remove_geometry(stale).unwrap();
    bind(&mut e, id);
    let before = state(&e);
    let image = frame(&mut e);
    let bytes = e.export_scene_glb(false).unwrap();
    let caps = [
        (id, 0, "PLY edge export exceeds maxBytes (0)"),
        (id, 638, "PLY edge export exceeds maxBytes (638)"),
        (p, 477, "PLY edge export exceeds maxBytes (477)"),
        (id, CAP + 1, "PLY edge export maxBytes exceeds 8 MiB"),
    ];
    for (g, cap, want) in cases.into_iter().map(|(g, w)| (g, CAP, w)).chain(caps) {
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
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        packet(true, false)
    );
    assert_eq!(e.export_scene_glb(false).unwrap(), bytes);
    assert_eq!(frame(&mut e), image);
    assert_eq!(e.import_ply(&gold(false, false)).unwrap(), stale + 1);
    println!(
        "R94_PLY_EDGES_RAW case=denials lossy=5 caps=4 stale=2 exact_errors=true unchanged=true no_id_consumed=true"
    );
}
