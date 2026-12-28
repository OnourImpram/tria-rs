//! Desired bounded local UTF-8 OBJ bridge; old projection excludes this module.
use super::r84_obj_export_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::{MorphTarget, to_obj, to_obj_bounded};
fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_obj(id, cap)
}

#[test]
fn r84_obj_export_native_owned_all_topologies_and_edit() {
    let mut e = owner();
    for (topology, ix, wire) in cases() {
        let m = mesh(topology, ix);
        let g = install(&mut e, m.clone());
        let n = wire.len() as u32;
        for cap in [n, CAP] {
            assert_eq!(to_obj_bounded(&m, cap as usize).unwrap(), wire.as_bytes());
            assert_eq!(export(&e, g, cap).unwrap(), wire.as_bytes());
        }
        assert!(to_obj_bounded(&m, n as usize - 1).is_err());
        assert!(export(&e, g, n - 1).is_err());
        let mut colored = mesh(topology, ix);
        colored.set_colors(Some(COLORS.to_vec())).unwrap();
        let c = install(&mut e, colored.clone());
        let bytes = to_obj_bounded(&colored, CAP as usize).unwrap();
        assert_eq!(bytes, to_obj(&colored).unwrap().as_bytes());
        rgb_rows(std::str::from_utf8(&bytes).unwrap());
        assert_eq!(export(&e, c, CAP).unwrap(), bytes);
    }
    let g = install(&mut e, mesh(Topology::TriangleList, &TRI));
    bind(&mut e, g);
    let image = frame(&mut e);
    let prior = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let original = allocation(&e, g);
    let bytes = export(&e, g, CAP).unwrap();
    let mut second = export(&e, g, CAP).unwrap();
    second.fill(0);
    assert_eq!(bytes, TRI_WIRE.as_bytes());
    assert_eq!(export(&e, g, CAP).unwrap(), TRI_WIRE.as_bytes());
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(state(&e), prior);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    let clone = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(export(&e, g, CAP).unwrap(), EDITED_WIRE.as_bytes());
    assert_eq!(export(&e, clone, CAP).unwrap(), TRI_WIRE.as_bytes());
    assert_eq!(
        to_obj_bounded(&original, CAP as usize).unwrap(),
        TRI_WIRE.as_bytes()
    );
    e.remove_geometry(clone).unwrap();
    drop(e);
    assert_eq!(bytes, TRI_WIRE.as_bytes());
    assert!(second.iter().all(|&x| x == 0));
    println!(
        "R84_OBJ_NATIVE case=owned topology=3 rgb_opaque=3 triangle={} line={} point={} edited={} local=true owned=true immutable=true range=true",
        hex(TRI_WIRE.as_bytes()),
        hex(LINE_WIRE.as_bytes()),
        hex(POINT_WIRE.as_bytes()),
        hex(EDITED_WIRE.as_bytes())
    );
}

#[test]
fn r84_obj_export_native_loss_caps_and_stale_denials() {
    let mut e = owner();
    let m = mesh(Topology::TriangleList, &TRI);
    let g = install(&mut e, m.clone());
    let original = allocation(&e, g);
    let mut losses = vec![
        mesh(Topology::TriangleList, &[]),
        mesh(Topology::LineList, &[]),
        mesh(Topology::PointList, &[]),
        MeshData::from_vertices(Vec::new(), Vec::new()).unwrap(),
    ];
    for color in [
        [1., 0., 0., 0.5],
        [1., 0., 0., 1.25],
        [-0.125, 0., 1., 1.],
        [1.25, 0., 1., 1.],
    ] {
        let mut v = m.clone();
        v.set_colors(Some(vec![color; 4])).unwrap();
        losses.push(v);
    }
    let mut v = m.clone();
    v.set_tangents(Some(vec![[1., 0., 0., 1.]; 4])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_uv1(Some(UV.to_vec())).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_source_uv0(Some(UV.to_vec())).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_joints(Some(vec![[0; 4]; 4])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_weights(Some(vec![[1., 0., 0., 0.]; 4])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.125, 0., 0.]; 4],
        ..Default::default()
    }])
    .unwrap();
    losses.push(v);
    let ids: Vec<_> = losses.into_iter().map(|v| install(&mut e, v)).collect();
    let retained: Vec<_> = ids.iter().map(|&id| allocation(&e, id)).collect();
    let stale = e.clone_geometry(g).unwrap();
    e.remove_geometry(stale).unwrap();
    bind(&mut e, g);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    for (&id, v) in ids.iter().zip(&retained) {
        assert!(to_obj_bounded(v, CAP as usize).is_err(), "loss {id}");
        assert!(export(&e, id, CAP).is_err(), "raw loss {id}");
        assert!(Arc::ptr_eq(v, &allocation(&e, id)));
        assert_eq!(state(&e), before);
    }
    for cap in [0, 155, CAP + 1] {
        assert!(to_obj_bounded(&m, cap as usize).is_err());
        assert!(export(&e, g, cap).is_err());
        assert_eq!(state(&e), before);
    }
    for id in [stale, u32::MAX] {
        assert!(export(&e, id, CAP).is_err());
        assert_eq!(state(&e), before);
    }
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(export(&e, g, 156).unwrap(), TRI_WIRE.as_bytes());
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    assert_eq!(install(&mut e, m), stale + 1);
    println!(
        "R84_OBJ_NATIVE case=denials losses={} caps=3 stale=2 native_and_raw=true immutable=true no_id_consumed=true",
        ids.len()
    );
}

#[test]
fn r84_obj_export_native_exact_whole_file_and_count_caps() {
    // Header10 + 250000*8 + 388598*9 + 361402*8 = precisely 8 MiB.
    const V: usize = 250_000;
    const I: usize = 750_000;
    const SIX: usize = 388_598;
    let vert = Vertex {
        position: Vec3::ZERO,
        normal: Vec3::Z,
        uv: [0.; 2],
    };
    let mut ix = vec![249_999; SIX];
    ix.resize(I, 9_999);
    let mut over_ix = ix.clone();
    over_ix[SIX] = 249_999;
    let good = MeshData::from_points(vec![vert; V], ix).unwrap();
    let over = MeshData::from_points(vec![vert; V], over_ix).unwrap();
    let v_ok = MeshData::from_points(vec![vert; V], vec![0]).unwrap();
    let v_over = MeshData::from_points(vec![vert; V + 1], vec![0]).unwrap();
    let i_ok = MeshData::from_points(vec![vert], vec![0; I]).unwrap();
    let i_over = MeshData::from_points(vec![vert], vec![0; I + 1]).unwrap();
    let mut e = owner();
    let ids = [good, over, v_ok, v_over, i_ok, i_over].map(|m| install(&mut e, m));
    let old = ids.map(|id| allocation(&e, id));
    let before = (
        e.geometries.len(),
        e.stage.meshes.len(),
        e.nodes.len(),
        e.telemetry_json(),
    );
    assert!(to_obj_bounded(&old[0], CAP as usize - 1).is_err());
    assert!(export(&e, ids[0], CAP - 1).is_err());
    for i in [1, 3, 5] {
        assert!(to_obj_bounded(&old[i], CAP as usize).is_err());
        assert!(export(&e, ids[i], CAP).is_err());
    }
    let b = to_obj_bounded(&old[0], CAP as usize).unwrap();
    assert_eq!(b.len(), CAP as usize);
    assert_eq!(&b[..10], b"# Tria.rs\n");
    assert!(
        b[10..10 + 8 * V]
            .as_chunks::<8>()
            .0
            .iter()
            .all(|x| x == b"v 0 0 0\n")
    );
    let at = 10 + 8 * V;
    assert!(
        b[at..at + 9 * SIX]
            .as_chunks::<9>()
            .0
            .iter()
            .all(|x| x == b"p 250000\n")
    );
    assert!(
        b[at + 9 * SIX..]
            .as_chunks::<8>()
            .0
            .iter()
            .all(|x| x == b"p 10000\n")
    );
    assert_eq!(fnv(&b), 0x8b373b04454972f9);
    assert_eq!(export(&e, ids[0], CAP).unwrap(), b);
    assert_eq!(export(&e, ids[2], CAP).unwrap().len(), 2_000_014);
    assert_eq!(export(&e, ids[4], CAP).unwrap().len(), 3_000_018);
    for (&id, v) in ids.iter().zip(&old) {
        assert!(Arc::ptr_eq(v, &allocation(&e, id)));
    }
    assert_eq!(
        (
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.telemetry_json()
        ),
        before
    );
    println!(
        "R84_OBJ_NATIVE case=records vertices=250000 indices=750000 bytes=8388608 over_bytes=8388609 vertex_over=250001 index_over=750001 six_digit=388598 five_digit=361402 fnv={:016x} all_records_exact=true immutable=true",
        fnv(&b)
    );
}
