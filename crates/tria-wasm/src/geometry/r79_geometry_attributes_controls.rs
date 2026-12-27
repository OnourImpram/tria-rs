//! Independent stored local mesh and legacy packet oracle, test only.
use super::*;
use std::sync::Arc;

pub(super) const P: [f32; 9] = [-0.0, 0., 0., 1., 0., 0., 0., 1., 0.];
pub(super) const I: [u32; 3] = [0, 1, 2];
pub(super) const N: [f32; 9] = [0., 0., 1., 0., 0., 1., 0., 0., 1.];
pub(super) const UV: [f32; 6] = [0.125, 0.875, 0.5, 0.875, 0.125, 0.25];
pub(super) const UV1: [f32; 6] = [0.25, 0.75, 0.75, 0.75, 0.25, 0.25];
pub(super) const C: [f32; 12] = [1., 0., 0., 1., 0., 0.5, 0., 0.5, 0., 0., 1., 0.25];
pub(super) const T: [f32; 12] = [1., 0., 0., 1., 1., 0., 0., 1., 1., 0., 0., -1.];
pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const PAYLOAD: u32 = 228;

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(48, 48).unwrap();
    e.set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 16.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn authored(e: &mut TriaEngine, hidden: bool) -> u32 {
    let primary = if hidden { UV1 } else { UV };
    let id = e
        .create_geometry(
            P.to_vec(),
            Some(I.to_vec()),
            Some(N.to_vec()),
            Some(primary.to_vec()),
            Some(UV1.to_vec()),
            Some(C.to_vec()),
            Some(T.to_vec()),
            None,
        )
        .unwrap();
    if hidden {
        let mut mesh = allocation(e, id).as_ref().clone();
        mesh.set_source_uv0(Some(UV.as_chunks::<2>().0.to_vec()))
            .unwrap();
        replace(e, id, mesh);
    }
    id
}
pub(super) fn basic(e: &mut TriaEngine, p: &[f32], i: &[u32], kind: &str) -> u32 {
    e.create_geometry(
        p.to_vec(),
        Some(i.to_vec()),
        None,
        None,
        None,
        None,
        None,
        Some(kind.into()),
    )
    .unwrap()
}
pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}
pub(super) fn replace(e: &mut TriaEngine, id: u32, mesh: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, mesh).is_some());
}
fn floats(out: &mut Vec<u8>, values: &[f32]) {
    for v in values {
        out.extend(v.to_le_bytes());
    }
}
pub(super) fn old_packet() -> Vec<u8> {
    let mut out = Vec::new();
    for v in [0_u32, 3, 3] {
        out.extend(v.to_le_bytes());
    }
    floats(&mut out, &P);
    for v in I {
        out.extend(v.to_le_bytes());
    }
    out
}
/// Authored literal independent wire oracle; not product encoder.
pub(super) fn full_packet(hidden: bool, p: &[f32]) -> Vec<u8> {
    let mut out = Vec::new();
    for v in [1_u32, 0, 3, 3, if hidden { 15 } else { 13 }] {
        out.extend(v.to_le_bytes());
    }
    for xs in [p, &N, if hidden { &UV1 } else { &UV }, &UV1] {
        floats(&mut out, xs);
    }
    if hidden {
        floats(&mut out, &UV);
    }
    floats(&mut out, &C);
    floats(&mut out, &T);
    for v in I {
        out.extend(v.to_le_bytes());
    }
    out
}
pub(super) fn minimal_packet(kind: u32, p: &[f32], i: &[u32], flags: u32) -> Vec<u8> {
    let mut out = Vec::new();
    for v in [1, kind, (p.len() / 3) as u32, i.len() as u32, flags] {
        out.extend(v.to_le_bytes());
    }
    floats(&mut out, p);
    for _ in 0..p.len() / 3 * 5 {
        out.extend(0_f32.to_le_bytes());
    }
    for v in i {
        out.extend(v.to_le_bytes());
    }
    out
}
pub(super) fn direct_check(e: &TriaEngine, id: u32, hidden: bool) {
    let m = allocation(e, id);
    assert_eq!(m.topology(), Topology::TriangleList);
    assert_eq!(m.indices(), I);
    let mut p = Vec::new();
    let mut n = Vec::new();
    let mut uv = Vec::new();
    for v in m.vertices() {
        p.extend(v.position.to_array().map(f32::to_bits));
        n.extend(v.normal.to_array());
        uv.extend(v.uv);
    }
    assert_eq!(p, P.map(f32::to_bits));
    assert_eq!(n, N);
    assert_eq!(uv, if hidden { UV1 } else { UV });
    assert_eq!(m.uv1(), Some(UV1.as_chunks::<2>().0));
    assert_eq!(m.source_uv0(), hidden.then_some(UV.as_chunks::<2>().0));
    assert_eq!(m.colors(), Some(C.as_chunks::<4>().0));
    assert_eq!(m.tangents(), Some(T.as_chunks::<4>().0));
    assert_eq!(
        static_mesh_payload(&m),
        Some(if hidden { 252 } else { 228 })
    );
    assert_eq!(e.geometry_mesh_snapshot(id, 48).unwrap(), old_packet());
}
pub(super) fn attach(e: &mut TriaEngine, id: u32) -> u32 {
    let material = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "authored triangle",
        None,
        Some(id),
        Some(material),
        &[0.125, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap()
}
#[test]
fn r79_geometry_attributes_native_existing_stored_reference() {
    let mut e = engine();
    let id = authored(&mut e, false);
    let hidden = authored(&mut e, true);
    direct_check(&e, id, false);
    direct_check(&e, hidden, true);
    let copy = e.clone_geometry(id).unwrap();
    let a = allocation(&e, id);
    assert!(Arc::ptr_eq(&a, &allocation(&e, copy)));
    let node = attach(&mut e, id);
    let frame = e.render_cpu().unwrap();
    assert_eq!(frame.len(), 48 * 48 * 4);
    assert!(frame.as_chunks::<4>().0.iter().any(|p| p[..3] != [0, 0, 0]));
    let glb = e.export_scene_glb(false).unwrap();
    let telemetry = e.telemetry_json();
    for g in [id, hidden, copy] {
        assert_eq!(e.geometry_mesh_snapshot(g, 48).unwrap(), old_packet());
        assert!(e.geometry_mesh_snapshot(g, 47).is_err());
    }
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.node_geometries(node).unwrap(), vec![id]);
    assert!(Arc::ptr_eq(&a, &allocation(&e, id)));
    assert_eq!(e.render_cpu().unwrap(), frame);
    e.remove_geometry(copy).unwrap();
    assert!(e.geometry_mesh_snapshot(copy, 48).is_err());
    println!(
        "R79_GEOMETRY_ATTRIBUTES_NATIVE old_stored=true legacy_packet60=true authored_streams=true hidden_uv0=true signed_zero=true retained_full_frame_glb=true no_mutation=true"
    );
}
