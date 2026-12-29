//! R91 retained authored attachment controls; no proposed API call.
use super::TriaEngine;
use super::r83_part_layer_controls::{
    ALL, Fixture, HIGH, bindings, direct_masks, fixture, literal, matrix, reference,
};

pub(super) fn rows(f: &Fixture, id: u32) -> Vec<u32> {
    let g = f.e.node_geometries(id).unwrap();
    let m = f.e.node_materials(id).unwrap();
    let masks = f.e.node_draw_layer_masks(id).unwrap();
    assert_eq!(g.len(), m.len());
    assert_eq!(g.len(), masks.len());
    g.into_iter()
        .zip(m)
        .zip(masks)
        .enumerate()
        .flat_map(|(i, ((geometry, material), mask))| [i as u32, geometry, material, mask])
        .collect()
}

pub(super) fn scene_state(e: &TriaEngine) -> (String, Vec<u32>, Vec<u8>) {
    (
        e.telemetry_json(),
        e.find_nodes(None, None).unwrap(),
        e.export_scene_glb(false).unwrap(),
    )
}

#[test]
fn r91_part_bindings_native_existing_controls() {
    let mut f = fixture();
    let mut r = reference();
    assert_eq!(f.g, [0, 1]);
    assert_eq!(f.m, [0, 1]);
    direct_masks(&mut f);
    let panel = rows(&f, f.panel);
    let peer = rows(&f, f.peer);
    assert_eq!(panel, [0, 0, 0, 1, 1, 1, 1, HIGH]);
    assert_eq!(peer, [0, 0, 0, 2, 1, 1, 1, 2]);
    println!(
        "R91_PART_BINDINGS_NATIVE CONTROL_PACKET {:?}",
        [panel, peer]
    );
    assert!(rows(&f, f.group).is_empty());
    assert_eq!(matrix(&mut f, &mut r), [15, 1, 2, 12, 0, 15]);
    f.e.set_active_draw_layer_mask(ALL);
    assert_eq!(f.e.render_cpu().unwrap(), literal(15));
    let saved = scene_state(&f.e);
    let original = bindings(&f.e, f.panel);
    let doomed = f.e.materials.remove(f.m[1]).unwrap();
    assert_eq!(f.e.node_materials(f.panel).unwrap(), [0]);
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), [0, 1]);
    assert_eq!(f.e.node_draw_layer_masks(f.panel).unwrap(), [1, HIGH]);
    assert_eq!(bindings(&f.e, f.panel), original);
    assert!(f.e.stage.materials.get(doomed).is_some());
    assert_eq!(f.e.telemetry_json(), saved.0);
    println!(
        "R91_PART_BINDINGS_NATIVE CONTROL panel=[0,0,0,1,1,1,1,2147483648] peer=[0,0,0,2,1,1,1,2] membership=15,1,2,12,0,15 full_rgba=true glb=true picks=true unregistered_old_material_omitted=true"
    );
}
