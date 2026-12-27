use super::r79_geometry_attributes_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn read(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.geometry_attributes_snapshot(id, cap)
}
#[test]
fn r79_geometry_attributes_native_full_owned_wire() {
    let mut e = engine();
    let id = authored(&mut e, false);
    let copy = e.clone_geometry(id).unwrap();
    let a = allocation(&e, id);
    let h = handle(&e, id);
    assert!(Arc::ptr_eq(&a, &allocation(&e, copy)));
    let node = attach(&mut e, id);
    let frame = e.render_cpu().unwrap();
    let glb = e.export_scene_glb(false).unwrap();
    let json = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let first = read(&e, id, PAYLOAD).unwrap();
    assert_eq!(first.len(), 248);
    assert_eq!(first, full_packet(false, &P));
    let mut other = read(&e, id, CAP).unwrap();
    assert_eq!(other, first);
    other.fill(0);
    assert_eq!(read(&e, id, PAYLOAD).unwrap(), first);
    assert!(read(&e, id, PAYLOAD - 1).is_err());
    direct_check(&e, id, false);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(e.export_scene_json().unwrap(), json);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
    assert_eq!(e.node_geometries(node).unwrap(), vec![id]);
    assert_eq!(handle(&e, id), h);
    assert!(Arc::ptr_eq(&a, &allocation(&e, id)));
    assert_eq!(e.render_cpu().unwrap(), frame);
    let mut changed = P;
    changed[3] = 1.25;
    e.update_geometry_positions_range(id, 1, &changed[3..6], CAP)
        .unwrap();
    assert_eq!(read(&e, id, PAYLOAD).unwrap(), full_packet(false, &changed));
    assert_eq!(read(&e, copy, PAYLOAD).unwrap(), first);
    assert!(Arc::ptr_eq(&a, &allocation(&e, copy)));
    e.remove_geometry(copy).unwrap();
    assert_eq!(first, full_packet(false, &P));
    println!(
        "R79_GEOMETRY_ATTRIBUTES_NATIVE full_packet248=true complete_owned_streams=true exact_budget=true signed_zero=true clone_range=true glb_json_frame=true no_mutation=true"
    );
}
#[test]
fn r79_geometry_attributes_native_hidden_optional_topologies() {
    let mut e = engine();
    let id = authored(&mut e, true);
    direct_check(&e, id, true);
    assert_eq!(read(&e, id, 252).unwrap(), full_packet(true, &P));
    assert!(read(&e, id, 251).is_err());
    let line = basic(&mut e, &P[..6], &[1, 0], "lines");
    let points = basic(&mut e, &P, &[2, 0], "points");
    assert_eq!(
        read(&e, line, 72).unwrap(),
        minimal_packet(1, &P[..6], &[1, 0], 0)
    );
    assert_eq!(
        read(&e, points, 104).unwrap(),
        minimal_packet(2, &P, &[2, 0], 0)
    );
    assert!(read(&e, line, 71).is_err());
    assert!(read(&e, points, 103).is_err());
    let cube = e.primitive_geometry("box").unwrap();
    let empty = e.geometry_edges(cube, std::f64::consts::PI).unwrap();
    let absent = read(&e, empty, 0).unwrap();
    assert_eq!(absent, minimal_packet(1, &[], &[], 0));
    let mut mesh = allocation(&e, empty).as_ref().clone();
    mesh.set_uv1(Some(Vec::new())).unwrap();
    replace(&mut e, empty, mesh);
    let present = read(&e, empty, 0).unwrap();
    assert_eq!(present, minimal_packet(1, &[], &[], 1));
    assert_ne!(present, absent);
    assert_eq!(
        e.geometry_mesh_snapshot(empty, 0).unwrap(),
        vec![1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(e.primitive_geometry("box").unwrap(), cube);
    println!(
        "R79_GEOMETRY_ATTRIBUTES_NATIVE hidden_packet272=true primary_sampling_uv1=true line92=true points124=true empty20=true absent_present_empty_distinct=true legacy_unchanged=true"
    );
}
#[test]
fn r79_geometry_attributes_native_atomic_denials() {
    let mut e = engine();
    let id = authored(&mut e, false);
    let retired = e.clone_geometry(id).unwrap();
    e.remove_geometry(retired).unwrap();
    let joint = authored(&mut e, false);
    let mut j = allocation(&e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    replace(&mut e, joint, j);
    let weight = authored(&mut e, false);
    let mut w = allocation(&e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    replace(&mut e, weight, w);
    let morph = authored(&mut e, false);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let missing = authored(&mut e, false);
    let missing_handle = handle(&e, missing);
    assert!(e.stage.meshes.remove(missing_handle).is_some());
    let cube = e.primitive_geometry("box").unwrap();
    let ids = [id, joint, weight, morph, cube];
    let arcs = ids.map(|g| allocation(&e, g));
    let json = e.export_scene_json().unwrap();
    let glb = e.export_scene_glb(false).unwrap();
    let telemetry = e.telemetry_json();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    for (g, cap) in [
        (id, 0),
        (id, PAYLOAD - 1),
        (id, CAP + 1),
        (id, u32::MAX),
        (retired, CAP),
        (u32::MAX, CAP),
        (joint, CAP),
        (weight, CAP),
        (morph, CAP),
        (missing, CAP),
    ] {
        assert!(read(&e, g, cap).is_err());
        for (g, a) in ids.iter().zip(&arcs) {
            assert!(Arc::ptr_eq(a, &allocation(&e, *g)));
        }
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), json);
        assert_eq!(e.export_scene_glb(false).unwrap(), glb);
        assert_eq!(e.telemetry_json(), telemetry);
        assert_eq!(e.shapes, shapes);
    }
    assert_eq!(read(&e, id, PAYLOAD).unwrap(), full_packet(false, &P));
    assert_eq!(e.clone_geometry(id).unwrap(), cube + 1);
    println!(
        "R79_GEOMETRY_ATTRIBUTES_NATIVE denials=10 stale_missing_deformed=true cap_exact=true arcs_cache_preserved=true unchanged_json_glb_telemetry=true no_id_consumed=true"
    );
}
