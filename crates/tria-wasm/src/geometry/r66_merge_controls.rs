use super::*;
use std::sync::Arc;
use tria::geometry::{Topology, merge_meshes_compatible};

pub(super) const PA: [f32; 15] = [
    -0.95, -0.30, 0.0, -0.35, -0.30, 0.0, -0.35, 0.30, 0.0, -0.95, 0.30, 0.0, -1.0, 0.4, 0.05,
];
pub(super) const PB: [f32; 15] = [
    0.35, -0.30, 0.0, 0.95, -0.30, 0.0, 0.95, 0.30, 0.0, 0.35, 0.30, 0.0, 1.0, 0.4, 0.05,
];
pub(super) const INDICES: [u32; 6] = [0, 1, 2, 0, 2, 3];

pub(super) fn authored(e: &mut TriaEngine, right: bool, smooth: bool, colors: bool) -> u32 {
    let p = if right { PB } else { PA };
    let color = if right {
        [0.0, 0.0, 1.0, 0.75]
    } else {
        [1.0, 0.0, 0.0, 1.0]
    };
    let uv = if right { [0.75, 0.25] } else { [0.25, 0.75] };
    let uv1 = if right { [0.25, 0.75] } else { [0.75, 0.25] };
    let tangent = if right {
        [1.0, 0.0, 0.0, -1.0]
    } else {
        [1.0, 0.0, 0.0, 1.0]
    };
    let id = e
        .create_geometry(
            p.to_vec(),
            Some(INDICES.to_vec()),
            (!smooth).then(|| [0.0, 0.0, 1.0].repeat(5)),
            Some(uv.repeat(5)),
            Some(uv1.repeat(5)),
            colors.then(|| color.repeat(5)),
            Some(tangent.repeat(5)),
            None,
        )
        .unwrap();
    let mut m = allocation(e, id).as_ref().clone();
    let hidden = if right {
        [0.125, 0.625]
    } else {
        [0.875, 0.375]
    };
    m.set_source_uv0(Some([hidden; 5].to_vec())).unwrap();
    replace(e, id, m);
    id
}

pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}
pub(super) fn replace(e: &mut TriaEngine, id: u32, m: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, m).is_some());
}

// Independently assembled literal topology, source identities and exact
// represented streams. No call to the candidate or to native merge in this oracle.
pub(super) fn reference(a: &MeshData, b: &MeshData) -> MeshData {
    assert_eq!(a.vertices().len(), 5);
    assert_eq!(b.vertices().len(), 5);
    let mut vertices = a.vertices().to_vec();
    vertices.extend_from_slice(b.vertices());
    let mut out = MeshData::from_vertices_with_topology(
        vertices,
        vec![0, 1, 2, 0, 2, 3, 5, 6, 7, 5, 7, 8],
        Topology::TriangleList,
    )
    .unwrap();
    out.set_tangents(Some(
        [a.tangents().unwrap(), b.tangents().unwrap()].concat(),
    ))
    .unwrap();
    out.set_uv1(Some([a.uv1().unwrap(), b.uv1().unwrap()].concat()))
        .unwrap();
    out.set_source_uv0(Some(
        [a.source_uv0().unwrap(), b.source_uv0().unwrap()].concat(),
    ))
    .unwrap();
    out.set_colors(Some([a.colors().unwrap(), b.colors().unwrap()].concat()))
        .unwrap();
    out
}

#[test]
fn r66_merge_legacy_control() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = authored(&mut e, false, false, true);
    let b = authored(&mut e, true, false, true);
    let aa = allocation(&e, a);
    let bb = allocation(&e, b);
    let expected = reference(&aa, &bb);
    assert_eq!(
        merge_meshes_compatible(&[&aa, &bb], 10, 12).unwrap(),
        expected
    );
    assert!(merge_meshes_compatible(&[&aa, &bb], 9, 12).is_err());
    assert!(merge_meshes_compatible(&[&aa, &bb], 10, 11).is_err());
    let copy = e.clone_geometry(a).unwrap();
    assert_eq!(
        e.geometry_mesh_snapshot(a, 1024).unwrap(),
        e.geometry_mesh_snapshot(copy, 1024).unwrap()
    );
    assert_eq!(allocation(&e, copy).as_ref(), aa.as_ref());
    e.remove_geometry(copy).unwrap();
    assert!(Arc::ptr_eq(&aa, &allocation(&e, a)));
    assert!(Arc::ptr_eq(&bb, &allocation(&e, b)));
    println!(
        "R66_RAW_GEOMETRY_MERGE_CONTROL native_exact=true hidden_uv0=true legacy_clone=true budgets=true sources_exact=true"
    );
}
