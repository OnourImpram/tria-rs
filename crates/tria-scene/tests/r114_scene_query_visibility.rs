//! Regression coverage for authored hierarchy visibility in semantic queries.

use tria_scene::{LayerMask, Node, NodeId, Scene, SceneQueryIndex};

const GROUPS: usize = 16;
const LEAVES: usize = 64;

fn report(label: &str, actual: &[NodeId], expected: &[NodeId], all: &[NodeId]) -> bool {
    let ordinals = |nodes: &[NodeId]| {
        nodes
            .iter()
            .map(|id| all.iter().position(|candidate| candidate == id).unwrap())
            .collect::<Vec<_>>()
    };
    let actual = ordinals(actual);
    let expected = ordinals(expected);
    println!("R114_QUERY {label} actual={actual:?} expected={expected:?}");
    actual == expected
}

#[test]
fn inherited_visibility_and_reparented_large_tagged_scene() {
    let mut scene = Scene::new();
    let mut index = SceneQueryIndex::new();
    let mut groups = Vec::new();
    let mut all = Vec::new();
    for g in 0..GROUPS {
        let mut parent = Node::new(format!("group-{g}"));
        parent.set_visible(g % 2 == 0);
        let parent = scene.add_root(parent).unwrap();
        groups.push(parent);
        // Sidecar visibility and layer are node-local: neither should
        // suppress a child whose authored ancestry is visible.
        index.set_visible(parent, false);
        index.set_layers(parent, LayerMask::layer(2));
        for l in 0..LEAVES {
            let mut node = Node::new(format!("leaf-{g}-{l}"));
            node.set_visible(l != 0);
            let id = scene.add_child(parent, node).unwrap();
            all.push(id);
            if l != 3 {
                index.add_tag(id, "pick");
            }
            if l == 1 {
                index.set_visible(id, false);
            }
            if l == 2 {
                index.set_layers(id, LayerMask::layer(2));
            }
        }
    }
    // Independent ordinal oracle: even groups, authored and sidecar visible,
    // correct tag and layer; groups precede their children in DFS.
    let baseline: Vec<_> = (0..GROUPS)
        .filter(|g| g % 2 == 0)
        .flat_map(|g| (4..LEAVES).map(move |l| g * LEAVES + l))
        .map(|i| all[i])
        .collect();
    assert_eq!(baseline.len(), 480);
    let query = |scene: &Scene| index.query_nodes(scene, LayerMask::DEFAULT, Some("pick"));
    let a = report("baseline", &query(&scene), &baseline, &all);

    scene.node_mut(groups[1]).unwrap().set_visible(true);
    let moved = all[3 * LEAVES + 4];
    scene.reparent(moved, Some(groups[0])).unwrap();
    let mut edited = baseline[..60].to_vec();
    edited.push(moved);
    edited.extend_from_slice(&all[LEAVES + 4..2 * LEAVES]);
    edited.extend_from_slice(&baseline[60..]);
    assert_eq!(edited.len(), 541);
    let b = report("edited", &query(&scene), &edited, &all);

    scene.reparent(moved, Some(groups[3])).unwrap();
    scene.node_mut(groups[1]).unwrap().set_visible(false);
    let c = report("restored", &query(&scene), &baseline, &all);
    assert!(a && b && c, "authored ancestor and local visibility");
}

#[test]
fn visible_tree_preserves_metadata_layer_tag_and_dfs_controls() {
    let mut scene = Scene::new();
    let mut index = SceneQueryIndex::new();
    let a = scene.add_root(Node::new("a")).unwrap();
    let b = scene.add_child(a, Node::new("b")).unwrap();
    let c = scene.add_child(a, Node::new("c")).unwrap();
    let d = scene.add_root(Node::new("d")).unwrap();
    let e = scene.add_child(b, Node::new("e")).unwrap();
    let all = [a, b, c, d, e];
    index.set_visible(a, false);
    index.set_layers(a, LayerMask::layer(2));
    index.set_layers(c, LayerMask::layer(2));
    for id in [a, b, c, e] {
        index.add_tag(id, "pick");
    }
    assert!(report(
        "healthy-tag-layer",
        &index.query_nodes(&scene, LayerMask::DEFAULT, Some("pick")),
        &[b, e],
        &all
    ));
    assert!(report(
        "healthy-all-layers",
        &index.query_nodes(&scene, LayerMask::ALL, None),
        &[b, e, c, d],
        &all
    ));
    assert!(report(
        "healthy-no-layer",
        &index.query_nodes(&scene, LayerMask::NONE, None),
        &[],
        &all
    ));
    index.set_visible(a, true);
    assert!(report(
        "healthy-parent-sidecar",
        &index.query_nodes(&scene, LayerMask::ALL, Some("pick")),
        &[a, b, e, c],
        &all
    ));
}
