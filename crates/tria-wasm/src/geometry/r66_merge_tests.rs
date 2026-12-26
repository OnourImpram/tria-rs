use super::r66_merge_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;
fn merge(e: &mut TriaEngine, ids: &[u32], vertices: u32, indices: u32) -> Result<u32> {
    e.merge_compatible_geometries(ids, vertices, indices)
}

#[test]
fn r66_merge_native_streams_and_independent_resources() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false, false, true);
    let b = authored(&mut e, true, false, true);
    let old_a = allocation(&e, a);
    let old_b = allocation(&e, b);
    let expected = reference(&old_a, &old_b);
    let old_scene = e.export_scene_json().unwrap();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let merged = merge(&mut e, &[a, b], 10, 12).unwrap();
    assert_ne!(merged, a);
    assert_ne!(merged, b);
    assert_ne!(handle(&e, merged), handle(&e, a));
    assert_ne!(handle(&e, merged), handle(&e, b));
    let payload = allocation(&e, merged);
    assert_eq!(payload.as_ref(), &expected);
    assert!(!Arc::ptr_eq(&payload, &old_a) && !Arc::ptr_eq(&payload, &old_b));
    assert!(Arc::ptr_eq(&old_a, &allocation(&e, a)) && Arc::ptr_eq(&old_b, &allocation(&e, b)));
    assert_eq!(
        (e.geometries.len(), e.stage.meshes.len()),
        (counts.0 + 1, counts.1 + 1)
    );
    assert_eq!(e.export_scene_json().unwrap(), old_scene);
    assert!(!e.geometries.get(merged).unwrap().smooth);
    let mut p = PA.to_vec();
    p.extend_from_slice(&PB);
    for row in p.as_chunks_mut::<3>().0 {
        row[2] += row[0];
    }
    e.update_geometry(merged, Some(p), None, None, None, None, None, None, None)
        .unwrap();
    let changed = allocation(&e, merged);
    assert_ne!(changed.vertices(), payload.vertices());
    for (x, y) in changed.vertices().iter().zip(payload.vertices()) {
        assert_eq!(x.normal, y.normal);
        assert_eq!(x.uv, y.uv);
    }
    assert_eq!(changed.indices(), payload.indices());
    assert_eq!(changed.tangents(), payload.tangents());
    assert_eq!(changed.uv1(), payload.uv1());
    assert_eq!(changed.source_uv0(), payload.source_uv0());
    assert_eq!(changed.colors(), payload.colors());
    e.remove_geometry(a).unwrap();
    e.remove_geometry(b).unwrap();
    assert!(Arc::ptr_eq(&changed, &allocation(&e, merged)));
    assert_eq!(payload.as_ref(), &expected);
    e.remove_geometry(merged).unwrap();
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), (0, 0));
    println!(
        "R66_RAW_GEOMETRY_MERGE streams=all hidden_uv0=true distinct_allocation=true authored_policy=true independent_release=true"
    );
}

#[test]
fn r66_merge_native_uniform_generated_normals_and_order() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false, true, true);
    let b = authored(&mut e, true, true, true);
    let old_a = allocation(&e, a);
    let old_b = allocation(&e, b);
    let id = merge(&mut e, &[b, a, b], 15, 18).unwrap();
    let original = allocation(&e, id);
    assert!(e.geometries.get(id).unwrap().smooth);
    assert_eq!(&original.vertices()[..5], old_b.vertices());
    assert_eq!(&original.vertices()[5..10], old_a.vertices());
    assert_eq!(&original.vertices()[10..], old_b.vertices());
    assert_eq!(
        original.indices(),
        &[0, 1, 2, 0, 2, 3, 5, 6, 7, 5, 7, 8, 10, 11, 12, 10, 12, 13]
    );
    let mut p = PB.to_vec();
    p.extend_from_slice(&PA);
    p.extend_from_slice(&PB);
    for row in p.as_chunks_mut::<3>().0 {
        row[2] = row[0];
    }
    e.update_geometry(id, Some(p), None, None, None, None, None, None, None)
        .unwrap();
    let after = allocation(&e, id);
    let want = Vec3::new(-1.0, 0.0, 1.0).try_normalize().unwrap();
    for i in [0, 1, 2, 3, 5, 6, 7, 8, 10, 11, 12, 13] {
        assert!((after.vertices()[i].normal - want).length() < 1e-5);
    }
    assert!(Arc::ptr_eq(&old_a, &allocation(&e, a)) && Arc::ptr_eq(&old_b, &allocation(&e, b)));
    assert_eq!(after.source_uv0(), original.source_uv0());
    println!(
        "R66_RAW_GEOMETRY_MERGE repeated_ids=true index_offsets=true generated_policy=true source_unchanged=true"
    );
}

#[test]
fn r66_merge_native_atomic_denials_and_caps() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false, false, true);
    let b = authored(&mut e, true, false, true);
    let mixed = authored(&mut e, false, true, true);
    let missing = authored(&mut e, true, false, false);
    let morph = authored(&mut e, false, false, true);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("pulse".into()),
        position_deltas: vec![[0.0, 0.0, 0.1]; 5],
        normal_deltas: Vec::new(),
        tangent_deltas: Vec::new(),
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let joint = authored(&mut e, true, false, true);
    let mut m = allocation(&e, joint).as_ref().clone();
    m.set_joints(Some(vec![[0u16; 4]; 5])).unwrap();
    replace(&mut e, joint, m);
    let weight = authored(&mut e, true, false, true);
    let mut m = allocation(&e, weight).as_ref().clone();
    m.set_weights(Some(vec![[1.0, 0.0, 0.0, 0.0]; 5])).unwrap();
    replace(&mut e, weight, m);
    let skin = authored(&mut e, true, false, true);
    let mut m = allocation(&e, skin).as_ref().clone();
    m.set_joints(Some(vec![[0u16; 4]; 5])).unwrap();
    m.set_weights(Some(vec![[1.0, 0.0, 0.0, 0.0]; 5])).unwrap();
    replace(&mut e, skin, m);
    let line = e
        .create_geometry(
            vec![0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let primitive = e.primitive_geometry("box").unwrap();
    let stale = e.clone_geometry(a).unwrap();
    e.remove_geometry(stale).unwrap();
    let original = allocation(&e, a);
    let shapes = e.shapes.clone();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    for (ids, verts, indices) in [
        (vec![], 10, 12),
        (vec![a, stale], 10, 12),
        (vec![a, line], 10, 12),
        (vec![a, missing], 10, 12),
        (vec![a, mixed], 10, 12),
        (vec![a, morph], 10, 12),
        (vec![a, joint], 10, 12),
        (vec![a, weight], 10, 12),
        (vec![a, skin], 10, 12),
        (vec![a, b], 9, 12),
        (vec![a, b], 10, 11),
    ] {
        assert!(merge(&mut e, &ids, verts, indices).is_err());
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), scene);
        assert_eq!(e.telemetry_json(), telemetry);
        assert_eq!(e.shapes, shapes);
        assert!(Arc::ptr_eq(&original, &allocation(&e, a)));
    }
    // The tiny five-vertex source repeated 600,000 times necessarily exceeds
    // 64 MiB static stored payload, even without optional streams. Retain the
    // small reference list but never allocate/copy the hypothetical large mesh.
    let repeated = vec![a; 600_000];
    let error = merge(&mut e, &repeated, u32::MAX, u32::MAX).unwrap_err();
    assert!(
        error.0.contains("64 MiB"),
        "not the explicit stored-payload cap: {}",
        error.0
    );
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    assert!(Arc::ptr_eq(&original, &allocation(&e, a)));
    assert_eq!(e.shapes, shapes);
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    let okay = merge(&mut e, &[a, b], 10, 12).unwrap();
    assert_eq!(okay, stale + 1);
    assert_eq!(
        allocation(&e, okay).as_ref(),
        &reference(&allocation(&e, a), &allocation(&e, b))
    );
    println!(
        "R66_RAW_GEOMETRY_MERGE mixed_policy_denied=true skin_joint_weight_morph_denied=true incompatible_denied=true budgets_denied=true payload_cap=true atomic=true no_id_consumption=true"
    );
}
