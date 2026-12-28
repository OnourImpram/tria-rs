//! Desired bridge: intentionally absent from old source, no product implementation here.
use super::r88_tangent_regeneration_controls::*;
use super::*;
use std::sync::Arc;
fn edit(e: &mut TriaEngine, id: u32, cap: u32) -> Result<()> {
    e.recompute_geometry_tangents(id, cap)
}

// Scene JSON only supports perspective. Retain the exact active orthographic
// camera across this test-only snapshot, without invoking a camera setter or
// resetting render history. The caller independently compares camera state.
fn perspective_json(e: &mut TriaEngine) -> String {
    assert_eq!(
        e.export_scene_json().unwrap_err().0,
        "scene JSON export does not support an orthographic camera"
    );
    let orthographic = e.orthographic_camera.take().unwrap();
    let result = e.export_scene_json();
    e.orthographic_camera = Some(orthographic);
    result.unwrap()
}

#[test]
fn r88_tangent_native_same_id_owned_and_budget() {
    let mut f = fixture();
    let mut reference = fixture();
    let before = frame(&mut f);
    assert_eq!(frame(&mut reference), before);
    let old_glb = f.e.export_scene_glb(false).unwrap();
    let old = allocation(&f.e, f.id);
    let h = handle(&f.e, f.id);
    let counts = (f.e.geometries.len(), f.e.stage.meshes.len());
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    assert_eq!(static_mesh_payload(&old), Some((PAYLOAD - 64) as usize));
    let stamp = f.e.telemetry_json();
    let cameras = (f.e.camera, f.e.orthographic_camera);
    assert!(edit(&mut f.e, f.id, PAYLOAD - 1).is_err());
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.id)));
    edit(&mut f.e, f.id, PAYLOAD).unwrap();
    manual(&mut reference.e, reference.id, &[PX; 4]);
    let new = allocation(&f.e, f.id);
    assert!(!Arc::ptr_eq(&old, &new));
    assert_other(&old, &new);
    assert_eq!(
        new.as_ref(),
        allocation(&reference.e, reference.id).as_ref()
    );
    assert_eq!(new.tangents(), Some(&[PX; 4][..]));
    assert_eq!(static_mesh_payload(&new), Some(PAYLOAD as usize));
    assert_eq!(handle(&f.e, f.id), h);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    assert_eq!((f.e.geometries.len(), f.e.stage.meshes.len()), counts);
    assert_eq!(f.e.telemetry_json(), stamp);
    attachments(&f);
    assert_ne!(f.e.export_scene_glb(false).unwrap(), old_glb);
    assert_eq!(
        f.e.export_scene_glb(false).unwrap(),
        reference.e.export_scene_glb(false).unwrap()
    );
    assert_eq!((f.e.camera, f.e.orthographic_camera), cameras);
    assert_eq!(
        (reference.e.camera, reference.e.orthographic_camera),
        cameras
    );
    assert_eq!(
        perspective_json(&mut f.e),
        perspective_json(&mut reference.e)
    );
    edit(&mut f.e, f.id, PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&new, &allocation(&f.e, f.id)));
    assert_eq!((f.e.camera, f.e.orthographic_camera), cameras);
    assert_eq!(f.e.telemetry_json(), stamp);
    assert_eq!(frame(&mut f), before);
    println!(
        "R88_TANGENT_NATIVE bridge=true payload344=true growth_checked=true same_handle=true literal_other_streams=true shared_clone=true arc_noop=true independent_glb=true full_rgba=true no_render=true"
    );
}
#[test]
fn r88_tangent_native_existing_math_and_cache() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    for c in cases() {
        let id = install(
            &mut e,
            c.mesh
                .with_tangents(vec![[0., 1., 0., -1.]; c.expect.len()])
                .unwrap(),
        );
        let old = allocation(&e, id);
        edit(&mut e, id, CAP).unwrap();
        let new = allocation(&e, id);
        assert_other(&old, &new);
        assert_eq!(words(new.tangents().unwrap()), words(&c.expect));
        assert_eq!(words(new.tangents().unwrap()), words(&computed(&old)));
        println!(
            "R88_TANGENT_NATIVE_PACKET {} words={:?}",
            c.name,
            words(new.tangents().unwrap())
        );
        let a = Arc::clone(&new);
        edit(&mut e, id, CAP).unwrap();
        assert!(Arc::ptr_eq(&a, &allocation(&e, id)));
    }
    let id = authored(&mut e, true);
    assert!(e.geometries.get(id).unwrap().smooth);
    edit(&mut e, id, PAYLOAD).unwrap();
    assert!(e.geometries.get(id).unwrap().smooth);
    let before = allocation(&e, id);
    e.update_geometry_positions_range(id, 1, &[0.25, -0.25, 0.5], PAYLOAD)
        .unwrap();
    assert!(e.geometries.get(id).unwrap().smooth);
    assert_ne!(
        allocation(&e, id).vertices()[1].normal,
        before.vertices()[1].normal
    );
    let primitive = e.primitive_geometry("box").unwrap();
    let old = allocation(&e, primitive);
    assert!(old.tangents().is_none());
    assert!(edit(&mut e, primitive, 0).is_err());
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    assert!(Arc::ptr_eq(&old, &allocation(&e, primitive)));
    edit(&mut e, primitive, CAP).unwrap();
    let now = allocation(&e, primitive);
    assert!(now.tangents().is_some());
    let fresh = e.primitive_geometry("box").unwrap();
    assert_ne!(fresh, primitive);
    let mut precomputed = allocation(&e, fresh).as_ref().clone();
    let tangents = computed(&precomputed);
    precomputed.set_tangents(Some(tangents)).unwrap();
    let fresh_handle = handle(&e, fresh);
    assert!(e.stage.meshes.replace(fresh_handle, precomputed).is_some());
    let seed = allocation(&e, fresh);
    edit(&mut e, fresh, CAP).unwrap();
    assert!(Arc::ptr_eq(&seed, &allocation(&e, fresh)));
    assert_eq!(e.primitive_geometry("box").unwrap(), fresh);
    edit(&mut e, primitive, CAP).unwrap();
    assert!(Arc::ptr_eq(&now, &allocation(&e, primitive)));
    println!(
        "R88_TANGENT_NATIVE math8=true existing_direction_hand=true overwrite=true exact_repeat=true smooth_policy=true primitive_denial_retains=true primitive_exact_noop_retains=true changed_evicts=true"
    );
}
#[test]
fn r88_tangent_native_atomic_denials() {
    let mut f = fixture();
    let e = &mut f.e;
    let source = allocation(e, f.id);
    let make = || source.as_ref().clone();
    let mut joints = make();
    joints.set_joints(Some(vec![[0; 4]; 4])).unwrap();
    let joints = install(e, joints);
    let mut weights = make();
    weights
        .set_weights(Some(vec![[1., 0., 0., 0.]; 4]))
        .unwrap();
    let weights = install(e, weights);
    let mut morph = make();
    morph
        .set_morph_targets(vec![tria::geometry::MorphTarget {
            position_deltas: vec![[0., 0., 1.]; 4],
            ..Default::default()
        }])
        .unwrap();
    let morph = install(e, morph);
    let verts = source.vertices().to_vec();
    let line = install(e, MeshData::from_lines(verts.clone(), vec![0, 1]).unwrap());
    let point = install(e, MeshData::from_points(verts.clone(), vec![0]).unwrap());
    let empty = install(e, MeshData::from_vertices(Vec::new(), Vec::new()).unwrap());
    let no_faces = install(
        e,
        MeshData::from_vertices(verts.clone(), Vec::new()).unwrap(),
    );
    let over_vertices = install(
        e,
        MeshData::from_vertices(vec![verts[0]; 250_001], vec![0, 1, 2]).unwrap(),
    );
    let over_indices = install(
        e,
        MeshData::from_vertices(verts, [0, 1, 2].repeat(250_001)).unwrap(),
    );
    let stale = install(e, make());
    let h = handle(e, stale);
    assert!(e.stage.meshes.remove(h).is_some());
    let retired = install(e, make());
    e.remove_geometry(retired).unwrap();
    let ids = [
        f.id,
        f.copy,
        joints,
        weights,
        morph,
        line,
        point,
        empty,
        no_faces,
        over_vertices,
        over_indices,
    ];
    let arcs = ids.map(|id| allocation(e, id));
    let telemetry = e.telemetry_json();
    let shapes = e.shapes.clone();
    let counts = (
        e.geometries.len(),
        e.stage.meshes.len(),
        e.nodes.len(),
        e.materials.len(),
    );
    let cameras = (e.camera, e.orthographic_camera);
    let glb = e.export_scene_glb(false).unwrap();
    let json = perspective_json(e);
    for (id, cap) in [
        (f.id, PAYLOAD - 1),
        (f.id, 0),
        (f.id, CAP + 1),
        (line, CAP),
        (point, CAP),
        (empty, CAP),
        (no_faces, CAP),
        (joints, CAP),
        (weights, CAP),
        (morph, CAP),
        (over_vertices, CAP),
        (over_indices, CAP),
        (stale, CAP),
        (retired, CAP),
        (u32::MAX, CAP),
    ] {
        assert!(edit(e, id, cap).is_err());
        for (id, old) in ids.iter().zip(&arcs) {
            assert!(Arc::ptr_eq(old, &allocation(e, *id)));
        }
        assert_eq!(
            (
                e.geometries.len(),
                e.stage.meshes.len(),
                e.nodes.len(),
                e.materials.len()
            ),
            counts
        );
        assert_eq!(e.shapes, shapes);
        assert_eq!(e.telemetry_json(), telemetry);
        assert_eq!(e.export_scene_glb(false).unwrap(), glb);
        assert_eq!((e.camera, e.orthographic_camera), cameras);
        assert_eq!(perspective_json(e), json);
    }
    assert_eq!(install(e, make()), retired + 1);
    frame(&mut f);
    println!(
        "R88_TANGENT_NATIVE denials=15 full_payload_growth=true hard_vertex_index_caps=true nontriangle_empty=true no_deformation=true stale=true arcs_atomic=true next_id_exact=true full_rgba=true"
    );
}
