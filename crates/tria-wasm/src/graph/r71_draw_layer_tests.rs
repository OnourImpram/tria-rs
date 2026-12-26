use super::r71_draw_layer_controls::*;
use super::*;

// Only these four method expressions are expected old compile diagnostics.
fn set_node(e: &mut TriaEngine, id: u32, mask: u32) -> Result<()> {
    e.set_node_draw_layer_mask(id, mask)
}
fn get_node(e: &TriaEngine, id: u32) -> Result<Vec<u32>> {
    e.node_draw_layer_masks(id)
}
fn set_active(e: &mut TriaEngine, mask: u32) {
    e.set_active_draw_layer_mask(mask);
}
fn get_active(e: &TriaEngine) -> u32 {
    e.active_draw_layer_mask()
}

#[test]
fn r71_draw_layer_native_active_and_authored_identity() {
    let mut f = fixture();
    let mut reference = fixture();
    let json = f.engine.export_scene_json().unwrap();
    let bounds = f.engine.world_bounds(None).unwrap();
    let ids = f.engine.find_nodes(None, None).unwrap();
    assert_eq!(get_active(&f.engine), ALL);
    assert!(get_node(&f.engine, f.group).unwrap().is_empty());
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [ALL]);
    set_node(&mut f.engine, f.left, 1).unwrap();
    set_node(&mut f.engine, f.right, HIGH).unwrap();
    for active in [ALL, 1, HIGH, 0, ALL, 1, 1] {
        set_active(&mut f.engine, active);
        assert_eq!(get_active(&f.engine), active);
        assert_eq!(get_node(&f.engine, f.left).unwrap(), [1]);
        assert_eq!(get_node(&f.engine, f.right).unwrap(), [HIGH]);
        assert_selection(&mut f, &mut reference, active);
        assert_eq!(f.engine.export_scene_json().unwrap(), json);
        assert_eq!(f.engine.world_bounds(None).unwrap(), bounds);
        assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    }
    assert_json_loss(&f.engine);
    let mut reopened = fixture();
    reopened.engine.import_scene_json(&json).unwrap();
    let left = reopened
        .engine
        .find_nodes(Some("left".into()), None)
        .unwrap()[0];
    assert_eq!(get_active(&reopened.engine), ALL);
    assert_eq!(get_node(&reopened.engine, left).unwrap(), [ALL]);
    assert_eq!(
        reopened.engine.render_cpu().unwrap(),
        visibility_reference(&mut reference, ALL)
    );
    println!(
        "R71_DRAW_LAYERS native_active=true getters_exact=true repeated_set=true full_rgba_visibility_reference=true picks=true authored_visibility_bounds_and_ids=true glb_active_meshes=true json_omitted_three_warnings=true reopen_all=true"
    );
}

#[test]
fn r71_draw_layer_native_order_ownership_and_denials() {
    let mut f = fixture();
    // Mixed existing multipart bindings have ordered masks. Set all, don't
    // imply that layers belong to the Node or change the two attachments.
    let node = *f.engine.nodes.get(f.left).unwrap();
    let mut parts = f.engine.stage.node_bindings(node).to_vec();
    parts.push(parts[0]);
    parts[0].layer_mask = HIGH;
    parts[1].layer_mask = 1;
    f.engine.stage.restore_node_bindings(node, parts).unwrap();
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [HIGH, 1]);
    let mut own = get_node(&f.engine, f.left).unwrap();
    own[0] = 0;
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [HIGH, 1]);
    let geometry = f.engine.node_geometries(f.left).unwrap();
    let material = f.engine.node_materials(f.left).unwrap();
    set_node(&mut f.engine, f.left, HIGH).unwrap();
    assert_eq!(masks(&f.engine, f.left), [HIGH, HIGH]);
    assert_eq!(f.engine.node_geometries(f.left).unwrap(), geometry);
    assert_eq!(f.engine.node_materials(f.left).unwrap(), material);
    f.engine.set_node_material_at(f.left, 1, f.red).unwrap();
    f.engine.set_node_material(f.left, f.red).unwrap();
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [HIGH, HIGH]);
    f.engine.set_node_mesh(f.left, f.geometry, f.red).unwrap();
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [ALL]);
    set_node(&mut f.engine, f.left, 1).unwrap();
    let stale = f
        .engine
        .add_node("stale", None, None, None, &trs_for_stale(), true)
        .unwrap();
    f.engine.remove_node(stale).unwrap();
    let frame = f.engine.render_cpu().unwrap();
    let telemetry = f.engine.telemetry_json();
    let json = f.engine.export_scene_json().unwrap();
    let glb = f.engine.export_scene_glb(false).unwrap();
    let ids = f.engine.find_nodes(None, None).unwrap();
    assert!(set_node(&mut f.engine, f.group, 0).is_err());
    assert!(set_node(&mut f.engine, stale, 0).is_err());
    assert!(get_node(&f.engine, stale).is_err());
    assert!(get_node(&f.engine, f.group).unwrap().is_empty());
    assert_eq!(get_active(&f.engine), ALL);
    assert_eq!(get_node(&f.engine, f.left).unwrap(), [1]);
    assert_eq!(get_node(&f.engine, f.right).unwrap(), [ALL]);
    assert_eq!(f.engine.telemetry_json(), telemetry);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.export_scene_glb(false).unwrap(), glb);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    assert_eq!(f.engine.render_cpu().unwrap(), frame);
    println!(
        "R71_DRAW_LAYERS native_order=true mixed_snapshot=true owned_snapshot=true all_parts_set=true materials_preserve=true mesh_replacement_defaults=true group_stale_atomic=true complete_rgba_retained=true"
    );
}
fn trs_for_stale() -> [f32; 10] {
    [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.]
}
