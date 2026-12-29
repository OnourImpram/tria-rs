//! R92 deliberately missing native atomic part replacement; one method reference for old E0599.
use super::r75_geometry_at_controls::{bind, material, node, secondary_node, triangle};
use super::r83_part_layer_controls::{ALL, HIGH, bindings, direct_masks, engine, fixture, literal};
use super::r91_part_bindings_controls::{rows, scene_state};
use super::{Mat4, MeshData, NodeBinding, Result, SkinPalette, TriaEngine};
use tria::geometry::MorphTarget;

fn replace(e: &mut TriaEngine, n: u32, i: u32, g: u32, m: u32, mask: u32, cap: u32) -> Result<()> {
    e.replace_node_part_binding(n, i, g, m, mask, cap)
}

#[test]
fn r92_part_replacement_native_atomic_order_and_ownership() {
    let mut f = fixture();
    let mut r = fixture();
    for a in [&mut f, &mut r] {
        direct_masks(a);
        a.e.set_active_draw_layer_mask(ALL);
        assert_eq!(a.e.render_cpu().unwrap(), literal(15));
        a.e.set_node_selected(a.panel, true).unwrap();
        assert_eq!(a.e.clone_geometry(a.g[1]).unwrap(), 2);
        assert_eq!(a.e.clone_material(a.m[1]).unwrap(), 2);
    }
    let old = rows(&f, f.panel);
    let peer = rows(&f, f.peer);
    let old_handles = bindings(&f.e, f.panel);
    let peer_handles = bindings(&f.e, f.peer);
    let key = *f.e.nodes.get(f.panel).unwrap();
    let rev = f.e.stage.scene.revision();
    let parent = f.e.node_parent(f.panel).unwrap();
    let trs = f.e.node_values(f.panel).unwrap();
    let camera = f.e.orthographic_camera_values();
    let stamp = f.e.telemetry_json();
    let g_handle = f.e.geometries.get(2).unwrap().handle;
    let m_handle = *f.e.materials.get(2).unwrap();
    let g_arc = f.e.stage.meshes.get(g_handle).unwrap().clone();
    let m_arc = f.e.stage.materials.get(m_handle).unwrap().clone();

    replace(&mut f.e, f.panel, 1, 2, 2, 0, 2).unwrap();
    r.e.set_node_geometry_at(r.panel, 1, 2).unwrap();
    r.e.set_node_material_at(r.panel, 1, 2).unwrap();
    r.e.set_node_draw_layer_mask_at(r.panel, 1, 0).unwrap();
    let updated = rows(&f, f.panel);
    assert_eq!(updated, [0, 0, 0, 1, 1, 2, 2, 0]);
    let mut wanted = old_handles.clone();
    wanted[1].mesh = g_handle;
    wanted[1].material = m_handle;
    wanted[1].layer_mask = 0;
    assert_eq!(bindings(&f.e, f.panel), wanted);
    assert_eq!(bindings(&f.e, f.peer), peer_handles);
    assert_eq!(rows(&f, f.peer), peer);
    assert_eq!(
        f.e.node_part_bindings_snapshot(f.panel, 2, 6).unwrap(),
        updated
    );
    assert_eq!(scene_state(&f.e), scene_state(&r.e));
    assert_eq!(f.e.telemetry_json(), stamp);
    assert_eq!(f.e.stage.scene.revision(), rev);
    assert_eq!(f.e.node_parent(f.panel).unwrap(), parent);
    assert_eq!(f.e.node_values(f.panel).unwrap(), trs);
    assert_eq!(f.e.orthographic_camera_values(), camera);
    assert_eq!(f.e.active_draw_layer_mask(), ALL);
    assert!(!f.e.node_casts_shadow(f.panel).unwrap());
    assert!(f.e.node_receives_shadow(f.panel).unwrap());
    assert!(f.e.stage.is_node_selected(key));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.meshes.get(g_handle).unwrap(),
        &g_arc
    ));
    assert!(std::sync::Arc::ptr_eq(
        f.e.stage.materials.get(m_handle).unwrap(),
        &m_arc
    ));
    let no_op = scene_state(&f.e);
    replace(&mut f.e, f.panel, 1, 2, 2, 0, 4096).unwrap();
    assert_eq!(scene_state(&f.e), no_op);
    assert_eq!(bindings(&f.e, f.panel), wanted);
    assert_eq!(f.e.stage.scene.revision(), rev);

    f.e.set_node_selected(f.panel, false).unwrap();
    r.e.set_node_selected(r.panel, false).unwrap();
    assert_eq!(f.e.render_cpu().unwrap(), literal(13));
    assert_eq!(r.e.render_cpu().unwrap(), literal(13));
    assert_eq!(
        f.e.pick_pixel(24, 54).unwrap().first().copied(),
        Some(f64::from(f.panel))
    );
    assert!(f.e.pick_pixel(72, 54).unwrap().is_empty());
    assert_eq!(
        f.e.pick_pixel(72, 18).unwrap().first().copied(),
        Some(f64::from(f.peer))
    );
    f.e.set_node_visible(f.group, false).unwrap();
    r.e.set_node_visible(r.group, false).unwrap();
    f.e.set_active_draw_layer_mask(0);
    r.e.set_active_draw_layer_mask(0);
    replace(&mut f.e, f.panel, 1, f.g[1], f.m[1], HIGH, 2).unwrap();
    r.e.set_node_geometry_at(r.panel, 1, r.g[1]).unwrap();
    r.e.set_node_material_at(r.panel, 1, r.m[1]).unwrap();
    r.e.set_node_draw_layer_mask_at(r.panel, 1, HIGH).unwrap();
    assert_eq!(rows(&f, f.panel), old);
    assert_eq!(rows(&f, f.peer), peer);
    assert_eq!(scene_state(&f.e), scene_state(&r.e));
    assert_eq!(f.e.render_cpu().unwrap(), literal(0));
    assert!(f.e.pick_pixel(24, 54).unwrap().is_empty());
    println!(
        "R92_PART_REPLACEMENT_NATIVE ORDER_PACKET {:?}",
        [old, updated, peer]
    );
    println!(
        "R92_PART_REPLACEMENT_NATIVE ORDER atomic=true hidden=true zero_mask=true high_mask=true siblings=true retained_resources=true exact_glb=true exact_rgba=true exact_picks=true no_render=true no_op=true"
    );
}

#[test]
fn r92_part_replacement_native_final_uv_compatibility() {
    let mut a = engine();
    let mut b = engine();
    let (n, g) = secondary_node(&mut a);
    let (ref_n, ref_g) = secondary_node(&mut b);
    assert_eq!((n, g), (ref_n, ref_g));
    let m = material(&mut a, [1., 0., 0.]);
    let ref_m = material(&mut b, [1., 0., 0.]);
    assert_eq!((m, ref_m), (1, 1));
    let before = scene_state(&a);
    let old = bindings(&a, n);
    assert!(a.set_node_geometry_at(n, 0, g).is_err());
    assert_eq!(scene_state(&a), before);
    assert!(replace(&mut a, n, 0, g, 0, HIGH, 1).is_err());
    assert_eq!(bindings(&a, n), old);
    assert_eq!(scene_state(&a), before);
    replace(&mut a, n, 0, g, m, HIGH, 1).unwrap();
    b.set_node_material_at(ref_n, 0, ref_m).unwrap();
    b.set_node_geometry_at(ref_n, 0, ref_g).unwrap();
    b.set_node_draw_layer_mask_at(ref_n, 0, HIGH).unwrap();
    assert_eq!(scene_state(&a), scene_state(&b));
    assert_eq!(a.node_geometries(n).unwrap(), [1]);
    assert_eq!(a.node_materials(n).unwrap(), [1]);
    assert_eq!(a.node_draw_layer_masks(n).unwrap(), [HIGH]);
    assert!(!a.node_visible(n).unwrap());
    println!(
        "R92_PART_REPLACEMENT_NATIVE UV final_pair=true old_geometry_only_denied=true bad_final_pair_atomic=true literal_manual_reference=true hidden=true"
    );
}

fn static_mesh(mesh: &MeshData) -> bool {
    mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty()
}

#[test]
fn r92_part_replacement_native_caps_and_denials() {
    let mut f = fixture();
    direct_masks(&mut f);
    let id = f.panel;
    let red = f.m[0];
    let green = f.m[1];
    let geometry = f.g[1];
    let stale_g = triangle(&mut f.e, 0., 0., false);
    f.e.remove_geometry(stale_g).unwrap();
    let stale_m = material(&mut f.e, [0., 0., 1.]);
    f.e.remove_material(stale_m).unwrap();
    let retired = node(&mut f.e, "retired", None, None, None, 0., false);
    f.e.remove_node(retired).unwrap();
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
    let line_n = node(&mut f.e, "line", Some(line), Some(red), None, 0., false);
    let morph = triangle(&mut f.e, 0., 0., false);
    let mh = f.e.geometries.get(morph).unwrap().handle;
    let mut mm = f.e.stage.meshes.get(mh).unwrap().as_ref().clone();
    assert!(static_mesh(&mm));
    mm.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.25, 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    assert!(f.e.stage.meshes.replace(mh, mm).is_some());
    let morph_n = node(
        &mut f.e,
        "morph sibling",
        Some(f.g[0]),
        Some(red),
        None,
        0.,
        false,
    );
    bind(&mut f.e, morph_n, morph, green);
    let mk = *f.e.nodes.get(morph_n).unwrap();
    f.e.stage.set_node_morph_weights(mk, vec![0.]);
    let skin = triangle(&mut f.e, 0., 0., false);
    let sh = f.e.geometries.get(skin).unwrap().handle;
    let mut sm = f.e.stage.meshes.get(sh).unwrap().as_ref().clone();
    assert!(static_mesh(&sm));
    sm.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    sm.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    assert!(f.e.stage.meshes.replace(sh, sm).is_some());
    let skin_n = node(
        &mut f.e,
        "skin sibling",
        Some(f.g[0]),
        Some(red),
        None,
        0.,
        false,
    );
    let sk = *f.e.nodes.get(skin_n).unwrap();
    f.e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    let palette = (f.e.stage.skin_palettes.len() - 1) as u32;
    f.e.stage
        .attach_skinned(sk, sh, *f.e.materials.get(green).unwrap(), Some(palette))
        .unwrap();
    let (uv_n, plain) = secondary_node(&mut f.e);
    let uv_m = f.e.node_materials(uv_n).unwrap()[0];
    let all = [id, f.peer, line_n, morph_n, skin_n, uv_n];
    let state: Vec<Vec<NodeBinding>> = all.iter().map(|&n| bindings(&f.e, n)).collect();
    let ids = f.e.find_nodes(None, None).unwrap();
    let stamp = f.e.telemetry_json();
    let rev = f.e.stage.scene.revision();
    let counts = (
        f.e.geometries.len(),
        f.e.materials.len(),
        f.e.textures.len(),
        f.e.stage.meshes.len(),
        f.e.stage.materials.len(),
    );
    let bad = [
        (ALL, 0, geometry, green, 0, 2),
        (retired, 0, geometry, green, 0, 2),
        (f.group, 0, geometry, green, 0, 2),
        (id, 2, geometry, green, 0, 2),
        (id, ALL, geometry, green, 0, 2),
        (id, 1, stale_g, green, 0, 2),
        (id, 1, geometry, stale_m, 0, 2),
        (id, 1, geometry, ALL, 0, 2),
        (id, 1, geometry, green, 0, 0),
        (id, 1, geometry, green, 0, 1),
        (id, 1, geometry, green, 0, 4097),
        (id, 1, geometry, green, 0, ALL),
        (id, 1, line, green, 0, 2),
        (id, 1, point, green, 0, 2),
        (line_n, 0, geometry, green, 0, 1),
        (id, 1, morph, green, 0, 2),
        (id, 1, skin, green, 0, 2),
        (morph_n, 0, geometry, green, 0, 2),
        (skin_n, 0, geometry, green, 0, 2),
        (uv_n, 0, plain, uv_m, 0, 1),
    ];
    for (n, i, g, m, l, cap) in bad {
        assert!(replace(&mut f.e, n, i, g, m, l, cap).is_err());
        assert_eq!(
            all.iter().map(|&k| bindings(&f.e, k)).collect::<Vec<_>>(),
            state
        );
        assert_eq!(f.e.find_nodes(None, None).unwrap(), ids);
        assert_eq!(f.e.telemetry_json(), stamp);
        assert_eq!(f.e.stage.scene.revision(), rev);
        assert_eq!(
            (
                f.e.geometries.len(),
                f.e.materials.len(),
                f.e.textures.len(),
                f.e.stage.meshes.len(),
                f.e.stage.materials.len()
            ),
            counts
        );
    }
    assert_eq!(f.e.stage.node_morph_weights(mk), Some([0.].as_slice()));
    assert_eq!(f.e.stage.node_bindings(sk)[1].skin_index, Some(palette));
    let next = triangle(&mut f.e, 0., 0., false);
    assert_eq!(next, plain + 1);
    f.e.remove_geometry(next).unwrap();

    let mut wide = fixture();
    let k = *wide.e.nodes.get(wide.panel).unwrap();
    let binding = bindings(&wide.e, wide.panel)[0];
    wide.e
        .stage
        .restore_node_bindings(k, vec![binding; 4096])
        .unwrap();
    let before = wide.e.telemetry_json();
    replace(
        &mut wide.e,
        wide.panel,
        4095,
        wide.g[1],
        wide.m[1],
        HIGH,
        4096,
    )
    .unwrap();
    assert_eq!(wide.e.telemetry_json(), before);
    let packet = rows(&wide, wide.panel);
    let (chunks, tail) = packet.as_chunks::<4>();
    assert!(tail.is_empty());
    assert_eq!(chunks.len(), 4096);
    for (i, row) in chunks.iter().enumerate() {
        assert_eq!(
            *row,
            if i == 4095 {
                [4095, 1, 1, HIGH]
            } else {
                [i as u32, 0, 0, ALL]
            }
        );
    }
    println!("R92_PART_REPLACEMENT_NATIVE MAX_PACKET {:?}", packet);
    let saved = bindings(&wide.e, wide.panel);
    assert!(replace(&mut wide.e, wide.panel, 4095, 1, 1, HIGH, 4095).is_err());
    assert_eq!(bindings(&wide.e, wide.panel), saved);
    wide.e
        .stage
        .restore_node_bindings(k, vec![binding; 4097])
        .unwrap();
    let saved = bindings(&wide.e, wide.panel);
    assert!(replace(&mut wide.e, wide.panel, 0, 0, 0, ALL, 4096).is_err());
    assert_eq!(bindings(&wide.e, wide.panel), saved);

    let mut bad = fixture();
    let old = bindings(&bad.e, bad.panel);
    assert!(bad.e.stage.meshes.remove(old[0].mesh).is_some());
    assert!(replace(&mut bad.e, bad.panel, 1, 1, 1, ALL, 2).is_err());
    assert_eq!(bindings(&bad.e, bad.panel), old);
    println!(
        "R92_PART_REPLACEMENT_NATIVE DENIALS typed=23 max_parts=4096 words=16384 static_only=true sibling_deformation=true complementary_uv=true stale_sibling=true atomic=true ids_unconsumed=true"
    );
}
