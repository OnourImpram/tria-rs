//! R92 retained selected attachment controls. No proposed atomic API call.
use super::r75_geometry_at_controls::{material, secondary_node};
use super::r83_part_layer_controls::{ALL, HIGH, bindings, direct_masks, engine, fixture, literal};
use super::r91_part_bindings_controls::{rows, scene_state};

#[test]
fn r92_part_replacement_native_existing_controls() {
    let mut f = fixture();
    direct_masks(&mut f);
    f.e.set_active_draw_layer_mask(ALL);
    let baseline = rows(&f, f.panel);
    let peer = rows(&f, f.peer);
    assert_eq!(baseline, [0, 0, 0, 1, 1, 1, 1, HIGH]);
    assert_eq!(peer, [0, 0, 0, 2, 1, 1, 1, 2]);
    assert_eq!(
        f.e.node_part_bindings_snapshot(f.panel, 2, 4).unwrap(),
        baseline
    );
    assert_eq!(f.e.render_cpu().unwrap(), literal(15));

    // An old sequential edit has no transaction over two independent calls.
    let geometry = f.e.clone_geometry(f.g[1]).unwrap();
    assert_eq!(geometry, 2);
    f.e.set_node_geometry_at(f.panel, 1, geometry).unwrap();
    assert!(f.e.set_node_material_at(f.panel, 1, ALL).is_err());
    let partial = rows(&f, f.panel);
    assert_eq!(partial, [0, 0, 0, 1, 1, 2, 1, HIGH]);
    assert_eq!(rows(&f, f.peer), peer);
    assert_eq!(f.e.render_cpu().unwrap(), literal(15));
    f.e.set_node_geometry_at(f.panel, 1, f.g[1]).unwrap();
    assert_eq!(rows(&f, f.panel), baseline);

    // Whole mesh replacement is intentionally NOT a per-part transaction.
    f.e.set_node_mesh(f.panel, f.g[1], f.m[1]).unwrap();
    let collapsed = rows(&f, f.panel);
    assert_eq!(collapsed, [0, 1, 1, ALL]);
    assert_eq!(rows(&f, f.peer), peer);
    assert_eq!(f.e.render_cpu().unwrap(), literal(14));
    println!(
        "R92_PART_REPLACEMENT_NATIVE CONTROL_PACKET {:?}",
        [baseline, partial, collapsed, peer]
    );

    // The retained complementary-UV gate checks the current material.
    let mut e = engine();
    let (n, plain) = secondary_node(&mut e);
    let ordinary = material(&mut e, [1., 0., 0.]);
    assert_eq!(plain, 1);
    assert_eq!(ordinary, 1);
    let original = bindings(&e, n);
    let saved = scene_state(&e);
    assert!(e.set_node_geometry_at(n, 0, plain).is_err());
    assert_eq!(bindings(&e, n), original);
    assert_eq!(scene_state(&e), saved);
    e.set_node_material_at(n, 0, ordinary).unwrap();
    e.set_node_geometry_at(n, 0, plain).unwrap();
    assert_eq!(e.node_geometries(n).unwrap(), [1]);
    assert_eq!(e.node_materials(n).unwrap(), [1]);
    assert_eq!(e.node_draw_layer_masks(n).unwrap(), [ALL]);
    println!(
        "R92_PART_REPLACEMENT_NATIVE CONTROL old_partial=true whole_mesh_collapse=true peer_unchanged=true ordinary_pixels=true old_uv_gate=true ordered_pair_works=true"
    );
}
