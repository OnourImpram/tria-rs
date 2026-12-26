use super::r75_geometry_at_controls::*;
use super::*;
use tria::geometry::MorphTarget;

fn replace(e: &mut TriaEngine, node: u32, part: u32, geometry: u32) -> Result<()> {
    e.set_node_geometry_at(node, part, geometry)
}

#[test]
fn r75_geometry_at_native_exact_rebind() {
    let mut f = fixture(false);
    let mut ref_f = fixture(true);
    let before = image(&mut f, false);
    let expected = image(&mut ref_f, true);
    let old = parts(&f, f.panel);
    let peer = parts(&f, f.peer);
    let trs = f.e.node_values(f.panel).unwrap();
    let parent = f.e.node_parent(f.panel).unwrap();
    let original_handle = f.e.geometries.get(f.right).unwrap().handle;
    let original = f.e.stage.meshes.get(original_handle).unwrap().clone();
    let moved_handle = f.e.geometries.get(f.moved).unwrap().handle;
    let moved = f.e.stage.meshes.get(moved_handle).unwrap().clone();
    let mat = f.e.stage.materials.get(old[1].material).unwrap().clone();
    let old_mesh = f.e.geometry_mesh_snapshot(f.right, 4096).unwrap();
    let same = f.e.telemetry_json();
    replace(&mut f.e, f.panel, 1, f.right).unwrap();
    assert_eq!(parts(&f, f.panel), old);
    assert_eq!(f.e.telemetry_json(), same);
    f.e.set_node_selected(f.panel, true).unwrap();
    let stamp = f.e.telemetry_json();
    replace(&mut f.e, f.panel, 1, f.moved).unwrap();
    assert_eq!(f.e.telemetry_json(), stamp);
    let mut wanted = old.clone();
    wanted[1].mesh = moved_handle;
    assert_eq!(parts(&f, f.panel), wanted);
    assert_eq!(parts(&f, f.peer), peer);
    assert_eq!(f.e.node_values(f.panel).unwrap(), trs);
    assert_eq!(f.e.node_parent(f.panel).unwrap(), parent);
    assert_eq!(f.e.node_materials(f.panel).unwrap(), [f.red, f.green]);
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), [f.left, f.moved]);
    assert_eq!(f.e.node_draw_layer_masks(f.panel).unwrap(), [1, 2]);
    assert!(!f.e.node_casts_shadow(f.panel).unwrap() && f.e.node_receives_shadow(f.panel).unwrap());
    assert!(f.e.stage.is_node_selected(*f.e.nodes.get(f.panel).unwrap()));
    f.e.set_node_selected(f.panel, false).unwrap();
    assert_eq!(image(&mut f, true), expected);
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(original_handle).unwrap(),
        &original
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(moved_handle).unwrap(),
        &moved
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.materials.get(old[1].material).unwrap(),
        &mat
    ));
    assert_eq!(f.e.geometry_mesh_snapshot(f.right, 4096).unwrap(), old_mesh);
    assert!(f.e.remove_geometry(f.right).is_err()); // still used by peer
    assert!(f.e.remove_geometry(f.moved).is_err()); // used by panel
    replace(&mut f.e, f.panel, 1, f.right).unwrap();
    assert_eq!(parts(&f, f.panel), old);
    assert_eq!(image(&mut f, false), before);
    f.e.remove_geometry(f.moved).unwrap();
    assert!(f.e.geometry_info(f.moved).is_err());
    println!(
        "R75_GEOMETRY_AT native_rebind=true full_reference=true exact_picks_bounds=true single_binding=true material_layer_hierarchy=true selected_shadows=true shared_resources=true old_rebind=true no_render=true"
    );
}

#[test]
fn r75_geometry_at_native_atomic_denials() {
    let mut f = fixture(false);
    let before = image(&mut f, false);
    let original = parts(&f, f.panel);
    let peer = parts(&f, f.peer);
    let stale = triangle(&mut f.e, 0., 0., false);
    f.e.remove_geometry(stale).unwrap();
    let line =
        f.e.create_geometry(
            vec![-1., 0., 0., 1., 0., 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let point =
        f.e.create_geometry(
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
    let line_node = node(&mut f.e, "line", Some(line), Some(f.red), None, 0., false);
    let morph = triangle(&mut f.e, 0., 0., false);
    let mh = f.e.geometries.get(morph).unwrap().handle;
    let mut mm = f.e.stage.meshes.get(mh).unwrap().as_ref().clone();
    mm.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.25, 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    assert!(f.e.stage.meshes.replace(mh, mm).is_some());
    let mixed_morph = node(
        &mut f.e,
        "morph sibling",
        Some(f.left),
        Some(f.red),
        None,
        0.,
        false,
    );
    bind(&mut f.e, mixed_morph, morph, f.green);
    let mn = *f.e.nodes.get(mixed_morph).unwrap();
    f.e.stage.set_node_morph_weights(mn, vec![0.]);
    let skin = triangle(&mut f.e, 0., 0., false);
    let sh = f.e.geometries.get(skin).unwrap().handle;
    let mut sm = f.e.stage.meshes.get(sh).unwrap().as_ref().clone();
    sm.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    sm.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    assert!(f.e.stage.meshes.replace(sh, sm).is_some());
    let mixed_skin = node(
        &mut f.e,
        "skin sibling",
        Some(f.left),
        Some(f.red),
        None,
        0.,
        false,
    );
    let sn = *f.e.nodes.get(mixed_skin).unwrap();
    f.e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    let palette = (f.e.stage.skin_palettes.len() - 1) as u32;
    f.e.stage
        .attach_skinned(sn, sh, *f.e.materials.get(f.green).unwrap(), Some(palette))
        .unwrap();
    let (uv_node, no_secondary) = secondary_node(&mut f.e);
    let bad = [
        (u32::MAX, 0, f.moved),
        (f.group, 0, f.moved),
        (f.panel, 2, f.moved),
        (f.panel, u32::MAX, f.moved),
        (f.panel, 1, stale),
        (f.panel, 1, line),
        (f.panel, 1, point),
        (line_node, 0, f.moved),
        (f.panel, 1, morph),
        (f.panel, 1, skin),
        (mixed_morph, 0, f.moved),
        (mixed_skin, 0, f.moved),
        (uv_node, 0, no_secondary),
    ];
    let all = [f.panel, f.peer, line_node, mixed_morph, mixed_skin, uv_node];
    let snapshot: Vec<Vec<NodeBinding>> = all.iter().map(|&n| parts(&f, n)).collect();
    let ids = f.e.find_nodes(None, None).unwrap();
    let camera = f.e.orthographic_camera_values();
    let mask = f.e.active_draw_layer_mask();
    let values: Vec<Vec<f32>> = all.iter().map(|&n| f.e.node_values(n).unwrap()).collect();
    let stamp = f.e.telemetry_json();
    let counts = (
        f.e.geometries.len(),
        f.e.materials.len(),
        f.e.textures.len(),
        f.e.stage.meshes.len(),
    );
    for (n, index, g) in bad {
        assert!(replace(&mut f.e, n, index, g).is_err(), "{n}/{index}/{g}");
        assert_eq!(
            all.iter().map(|&n| parts(&f, n)).collect::<Vec<_>>(),
            snapshot
        );
        assert_eq!(f.e.find_nodes(None, None).unwrap(), ids);
        assert_eq!(f.e.orthographic_camera_values(), camera);
        assert_eq!(f.e.active_draw_layer_mask(), mask);
        assert_eq!(
            all.iter()
                .map(|&n| f.e.node_values(n).unwrap())
                .collect::<Vec<_>>(),
            values
        );
        assert_eq!(f.e.telemetry_json(), stamp);
        assert_eq!(
            (
                f.e.geometries.len(),
                f.e.materials.len(),
                f.e.textures.len(),
                f.e.stage.meshes.len()
            ),
            counts
        );
    }
    let next = triangle(&mut f.e, 0., 0., false);
    assert_eq!(next, no_secondary + 1);
    f.e.remove_geometry(next).unwrap();
    assert_eq!(f.e.stage.node_morph_weights(mn), Some([0.].as_slice()));
    assert_eq!(f.e.stage.node_bindings(sn)[1].skin_index, Some(palette));
    assert_eq!(image(&mut f, false), before);
    assert_eq!(parts(&f, f.panel), original);
    assert_eq!(parts(&f, f.peer), peer);
    println!(
        "R75_GEOMETRY_AT native_denials=true invalid=13 atomic=true static_only=true sibling_deformation=true hidden_complementary_uv=true ids_unconsumed=true full_rgba_unchanged=true"
    );
}
