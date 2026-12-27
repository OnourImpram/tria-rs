//! R54: structural authoring copies retain authored TRS and never import original links.
use std::collections::BTreeSet;
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, SceneError, Transform};

fn node(name: &str, t: Vec3, s: Vec3) -> Node {
    let mut n = Node::new(name);
    *n.transform_mut() = Transform::new(t, Quat::IDENTITY, s);
    n
}

type Authored = (NodeId, Option<NodeId>, Vec<NodeId>, String, bool, [u32; 10]);
fn authored(scene: &Scene) -> Vec<Authored> {
    let mut stack: Vec<_> = scene.roots().iter().rev().copied().collect();
    let mut out = Vec::new();
    while let Some(id) = stack.pop() {
        let n = scene.node(id).unwrap();
        let tr = n.transform();
        let t = tr.translation().to_array();
        let q = tr.rotation();
        let s = tr.scale().to_array();
        let bits = [t[0], t[1], t[2], q.x, q.y, q.z, q.w, s[0], s[1], s[2]].map(f32::to_bits);
        out.push((
            id,
            n.parent(),
            n.children().to_vec(),
            n.name().to_owned(),
            n.is_visible(),
            bits,
        ));
        stack.extend(n.children().iter().rev().copied());
    }
    out
}

#[test]
fn copied_subtrees_preserve_exact_local_values_and_append_in_preorder() {
    let mut scene = Scene::new();
    let p = scene
        .add_root(node("source parent", Vec3::new(5., 0., 0.), Vec3::ONE))
        .unwrap();
    let d = scene
        .add_root(node(
            "destination",
            Vec3::new(-10., 4., 0.),
            Vec3::new(3., -1., 2.),
        ))
        .unwrap();
    let root = scene
        .add_child(
            p,
            node("group", Vec3::new(-2., 1., 0.), Vec3::new(-2., 3., 1.)),
        )
        .unwrap();
    let c = scene
        .add_child(
            root,
            node(
                "zero-scale child",
                Vec3::new(1., 2., 0.),
                Vec3::new(1., 0., 1.),
            ),
        )
        .unwrap();
    let g = scene
        .add_child(c, node("grandchild", Vec3::Z, Vec3::ONE))
        .unwrap();
    let s = scene
        .add_child(root, node("sibling", Vec3::X, Vec3::ONE))
        .unwrap();
    scene.node_mut(c).unwrap().set_visible(false);
    scene
        .node_mut(s)
        .unwrap()
        .transform_mut()
        .set_rotation(Quat::from_axis_angle(Vec3::Z, 0.625).unwrap());
    let tail = scene.add_child(p, Node::new("existing sibling")).unwrap();
    let d_tail = scene
        .add_child(d, Node::new("existing destination child"))
        .unwrap();
    let ids = [root, c, g, s];
    let original: Vec<_> = ids
        .iter()
        .map(|&id| scene.world_matrix(id).unwrap())
        .collect();
    let prior_rev = scene.revision();
    let map = scene.duplicate_subtree(root, Some(p)).unwrap();
    assert_eq!(map.iter().map(|x| x.0).collect::<Vec<_>>(), ids);
    assert_ne!(scene.revision(), prior_rev);
    let copies: Vec<_> = map.iter().map(|x| x.1).collect();
    assert_eq!(
        copies.iter().copied().collect::<BTreeSet<_>>().len(),
        ids.len()
    );
    assert!(copies.iter().all(|n| !ids.contains(n)));
    assert_eq!(scene.node(p).unwrap().children(), &[root, tail, copies[0]]);
    assert_eq!(
        scene.node(copies[0]).unwrap().children(),
        &[copies[1], copies[3]]
    );
    assert_eq!(scene.node(copies[1]).unwrap().children(), &[copies[2]]);
    assert_eq!(scene.node(copies[1]).unwrap().parent(), Some(copies[0]));
    for (i, &(old, new)) in map.iter().enumerate() {
        let a = scene.node(old).unwrap();
        let b = scene.node(new).unwrap();
        assert_eq!(
            (a.name(), a.transform(), a.is_visible()),
            (b.name(), b.transform(), b.is_visible())
        );
        assert_eq!(scene.world_matrix(old).unwrap(), original[i]);
        assert_eq!(scene.world_matrix(new).unwrap(), original[i]);
    }
    let new = scene.duplicate_subtree(root, Some(d)).unwrap();
    assert_eq!(scene.node(d).unwrap().children(), &[d_tail, new[0].1]);
    assert_eq!(
        scene
            .world_matrix(new[0].1)
            .unwrap()
            .transform_point(Vec3::ZERO),
        Some(Vec3::new(-16., 3., 0.))
    );
    assert_eq!(
        scene
            .world_matrix(new[1].1)
            .unwrap()
            .transform_point(Vec3::ZERO),
        Some(Vec3::new(-22., -3., 0.))
    );
    let out = scene.duplicate_subtree(root, None).unwrap();
    assert_eq!(scene.roots(), &[p, d, out[0].1]);
    assert_eq!(
        scene.world_matrix(out[0].1).unwrap(),
        scene.node(root).unwrap().transform().matrix().unwrap()
    );
    scene.node_mut(copies[0]).unwrap().set_name("copy only");
    scene
        .node_mut(copies[0])
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::ZERO);
    assert_eq!(scene.node(root).unwrap().name(), "group");
    assert_eq!(scene.world_matrix(root).unwrap(), original[0]);
    assert_eq!(scene.remove_subtree(copies[0]).unwrap(), copies);
    assert!(ids.iter().all(|&id| scene.node(id).is_some()));
    assert_eq!(scene.node(p).unwrap().children(), &[root, tail]);
    println!(
        "R54_SCENE_COPY same=4 relocated=4 promoted=4 exact_local=true signed_zero=true order=true independent=true"
    );
}

#[test]
fn descendant_destination_uses_a_bounded_iterative_original_snapshot() {
    const N: usize = 4096;
    let mut scene = Scene::new();
    let root = scene.add_root(Node::new("root")).unwrap();
    let mut ids = vec![root];
    let step = node("step", Vec3::X, Vec3::ONE);
    for _ in 1..N {
        ids.push(scene.add_child(*ids.last().unwrap(), step.clone()).unwrap());
    }
    let end = ids[N - 1];
    let map = scene.duplicate_subtree(root, Some(end)).unwrap();
    let copies: Vec<_> = map.iter().map(|x| x.1).collect();
    assert_eq!(map.iter().map(|x| x.0).collect::<Vec<_>>(), ids);
    assert_eq!(scene.len(), N * 2);
    assert_eq!(scene.node(end).unwrap().children(), &[copies[0]]);
    assert_eq!(
        scene
            .world_matrix(copies[N - 1])
            .unwrap()
            .transform_point(Vec3::ZERO),
        Some(Vec3::X * ((2 * N - 2) as f32))
    );
    assert_eq!(
        scene
            .world_nodes()
            .unwrap()
            .iter()
            .map(|x| x.id)
            .collect::<Vec<_>>(),
        ids.iter().chain(&copies).copied().collect::<Vec<_>>()
    );
    assert_eq!(scene.remove_subtree(copies[0]).unwrap(), copies);
    assert_eq!(scene.len(), N);
    assert!(scene.node(end).unwrap().children().is_empty());
    assert!(!scene.node(root).unwrap().children().is_empty());
    println!("R54_SCENE_DEEP source={N} copy={N} bounded=true original_retained=true");
}

#[test]
fn rejected_copies_leave_all_authored_state_and_revision_unchanged() {
    for mode in 0..6 {
        let mut scene = Scene::new();
        let source = scene
            .add_root(node("source", Vec3::X * 2., Vec3::ONE))
            .unwrap();
        let child = scene
            .add_child(source, Node::new("hidden invalid child"))
            .unwrap();
        scene.node_mut(child).unwrap().set_visible(false);
        let dest = scene.add_root(Node::new("destination")).unwrap();
        let foreign = Scene::new().add_root(Node::new("other scene")).unwrap();
        let retired = scene.add_root(Node::new("retired")).unwrap();
        scene.remove_subtree(retired).unwrap();
        let (src, parent, expected) = match mode {
            0 => (foreign, Some(dest), SceneError::MissingNode),
            1 => (retired, Some(dest), SceneError::MissingNode),
            2 => (source, Some(foreign), SceneError::MissingParent),
            3 => {
                scene
                    .node_mut(child)
                    .unwrap()
                    .transform_mut()
                    .set_translation(Vec3::new(f32::NAN, 0., 0.));
                (source, Some(dest), SceneError::InvalidTransform)
            }
            4 => {
                scene
                    .node_mut(dest)
                    .unwrap()
                    .transform_mut()
                    .set_scale(Vec3::ONE * f32::MAX);
                (source, Some(dest), SceneError::InvalidTransform)
            }
            5 => {
                scene
                    .node_mut(dest)
                    .unwrap()
                    .transform_mut()
                    .set_translation(Vec3::new(f32::INFINITY, 0., 0.));
                (source, Some(dest), SceneError::InvalidTransform)
            }
            _ => unreachable!(),
        };
        let before = authored(&scene);
        let rev = scene.revision();
        assert_eq!(scene.duplicate_subtree(src, parent), Err(expected));
        assert_eq!(authored(&scene), before);
        assert_eq!(scene.revision(), rev);
        assert_eq!(scene.len(), 3);
    }
    println!("R54_SCENE_REJECT rows=6 atomic=true foreign_stale=true nonfinite_overflow=true");
}

#[test]
fn a_copy_leaves_out_skipped_nodes_with_all_below_them() {
    let mut scene = Scene::new();
    let root = scene.add_root(Node::new("root")).unwrap();
    let arm = scene.add_child(root, Node::new("arm")).unwrap();
    let ring = scene.add_child(arm, Node::new("ring")).unwrap();
    let leg = scene.add_child(root, Node::new("leg")).unwrap();
    // Asked for by name, the source is copied in any case.
    let map = scene
        .duplicate_subtree_without(root, None, |id| id == arm || id == root)
        .unwrap();
    assert_eq!(map.iter().map(|x| x.0).collect::<Vec<_>>(), [root, leg]);
    assert_eq!(scene.node(map[0].1).unwrap().children(), &[map[1].1]);
    assert_eq!(scene.node(root).unwrap().children(), &[arm, leg]);
    assert_eq!(scene.node(arm).unwrap().children(), &[ring]);
    assert_eq!(scene.len(), 6);
}
