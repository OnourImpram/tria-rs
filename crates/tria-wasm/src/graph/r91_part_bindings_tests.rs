//! R91 deliberately missing native snapshot; one method reference for old E0599.
use super::r83_part_layer_controls::{ALL, HIGH, bindings, direct_masks, fixture, literal};
use super::r91_part_bindings_controls::{rows, scene_state};
use super::{Result, TriaEngine};

fn snapshot(e: &TriaEngine, id: u32, max_parts: u32, max_resources: u32) -> Result<Vec<u32>> {
    e.node_part_bindings_snapshot(id, max_parts, max_resources)
}

#[test]
fn r91_part_bindings_native_order_and_ownership() {
    let mut f = fixture();
    direct_masks(&mut f);
    let e = &mut f.e;
    e.set_active_draw_layer_mask(ALL);
    assert_eq!(e.render_cpu().unwrap(), literal(15));
    let state = scene_state(e);
    let original = bindings(e, f.panel);
    let mut owned = snapshot(e, f.panel, 2, 4).unwrap();
    let wanted = [0, 0, 0, 1, 1, 1, 1, HIGH];
    assert_eq!(owned, wanted);
    let first = owned.clone();
    assert_eq!(snapshot(e, f.peer, 2, 4).unwrap(), [0, 0, 0, 2, 1, 1, 1, 2]);
    assert!(snapshot(e, f.group, 1, 1).unwrap().is_empty());
    owned[1] = ALL;
    assert_eq!(snapshot(e, f.panel, 2, 4).unwrap(), wanted);
    assert_eq!(scene_state(e), state);
    assert_eq!(bindings(e, f.panel), original);
    let geometry = e.clone_geometry(f.g[1]).unwrap();
    let material = e.clone_material(f.m[1]).unwrap();
    assert_eq!((geometry, material), (2, 2));
    e.set_node_geometry_at(f.panel, 1, geometry).unwrap();
    e.set_node_material_at(f.panel, 1, material).unwrap();
    e.set_node_draw_layer_mask_at(f.panel, 1, 0).unwrap();
    let new = [0, 0, 0, 1, 1, 2, 2, 0];
    let save = scene_state(e);
    let current = snapshot(e, f.panel, 2, 6).unwrap();
    let peer = snapshot(e, f.peer, 2, 6).unwrap();
    assert_eq!(current, new);
    assert_eq!(peer, [0, 0, 0, 2, 1, 1, 1, 2]);
    println!(
        "R91_PART_BINDINGS_NATIVE ORDER_PACKET {:?}",
        [first, current, peer]
    );
    assert_eq!(scene_state(e), save);
    assert_eq!(owned, [0, ALL, 0, 1, 1, 1, 1, HIGH]);
    assert_eq!(e.render_cpu().unwrap(), literal(13));
    e.set_node_visible(f.group, false).unwrap();
    e.set_active_draw_layer_mask(0);
    let hidden = scene_state(e);
    assert_eq!(snapshot(e, f.panel, 2, 6).unwrap(), new);
    assert_eq!(scene_state(e), hidden);
    assert_eq!(e.render_cpu().unwrap(), literal(0));
    assert_eq!(rows(&f, f.panel), new);
    println!(
        "R91_PART_BINDINGS_NATIVE ORDER original=[0,0,0,1,1,1,1,2147483648] updated=[0,0,0,1,1,2,2,0] peer=[0,0,0,2,1,1,1,2] owned=true hidden=true zero_active=true group_empty=true exact_rgba=true glb_unchanged=true no_render=true"
    );
}

#[test]
fn r91_part_bindings_native_caps_and_stale() {
    let mut f = fixture();
    direct_masks(&mut f);
    let id = f.panel;
    let e = &mut f.e;
    let retired = e
        .add_node(
            "retired",
            None,
            None,
            None,
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
            true,
        )
        .unwrap();
    e.remove_node(retired).unwrap();
    let state = scene_state(e);
    for (node, parts, resources) in [
        (id, 0, 4),
        (id, 4097, 4),
        (id, ALL, 4),
        (id, 2, 0),
        (id, 2, 65537),
        (id, 2, ALL),
        (id, 1, 4),
        (id, 2, 3),
        (retired, 2, 4),
        (ALL, 2, 4),
    ] {
        assert!(snapshot(e, node, parts, resources).is_err());
        assert_eq!(scene_state(e), state);
    }
    assert_eq!(
        snapshot(e, id, 4096, 65536).unwrap(),
        [0, 0, 0, 1, 1, 1, 1, HIGH]
    );
    let key = *e.nodes.get(id).unwrap();
    let part = bindings(e, id)[0];
    e.stage
        .restore_node_bindings(key, vec![part; 4096])
        .unwrap();
    let telemetry = e.telemetry_json();
    let packet = snapshot(e, id, 4096, 4).unwrap();
    assert_eq!(packet.len(), 4096 * 4);
    let (chunks, remainder) = packet.as_chunks::<4>();
    assert!(remainder.is_empty());
    for (i, row) in chunks.iter().enumerate() {
        assert_eq!(*row, [i as u32, 0, 0, 1]);
    }
    println!("R91_PART_BINDINGS_NATIVE MAX_PACKET {:?}", packet);
    assert!(snapshot(e, id, 4095, 4).is_err());
    assert_eq!(e.stage.node_bindings(key).len(), 4096);
    assert_eq!(e.telemetry_json(), telemetry);
    e.stage
        .restore_node_bindings(key, vec![part; 4097])
        .unwrap();
    let telemetry = e.telemetry_json();
    assert!(snapshot(e, id, 4096, 4).is_err());
    assert_eq!(e.stage.node_bindings(key).len(), 4097);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R91_PART_BINDINGS_NATIVE CAPS denials=12 maximum=4096 words=16384 over=4097 resources=4 max_resources=65536 exact_rows=true atomic=true stale=true"
    );
}

#[test]
fn r91_part_bindings_native_registry_integrity() {
    let mut f = fixture();
    direct_masks(&mut f);
    let e = &mut f.e;
    let id = f.panel;
    let original = bindings(e, id);
    let stamp = e.telemetry_json();
    let material = *e.materials.get(f.m[1]).unwrap();
    let duplicate = e.materials.insert(material);
    assert!(snapshot(e, id, 2, 5).is_err());
    assert_eq!(e.materials.len(), 3);
    assert_eq!(bindings(e, id), original);
    assert_eq!(e.telemetry_json(), stamp);
    assert_eq!(e.materials.remove(duplicate), Some(material));
    let mesh = e.geometries.get(f.g[1]).unwrap().handle;
    let duplicate = e
        .geometries
        .insert(crate::geometry::Geometry::imported(mesh));
    assert!(snapshot(e, id, 2, 5).is_err());
    assert_eq!(e.geometries.len(), 3);
    assert_eq!(bindings(e, id), original);
    assert_eq!(e.telemetry_json(), stamp);
    assert!(e.geometries.remove(duplicate).is_some());
    let stored = e.materials.remove(f.m[1]).unwrap();
    assert_eq!(stored, material);
    assert_eq!(e.node_materials(id).unwrap(), [0]);
    assert!(snapshot(e, id, 2, 4).is_err());
    assert_eq!(e.materials.len(), 1);
    assert_eq!(bindings(e, id), original);
    assert_eq!(e.telemetry_json(), stamp);
    let mut f = fixture();
    direct_masks(&mut f);
    let e = &mut f.e;
    let id = f.panel;
    let original = bindings(e, id);
    assert!(e.stage.meshes.remove(original[1].mesh).is_some());
    let stamp = e.telemetry_json();
    assert!(snapshot(e, id, 2, 4).is_err());
    assert_eq!(bindings(e, id), original);
    assert_eq!(e.telemetry_json(), stamp);
    println!(
        "R91_PART_BINDINGS_NATIVE REGISTRY ambiguous_material=true ambiguous_geometry=true missing_registration=true stale_handle=true no_partial=true no_mutation=true"
    );
}
