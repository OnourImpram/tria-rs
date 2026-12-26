//! R62 test-first bridge only. The existing checked MeshData method is the native oracle.
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

const POS: [f32; 15] = [
    -0.375, -0.375, 0.0, 0.375, -0.375, 0.0, 0.375, 0.375, 0.0, -0.375, 0.375, 0.0, 0.0625, 0.0625,
    0.125,
];
const INDEX: [u32; 6] = [0, 1, 2, 0, 2, 3];

fn wrong_normals() -> Vec<f32> {
    let mut n = [1.0, 0.0, 0.0].repeat(4);
    n.extend([-0.0, 1.0, -0.0]);
    n
}

fn authored(e: &mut TriaEngine, smooth: bool) -> u32 {
    e.create_geometry(
        POS.to_vec(),
        Some(INDEX.to_vec()),
        (!smooth).then(wrong_normals),
        Some([0.75, 0.5].repeat(5)),
        Some([0.25, 0.5].repeat(5)),
        Some([0.75, 0.5, 0.25, 1.0].repeat(5)),
        None,
        None,
    )
    .unwrap()
}

fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(
        e.stage
            .meshes
            .get(e.geometries.get(id).unwrap().handle)
            .unwrap(),
    )
}

fn replace(e: &mut TriaEngine, id: u32, mesh: MeshData) {
    assert!(
        e.stage
            .meshes
            .replace(e.geometries.get(id).unwrap().handle, mesh)
            .is_some()
    );
}

// One deliberately missing raw method yields exactly one E0599 on the old SDK.
// Do not substitute geometry.update(): that would hide the additive API gap.
fn recompute(e: &mut TriaEngine, id: u32) -> Result<()> {
    e.recompute_geometry_smooth_normals(id)
}

fn counts(e: &TriaEngine) -> (usize, usize) {
    (e.geometries.len(), e.stage.meshes.len())
}

#[test]
fn r62_normal_bridge_shared_identity_and_base_streams() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let source = authored(&mut e, false);
    let mut rich = allocation(&e, source).as_ref().clone();
    rich.set_source_uv0(Some(vec![[0.125, 0.875]; 5])).unwrap();
    replace(&mut e, source, rich);
    let original = allocation(&e, source);
    let peer = e.clone_geometry(source).unwrap();
    let source_handle = e.geometries.get(source).unwrap().handle;
    let peer_handle = e.geometries.get(peer).unwrap().handle;
    assert_ne!(source_handle, peer_handle);
    assert!(Arc::ptr_eq(&original, &allocation(&e, peer)));
    let expected = original.recomputed_smooth_normals().unwrap();
    assert_eq!(expected.indices(), INDEX);
    for v in &expected.vertices()[..4] {
        assert_eq!(v.normal, Vec3::Z);
    }
    assert_eq!(
        original.vertices()[4].normal.to_array().map(f32::to_bits),
        expected.vertices()[4].normal.to_array().map(f32::to_bits)
    );
    assert_ne!(expected, *original);
    let packet = e.geometry_mesh_snapshot(source, 256).unwrap();
    let before = counts(&e);
    recompute(&mut e, source).unwrap();
    let changed = allocation(&e, source);
    assert_eq!(e.geometries.get(source).unwrap().handle, source_handle);
    assert_eq!(e.geometries.get(peer).unwrap().handle, peer_handle);
    assert!(!Arc::ptr_eq(&original, &changed));
    assert!(Arc::ptr_eq(&original, &allocation(&e, peer)));
    assert_eq!(*changed, expected);
    assert_eq!(e.geometry_mesh_snapshot(source, 256).unwrap(), packet);
    assert_eq!(e.geometry_mesh_snapshot(peer, 256).unwrap(), packet);
    assert_eq!(counts(&e), before);
    assert_eq!(changed.uv1(), original.uv1());
    assert_eq!(changed.source_uv0(), original.source_uv0());
    assert_eq!(changed.colors(), original.colors());
    for (a, b) in changed.vertices().iter().zip(original.vertices()) {
        assert_eq!(a.position, b.position);
        assert_eq!(a.uv, b.uv);
    }
    assert!(!e.geometries.get(source).unwrap().smooth);
    assert!(!e.geometries.get(peer).unwrap().smooth);
    println!(
        "R62_RAW_NORMALS identity=same peer=exact indexed=true unused_bits=true streams=true no_new_ids=true"
    );
}

#[test]
fn r62_normal_bridge_skin_and_position_morph_retained_dependent_streams_atomic() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let source = authored(&mut e, false);
    let rich = allocation(&e, source)
        .as_ref()
        .clone()
        .with_skinning(vec![[0, 1, 0, 0]; 5], vec![[0.75, 0.25, 0.0, 0.0]; 5])
        .unwrap()
        .with_morph_targets(vec![
            MorphTarget {
                name: Some("move".into()),
                position_deltas: vec![[0.125, 0.0, 0.0]; 5],
                ..Default::default()
            },
            MorphTarget {
                name: Some("empty".into()),
                ..Default::default()
            },
        ])
        .unwrap();
    replace(&mut e, source, rich);
    let old = allocation(&e, source);
    let expected = old.recomputed_smooth_normals().unwrap();
    recompute(&mut e, source).unwrap();
    let changed = allocation(&e, source);
    assert_eq!(*changed, expected);
    assert_eq!(changed.joints(), old.joints());
    assert_eq!(changed.weights(), old.weights());
    assert_eq!(changed.morph_targets(), old.morph_targets());
    assert_eq!(changed.active_skin_joints(), old.active_skin_joints());
    let line = e
        .create_geometry(
            POS[..6].to_vec(),
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let point = e.primitive_geometry("point").unwrap();
    let tangent = authored(&mut e, false);
    let mut mesh = allocation(&e, tangent).as_ref().clone();
    mesh.set_tangents(Some(vec![[0.0, 1.0, 0.0, 1.0]; 5]))
        .unwrap();
    replace(&mut e, tangent, mesh);
    let normal_morph = authored(&mut e, false);
    let tangent_morph = authored(&mut e, false);
    for (id, normal) in [(normal_morph, true), (tangent_morph, false)] {
        let mut mesh = allocation(&e, id).as_ref().clone();
        let mut target = MorphTarget::default();
        if normal {
            target.normal_deltas = vec![[0.0, 0.125, 0.0]; 5];
        } else {
            target.tangent_deltas = vec![[0.0, 0.125, 0.0]; 5];
        }
        mesh.set_morph_targets(vec![target]).unwrap();
        replace(&mut e, id, mesh);
    }
    let stale = authored(&mut e, false);
    e.remove_geometry(stale).unwrap();
    let before = counts(&e);
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    for id in [line, point, tangent, normal_morph, tangent_morph] {
        let initial = allocation(&e, id);
        assert!(initial.recomputed_smooth_normals().is_err());
        assert!(recompute(&mut e, id).is_err());
        assert!(Arc::ptr_eq(&initial, &allocation(&e, id)));
        assert_eq!(counts(&e), before);
    }
    for id in [stale, u32::MAX] {
        assert!(recompute(&mut e, id).unwrap_err().0.contains("geometryId"));
        assert_eq!(counts(&e), before);
    }
    assert_eq!(e.primitive_geometry("point").unwrap(), point);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    assert!(Arc::ptr_eq(&changed, &allocation(&e, source)));
    assert_eq!(authored(&mut e, true), stale + 1);
    println!(
        "R62_RAW_NORMALS skin=true position_and_empty_morph=true dependent_rejections=5 stale_rejections=2 exact_atomic=true"
    );
}

#[test]
fn r62_normal_bridge_keeps_normal_policy_and_retires_only_successful_cache_entry() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let explicit = authored(&mut e, false);
    let automatic = authored(&mut e, true);
    for id in [explicit, automatic] {
        recompute(&mut e, id).unwrap();
    }
    assert!(!e.geometries.get(explicit).unwrap().smooth);
    assert!(e.geometries.get(automatic).unwrap().smooth);
    let mut tilted = POS;
    for v in tilted.as_chunks_mut::<3>().0 {
        v[2] = v[0];
    }
    for id in [explicit, automatic] {
        e.update_geometry(
            id,
            Some(tilted.to_vec()),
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
    let n = Vec3::new(-1.0, 0.0, 1.0).try_normalize().unwrap();
    for v in &allocation(&e, explicit).vertices()[..4] {
        assert_eq!(v.normal, Vec3::Z);
    }
    for v in &allocation(&e, automatic).vertices()[..4] {
        assert!((v.normal - n).length() < 1.0e-6);
    }
    let point = e.primitive_geometry("point").unwrap();
    let plane = e.primitive_geometry("plane").unwrap();
    let original = allocation(&e, plane);
    let before = counts(&e);
    assert_eq!(e.primitive_geometry("plane").unwrap(), plane);
    assert!(recompute(&mut e, point).is_err());
    assert_eq!(e.primitive_geometry("point").unwrap(), point);
    assert_eq!(e.primitive_geometry("plane").unwrap(), plane);
    assert_eq!(counts(&e), before);
    recompute(&mut e, plane).unwrap();
    assert_eq!(counts(&e), before);
    let next = e.primitive_geometry("plane").unwrap();
    assert_ne!(plane, next);
    assert_eq!(next, plane + 1);
    assert_eq!(
        *allocation(&e, plane),
        original.recomputed_smooth_normals().unwrap()
    );
    assert_eq!(*allocation(&e, next), *original);
    assert_eq!(e.primitive_geometry("plane").unwrap(), next);
    println!(
        "R62_RAW_NORMALS explicit_policy=true computed_policy=true successful_cache_retired=true rejected_cache_retained=true"
    );
}
