use super::*;
const STILL: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
fn at(x: f32, y: f32) -> [f32; 10] {
    let mut trs = STILL;
    trs[0] = x;
    trs[1] = y;
    trs
}
#[test]
fn r55_raw_duplicate_registers_all_nodes_and_shares_resource_handles() {
    let mut e = TriaEngine::new(64, 64).unwrap();
    let g = e
        .create_geometry(
            vec![-0.3, -0.3, 0., 0.3, -0.3, 0., 0., 0.3, 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let m = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let src = e
        .add_node("p", None, None, None, &at(-0.5, 0.), true)
        .unwrap();
    let child = e
        .add_node("m", Some(src), Some(g), Some(m), &at(0., 0.2), true)
        .unwrap();
    let hidden = e
        .add_node("h", Some(child), None, None, &STILL, false)
        .unwrap();
    e.set_node_shadows(child, Some(false), Some(true)).unwrap();
    let dest = e
        .add_node("dest", None, None, None, &at(1., 0.), true)
        .unwrap();
    let map = e.duplicate_unskinned_subtree(src, Some(dest)).unwrap();
    assert_eq!(map.len(), 6);
    assert_eq!([map[0], map[2], map[4]], [src, child, hidden]);
    let (root, mesh, hidden_copy) = (map[1], map[3], map[5]);
    assert_eq!(
        e.find_nodes(None, Some(root)).unwrap(),
        vec![root, mesh, hidden_copy]
    );
    assert_eq!(e.node_children(Some(dest)).unwrap(), vec![root]);
    assert_eq!(e.node_children(Some(root)).unwrap(), vec![mesh]);
    assert_eq!(e.node_children(Some(mesh)).unwrap(), vec![hidden_copy]);
    assert_eq!(e.node_values(child).unwrap(), e.node_values(mesh).unwrap());
    assert_eq!(e.node_world(mesh).unwrap()[12], 0.5);
    assert_eq!(e.node_geometries(mesh).unwrap(), vec![g]);
    assert_eq!(e.node_materials(mesh).unwrap(), vec![m]);
    assert!(!e.node_visible(hidden_copy).unwrap());
    assert!(!e.node_casts_shadow(mesh).unwrap());
    for id in [root, mesh, hidden_copy] {
        assert_eq!(e.node_numbers.get(e.nodes.get(id).unwrap()), Some(&id));
    }
    assert_eq!(e.remove_node(src).unwrap(), 3);
    assert!(e.remove_geometry(g).is_err());
    assert!(e.remove_material(m).is_err());
    assert_eq!(e.remove_node(root).unwrap(), 3);
    e.remove_geometry(g).unwrap();
    e.remove_material(m).unwrap();
}
#[test]
fn r55_raw_duplicate_atomic_missing_reverse_and_skin() {
    let mut e = TriaEngine::new(64, 64).unwrap();
    let root = e.add_node("root", None, None, None, &STILL, true).unwrap();
    let child = e
        .add_node("child", Some(root), None, None, &STILL, false)
        .unwrap();
    let child_native = *e.nodes.get(child).unwrap();
    let dead = e.add_node("dead", None, None, None, &STILL, true).unwrap();
    e.remove_node(dead).unwrap();
    let before = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    assert!(e.duplicate_unskinned_subtree(root, Some(dead)).is_err());
    assert!(e.duplicate_unskinned_subtree(dead, None).is_err());
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.telemetry_json(), telemetry);
    // Deliberate internal table inconsistency: reject BEFORE Scene mutation.
    assert_eq!(e.node_numbers.remove(&child_native), Some(child));
    assert!(e.duplicate_unskinned_subtree(root, None).is_err());
    assert!(e.duplicate_unskinned_subtree(root, Some(child)).is_err());
    assert_eq!(e.stage.scene.roots().len(), 1);
    assert_eq!(
        e.stage
            .scene
            .node(*e.nodes.get(root).unwrap())
            .unwrap()
            .children()
            .len(),
        1
    );
    assert_eq!(e.nodes.len(), 2);
    e.node_numbers.insert(child_native, child);
    let g = e
        .create_geometry(
            vec![-0.3, -0.3, 0., 0.3, -0.3, 0., 0., 0.3, 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let m = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let mesh = e.geometries.get(g).unwrap().handle;
    let material = *e.materials.get(m).unwrap();
    e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    e.stage
        .attach_skinned(child_native, mesh, material, Some(0))
        .unwrap();
    let before = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let err = e.duplicate_unskinned_subtree(root, None).unwrap_err();
    assert!(err.0.to_ascii_lowercase().contains("skin"), "{err:?}");
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.nodes.len(), 2);
    assert_eq!(e.node_numbers.get(&child_native), Some(&child));
}
