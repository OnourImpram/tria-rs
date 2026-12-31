//! Supplemental corrected native coverage for the selected-index edit bridge.
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

const POS: [f32; 12] = [0., 0., 0., 1., 0., 0., 1., 1., 0., 0., 1., 0.];
const IND: [u32; 9] = [3, 0, 1, 1, 2, 3, 3, 0, 2];
const PATCH: [u32; 2] = [2, 0];
const UPDATED: [u32; 9] = [3, 0, 2, 0, 2, 3, 3, 0, 2];
const CAP: u32 = 64 * 1024 * 1024;
const PAYLOAD: u32 = 164;
const AUTHORED_PAYLOAD: u32 = 356;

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
fn make(e: &mut TriaEngine, positions: Vec<f32>, indices: Vec<u32>, topology: &str) -> u32 {
    e.create_geometry(
        positions,
        Some(indices),
        None,
        None,
        None,
        None,
        None,
        Some(topology.to_owned()),
    )
    .unwrap()
}
fn triangle(e: &mut TriaEngine) -> u32 {
    make(e, POS.to_vec(), IND.to_vec(), "triangles")
}
fn full_update(e: &mut TriaEngine, id: u32, indices: &[u32]) {
    e.update_geometry(
        id,
        None,
        Some(indices.to_vec()),
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
}
fn edit(e: &mut TriaEngine, id: u32, first: u32, indices: &[u32], cap: u32) -> Result<()> {
    e.update_geometry_indices_range(id, first, indices, cap)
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
fn r102_index_range_update_native_identity_and_smooth_reference() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = triangle(&mut e);
    let reference = triangle(&mut e);
    let clone = e.clone_geometry(source).unwrap();
    let material = e
        .set_material(None, "unlit,baseColor", &[1., 1., 1., 1., 1.])
        .unwrap();
    let a = add_node(&mut e, source, "source A", material);
    let b = add_node(&mut e, source, "source B", material);
    let c = add_node(&mut e, clone, "clone", material);
    let h = handle(&e, source);
    let before = allocation(&e, source);
    let packet = e.geometry_attributes_snapshot(source, PAYLOAD).unwrap();
    let prior = e.geometry_index_range(source, 2, 2, 8).unwrap();
    assert_eq!(prior, vec![0, 4, 9, 2, 2, 1, 1]);
    assert_eq!(static_mesh_payload(&before), Some(PAYLOAD as usize));
    assert!(Arc::ptr_eq(&before, &allocation(&e, clone)));
    assert!(edit(&mut e, source, 2, &IND[2..4], PAYLOAD - 1).is_err());
    edit(&mut e, source, 2, &IND[2..4], PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&before, &allocation(&e, source)));
    full_update(&mut e, reference, &UPDATED);
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let telemetry = e.telemetry_json();
    edit(&mut e, source, 2, &PATCH, PAYLOAD).unwrap();
    let result = allocation(&e, source);
    assert!(!Arc::ptr_eq(&before, &result));
    assert_eq!(result.as_ref(), allocation(&e, reference).as_ref());
    assert_eq!(result.indices(), &UPDATED);
    assert_eq!(result.vertices()[1].normal, Vec3::ZERO);
    assert_eq!(
        e.geometry_attributes_snapshot(source, PAYLOAD).unwrap(),
        e.geometry_attributes_snapshot(reference, PAYLOAD).unwrap()
    );
    assert!(e.geometries.get(source).unwrap().smooth);
    assert_eq!(handle(&e, source), h);
    assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.node_geometries(a).unwrap(), vec![source]);
    assert_eq!(e.node_geometries(b).unwrap(), vec![source]);
    assert_eq!(e.node_geometries(c).unwrap(), vec![clone]);
    assert!(Arc::ptr_eq(&before, &allocation(&e, clone)));
    assert_eq!(
        e.geometry_attributes_snapshot(clone, PAYLOAD).unwrap(),
        packet
    );
    assert_eq!(prior, vec![0, 4, 9, 2, 2, 1, 1]);
    edit(&mut e, source, 2, &PATCH, PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&result, &allocation(&e, source)));
    println!(
        "R102_INDEX_UPDATE_NATIVE identity=true smooth_reference=true complete_cap=true clone=true shared_bindings=true noop_arc=true"
    );
}

fn authored(e: &mut TriaEngine) -> u32 {
    let g = e
        .create_geometry(
            POS.to_vec(),
            Some(IND.to_vec()),
            Some([0., -0., 2.].repeat(4)),
            Some([0., 0., 1., 0., 1., 1., 0., 1.].to_vec()),
            Some([0.25, 0.5].repeat(4)),
            Some([0.25, -0., 0.75, 1.].repeat(4)),
            Some([1., -0., 0., 1.].repeat(4)),
            None,
        )
        .unwrap();
    let mut mesh = allocation(e, g).as_ref().clone();
    mesh.set_source_uv0(Some(vec![[0.125, -0.]; 4])).unwrap();
    replace(e, g, mesh);
    g
}

#[test]
fn r102_index_range_update_native_authored_bits_and_hidden_uv0() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = authored(&mut e);
    let reference = authored(&mut e);
    let before = allocation(&e, source);
    let old = e
        .geometry_attributes_snapshot(source, AUTHORED_PAYLOAD)
        .unwrap();
    assert_eq!(
        static_mesh_payload(&before),
        Some(AUTHORED_PAYLOAD as usize)
    );
    assert!(edit(&mut e, source, 2, &PATCH, AUTHORED_PAYLOAD - 1).is_err());
    assert!(Arc::ptr_eq(&before, &allocation(&e, source)));
    full_update(&mut e, reference, &UPDATED);
    edit(&mut e, source, 2, &PATCH, AUTHORED_PAYLOAD).unwrap();
    let result = allocation(&e, source);
    let after = e
        .geometry_attributes_snapshot(source, AUTHORED_PAYLOAD)
        .unwrap();
    assert_eq!(
        after,
        e.geometry_attributes_snapshot(reference, AUTHORED_PAYLOAD)
            .unwrap()
    );
    // The native packet contains the explicit indices last, after all stored attributes.
    let end = old.len() - IND.len() * 4;
    assert_eq!(&old[..end], &after[..end]);
    assert_eq!(result.indices(), &UPDATED);
    assert!(!e.geometries.get(source).unwrap().smooth);
    for v in result.vertices() {
        assert_eq!(
            v.normal.to_array().map(f32::to_bits),
            [0.0_f32, -0., 2.].map(f32::to_bits)
        );
    }
    assert_eq!(
        result.tangents().unwrap()[0].map(f32::to_bits),
        [1.0_f32, -0., 0., 1.].map(f32::to_bits)
    );
    assert_eq!(
        result.colors().unwrap()[0][1].to_bits(),
        (-0.0_f32).to_bits()
    );
    assert_eq!(
        result.source_uv0().unwrap()[0][1].to_bits(),
        (-0.0_f32).to_bits()
    );
    println!(
        "R102_INDEX_UPDATE_NATIVE authored_bits=true hidden_uv0_cap=true literal_nonindex_packet=true full_reference=true"
    );
}

#[test]
fn r102_index_range_update_native_line_point_width_and_primitive_cache() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let line = make(&mut e, POS.to_vec(), vec![0, 0, 2, 3], "lines");
    edit(&mut e, line, 1, &[3, 1], 144).unwrap();
    assert_eq!(allocation(&e, line).indices(), &[0, 3, 1, 3]);
    assert_eq!(allocation(&e, line).topology(), Topology::LineList);
    let point = make(&mut e, POS.to_vec(), vec![0, 2, 1], "points");
    edit(&mut e, point, 1, &[3], 140).unwrap();
    assert_eq!(allocation(&e, point).indices(), &[0, 3, 1]);
    assert_eq!(allocation(&e, point).topology(), Topology::PointList);
    let wide = make(
        &mut e,
        vec![0.; 65537 * 3],
        vec![65536, 0, 65535, 65536],
        "points",
    );
    let h = handle(&e, wide);
    assert!(edit(&mut e, wide, 1, &[65536], 2_097_199).is_err());
    edit(&mut e, wide, 1, &[65536], 2_097_200).unwrap();
    assert_eq!(
        allocation(&e, wide).indices(),
        &[65536, 65536, 65535, 65536]
    );
    assert_eq!(handle(&e, wide), h);
    let primitive = e.primitive_geometry("box").unwrap();
    let other = e.primitive_geometry("sphere").unwrap();
    let before = allocation(&e, primitive);
    let item = before.indices()[0];
    let alternate = (item + 1) % before.vertices().len() as u32;
    assert_ne!(item, alternate);
    edit(&mut e, primitive, 0, &[item], CAP).unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    assert!(Arc::ptr_eq(&before, &allocation(&e, primitive)));
    edit(&mut e, primitive, 0, &[alternate], CAP).unwrap();
    assert_ne!(e.primitive_geometry("box").unwrap(), primitive);
    assert_eq!(e.primitive_geometry("sphere").unwrap(), other);
    assert_eq!(before.indices()[0], item);
    assert_eq!(allocation(&e, primitive).indices()[0], alternate);
    println!(
        "R102_INDEX_UPDATE_NATIVE line_crossing=true point=true wide_u32=true exact_cap=true primitive_noop=true changed_cache_only=true"
    );
}

#[test]
fn r102_index_range_update_native_atomic_denials() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let source = triangle(&mut e);
    let retired = e.clone_geometry(source).unwrap();
    e.remove_geometry(retired).unwrap();
    let joint = triangle(&mut e);
    let mut m = allocation(&e, joint).as_ref().clone();
    m.set_joints(Some(vec![[0; 4]; 4])).unwrap();
    replace(&mut e, joint, m);
    let weight = triangle(&mut e);
    let mut m = allocation(&e, weight).as_ref().clone();
    m.set_weights(Some(vec![[1., 0., 0., 0.]; 4])).unwrap();
    replace(&mut e, weight, m);
    let morph = triangle(&mut e);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let box_id = e.primitive_geometry("box").unwrap();
    let empty = e.geometry_edges(box_id, std::f64::consts::PI).unwrap();
    assert!(allocation(&e, empty).indices().is_empty());
    let missing = triangle(&mut e);
    let h = handle(&e, missing);
    assert!(e.stage.meshes.remove(h).is_some());
    let ids = [source, joint, weight, morph, empty];
    let before = ids.map(|g| allocation(&e, g));
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    let telemetry = e.telemetry_json();
    let cases: [(u32, u32, &[u32], u32); 16] = [
        (source, 0, &[], CAP),
        (source, 8, &PATCH, CAP),
        (source, 9, &[0], CAP),
        (source, u32::MAX, &[0], CAP),
        (source, 2, &[4, 0], CAP),
        (source, 2, &[u32::MAX, 0], CAP),
        (source, 2, &IND[2..4], PAYLOAD - 1),
        (source, 2, &PATCH, CAP + 1),
        (source, 2, &PATCH, 0),
        (retired, 0, &[0], CAP),
        (missing, 0, &[0], CAP),
        (u32::MAX, 0, &[0], CAP),
        (joint, 0, &[0], CAP),
        (weight, 0, &[0], CAP),
        (empty, 0, &[0], CAP),
        (empty, 0, &[], CAP),
    ];
    for (g, first, indices, cap) in cases.into_iter().chain([(morph, 0, &[0][..], CAP)]) {
        assert!(edit(&mut e, g, first, indices, cap).is_err());
        for (g, old) in ids.iter().zip(&before) {
            assert!(Arc::ptr_eq(old, &allocation(&e, *g)));
        }
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.shapes, shapes);
        assert_eq!(e.telemetry_json(), telemetry);
    }
    assert_eq!(e.clone_geometry(source).unwrap(), missing + 1);
    println!(
        "R102_INDEX_UPDATE_NATIVE denials=17 no_partial=true stale_missing=true skin_morph=true arcs_retained=true ids_unconsumed=true"
    );
}
