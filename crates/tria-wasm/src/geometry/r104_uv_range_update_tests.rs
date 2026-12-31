//! Supplemental corrected native coverage; the independently admitted OLD fixture is unchanged.
use super::r95_vertex_attribute_range_controls::{
    CAP, GREEN, PAYLOAD, U, U0, U1, allocation, authored, basic, handle, packet, replace, words,
};
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn edit(e: &mut TriaEngine, id: u32, first: u32, values: &[f32], cap: u32) -> Result<()> {
    e.update_geometry_uvs_range(id, first, values, cap)
}

fn patched_packet(mut before: Vec<u8>, count: usize, first: usize, values: &[f32]) -> Vec<u8> {
    // Five u32 header words, then positions and normals (six f32 per vertex).
    let at = 20 + count * 6 * 4 + first * 2 * 4;
    for (i, value) in values.iter().enumerate() {
        before[at + i * 4..at + i * 4 + 4].copy_from_slice(&value.to_le_bytes());
    }
    before
}

fn add_node(e: &mut TriaEngine, id: u32, name: &str, material: u32) -> u32 {
    e.add_node(
        name,
        None,
        Some(id),
        Some(material),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap()
}

#[test]
fn r104_uv_range_native_hidden_authored_bits_bindings_and_noop() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = authored(&mut e);
    let clone = e.clone_geometry(source).unwrap();
    let h = handle(&e, source);
    let original = allocation(&e, source);
    let before = e.geometry_attributes_snapshot(source, PAYLOAD).unwrap();
    assert_eq!(before, packet(GREEN));
    assert_eq!(static_mesh_payload(&original), Some(PAYLOAD as usize));
    let held = e.geometry_attribute_range(source, 2, 3, 2, 16).unwrap();
    assert_eq!(words(&held), words(&U[6..10]));
    let material = e
        .set_material(None, "unlit,baseColor", &[1., 1., 1., 1., 1.])
        .unwrap();
    let a = add_node(&mut e, source, "UV source A", material);
    let b = add_node(&mut e, source, "UV source B", material);
    let c = add_node(&mut e, clone, "UV clone", material);
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let telemetry = e.telemetry_json();
    let shapes = e.shapes.clone();

    // Even a no-op must satisfy the complete budget, including the hidden 48 bytes.
    assert!(edit(&mut e, source, 3, &U[6..10], PAYLOAD - 48).is_err());
    assert!(edit(&mut e, source, 3, &U[6..10], PAYLOAD - 1).is_err());
    edit(&mut e, source, 3, &U[6..10], PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&original, &allocation(&e, source)));

    // Equal numeric zeros are not the same stored Float32 bits.
    edit(&mut e, source, 0, &[0., U[1]], PAYLOAD).unwrap();
    let signed = allocation(&e, source);
    assert!(!Arc::ptr_eq(&original, &signed));
    assert_eq!(signed.vertices()[0].uv[0].to_bits(), 0);
    assert_eq!(original.vertices()[0].uv[0].to_bits(), (-0.0_f32).to_bits());
    assert_eq!(
        e.geometry_attributes_snapshot(source, PAYLOAD).unwrap(),
        patched_packet(before.clone(), 6, 0, &[0., U[1]])
    );
    let values = [-0., 1.5, 2., -0.25];
    let expected = patched_packet(
        patched_packet(before.clone(), 6, 0, &[0., U[1]]),
        6,
        3,
        &values,
    );
    edit(&mut e, source, 3, &values, PAYLOAD).unwrap();
    let changed = allocation(&e, source);
    assert!(!Arc::ptr_eq(&signed, &changed));
    assert_eq!(
        e.geometry_attributes_snapshot(source, PAYLOAD).unwrap(),
        expected
    );
    assert_eq!(
        words(&e.geometry_attribute_range(source, 3, 0, 6, 48).unwrap()),
        words(&U1)
    );
    assert_eq!(
        words(&e.geometry_attribute_range(source, 4, 0, 6, 48).unwrap()),
        words(&U0)
    );
    assert_eq!(words(&held), words(&U[6..10]));
    assert!(Arc::ptr_eq(&original, &allocation(&e, clone)));
    assert_eq!(
        e.geometry_attributes_snapshot(clone, PAYLOAD).unwrap(),
        before
    );
    assert_eq!(handle(&e, source), h);
    assert_eq!(e.node_geometries(a).unwrap(), vec![source]);
    assert_eq!(e.node_geometries(b).unwrap(), vec![source]);
    assert_eq!(e.node_geometries(c).unwrap(), vec![clone]);
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.shapes, shapes);
    assert!(!e.geometries.get(source).unwrap().smooth);
    edit(&mut e, source, 3, &values, PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&changed, &allocation(&e, source)));
    println!(
        "R104_UV_RANGE_NATIVE hidden_uv0=true uv1=true exact_packet=true signed_zero=true clone=true bindings=true noop_arc=true complete_cap=true no_resources=true"
    );
}

#[test]
fn r104_uv_range_native_transformed_smooth_and_primitive_cache() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let smooth = super::r67_affine_controls::authored(&mut e, true);
    let transformed = e
        .transformed_geometry(smooth, &super::r67_affine_controls::REFLECT, CAP)
        .unwrap();
    let h = handle(&e, transformed);
    let original = allocation(&e, transformed);
    let cap = static_mesh_payload(&original).unwrap() as u32;
    assert_eq!(cap, 252);
    assert!(e.geometries.get(transformed).unwrap().smooth);
    let before = e.geometry_attributes_snapshot(transformed, cap).unwrap();
    let values = [-0., 1.5];
    edit(&mut e, transformed, 1, &values, cap).unwrap();
    let after = allocation(&e, transformed);
    assert!(!Arc::ptr_eq(&original, &after));
    assert_eq!(
        e.geometry_attributes_snapshot(transformed, cap).unwrap(),
        patched_packet(before, 3, 1, &values)
    );
    assert_eq!(handle(&e, transformed), h);
    assert!(e.geometries.get(transformed).unwrap().smooth);
    assert_eq!(after.bounds(), original.bounds());

    let box_id = e.primitive_geometry("box").unwrap();
    let sphere_id = e.primitive_geometry("sphere").unwrap();
    let original = allocation(&e, box_id);
    let prior = original.vertices()[0].uv;
    let cap = static_mesh_payload(&original).unwrap() as u32;
    let clone = e.clone_geometry(box_id).unwrap();
    let h = handle(&e, box_id);
    edit(&mut e, box_id, 0, &prior, cap).unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), box_id);
    assert!(Arc::ptr_eq(&original, &allocation(&e, box_id)));
    assert_ne!(prior, [2., -1.]);
    edit(&mut e, box_id, 0, &[2., -1.], cap).unwrap();
    assert_eq!(handle(&e, box_id), h);
    assert_ne!(e.primitive_geometry("box").unwrap(), box_id);
    assert_eq!(e.primitive_geometry("sphere").unwrap(), sphere_id);
    assert!(Arc::ptr_eq(&original, &allocation(&e, clone)));
    assert_eq!(allocation(&e, box_id).vertices()[0].uv, [2., -1.]);

    let point = basic(&mut e, &[0., 0., 0.], &[0], "points");
    edit(&mut e, point, 0, &[-0., -0.25], 36).unwrap();
    assert_eq!(
        words(&e.geometry_attribute_range(point, 2, 0, 1, 8).unwrap()),
        words(&[-0., -0.25])
    );
    assert_eq!(allocation(&e, point).topology(), Topology::PointList);
    let line = basic(&mut e, &[0., 0., 0., 1., 0., 0.], &[0, 1], "lines");
    edit(&mut e, line, 1, &[2., -1.], 72).unwrap();
    assert_eq!(
        e.geometry_attribute_range(line, 2, 0, 2, 16).unwrap(),
        [0., 0., 2., -1.]
    );
    assert_eq!(allocation(&e, line).topology(), Topology::LineList);
    println!(
        "R104_UV_RANGE_NATIVE transformed_smooth_bits=true normal_policy=true bounds=true primitive_noop=true changed_cache_only=true point=true line=true"
    );
}

#[test]
fn r104_uv_range_native_atomic_denials_and_direct_setter() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = authored(&mut e);
    let retired = e.clone_geometry(source).unwrap();
    e.remove_geometry(retired).unwrap();
    let joint = authored(&mut e);
    let mut m = allocation(&e, joint).as_ref().clone();
    m.set_joints(Some(vec![[0; 4]; 6])).unwrap();
    replace(&mut e, joint, m);
    let weight = authored(&mut e);
    let mut m = allocation(&e, weight).as_ref().clone();
    m.set_weights(Some(vec![[1., 0., 0., 0.]; 6])).unwrap();
    replace(&mut e, weight, m);
    let morph = authored(&mut e);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let missing = authored(&mut e);
    let h = handle(&e, missing);
    assert!(e.stage.meshes.remove(h).is_some());
    let ids = [source, joint, weight, morph];
    let before = ids.map(|g| allocation(&e, g));
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    let telemetry = e.telemetry_json();
    let cases: [(u32, u32, &[f32], u32); 16] = [
        (source, 0, &[], CAP),
        (source, 0, &[1.], CAP),
        (source, 0, &[1., 2., 3.], CAP),
        (source, 5, &[1., 2., 3., 4.], CAP),
        (source, 6, &[1., 2.], CAP),
        (source, u32::MAX, &[1., 2.], CAP),
        (source, 0, &[1., f32::NAN], CAP),
        (source, 0, &[1., 2., f32::INFINITY, 4.], CAP),
        (source, 3, &U[6..10], PAYLOAD - 1),
        (source, 3, &[1., 2.], CAP + 1),
        (source, 3, &[1., 2.], 0),
        (retired, 0, &[1., 2.], CAP),
        (missing, 0, &[1., 2.], CAP),
        (u32::MAX, 0, &[1., 2.], CAP),
        (joint, 0, &[1., 2.], CAP),
        (weight, 0, &[1., 2.], CAP),
    ];
    for (g, first, values, cap) in cases.into_iter().chain([(morph, 0, &[1., 2.][..], CAP)]) {
        assert!(edit(&mut e, g, first, values, cap).is_err());
        for (g, old) in ids.iter().zip(&before) {
            assert!(Arc::ptr_eq(old, &allocation(&e, *g)));
        }
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.shapes, shapes);
        assert_eq!(e.telemetry_json(), telemetry);
    }
    assert_eq!(e.clone_geometry(source).unwrap(), missing + 1);

    // Direct validated native mesh setter rejects before touching any pair.
    let mut m = before[0].as_ref().clone();
    let uv_bits = |mesh: &MeshData| {
        mesh.vertices()
            .iter()
            .map(|v| v.uv.map(f32::to_bits))
            .collect::<Vec<_>>()
    };
    let old_uvs = uv_bits(&m);
    assert!(m.set_primary_uvs_range(0, &[]).is_err());
    assert!(m.set_primary_uvs_range(usize::MAX, &[[1., 2.]]).is_err());
    assert!(m.set_primary_uvs_range(5, &[[1., 2.], [3., 4.]]).is_err());
    assert!(
        m.set_primary_uvs_range(0, &[[1., 2.], [f32::NAN, 4.]])
            .is_err()
    );
    assert_eq!(uv_bits(&m), old_uvs);
    m.set_primary_uvs_range(0, &[[0., -0.]]).unwrap();
    assert_eq!(
        m.vertices()[0].uv.map(f32::to_bits),
        [0, (-0.0_f32).to_bits()]
    );
    assert_eq!(&uv_bits(&m)[1..], &old_uvs[1..]);
    assert_eq!(m.bounds(), before[0].bounds());
    println!(
        "R104_UV_RANGE_NATIVE denials=17 atomic=true skin_morph=true stale_missing=true arcs_retained=true ids_unconsumed=true direct_setter=true"
    );
}
