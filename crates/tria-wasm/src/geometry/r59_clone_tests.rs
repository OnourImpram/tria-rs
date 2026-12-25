use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

const P: [f32; 12] = [
    -0.32, -0.27, 0.0, 0.32, -0.27, 0.0, 0.32, 0.27, 0.0, -0.32, 0.27, 0.0,
];
const I: [u32; 6] = [0, 1, 2, 0, 2, 3];

fn authored(e: &mut TriaEngine, smooth: bool) -> u32 {
    e.create_geometry(
        P.to_vec(),
        Some(I.to_vec()),
        (!smooth).then(|| [0.0, 0.0, 1.0].repeat(4)),
        Some([0.75, 0.5].repeat(4)),
        Some([0.25, 0.5].repeat(4)),
        Some([1.0, 0.0, 1.0, 1.0].repeat(4)),
        Some([1.0, 0.0, 0.0, 1.0].repeat(4)),
        None,
    )
    .unwrap()
}

fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}

fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}

fn replace(e: &mut TriaEngine, id: u32, mesh: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, mesh).is_some());
}

fn tilt(e: &mut TriaEngine, id: u32) {
    let mut p = P;
    for v in p.as_chunks_mut::<3>().0 {
        v[2] = v[0];
    }
    e.update_geometry(
        id,
        Some(p.to_vec()),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
}

#[test]
fn r59_geometry_clone_keeps_all_stored_streams_and_independent_handles() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let source = authored(&mut e, false);
    let mut mesh = allocation(&e, source).as_ref().clone();
    mesh.set_source_uv0(Some([[0.25, 0.5]; 4].to_vec()))
        .unwrap();
    replace(&mut e, source, mesh);
    let old = allocation(&e, source);
    assert!(
        old.uv1().is_some()
            && old.source_uv0().is_some()
            && old.colors().is_some()
            && old.tangents().is_some()
    );
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let copy = e.clone_geometry(source).unwrap();
    assert_ne!(source, copy);
    assert_ne!(handle(&e, source), handle(&e, copy));
    assert_eq!(
        (e.geometries.len(), e.stage.meshes.len()),
        (counts.0 + 1, counts.1 + 1)
    );
    assert!(Arc::ptr_eq(&old, &allocation(&e, copy)));
    assert!(!e.geometries.get(source).unwrap().smooth && !e.geometries.get(copy).unwrap().smooth);
    let snapshot = old.as_ref().clone();
    tilt(&mut e, copy);
    let changed = allocation(&e, copy);
    assert!(!Arc::ptr_eq(&old, &changed));
    assert_ne!(snapshot.vertices(), changed.vertices());
    assert_eq!(&snapshot, allocation(&e, source).as_ref());
    assert_eq!(changed.indices(), snapshot.indices());
    assert_eq!(changed.uv1(), snapshot.uv1());
    assert_eq!(changed.source_uv0(), snapshot.source_uv0());
    assert_eq!(changed.colors(), snapshot.colors());
    assert_eq!(changed.tangents(), snapshot.tangents());
    for (a, b) in changed.vertices().iter().zip(snapshot.vertices()) {
        assert_eq!(a.normal, b.normal);
        assert_eq!(a.uv, b.uv);
    }
    e.remove_geometry(source).unwrap();
    assert!(e.geometry_info(source).is_err());
    assert!(Arc::ptr_eq(&changed, &allocation(&e, copy)));
    assert_eq!(old.as_ref(), &snapshot);
    e.remove_geometry(copy).unwrap();
    assert_eq!(
        (e.geometries.len(), e.stage.meshes.len()),
        (counts.0 - 1, counts.1 - 1)
    );
    println!(
        "R59_RAW_CLONE streams=all hidden_uv0=true shared_initial=true distinct_updates=true retained_snapshot=true"
    );
}

#[test]
fn r59_geometry_clone_preserves_generated_normals_topologies_and_primitive_cache() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let source = authored(&mut e, true);
    let copy = e.clone_geometry(source).unwrap();
    assert!(e.geometries.get(source).unwrap().smooth && e.geometries.get(copy).unwrap().smooth);
    let old = allocation(&e, source);
    tilt(&mut e, copy);
    for vertex in allocation(&e, copy).vertices() {
        let expected = Vec3::new(-1.0, 0.0, 1.0).try_normalize().unwrap();
        assert!((vertex.normal - expected).length() < 1.0e-5);
    }
    for vertex in old.vertices() {
        assert!((vertex.normal - Vec3::Z).length() < 1.0e-5);
    }
    assert!(Arc::ptr_eq(&old, &allocation(&e, source)));
    let primitive = e.primitive_geometry("box").unwrap();
    let candidate = e.clone_geometry(primitive).unwrap();
    let original = allocation(&e, primitive);
    let scaled: Vec<f32> = original
        .vertices()
        .iter()
        .flat_map(|v| [v.position.x * 2.0, v.position.y, v.position.z])
        .collect();
    e.update_geometry(
        candidate,
        Some(scaled),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    assert!(Arc::ptr_eq(&original, &allocation(&e, primitive)));
    assert!(!Arc::ptr_eq(&original, &allocation(&e, candidate)));
    e.remove_geometry(candidate).unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    let line = e
        .create_geometry(
            P[..6].to_vec(),
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let points = e
        .create_geometry(
            P.to_vec(),
            Some(vec![2, 0]),
            None,
            None,
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    let empty = e.geometry_edges(primitive, std::f64::consts::PI).unwrap();
    assert!(allocation(&e, empty).vertices().is_empty());
    for id in [line, points, empty] {
        let next = e.clone_geometry(id).unwrap();
        let before = e.geometry_mesh_snapshot(id, 1024).unwrap();
        assert_eq!(e.geometry_mesh_snapshot(next, 1024).unwrap(), before);
        e.remove_geometry(id).unwrap();
        assert_eq!(e.geometry_mesh_snapshot(next, 1024).unwrap(), before);
        e.remove_geometry(next).unwrap();
    }
    println!("R59_RAW_CLONE smooth=true explicit_cache=true lines_points_empty=true");
}

#[test]
fn r59_geometry_clone_preflight_rejects_each_deformation_stream_and_stale_id_atomically() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let live = authored(&mut e, false);
    let joint = authored(&mut e, false);
    let weight = authored(&mut e, false);
    let skin = authored(&mut e, false);
    let morph = authored(&mut e, false);
    let stale = authored(&mut e, false);
    let mut j = allocation(&e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0, 0, 0, 0]; 4])).unwrap();
    replace(&mut e, joint, j);
    let mut w = allocation(&e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1.0, 0.0, 0.0, 0.0]; 4])).unwrap();
    replace(&mut e, weight, w);
    let s = allocation(&e, skin)
        .as_ref()
        .clone()
        .with_skinning(vec![[0, 0, 0, 0]; 4], vec![[1.0, 0.0, 0.0, 0.0]; 4])
        .unwrap();
    replace(&mut e, skin, s);
    let m = allocation(&e, morph)
        .as_ref()
        .clone()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.1, 0.0, 0.0]; 4],
            ..Default::default()
        }])
        .unwrap();
    replace(&mut e, morph, m);
    e.remove_geometry(stale).unwrap();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let state = e.export_scene_json().unwrap();
    let live_old = allocation(&e, live);
    for invalid in [joint, weight, skin, morph] {
        let old = allocation(&e, invalid);
        let error = e.clone_geometry(invalid).unwrap_err().0;
        assert!(
            error.contains("skin") || error.contains("morph") || error.contains("deform"),
            "{error}"
        );
        assert!(Arc::ptr_eq(&old, &allocation(&e, invalid)));
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), state);
    }
    for invalid in [stale, u32::MAX] {
        assert!(
            e.clone_geometry(invalid)
                .unwrap_err()
                .0
                .contains("geometryId")
        );
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), state);
    }
    let copy = e.clone_geometry(live).unwrap();
    assert_eq!(copy, stale + 1);
    assert!(Arc::ptr_eq(&live_old, &allocation(&e, copy)));
    println!("R59_RAW_CLONE rejected=6 no_id_or_store_allocation=true healthy=true");
}
