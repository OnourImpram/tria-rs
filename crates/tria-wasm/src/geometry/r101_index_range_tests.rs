use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

const POS: [f32; 12] = [0., 0., 0., 1., 0., 0., 1., 1., 0., 0., 1., 0.];
const IND: [u32; 9] = [3, 0, 1, 1, 2, 3, 3, 0, 2];
const CHANGED: [u32; 9] = [0, 1, 2, 2, 1, 3, 1, 0, 3];
const CAP: u32 = 64 * 1024 * 1024;

fn make(e: &mut TriaEngine, positions: Vec<f32>, indices: Option<Vec<u32>>, topology: &str) -> u32 {
    e.create_geometry(
        positions,
        indices,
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
    make(e, POS.to_vec(), Some(IND.to_vec()), "triangles")
}

fn exact(
    e: &TriaEngine,
    id: u32,
    topology: u32,
    vertices: u32,
    total: u32,
    first: u32,
    items: &[u32],
) -> Vec<u32> {
    let count = items.len() as u32;
    let output = e.geometry_index_range(id, first, count, count * 4).unwrap();
    let mut wanted = vec![topology, vertices, total, first, count];
    wanted.extend_from_slice(items);
    assert_eq!(output, wanted);
    output
}

fn handle(e: &TriaEngine, g: u32) -> Handle<MeshData> {
    e.geometries.get(g).unwrap().handle
}

#[test]
fn r101_index_range_native_legacy_whole_read_budget() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let g = triangle(&mut e);
    assert!(e.geometry_mesh_snapshot(g, 12).is_err());
    assert!(e.geometry_mesh_snapshot(g, 83).is_err());
    assert!(e.geometry_attributes_snapshot(g, 12).is_err());
    assert!(e.geometry_attributes_snapshot(g, 163).is_err());
    assert!(e.geometry_attribute_range(g, 7, 0, 1, 4).is_err());
    let raw = e.geometry_mesh_snapshot(g, 84).unwrap();
    assert_eq!(raw.len(), 96);
    let (words, remainder) = raw.as_chunks::<4>();
    assert!(remainder.is_empty());
    assert_eq!(
        words[..3]
            .iter()
            .copied()
            .map(u32::from_le_bytes)
            .collect::<Vec<_>>(),
        [0, 4, 9]
    );
    assert_eq!(
        words[15..]
            .iter()
            .copied()
            .map(u32::from_le_bytes)
            .collect::<Vec<_>>(),
        IND
    );
    assert_eq!(e.geometry_attributes_snapshot(g, 164).unwrap().len(), 184);
}

#[test]
fn r101_index_range_native_exact_owned_selected_items() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let g = triangle(&mut e);
    let original = e.geometry_mesh_snapshot(g, 84).unwrap();
    let arc = Arc::clone(e.stage.meshes.get(handle(&e, g)).unwrap());
    let telemetry = e.telemetry_json();
    for (first, end) in [(0, 1), (2, 5), (8, 9), (3, 3), (9, 9), (0, 9)] {
        let mut output = exact(&e, g, 0, 4, 9, first as u32, &IND[first..end]);
        output.fill(u32::MAX);
        exact(&e, g, 0, 4, 9, first as u32, &IND[first..end]);
    }
    assert!(Arc::ptr_eq(
        &arc,
        e.stage.meshes.get(handle(&e, g)).unwrap()
    ));
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.geometry_mesh_snapshot(g, 84).unwrap(), original);
    let line = make(&mut e, POS.to_vec(), Some(vec![0, 0, 2, 3]), "lines");
    let point = make(&mut e, POS.to_vec(), Some(vec![2, 0, 2]), "points");
    let identity = make(&mut e, POS[..9].to_vec(), None, "triangles");
    let box_id = e.primitive_geometry("box").unwrap();
    let empty = e.geometry_edges(box_id, std::f64::consts::PI).unwrap();
    let wide = make(
        &mut e,
        vec![0.; 65537 * 3],
        Some(vec![65536, 0, 65535, 65536]),
        "points",
    );
    exact(&e, line, 1, 4, 4, 1, &[0, 2]);
    exact(&e, point, 2, 4, 3, 1, &[0, 2]);
    exact(&e, identity, 0, 3, 3, 1, &[1, 2]);
    exact(&e, empty, 1, 0, 0, 0, &[]);
    exact(&e, wide, 2, 65537, 4, 0, &[65536, 0, 65535, 65536]);
    assert!(e.geometry_mesh_snapshot(wide, 16).is_err());
}

#[test]
fn r101_index_range_native_clone_and_denials() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let g = triangle(&mut e);
    let copy = e.clone_geometry(g).unwrap();
    let old = exact(&e, g, 0, 4, 9, 2, &IND[2..5]);
    e.update_geometry(
        g,
        None,
        Some(CHANGED.to_vec()),
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    exact(&e, g, 0, 4, 9, 2, &CHANGED[2..5]);
    exact(&e, copy, 0, 4, 9, 2, &IND[2..5]);
    e.remove_geometry(copy).unwrap();
    assert_eq!(old, vec![0, 4, 9, 2, 3, 1, 1, 2]);
    let missing = triangle(&mut e);
    let missing_handle = handle(&e, missing);
    assert!(e.stage.meshes.remove(missing_handle).is_some());
    let original = e.geometry_mesh_snapshot(g, 84).unwrap();
    let arc = Arc::clone(e.stage.meshes.get(handle(&e, g)).unwrap());
    let telemetry = e.telemetry_json();
    for (id, first, count, cap) in [
        (g, 10, 0, 0),
        (g, 8, 2, 8),
        (g, u32::MAX, 1, CAP),
        (g, 0, u32::MAX, CAP),
        (g, 0, 3, 11),
        (g, 0, 0, CAP + 1),
        (copy, 0, 0, 0),
        (missing, 0, 0, 0),
        (u32::MAX, 0, 0, 0),
    ] {
        assert!(e.geometry_index_range(id, first, count, cap).is_err());
    }
    assert!(Arc::ptr_eq(
        &arc,
        e.stage.meshes.get(handle(&e, g)).unwrap()
    ));
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.geometry_mesh_snapshot(g, 84).unwrap(), original);
}

#[test]
fn r101_index_range_native_authored_deforming_connectivity() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let g = triangle(&mut e);
    let h = handle(&e, g);
    let mut data = e.stage.meshes.get(h).unwrap().as_ref().clone();
    data.set_joints(Some(vec![[0; 4]; 4])).unwrap();
    data.set_weights(Some(vec![[1., 0., 0., 0.]; 4])).unwrap();
    data.set_morph_targets(vec![MorphTarget {
        name: Some("authored".into()),
        ..Default::default()
    }])
    .unwrap();
    assert!(e.stage.meshes.replace(h, data).is_some());
    let original = e.geometry_mesh_snapshot(g, 84).unwrap();
    assert!(e.geometry_attributes_snapshot(g, CAP).is_err());
    assert!(e.geometry_attribute_range(g, 0, 0, 1, 12).is_err());
    let arc = Arc::clone(e.stage.meshes.get(h).unwrap());
    exact(&e, g, 0, 4, 9, 2, &IND[2..5]);
    exact(&e, g, 0, 4, 9, 9, &[]);
    assert!(Arc::ptr_eq(&arc, e.stage.meshes.get(h).unwrap()));
    assert_eq!(e.geometry_mesh_snapshot(g, 84).unwrap(), original);
}
