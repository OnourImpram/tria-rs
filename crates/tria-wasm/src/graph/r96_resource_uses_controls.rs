//! Existing native attachment identity and removal diagnostics, independent of the absent API.
use super::TriaEngine;
use super::r75_geometry_at_controls::node;
use super::r83_part_layer_controls::{
    ALL, Fixture, HIGH, bindings, direct_masks, fixture, literal,
};

pub(super) const CAP: u32 = 65536;
pub(super) const G0: [u32; 12] = [1, 0, 1, 2, 0, 2, 4, 0, 0, 4, 1, HIGH];
pub(super) const G1: [u32; 6] = [1, 1, HIGH, 2, 1, 2];
pub(super) const M0: [u32; 12] = [1, 0, 1, 2, 0, 2, 4, 1, HIGH, 7, 0, 0];
pub(super) const M1: [u32; 12] = [1, 1, HIGH, 2, 1, 2, 4, 0, 0, 6, 0, 2];

pub(super) struct Uses {
    pub f: Fixture,
    pub hidden_group: u32,
    pub hidden: u32,
    pub empty_group: u32,
    pub line: u32,
    pub point: u32,
    pub g_clone: u32,
    pub m_clone: u32,
    pub g_line: u32,
    pub g_point: u32,
}

pub(super) fn make() -> Uses {
    let mut f = fixture();
    direct_masks(&mut f);
    let e = &mut f.e;
    let g_clone = e.clone_geometry(f.g[0]).unwrap();
    let m_clone = e.clone_material(f.m[0]).unwrap();
    let g_line = e
        .create_geometry(
            vec![0., 0., 0., 1., 0., 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let g_point = e
        .create_geometry(
            vec![0., 0., 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    assert_eq!((g_clone, m_clone, g_line, g_point), (2, 2, 3, 4));
    let hidden_group = node(e, "hidden group", None, None, None, 0., false);
    let hidden = node(
        e,
        "hidden repeated",
        Some(f.g[0]),
        Some(f.m[1]),
        Some(hidden_group),
        0.,
        true,
    );
    let empty_group = node(e, "empty group", None, None, None, 0., true);
    let line = node(
        e,
        "hidden line",
        Some(g_line),
        Some(f.m[1]),
        Some(hidden_group),
        0.,
        true,
    );
    let point = node(
        e,
        "hidden point",
        Some(g_point),
        Some(f.m[0]),
        Some(hidden_group),
        0.,
        true,
    );
    assert_eq!(
        [
            f.group,
            f.panel,
            f.peer,
            hidden_group,
            hidden,
            empty_group,
            line,
            point
        ],
        [0, 1, 2, 3, 4, 5, 6, 7]
    );
    let key = *e.nodes.get(hidden).unwrap();
    let mut part = bindings(e, hidden)[0];
    part.layer_mask = 0;
    let mut repeat = part;
    repeat.material = *e.materials.get(f.m[0]).unwrap();
    repeat.layer_mask = HIGH;
    e.stage
        .restore_node_bindings(key, vec![part, repeat])
        .unwrap();
    e.set_node_draw_layer_mask(line, 2).unwrap();
    e.set_node_draw_layer_mask(point, 0).unwrap();
    e.set_active_draw_layer_mask(ALL);
    Uses {
        f,
        hidden_group,
        hidden,
        empty_group,
        line,
        point,
        g_clone,
        m_clone,
        g_line,
        g_point,
    }
}

// Independent old public path: bounded per-node bridge plus explicit IDs.
// Deliberately not the future reverse helper or viewport-visible traversal.
pub(super) fn legacy(e: &TriaEngine, kind: u32, id: u32) -> Vec<u32> {
    let mut nodes = e.find_nodes(None, None).unwrap();
    nodes.sort_unstable();
    let mut out = Vec::new();
    for n in nodes {
        for row in e
            .node_part_bindings_snapshot(n, 4096, CAP)
            .unwrap()
            .as_chunks::<4>()
            .0
        {
            if row[1 + kind as usize] == id {
                out.extend_from_slice(&[n, row[0], row[3]]);
            }
        }
    }
    out
}
pub(super) fn baseline(e: &TriaEngine) -> Vec<Vec<u32>> {
    vec![
        legacy(e, 0, 0),
        legacy(e, 0, 1),
        legacy(e, 1, 0),
        legacy(e, 1, 1),
        legacy(e, 0, 2),
        legacy(e, 1, 2),
        legacy(e, 0, 3),
        legacy(e, 0, 4),
    ]
}
pub(super) fn expected() -> Vec<Vec<u32>> {
    vec![
        G0.to_vec(),
        G1.to_vec(),
        M0.to_vec(),
        M1.to_vec(),
        vec![],
        vec![],
        vec![6, 0, 2],
        vec![7, 0, 0],
    ]
}
pub(super) fn state(e: &TriaEngine) -> (String, Vec<u32>, Vec<Vec<u32>>, Vec<u8>, u32) {
    let ids = e.find_nodes(None, None).unwrap();
    let rows = ids
        .iter()
        .map(|&n| e.node_part_bindings_snapshot(n, 4096, CAP).unwrap())
        .collect();
    (
        e.telemetry_json(),
        ids,
        rows,
        e.export_scene_glb(false).unwrap(),
        e.active_draw_layer_mask(),
    )
}
pub(super) fn image(e: &mut TriaEngine, bits: u8) -> Vec<u8> {
    let rgba = e.render_cpu().unwrap();
    assert_eq!(rgba, literal(bits));
    rgba
}
pub(super) fn hex(b: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(b.len() * 2);
    for v in b {
        write!(&mut out, "{v:02x}").unwrap();
    }
    out
}
#[test]
fn r96_resource_uses_native_existing_reference() {
    let mut u = make();
    let e = &mut u.f.e;
    let rgba = image(e, 15);
    assert_eq!(
        e.pick_pixel(24, 54).unwrap().first().copied(),
        Some(f64::from(u.f.panel))
    );
    assert_eq!(
        e.pick_pixel(72, 18).unwrap().first().copied(),
        Some(f64::from(u.f.peer))
    );
    let before = state(e);
    let rows = baseline(e);
    assert_eq!(rows, expected());
    assert_eq!(rows[6], [u.line, 0, 2]);
    assert_eq!(rows[7], [u.point, 0, 0]);
    assert_eq!(
        e.nodes_where(|p| p.mesh == e.geometries.get(0).unwrap().handle),
        3
    );
    assert_eq!(
        e.remove_geometry(0).unwrap_err().0,
        "geometry 0 is still used by 3 nodes, so remove or change those first"
    );
    assert_eq!(
        e.remove_material(0).unwrap_err().0,
        "material 0 is still used by 4 nodes, so remove or change those first"
    );
    assert_eq!(state(e), before);
    println!("R96_RESOURCE_USES_NATIVE CONTROL_ROWS {rows:?}");
    println!("R96_RESOURCE_USES_NATIVE CONTROL_RGBA {}", hex(&rgba));
    println!("R96_RESOURCE_USES_NATIVE CONTROL_GLB {}", hex(&before.3));
    println!(
        "R96_RESOURCE_USES_NATIVE CONTROL nodes=8 parts=8 geometry_users=3 geometry_occurrences=4 material_users=4 full_frame=true hidden=true clones_unbound=true"
    );
}
