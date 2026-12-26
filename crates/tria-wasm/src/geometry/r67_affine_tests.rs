use super::r67_affine_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn bake(e: &mut TriaEngine, id: u32, matrix: &[f32], bytes: u32) -> Result<u32> {
    e.transformed_geometry(id, matrix, bytes)
}
const CAP: u32 = 64 * 1024 * 1024;
fn payload() -> u32 {
    // Independent literal three vertices: base 8 floats, tangent 4, UV1 2,
    // original UV0 2 and color 4; three u32 indices.
    3 * (8 + 4 + 2 + 2 + 4) * 4 + 3 * 4
}
#[test]
fn r67_affine_native_streams_and_independent_resources() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false);
    let old = mesh(&e, a);
    let old_scene = e.export_scene_json().unwrap();
    let state = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    assert_eq!(static_mesh_payload(&old), Some(payload() as usize));
    let id = bake(&mut e, a, &REFLECT, payload()).unwrap();
    let copied = mesh(&e, id);
    literal_bake(&copied);
    same_streams(&old, &copied);
    assert_ne!(a, id);
    assert_ne!(handle(&e, a), handle(&e, id));
    assert!(!Arc::ptr_eq(&old, &copied));
    assert!(Arc::ptr_eq(&old, &mesh(&e, a)));
    assert_eq!(
        (e.geometries.len(), e.stage.meshes.len()),
        (state.0 + 1, state.1 + 1)
    );
    assert_eq!(e.export_scene_json().unwrap(), old_scene);
    assert_eq!(e.shapes, shapes);
    assert!(!e.geometries.get(id).unwrap().smooth);
    let changed = BAKED
        .as_chunks::<3>()
        .0
        .iter()
        .flat_map(|p| [p[0], p[1], 0.])
        .collect();
    e.update_geometry(id, Some(changed), None, None, None, None, None, None, None)
        .unwrap();
    let current = mesh(&e, id);
    assert_ne!(current.vertices(), copied.vertices());
    for (a, b) in current.vertices().iter().zip(copied.vertices()) {
        assert_eq!(a.normal, b.normal);
    }
    same_streams(&copied, &current);
    e.remove_geometry(a).unwrap();
    assert!(Arc::ptr_eq(&current, &mesh(&e, id)));
    e.remove_geometry(id).unwrap();
    println!(
        "R67_RAW_GEOMETRY_AFFINE literal=true reflection=true normals_tangents=true all_streams=true hidden_uv0=true payload_exact=true source_unchanged=true independent_edit_release=true"
    );
}
#[test]
fn r67_affine_native_policy_and_topology() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, true);
    let old = mesh(&e, a);
    let id = bake(&mut e, a, &REFLECT, CAP).unwrap();
    let copy = mesh(&e, id);
    literal_bake(&copy);
    same_streams(&old, &copy);
    let rotated_id = bake(&mut e, a, &ROTATE, CAP).unwrap();
    let rotated = mesh(&e, rotated_id);
    literal_rotate(&rotated);
    same_streams(&old, &rotated);
    assert!(e.geometries.get(id).unwrap().smooth);
    let flat = BAKED
        .as_chunks::<3>()
        .0
        .iter()
        .flat_map(|p| [p[0], p[1], 0.])
        .collect();
    e.update_geometry(id, Some(flat), None, None, None, None, None, None, None)
        .unwrap();
    let changed = mesh(&e, id);
    assert!(changed.vertices().iter().all(|v| v.normal == Vec3::Z));
    assert_eq!(changed.indices(), &[0, 2, 1]);
    assert!(Arc::ptr_eq(&old, &mesh(&e, a)));
    for (topology, count) in [("lines", 2), ("points", 1)] {
        let p = [0., 0., 0., 1., 0., 0.][..count * 3].to_vec();
        let src = e
            .create_geometry(p, None, None, None, None, None, None, Some(topology.into()))
            .unwrap();
        let result = bake(&mut e, src, &TRANSLATE, CAP).unwrap();
        let before = mesh(&e, src);
        let out = mesh(&e, result);
        same_streams(&before, &out);
        assert_eq!(before.indices(), out.indices());
        for (v, p) in out.vertices().iter().zip(before.vertices()) {
            assert_eq!(v.position, p.position + Vec3::new(0.5, 0.25, -0.5));
        }
    }
    let primitive = e.primitive_geometry("box").unwrap();
    let original = mesh(&e, primitive);
    let other = bake(&mut e, primitive, &REFLECT, CAP).unwrap();
    assert_ne!(other, primitive);
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    assert!(Arc::ptr_eq(&original, &mesh(&e, primitive)));
    println!(
        "R67_RAW_GEOMETRY_AFFINE generated_policy=true line_point=true translation=true rotation=true primitive_cache_exact=true"
    );
}
#[test]
fn r67_affine_native_atomic_denials() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false);
    let original = mesh(&e, a);
    let joint = authored(&mut e, false);
    let mut j = mesh(&e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    replace(&mut e, joint, j);
    let weight = authored(&mut e, false);
    let mut w = mesh(&e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    replace(&mut e, weight, w);
    let morph = authored(&mut e, false);
    let mut m = mesh(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let huge = e
        .create_geometry(
            vec![f32::MAX, 0., 0., 0., 0., 0., 0., 1., 0.],
            None,
            Some([0., 0., 1.].repeat(3)),
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let mut singular = REFLECT;
    singular[0] = 0.;
    let mut projective = REFLECT;
    projective[3] = 0.25;
    let mut nonfinite = REFLECT;
    nonfinite[0] = f32::NAN;
    let mut orientation_underflow = REFLECT;
    orientation_underflow[0] = -1e-20;
    orientation_underflow[5] = 1e-20;
    orientation_underflow[10] = 1e-20;
    let mut orientation_overflow = REFLECT;
    orientation_overflow[0] = -1e20;
    orientation_overflow[5] = 1e20;
    orientation_overflow[10] = 1e20;
    let mut position_overflow = TRANSLATE;
    position_overflow[0] = 2.;
    let stale = e.clone_geometry(a).unwrap();
    e.remove_geometry(stale).unwrap();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let shapes = e.shapes.clone();
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let before = [a, joint, weight, morph, huge].map(|x| mesh(&e, x));
    let cases = [
        (a, &REFLECT[..15], CAP),
        (a, &singular[..], CAP),
        (a, &projective[..], CAP),
        (a, &nonfinite[..], CAP),
        (a, &orientation_underflow[..], CAP),
        (a, &orientation_overflow[..], CAP),
        (huge, &position_overflow[..], CAP),
        (a, &REFLECT[..], payload() - 1),
        (a, &REFLECT[..], CAP + 1),
        (joint, &REFLECT[..], CAP),
        (weight, &REFLECT[..], CAP),
        (morph, &REFLECT[..], CAP),
        (stale, &REFLECT[..], CAP),
        (u32::MAX, &REFLECT[..], CAP),
    ];
    for (id, matrix, cost) in cases {
        assert!(bake(&mut e, id, matrix, cost).is_err());
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.export_scene_json().unwrap(), scene);
        assert_eq!(e.telemetry_json(), telemetry);
        assert_eq!(e.shapes, shapes);
        for (id, prior) in [a, joint, weight, morph, huge].iter().zip(before.iter()) {
            assert!(Arc::ptr_eq(prior, &mesh(&e, *id)));
        }
    }
    assert!(Arc::ptr_eq(&original, &mesh(&e, a)));
    let okay = bake(&mut e, a, &REFLECT, payload()).unwrap();
    assert_eq!(okay, stale + 1);
    literal_bake(&mesh(&e, okay));
    same_streams(&original, &mesh(&e, okay));
    println!(
        "R67_RAW_GEOMETRY_AFFINE denials=14 malformed_matrix=true orientation_range=true overflow=true budget=true skin_morph=true stale=true atomic=true no_id_consumption=true"
    );
}
