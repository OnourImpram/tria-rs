//! Sole missing method (old E0599) and bounded reverse registered resource snapshot.
use super::r75_geometry_at_controls::node;
use super::r83_part_layer_controls::{ALL, HIGH, bindings};
use super::r96_resource_uses_controls::{
    CAP, G0, G1, M0, M1, baseline, expected, image, make, state,
};
use super::{Mat4, Result, SkinPalette, TriaEngine};
use std::sync::Arc;
fn uses(e: &TriaEngine, kind: u32, id: u32, nodes: u32, parts: u32) -> Result<Vec<u32>> {
    e.resource_node_uses(kind, id, nodes, parts)
}
use tria::geometry::MorphTarget;
#[test]
fn r96_resource_uses_native_identity_order_and_visibility() {
    let mut u = make();
    let e = &mut u.f.e;
    assert_eq!(e.nodes.len(), 8);
    let _ = image(e, 15);
    let before = state(e);
    let rev = e.stage.scene.revision();
    let gh = e.geometries.get(0).unwrap().handle;
    let gc = e.geometries.get(u.g_clone).unwrap().handle;
    let mh = *e.materials.get(0).unwrap();
    let mc = *e.materials.get(u.m_clone).unwrap();
    assert_ne!(gh, gc);
    assert_ne!(mh, mc);
    assert!(Arc::ptr_eq(
        e.stage.meshes.get(gh).unwrap(),
        e.stage.meshes.get(gc).unwrap()
    ));
    assert!(Arc::ptr_eq(
        e.stage.materials.get(mh).unwrap(),
        e.stage.materials.get(mc).unwrap()
    ));
    let selectors = [
        (0, 0),
        (0, 1),
        (1, 0),
        (1, 1),
        (0, u.g_clone),
        (1, u.m_clone),
        (0, u.g_line),
        (0, u.g_point),
    ];
    let actual = selectors
        .map(|(k, id)| uses(e, k, id, 8, 8).unwrap())
        .to_vec();
    assert_eq!(actual, expected());
    assert_eq!(actual, baseline(e));
    let mut owned = uses(e, 0, 0, CAP, CAP).unwrap();
    owned.fill(ALL);
    assert_eq!(uses(e, 0, 0, 8, 8).unwrap(), G0);
    assert_eq!(state(e), before);
    assert_eq!(e.stage.scene.revision(), rev);
    e.set_node_visible(u.f.group, false).unwrap();
    e.set_active_draw_layer_mask(0);
    let _ = image(e, 0);
    let hidden = state(e);
    assert_eq!(uses(e, 0, 0, 8, 8).unwrap(), G0);
    assert_eq!(uses(e, 1, 1, 8, 8).unwrap(), M1);
    assert_eq!(state(e), hidden);
    // Reparent changes preorder, never public numeric ID ordering.
    e.set_node_parent(u.f.panel, Some(u.empty_group), false)
        .unwrap();
    assert_ne!(e.find_nodes(None, None).unwrap(), before.1);
    assert_eq!(uses(e, 0, 0, 8, 8).unwrap(), G0);
    // Actual authored, hidden morph/skin attachments are still attachments.
    let mut d = make();
    let e = &mut d.f.e;
    let morph = d.g_clone;
    let mh = e.geometries.get(morph).unwrap().handle;
    let mut mm = e.stage.meshes.get(mh).unwrap().as_ref().clone();
    mm.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0., 0.25, 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    assert!(e.stage.meshes.replace(mh, mm).is_some());
    let mn = node(
        e,
        "hidden morph",
        Some(d.f.g[0]),
        Some(d.f.m[0]),
        Some(d.hidden_group),
        0.,
        false,
    );
    super::r75_geometry_at_controls::bind(e, mn, morph, d.m_clone);
    let mk = *e.nodes.get(mn).unwrap();
    e.stage.set_node_morph_weights(mk, vec![0.5]);
    let skin = e.clone_geometry(d.f.g[1]).unwrap();
    let sh = e.geometries.get(skin).unwrap().handle;
    let mut sm = e.stage.meshes.get(sh).unwrap().as_ref().clone();
    sm.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    sm.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    assert!(e.stage.meshes.replace(sh, sm).is_some());
    let sn = node(
        e,
        "hidden skin",
        Some(d.f.g[0]),
        Some(d.f.m[0]),
        Some(d.hidden_group),
        0.,
        false,
    );
    let sk = *e.nodes.get(sn).unwrap();
    e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    let palette = (e.stage.skin_palettes.len() - 1) as u32;
    e.stage.detach(sk);
    e.stage
        .attach_skinned(sk, sh, *e.materials.get(d.m_clone).unwrap(), Some(palette))
        .unwrap();
    e.set_node_draw_layer_mask_at(mn, 1, 0).unwrap();
    e.set_node_draw_layer_mask(sn, HIGH).unwrap();
    assert_eq!([mn, sn], [8, 9]);
    let deform = [
        uses(e, 0, morph, 10, 11).unwrap(),
        uses(e, 0, skin, 10, 11).unwrap(),
        uses(e, 1, d.m_clone, 10, 11).unwrap(),
    ];
    assert_eq!(
        deform,
        [vec![8, 1, 0], vec![9, 0, HIGH], vec![8, 1, 0, 9, 0, HIGH]]
    );
    assert_eq!(e.stage.node_bindings(sk)[0].skin_index, Some(palette));
    println!("R96_RESOURCE_USES_NATIVE DEFORM_ROWS {deform:?}");
    println!("R96_RESOURCE_USES_NATIVE IDENTITY_ROWS {actual:?}");
    println!(
        "R96_RESOURCE_USES_NATIVE IDENTITY handle_not_arc=true sorted_ids=true repeated_parts=true hidden_and_zero_masks=true line_point=true deforming_authored=true no_render_or_mutation=true owned=true"
    );
}
#[test]
fn r96_resource_uses_native_live_rebind_retire_and_empty() {
    let mut u = make();
    let e = &mut u.f.e;
    let held = uses(e, 0, 0, 8, 8).unwrap();
    let held_m = uses(e, 1, 0, 8, 8).unwrap();
    e.replace_node_part_binding(u.f.panel, 0, u.g_clone, u.m_clone, 0, 2)
        .unwrap();
    assert_eq!(uses(e, 0, u.g_clone, 8, 8).unwrap(), [1, 0, 0]);
    assert_eq!(uses(e, 1, u.m_clone, 8, 8).unwrap(), [1, 0, 0]);
    let changed = uses(e, 0, 0, 8, 8).unwrap();
    assert_eq!(changed.as_slice(), &G0[3..]);
    assert_eq!(uses(e, 1, 0, 8, 8).unwrap().as_slice(), &M0[3..]);
    assert_eq!(uses(e, 0, 1, 8, 8).unwrap(), G1);
    let copied = e
        .duplicate_unskinned_subtree(u.hidden, Some(u.hidden_group))
        .unwrap();
    assert_eq!(copied, [u.hidden, 8]);
    let repeated = uses(e, 0, 0, 9, 10).unwrap();
    assert_eq!(
        repeated,
        [2, 0, 2, 4, 0, 0, 4, 1, HIGH, 8, 0, 0, 8, 1, HIGH]
    );
    e.remove_node(8).unwrap();
    assert_eq!(uses(e, 0, 0, 8, 8).unwrap(), changed);
    e.remove_node(u.hidden_group).unwrap();
    assert_eq!(uses(e, 0, 0, 4, 4).unwrap(), [2, 0, 2]);
    e.remove_node(u.f.peer).unwrap();
    assert!(uses(e, 0, 0, 3, 2).unwrap().is_empty());
    e.remove_geometry(0).unwrap();
    e.remove_material(0).unwrap();
    assert!(uses(e, 0, 0, 3, 2).is_err());
    assert!(uses(e, 1, 0, 3, 2).is_err());
    assert_eq!(held, G0);
    assert_eq!(held_m, M0);
    let _ = image(e, 2);
    let state0 = state(e);
    assert_eq!(uses(e, 0, u.g_clone, 3, 2).unwrap(), [1, 0, 0]);
    assert_eq!(state(e), state0);
    let mut z = TriaEngine::new(8, 8).unwrap();
    let empty = z.primitive_geometry("box").unwrap();
    assert!(uses(&z, 0, empty, 0, 0).unwrap().is_empty());
    let _ = node(&mut z, "empty", None, None, None, 0., true);
    assert!(uses(&z, 0, empty, 1, 0).unwrap().is_empty());
    assert!(uses(&z, 0, empty, 0, 0).is_err());
    println!(
        "R96_RESOURCE_USES_NATIVE EDIT_ROWS {:?}",
        [held, held_m, changed, repeated]
    );
    println!(
        "R96_RESOURCE_USES_NATIVE EDIT rebind=true duplicate=true remove=true unbound=true retired=true owned=true exact_zero_caps=true"
    );
}
#[test]
fn r96_resource_uses_native_exact_caps_and_stale() {
    let mut u = make();
    let e = &mut u.f.e;
    let dead = e.clone_geometry(0).unwrap();
    e.remove_geometry(dead).unwrap();
    let deadm = e.clone_material(0).unwrap();
    e.remove_material(deadm).unwrap();
    let _ = image(e, 15);
    let prev = state(e);
    let rev = e.stage.scene.revision();
    let rows = [
        (2, 0, 8, 8),
        (ALL, 0, 8, 8),
        (0, ALL, 8, 8),
        (1, ALL, 8, 8),
        (0, dead, 8, 8),
        (1, deadm, 8, 8),
        (0, 0, 0, 8),
        (0, 0, 7, 8),
        (0, 0, 8, 0),
        (0, 0, 8, 7),
        (0, u.g_clone, 7, 8),
        (1, u.m_clone, 8, 7),
        (0, 0, CAP + 1, 8),
        (1, 0, 8, CAP + 1),
    ];
    for (k, id, n, p) in rows {
        assert!(uses(e, k, id, n, p).is_err());
        assert_eq!(state(e), prev);
        assert_eq!(e.stage.scene.revision(), rev);
    }
    assert_eq!(e.clone_geometry(0).unwrap(), dead + 1);
    assert_eq!(e.clone_material(0).unwrap(), deadm + 1);
    let mut a = make();
    let e = &mut a.f.e;
    let key = *e.nodes.get(a.hidden).unwrap();
    let dup = e.nodes.insert(key);
    assert!(uses(e, 0, 0, 9, 10).is_err());
    assert_eq!(e.nodes.remove(dup), Some(key));
    assert_eq!(uses(e, 0, 0, 8, 8).unwrap(), G0);
    let old = e.node_numbers.remove(&key).unwrap();
    assert!(uses(e, 1, 0, 8, 8).is_err());
    e.node_numbers.insert(key, old);
    assert_eq!(uses(e, 1, 0, 8, 8).unwrap(), M0);
    let mut a = make();
    let e = &mut a.f.e;
    let key = *e.nodes.get(a.hidden).unwrap();
    assert!(e.stage.scene.remove_subtree(key).is_ok());
    assert!(uses(e, 0, a.g_clone, 8, 8).is_err());
    let mut a = make();
    let e = &mut a.f.e;
    let g = e.geometries.get(0).unwrap().handle;
    assert!(e.stage.meshes.remove(g).is_some());
    assert!(uses(e, 0, 0, 8, 8).is_err());
    assert!(uses(e, 1, 0, 8, 8).is_err());
    let saved = bindings(e, a.f.panel);
    assert!(uses(e, 0, a.g_clone, 8, 8).unwrap().is_empty());
    assert_eq!(bindings(e, a.f.panel), saved);
    println!(
        "R96_RESOURCE_USES_NATIVE DENIAL typed=19 global_counts_include_nonmatches=true duplicate_or_missing_reverse=true stale_node=true stale_target_and_counterpart=true unselected_stale_not_resolved=true no_id_consumed=true"
    );
}
