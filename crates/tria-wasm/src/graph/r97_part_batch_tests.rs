//! Sole proposed raw method reference for genuine old missing-method E0599.
use super::r75_geometry_at_controls::{bind, material, node, secondary_node, triangle};
use super::r83_part_layer_controls::{ALL, HIGH, bindings, engine, literal};
use super::r91_part_bindings_controls::{rows, scene_state};
use super::r97_part_batch_controls::{hex, make};
use super::{Mat4, Result, SkinPalette, TriaEngine};
use std::sync::Arc;
use tria::geometry::MorphTarget;
fn batch(e: &mut TriaEngine, n: u32, packet: &[u32], cap: u32) -> Result<()> {
    e.replace_node_part_bindings(n, packet, cap)
}

#[test]
fn r97_part_batch_native_atomic_identity_order() {
    let mut f = make();
    let mut r = make();
    for a in [&mut f, &mut r] {
        assert_eq!(a.e.render_cpu().unwrap(), literal(15));
        a.e.set_node_selected(a.panel, true).unwrap();
    }
    let n = f.panel;
    let p = bindings(&f.e, n);
    let peer = bindings(&f.e, f.peer);
    let held = f.e.node_part_bindings_snapshot(n, 2, 8).unwrap();
    let held_uses = f.e.resource_node_uses(0, 0, 3, 4).unwrap();
    let rev = f.e.stage.scene.revision();
    let stamp = f.e.telemetry_json();
    let trs = f.e.node_values(n).unwrap();
    let parent = f.e.node_parent(n).unwrap();
    let key = *f.e.nodes.get(n).unwrap();
    let gh = f.e.geometries.get(2).unwrap().handle;
    let mh = *f.e.materials.get(2).unwrap();
    let gc = f.e.stage.meshes.get(gh).unwrap().clone();
    let mc = f.e.stage.materials.get(mh).unwrap().clone();
    assert_ne!(gh, p[0].mesh);
    assert_ne!(mh, p[0].material);
    assert!(Arc::ptr_eq(&gc, f.e.stage.meshes.get(p[0].mesh).unwrap()));
    assert!(Arc::ptr_eq(
        &mc,
        f.e.stage.materials.get(p[0].material).unwrap()
    ));

    let packet = [1, 3, 3, 0, 0, 2, 2, HIGH];
    let saved = scene_state(&f.e);
    assert!(batch(&mut f.e, n, &[0, 2, 2, HIGH, 1, 3, ALL, 0], 2).is_err());
    assert_eq!(bindings(&f.e, n), p);
    assert_eq!(scene_state(&f.e), saved);
    batch(&mut f.e, n, &packet, 2).unwrap();
    r.e.replace_node_part_binding(r.panel, 1, 3, 3, 0, 2)
        .unwrap();
    r.e.replace_node_part_binding(r.panel, 0, 2, 2, HIGH, 2)
        .unwrap();
    let updated = rows(&f, n);
    assert_eq!(updated, [0, 2, 2, HIGH, 1, 3, 3, 0]);
    assert_eq!(held, [0, 0, 0, 1, 1, 1, 1, HIGH]);
    assert_eq!(held_uses, [1, 0, 1, 2, 0, 2]);
    assert_eq!(f.e.resource_node_uses(0, 2, 3, 4).unwrap(), [1, 0, HIGH]);
    assert_eq!(f.e.resource_node_uses(1, 3, 3, 4).unwrap(), [1, 1, 0]);
    assert_eq!(bindings(&f.e, f.peer), peer);
    assert_eq!(scene_state(&f.e), scene_state(&r.e));
    assert_eq!(f.e.telemetry_json(), stamp);
    assert_eq!(f.e.stage.scene.revision(), rev);
    assert_eq!(f.e.node_values(n).unwrap(), trs);
    assert_eq!(f.e.node_parent(n).unwrap(), parent);
    assert!(f.e.stage.is_node_selected(key));
    assert!(!f.e.node_casts_shadow(n).unwrap());
    assert!(f.e.node_receives_shadow(n).unwrap());
    assert!(Arc::ptr_eq(&gc, f.e.stage.meshes.get(gh).unwrap()));
    assert!(Arc::ptr_eq(&mc, f.e.stage.materials.get(mh).unwrap()));
    let no_op = scene_state(&f.e);
    batch(&mut f.e, n, &[0, 2, 2, HIGH, 1, 3, 3, 0], 4096).unwrap();
    assert_eq!(scene_state(&f.e), no_op);
    // Subset writes are not replacements of the attachment list itself.
    let sibling = bindings(&f.e, n)[0];
    batch(&mut f.e, n, &[1, 1, 1, 0], 2).unwrap();
    assert_eq!(bindings(&f.e, n)[0], sibling);
    assert_eq!(rows(&f, n), [0, 2, 2, HIGH, 1, 1, 1, 0]);
    batch(&mut f.e, n, &[1, 3, 3, 0], 2).unwrap();
    assert_eq!(scene_state(&f.e), no_op);
    f.e.set_node_selected(n, false).unwrap();
    r.e.set_node_selected(r.panel, false).unwrap();
    let frame = f.e.render_cpu().unwrap();
    assert_eq!(frame, literal(13));
    assert_eq!(frame, r.e.render_cpu().unwrap());
    assert_eq!(
        f.e.pick_pixel(24, 54).unwrap().first().copied(),
        Some(f64::from(n))
    );
    assert!(f.e.pick_pixel(72, 54).unwrap().is_empty());
    let glb = f.e.export_scene_glb(false).unwrap();
    assert_eq!(glb, r.e.export_scene_glb(false).unwrap());
    f.e.set_node_visible(f.group, false).unwrap();
    f.e.set_active_draw_layer_mask(0);
    batch(&mut f.e, n, &[1, 1, 1, HIGH, 0, 0, 0, 1], 2).unwrap();
    assert_eq!(rows(&f, n), held);
    assert_eq!(f.e.render_cpu().unwrap(), literal(0));
    println!(
        "R97_PART_BATCH_NATIVE ATOMIC_ROWS {:?}",
        [held, updated, held_uses]
    );
    println!("R97_PART_BATCH_NATIVE ATOMIC_GLB {}", hex(&glb));
    println!("R97_PART_BATCH_NATIVE ATOMIC_RGBA {}", hex(&frame));
    println!(
        "R97_PART_BATCH_NATIVE ATOMIC unsorted=true late_failure_atomic=true no_op=true owned=true arc_identity=true hidden=true zero_mask=true high_mask=true subset=true peer=true reverse_uses=true no_render=true"
    );
}

#[test]
fn r97_part_batch_native_final_pairs_and_denials() {
    let mut e = engine();
    let (n, plain) = secondary_node(&mut e);
    let ordinary = material(&mut e, [1., 0., 0.]);
    bind(&mut e, n, plain, ordinary);
    let before = bindings(&e, n);
    let baseline = scene_state(&e);
    assert!(e.set_node_geometry_at(n, 0, plain).is_err());
    // First row is legal. Second row has a final incompatible geometry/material pair.
    assert!(batch(&mut e, n, &[0, plain, ordinary, HIGH, 1, plain, 0, 0], 2).is_err());
    assert_eq!(bindings(&e, n), before);
    assert_eq!(scene_state(&e), baseline);
    batch(&mut e, n, &[1, 0, 0, 0, 0, plain, ordinary, HIGH], 2).unwrap();
    assert_eq!(
        e.node_part_bindings_snapshot(n, 2, 4).unwrap(),
        [0, 1, 1, HIGH, 1, 0, 0, 0]
    );
    assert!(!e.node_visible(n).unwrap());

    let mut f = make();
    let n = f.panel;
    let stale_g = f.e.clone_geometry(0).unwrap();
    f.e.remove_geometry(stale_g).unwrap();
    let stale_m = f.e.clone_material(0).unwrap();
    f.e.remove_material(stale_m).unwrap();
    let stale_node = node(&mut f.e, "retired", None, None, None, 0., false);
    f.e.remove_node(stale_node).unwrap();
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
    let line_n = node(&mut f.e, "line", Some(line), Some(0), None, 0., false);
    let mixed = node(&mut f.e, "mixed static", Some(0), Some(0), None, 0., false);
    bind(&mut f.e, mixed, line, 0);
    let sibling = bindings(&f.e, mixed)[1];
    batch(&mut f.e, mixed, &[0, 2, 2, HIGH], 2).unwrap();
    assert_eq!(bindings(&f.e, mixed)[1], sibling);
    assert_eq!(
        f.e.node_part_bindings_snapshot(mixed, 2, 64).unwrap(),
        [0, 2, 2, HIGH, 1, line, 0, ALL]
    );
    let morph = triangle(&mut f.e, 0., 0., false);
    let mh = f.e.geometries.get(morph).unwrap().handle;
    let mut mm = f.e.stage.meshes.get(mh).unwrap().as_ref().clone();
    mm.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.25, 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    assert!(f.e.stage.meshes.replace(mh, mm).is_some());
    let morph_n = node(&mut f.e, "hidden morph", Some(0), Some(0), None, 0., false);
    bind(&mut f.e, morph_n, morph, 1);
    let mk = *f.e.nodes.get(morph_n).unwrap();
    f.e.stage.set_node_morph_weights(mk, vec![0.]);
    let skin = triangle(&mut f.e, 0., 0., false);
    let sh = f.e.geometries.get(skin).unwrap().handle;
    let mut sm = f.e.stage.meshes.get(sh).unwrap().as_ref().clone();
    sm.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    sm.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    assert!(f.e.stage.meshes.replace(sh, sm).is_some());
    let skin_n = node(&mut f.e, "hidden skin", Some(0), Some(0), None, 0., false);
    let sk = *f.e.nodes.get(skin_n).unwrap();
    f.e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    let palette = (f.e.stage.skin_palettes.len() - 1) as u32;
    f.e.stage
        .attach_skinned(sk, sh, *f.e.materials.get(1).unwrap(), Some(palette))
        .unwrap();
    let all = [n, f.peer, line_n, mixed, morph_n, skin_n];
    let state: Vec<_> = all.iter().map(|&id| bindings(&f.e, id)).collect();
    let rev = f.e.stage.scene.revision();
    let stamp = f.e.telemetry_json();
    let ids = f.e.find_nodes(None, None).unwrap();
    let counts = (f.e.geometries.len(), f.e.materials.len(), f.e.nodes.len());
    let good = vec![0, 2, 2, HIGH];
    let mut bad = vec![
        (n, vec![], 2),
        (n, vec![0], 2),
        (n, vec![0, 2, 2], 2),
        (n, vec![0, 2, 2, HIGH, 1], 2),
        (n, good.clone(), 0),
        (n, good.clone(), 1),
        (n, good.clone(), 4097),
        (n, good.clone(), ALL),
        (ALL, good.clone(), 2),
        (stale_node, good.clone(), 2),
        (f.group, good.clone(), 2),
        (n, vec![2, 2, 2, HIGH], 2),
        (n, vec![ALL, 2, 2, HIGH], 2),
        (n, vec![0, 2, 2, HIGH, 0, 2, 2, HIGH], 2),
        (n, vec![0, 2, 2, HIGH, 0, 3, 3, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, stale_g, 3, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, 3, stale_m, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, line, 3, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, point, 3, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, morph, 3, 0], 2),
        (n, vec![0, 2, 2, HIGH, 1, skin, 3, 0], 2),
        (line_n, good.clone(), 1),
        (morph_n, good.clone(), 2),
        (skin_n, good.clone(), 2),
    ];
    bad.push((n, [0, 2, 2, HIGH].repeat(3), 2));
    assert_eq!(bad.len(), 25);
    for (id, p, cap) in bad {
        assert!(batch(&mut f.e, id, &p, cap).is_err());
        assert_eq!(
            all.iter().map(|&x| bindings(&f.e, x)).collect::<Vec<_>>(),
            state
        );
        assert_eq!(f.e.stage.scene.revision(), rev);
        assert_eq!(f.e.telemetry_json(), stamp);
        assert_eq!(f.e.find_nodes(None, None).unwrap(), ids);
        assert_eq!(
            (f.e.geometries.len(), f.e.materials.len(), f.e.nodes.len()),
            counts
        );
    }
    assert_eq!(f.e.stage.node_morph_weights(mk), Some([0.].as_slice()));
    assert_eq!(f.e.stage.node_bindings(sk)[1].skin_index, Some(palette));
    assert_eq!(f.e.clone_geometry(0).unwrap(), skin + 1);
    assert_eq!(f.e.clone_material(0).unwrap(), stale_m + 1);
    let mut f = make();
    let old = bindings(&f.e, f.panel);
    assert!(f.e.stage.meshes.remove(old[1].mesh).is_some());
    assert!(batch(&mut f.e, f.panel, &[0, 0, 0, 1], 2).is_err());
    assert_eq!(bindings(&f.e, f.panel), old);
    let mut f = make();
    let old = bindings(&f.e, f.panel);
    assert!(f.e.materials.remove(1).is_some());
    assert!(batch(&mut f.e, f.panel, &[0, 0, 0, 1], 2).is_err());
    assert_eq!(bindings(&f.e, f.panel), old);
    println!(
        "R97_PART_BATCH_NATIVE DENIAL typed=28 complementary_uv=true selected_topology=true static_line_sibling_retained=true deformation=true stale_unselected=true no_id_consumed=true no_op_validates=true"
    );
}

#[test]
fn r97_part_batch_native_exact_cap() {
    let mut f = make();
    let n = f.panel;
    let key = *f.e.nodes.get(n).unwrap();
    let binding = bindings(&f.e, n)[0];
    f.e.stage
        .restore_node_bindings(key, vec![binding; 4096])
        .unwrap();
    let before = bindings(&f.e, n);
    let packet: Vec<u32> = (0..4096)
        .rev()
        .flat_map(|i| [i, 2, 2, if i % 2 == 0 { 0 } else { HIGH }])
        .collect();
    assert_eq!(packet.len(), 16384);
    assert!(batch(&mut f.e, n, &packet, 4095).is_err());
    assert_eq!(bindings(&f.e, n), before);
    batch(&mut f.e, n, &packet, 4096).unwrap();
    let actual = f.e.node_part_bindings_snapshot(n, 4096, 8).unwrap();
    let gold: Vec<u32> = (0..4096)
        .flat_map(|i| [i, 2, 2, if i % 2 == 0 { 0 } else { HIGH }])
        .collect();
    assert_eq!(actual, gold);
    let saved = bindings(&f.e, n);
    batch(&mut f.e, n, &packet, 4096).unwrap();
    assert_eq!(bindings(&f.e, n), saved);
    let mut too_many = packet;
    too_many.extend([0, 2, 2, 0]);
    assert!(batch(&mut f.e, n, &too_many, 4096).is_err());
    assert_eq!(bindings(&f.e, n), saved);
    f.e.stage
        .restore_node_bindings(key, vec![binding; 4097])
        .unwrap();
    let saved = bindings(&f.e, n);
    assert!(batch(&mut f.e, n, &[0, 2, 2, 0], 4096).is_err());
    assert_eq!(bindings(&f.e, n), saved);
    println!("R97_PART_BATCH_NATIVE MAX_PACKET {actual:?}");
    println!(
        "R97_PART_BATCH_NATIVE CAP parts=4096 words=16384 typed=3 all_ordinals=true no_op=true"
    );
}
