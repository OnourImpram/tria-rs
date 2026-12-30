//! Genuine asset-enabled native raw old/default controls; no JS Files import needed.
use super::*;
#[allow(dead_code)]
#[path = "r98_scene_selection_data.rs"]
mod data;
pub(super) use data::*;

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(64, 64).unwrap();
    e.set_camera(0.0, 0.0, 4.0, 0.0, 0.0, 0.0, 0.9, 0.1, 100.0)
        .unwrap();
    e.set_clear_color(0.0, 0.0, 0.0, 1.0).unwrap();
    e
}
pub(super) fn packet() -> Vec<u8> {
    let mut p = Vec::new();
    for v in [1_u32, 0, 3, 3, 0] {
        p.extend(v.to_le_bytes());
    }
    for a in [
        POSITIONS.as_flattened(),
        NORMALS.as_flattened(),
        UV.as_flattened(),
    ] {
        for v in a {
            p.extend(v.to_le_bytes());
        }
    }
    for i in [0_u32, 1, 2] {
        p.extend(i.to_le_bytes());
    }
    p
}
pub(super) fn check(e: &TriaEngine, id: u32, order: &[usize], roots: &[usize]) -> Vec<u32> {
    let root = e.model_root(id).unwrap();
    let mut pending = e.node_children(Some(root)).unwrap();
    pending.reverse();
    let mut rows = Vec::new();
    while let Some(n) = pending.pop() {
        rows.push(n);
        pending.extend(e.node_children(Some(n)).unwrap().into_iter().rev());
    }
    assert_eq!(
        rows.iter()
            .map(|&n| e.node_name(n).unwrap())
            .collect::<Vec<_>>(),
        order.iter().map(|&s| NAMES[s]).collect::<Vec<_>>()
    );
    assert_eq!(
        e.node_children(Some(root))
            .unwrap()
            .iter()
            .map(|&n| e.node_name(n).unwrap())
            .collect::<Vec<_>>(),
        roots.iter().map(|&s| NAMES[s]).collect::<Vec<_>>()
    );
    let mut ids = [None; 8];
    for (&s, &n) in order.iter().zip(&rows) {
        ids[s] = Some(n);
    }
    for (&s, &n) in order.iter().zip(&rows) {
        assert_eq!(
            e.node_parent(n).unwrap(),
            Some(PARENTS[s].map_or(root, |p| ids[p].unwrap()))
        );
        assert_eq!(&e.node_values(n).unwrap()[..3], &LOCAL[s]);
        assert_eq!(&e.node_world(n).unwrap()[12..15], &WORLD[s]);
        let g = e.node_geometries(n).unwrap();
        let m = e.node_materials(n).unwrap();
        assert_eq!(g.len(), usize::from(MESH[s].is_some()));
        assert_eq!(m.len(), g.len());
        if let Some(mesh) = MESH[s] {
            assert_eq!(e.geometry_attributes_snapshot(g[0], 108).unwrap(), packet());
            assert_eq!(
                e.material_values(m[0], "baseColor").unwrap(),
                RGBA[mesh].map(|v| f64::from(v) / 255.0)
            );
        }
    }
    if let Some(shared) = ids[2] {
        for s in [5, 6] {
            if let Some(other) = ids[s] {
                assert_eq!(
                    e.node_geometries(shared).unwrap(),
                    e.node_geometries(other).unwrap()
                );
                assert_eq!(
                    e.node_materials(shared).unwrap(),
                    e.node_materials(other).unwrap()
                );
            }
        }
    }
    rows
}
pub(super) fn compare(e: &mut TriaEngine, id: u32, ordinal: usize, label: &str) -> u64 {
    check(e, id, ORDERS[ordinal], ROOTS[ordinal]);
    let mut r = engine();
    let m = r
        .load_glb(&glb(&format!("glb_ref{ordinal}")), "selected", false)
        .unwrap();
    check(&r, m, ORDERS[ordinal], ROOTS[ordinal]);
    let x = e.render_cpu().unwrap();
    let y = r.render_cpu().unwrap();
    assert_eq!(x, y);
    let depth = e.framebuffer.as_ref().unwrap().depth();
    assert_eq!(depth, r.framebuffer.as_ref().unwrap().depth());
    let a = e.export_scene_glb(false).unwrap();
    let b = r.export_scene_glb(false).unwrap();
    assert_eq!(a, b);
    let raw_depth: Vec<u8> = depth.iter().flat_map(|v| v.to_le_bytes()).collect();
    for (field, bytes) in [
        ("rgba", x.as_slice()),
        ("depth", raw_depth.as_slice()),
        ("glb", a.as_slice()),
    ] {
        println!(
            "R98_SCENE_RAW_BYTES {label} {ordinal} {field} {}",
            hex(bytes)
        );
    }
    println!(
        "R98_SCENE_RAW {label} ordinal={ordinal} nodes={} rgba={:016x} depth={:016x} glb={:016x} packet={:016x}",
        ORDERS[ordinal].len(),
        fnv(&x),
        fnv(&raw_depth),
        fnv(&a),
        fnv(&packet())
    );
    fnv(&x)
}
#[test]
fn r98_raw_existing_default_first_implicit_and_reference() {
    let mut e = engine();
    let mut asks = Vec::new();
    let id = e
        .gltf_from(json("external"), "selected", false, |u| {
            asks.push(u.to_owned());
            sidecar(u)
        })
        .unwrap();
    assert_eq!(asks, [BIN_URI, IMAGE_URI]);
    let h = compare(&mut e, id, 1, "default");
    let mut e = engine();
    let id = e.load_glb(&glb("glb_first"), "selected", false).unwrap();
    assert_ne!(h, compare(&mut e, id, 0, "first"));
    let mut e = engine();
    let id = e.load_glb(&glb("glb_implicit"), "selected", false).unwrap();
    check(&e, id, IMPLICIT, &[0, 2, 3, 7]);
    let mut e = engine();
    let id = e.load_glb(&glb("glb_ref2"), "selected", false).unwrap();
    compare(&mut e, id, 2, "empty-authored");
    println!("R98_SCENE_RAW legacy default=1 first=0 implicit=8 empty=0");
}
#[test]
fn r98_raw_existing_dependencies_and_active_variant() {
    let mut e = engine();
    assert_eq!(
        e.gltf_dependency_names(json("external")).unwrap(),
        [BIN_URI, IMAGE_URI]
    );
    assert_eq!(
        e.glb_dependency_names(&glb("glb_external")).unwrap(),
        [IMAGE_URI]
    );
    assert!(e.glb_dependency_names(&glb("glb")).unwrap().is_empty());
    let id = e
        .gltf_bytes_from_variant(
            json("variant").as_bytes(),
            "legacy variant",
            false,
            0,
            sidecar,
        )
        .unwrap();
    let root = e.model_root(id).unwrap();
    assert_eq!(
        e.node_children(Some(root))
            .unwrap()
            .iter()
            .map(|&n| e.node_name(n).unwrap())
            .collect::<Vec<_>>(),
        ["RightRoot", "SharedBlue"]
    );
    println!("R98_SCENE_RAW old dependency names exact, variant default retained");
}
