use super::r83_part_layer_controls::*;
use super::*;

fn mask(e: &mut TriaEngine, id: u32, part: u32, mask: u32) -> Result<()> {
    e.set_node_draw_layer_mask_at(id, part, mask)
}

#[test]
fn r83_part_layer_native_indexed_mask() {
    let mut f = fixture();
    let mut r = reference();
    let original = bindings(&f.e, f.panel);
    let peer = bindings(&f.e, f.peer);
    let values = f.e.node_values(f.panel).unwrap();
    let world = f.e.node_world(f.panel).unwrap();
    let parent = f.e.node_parent(f.panel).unwrap();
    let ids = f.e.find_nodes(None, None).unwrap();
    let mesh = f.e.stage.meshes.get(original[1].mesh).unwrap().clone();
    let material =
        f.e.stage
            .materials
            .get(original[1].material)
            .unwrap()
            .clone();
    f.e.set_node_selected(f.panel, true).unwrap();
    let stamp = f.e.telemetry_json();
    mask(&mut f.e, f.panel, 1, ALL).unwrap();
    assert_eq!(bindings(&f.e, f.panel), original);
    mask(&mut f.e, f.panel, 0, 1).unwrap();
    mask(&mut f.e, f.panel, 1, HIGH).unwrap();
    assert_eq!(f.e.telemetry_json(), stamp);
    let mut wanted = original;
    wanted[0].layer_mask = 1;
    wanted[1].layer_mask = HIGH;
    assert_eq!(bindings(&f.e, f.panel), wanted);
    assert_eq!(bindings(&f.e, f.peer), peer);
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), f.g);
    assert_eq!(f.e.node_materials(f.panel).unwrap(), f.m);
    assert_eq!(f.e.node_values(f.panel).unwrap(), values);
    assert_eq!(f.e.node_world(f.panel).unwrap(), world);
    assert_eq!(f.e.node_parent(f.panel).unwrap(), parent);
    assert_eq!(f.e.find_nodes(None, None).unwrap(), ids);
    assert!(f.e.stage.is_node_selected(*f.e.nodes.get(f.panel).unwrap()));
    assert!(!f.e.node_casts_shadow(f.panel).unwrap() && f.e.node_receives_shadow(f.panel).unwrap());
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(wanted[1].mesh).unwrap(),
        &mesh
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.materials.get(wanted[1].material).unwrap(),
        &material
    ));
    f.e.set_node_selected(f.panel, false).unwrap();
    f.e.set_node_draw_layer_mask(f.peer, 2).unwrap();
    assert_eq!(matrix(&mut f, &mut r), [15, 1, 2, 12, 0, 15]);
    mask(&mut f.e, f.panel, 1, 0).unwrap();
    assert_eq!(observe(&mut f, &mut r, [1, 0, 2, 2], ALL, false), 13);
    mask(&mut f.e, f.panel, 1, HIGH).unwrap();
    assert_eq!(observe(&mut f, &mut r, SELECTED, ALL, true), 0);
    assert_eq!(observe(&mut f, &mut r, SELECTED, ALL, false), 15);
    assert_eq!(bindings(&f.e, f.panel), wanted);
    perspective(&mut f.e);
    let json = f.e.export_scene_json().unwrap();
    let stamp2 = f.e.telemetry_json();
    mask(&mut f.e, f.panel, 0, 0).unwrap();
    assert_eq!(f.e.export_scene_json().unwrap(), json);
    assert_eq!(f.e.telemetry_json(), stamp2);
    mask(&mut f.e, f.panel, 0, 1).unwrap();
    assert_eq!(bindings(&f.e, f.panel), wanted);
    println!(
        "R83_PART_LAYER_NATIVE indexed=9 membership=15,1,2,12,0,15 zero=13 full_rgba=true analytic=true picks=true glb_parts=true exact_other_fields=true shared_arc=true same_noop=true hidden_parent=true json_omitted=true no_render=true"
    );
}

#[test]
fn r83_part_layer_native_deformation_metadata() {
    use super::r75_geometry_at_controls::{bind, node};
    use tria::geometry::MorphTarget;
    let mut f = fixture();

    let morph = tri(&mut f.e, 0.);
    let mh = f.e.geometries.get(morph).unwrap().handle;
    let mut mm = f.e.stage.meshes.get(mh).unwrap().as_ref().clone();
    mm.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.25, 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    assert!(f.e.stage.meshes.replace(mh, mm).is_some());
    let morph_node = node(
        &mut f.e,
        "hidden morph",
        Some(f.g[0]),
        Some(f.m[0]),
        None,
        0.,
        false,
    );
    bind(&mut f.e, morph_node, morph, f.m[1]);
    let mn = *f.e.nodes.get(morph_node).unwrap();
    f.e.stage.set_node_morph_weights(mn, vec![0.5]);

    let skin = tri(&mut f.e, 0.);
    let sh = f.e.geometries.get(skin).unwrap().handle;
    let mut sm = f.e.stage.meshes.get(sh).unwrap().as_ref().clone();
    sm.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    sm.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    assert!(f.e.stage.meshes.replace(sh, sm).is_some());
    let skin_node = node(
        &mut f.e,
        "hidden skin",
        Some(f.g[0]),
        Some(f.m[0]),
        None,
        0.,
        false,
    );
    let sn = *f.e.nodes.get(skin_node).unwrap();
    f.e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    let palette = (f.e.stage.skin_palettes.len() - 1) as u32;
    f.e.stage
        .attach_skinned(sn, sh, *f.e.materials.get(f.m[1]).unwrap(), Some(palette))
        .unwrap();

    let before_morph = f.e.stage.meshes.get(mh).unwrap().clone();
    let before_skin = f.e.stage.meshes.get(sh).unwrap().clone();
    let before_palette = f.e.stage.skin_palettes.clone();
    let before_ids = f.e.find_nodes(None, None).unwrap();
    let stamp = f.e.telemetry_json();
    for id in [morph_node, skin_node] {
        let mut expected = bindings(&f.e, id);
        mask(&mut f.e, id, 0, 0).unwrap();
        expected[0].layer_mask = 0;
        assert_eq!(bindings(&f.e, id), expected);
        mask(&mut f.e, id, 1, HIGH).unwrap();
        expected[1].layer_mask = HIGH;
        assert_eq!(bindings(&f.e, id), expected);
        assert!(!f.e.node_visible(id).unwrap());
    }
    assert_eq!(f.e.stage.skin_palettes, before_palette);
    assert_eq!(f.e.stage.node_morph_weights(mn), Some([0.5].as_slice()));
    assert_eq!(f.e.stage.node_bindings(sn)[1].skin_index, Some(palette));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(mh).unwrap(),
        &before_morph
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(sh).unwrap(),
        &before_skin
    ));
    assert_eq!(f.e.find_nodes(None, None).unwrap(), before_ids);
    assert_eq!(f.e.telemetry_json(), stamp);
    println!(
        "R83_PART_LAYER_NATIVE deformation=4 hidden=true exact_skin_palette=true exact_morph_weights=true exact_mesh_arcs=true ids_exact=true no_render=true"
    );
}

#[test]
fn r83_part_layer_native_atomic_denials() {
    use super::r75_geometry_at_controls::node;
    let mut f = fixture();
    let mut r = reference();
    direct_masks(&mut f);
    let _ = observe(&mut f, &mut r, SELECTED, ALL, false);
    let stale = node(&mut f.e, "stale", None, None, None, 0., true);
    f.e.remove_node(stale).unwrap();
    perspective(&mut f.e);
    let json = f.e.export_scene_json().unwrap();
    let panel = bindings(&f.e, f.panel);
    let peer = bindings(&f.e, f.peer);
    let ids = f.e.find_nodes(None, None).unwrap();
    let stamp = f.e.telemetry_json();
    let counts = (
        f.e.geometries.len(),
        f.e.materials.len(),
        f.e.stage.meshes.len(),
        f.e.stage.materials.len(),
    );
    for (id, part) in [
        (u32::MAX, 0),
        (stale, 0),
        (f.group, 0),
        (f.panel, 2),
        (f.panel, u32::MAX),
    ] {
        assert!(mask(&mut f.e, id, part, 0).is_err());
        assert_eq!(bindings(&f.e, f.panel), panel);
        assert_eq!(bindings(&f.e, f.peer), peer);
        assert_eq!(f.e.find_nodes(None, None).unwrap(), ids);
        assert_eq!(f.e.telemetry_json(), stamp);
        assert_eq!(f.e.export_scene_json().unwrap(), json);
        assert_eq!(
            (
                f.e.geometries.len(),
                f.e.materials.len(),
                f.e.stage.meshes.len(),
                f.e.stage.materials.len()
            ),
            counts
        );
    }
    let before = f.e.render_cpu().unwrap();
    assert!(mask(&mut f.e, f.group, 0, ALL).is_err());
    assert_eq!(f.e.render_cpu().unwrap(), before);

    // Separate malformed hidden native stage: stale sibling must fail even on a
    // selected same-mask no-op, before modifying any binding. No render/export
    // is attempted for the intentionally corrupted fixture.
    let mut broken = fixture();
    let old = bindings(&broken.e, broken.panel);
    broken.e.stage.meshes.remove(old[1].mesh).unwrap();
    let before_stamp = broken.e.telemetry_json();
    for change in [ALL, 1] {
        assert!(mask(&mut broken.e, broken.panel, 0, change).is_err());
        assert_eq!(bindings(&broken.e, broken.panel), old);
        assert_eq!(broken.e.telemetry_json(), before_stamp);
    }
    println!(
        "R83_PART_LAYER_NATIVE denials=8 atomic=true same_noop_stale_sibling_denied=true resource_counts_exact=true json_exact=true full_rgba_unchanged=true"
    );
}
