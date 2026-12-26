//! R70 authored metadata and undo snapshots are structural, not world evaluation.
use std::collections::BTreeMap;

use tria_math::{Quat, Vec3};
use tria_scene::{
    LayerMask, Node, NodeId, NodeMetadata, Scene, SceneError, SceneQueryIndex, SceneRevision,
    SceneSnapshot, Transform,
};

#[derive(Clone, Copy)]
enum Fault {
    Root,
    Descendant,
    Overflow,
}
impl Fault {
    const ALL: [Self; 3] = [Self::Root, Self::Descendant, Self::Overflow];
    const fn label(self) -> &'static str {
        match self {
            Self::Root => "invalid-root",
            Self::Descendant => "invalid-descendant",
            Self::Overflow => "world-overflow",
        }
    }
    const fn prefix(self) -> usize {
        match self {
            Self::Root => 2,
            Self::Descendant | Self::Overflow => 3,
        }
    }
}

#[derive(Debug, PartialEq)]
struct AuthoredNode {
    id: NodeId,
    name: String,
    parent: Option<NodeId>,
    children: Vec<NodeId>,
    local: Transform,
    visible: bool,
}

#[derive(Debug, PartialEq)]
struct AuthoredGraph {
    roots: Vec<NodeId>,
    revision: SceneRevision,
    nodes: Vec<AuthoredNode>,
    len: usize,
}

struct Fixture {
    scene: Scene,
    index: SceneQueryIndex,
    ids: [NodeId; 7],
    stale: [NodeId; 3],
    meta: Vec<(NodeId, NodeMetadata)>,
}
fn make() -> Fixture {
    let mut scene = Scene::new();
    let a = scene.add_root(Node::new("prefix")).unwrap();
    let ac = scene.add_child(a, Node::new("prefix-child")).unwrap();
    let b = scene.add_root(Node::new("middle")).unwrap();
    let bc = scene.add_child(b, Node::new("middle-child")).unwrap();
    let bg = scene.add_child(bc, Node::new("middle-grandchild")).unwrap();
    let c = scene.add_root(Node::new("tail")).unwrap();
    let cc = scene.add_child(c, Node::new("tail-child")).unwrap();
    let d = scene.add_root(Node::new("retired")).unwrap();
    let dc = scene.add_child(d, Node::new("retired-child")).unwrap();
    let mut other = Scene::new();
    let foreign = other.add_root(Node::new("foreign")).unwrap();
    let ids = [a, ac, b, bc, bg, c, cc];
    let stale = [d, dc, foreign];
    let mut index = SceneQueryIndex::new();
    for (i, id) in ids.iter().chain(&stale).copied().enumerate() {
        let m = index.entry_mut(id);
        m.visible = i % 2 == 0;
        m.layers = LayerMask::layer(i as u32);
        m.tags.insert("retained-tag".into());
        m.tags.insert(format!("tag-{i}"));
        m.properties.insert("owner".into(), format!("metadata-{i}"));
        m.properties
            .insert("custom".into(), format!("value-{}", i * 7));
        if let Some(mut node) = scene.node_mut(id) {
            node.transform_mut()
                .set_translation(Vec3::new(i as f32, 2., -3.));
            node.set_visible(i % 3 != 1);
        }
    }
    assert_eq!(scene.remove_subtree(d).unwrap(), vec![d, dc]);
    assert!(stale.iter().all(|&id| scene.node(id).is_none()));
    assert_eq!(scene.len(), ids.len());
    assert_eq!(
        scene
            .world_nodes()
            .unwrap()
            .iter()
            .map(|n| n.id)
            .collect::<Vec<_>>(),
        ids
    );
    let meta = ids
        .iter()
        .map(|&id| (id, index.get(id).unwrap().clone()))
        .collect();
    Fixture {
        scene,
        index,
        ids,
        stale,
        meta,
    }
}
fn graph(f: &Fixture) -> AuthoredGraph {
    let nodes = f
        .ids
        .iter()
        .map(|&id| {
            let node = f.scene.node(id).expect("all authored nodes live");
            AuthoredNode {
                id,
                name: node.name().into(),
                parent: node.parent(),
                children: node.children().to_vec(),
                local: *node.transform(),
                visible: node.is_visible(),
            }
        })
        .collect();
    AuthoredGraph {
        roots: f.scene.roots().to_vec(),
        revision: f.scene.revision(),
        nodes,
        len: f.scene.len(),
    }
}
fn expected_snapshot(f: &Fixture) -> BTreeMap<u64, Transform> {
    f.ids
        .iter()
        .map(|&id| (id.get(), *f.scene.node(id).unwrap().transform()))
        .collect()
}
fn matching_metadata(f: &Fixture) -> usize {
    f.meta
        .iter()
        .filter(|(id, expected)| f.index.get(*id) == Some(expected))
        .count()
}
fn invalidate(f: &mut Fixture, fault: Fault) -> Vec<(NodeId, Transform)> {
    let changes = match fault {
        Fault::Root => vec![f.ids[2]],
        Fault::Descendant => vec![f.ids[3]],
        Fault::Overflow => vec![f.ids[2], f.ids[3]],
    };
    let previous = changes
        .iter()
        .map(|&id| (id, *f.scene.node(id).unwrap().transform()))
        .collect::<Vec<_>>();
    for id in changes {
        let mut n = f.scene.node_mut(id).unwrap();
        match fault {
            Fault::Root | Fault::Descendant => {
                n.transform_mut().set_rotation(Quat::new(0., 0., 0., 0.))
            }
            Fault::Overflow => n
                .transform_mut()
                .set_scale(Vec3::new(2.0_f32.powi(100), 1., 1.)),
        }
    }
    let stop = f.ids[fault.prefix()];
    assert_eq!(
        f.scene.world_matrix(stop),
        Err(SceneError::InvalidTransform)
    );
    assert_eq!(f.scene.world_nodes(), Err(SceneError::InvalidTransform));
    let mut prefix = Vec::new();
    assert_eq!(
        f.scene.visit_world(|n, _| prefix.push(n.id)),
        Err(SceneError::InvalidTransform)
    );
    assert_eq!(prefix, f.ids[..fault.prefix()]);
    if matches!(fault, Fault::Overflow) {
        assert!(
            f.scene
                .node(f.ids[2])
                .unwrap()
                .transform()
                .matrix()
                .unwrap()
                .is_finite()
        );
        assert!(
            f.scene
                .node(f.ids[3])
                .unwrap()
                .transform()
                .matrix()
                .unwrap()
                .is_finite()
        );
        assert!(f.scene.world_matrix(f.ids[2]).unwrap().is_finite());
    }
    assert_eq!(f.scene.len(), f.ids.len());
    previous
}
fn recover(f: &mut Fixture, changes: &[(NodeId, Transform)]) {
    for &(id, local) in changes {
        *f.scene.node_mut(id).unwrap().transform_mut() = local;
    }
    assert_eq!(f.scene.world_nodes().unwrap().len(), f.ids.len());
}

#[test]
fn r70_legacy_prune_healthy_retired_and_foreign() {
    let mut f = make();
    let before = graph(&f);
    f.index.prune(&f.scene);
    assert_eq!(matching_metadata(&f), 7);
    assert!(f.stale.iter().all(|&id| f.index.get(id).is_none()));
    f.index.prune(&f.scene);
    assert_eq!(matching_metadata(&f), 7);
    assert_eq!(graph(&f), before);
    println!("R70_AUTHOR_HEALTHY_PRUNE live=7 kept=7 stale_gone=3 repeated=true graph_exact=true");
}
#[test]
fn r70_legacy_snapshot_healthy_edit_add_remove() {
    let mut f = make();
    let before = SceneSnapshot::capture(&f.scene);
    assert_eq!(before.transforms, expected_snapshot(&f));
    let edit = f.ids[0];
    let removed = f.scene.remove_subtree(f.ids[5]).unwrap();
    f.scene
        .node_mut(edit)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(1.25, -2.5, 3.75));
    let added = f
        .scene
        .add_child(f.ids[2], Node::new("new-authored-child"))
        .unwrap();
    let after = SceneSnapshot::capture(&f.scene);
    let diff = before.diff(&after);
    assert_eq!(diff.added, vec![added.get()]);
    assert_eq!(
        diff.removed,
        removed.iter().map(|id| id.get()).collect::<Vec<_>>()
    );
    assert_eq!(diff.transformed, vec![edit.get()]);
    assert_eq!(after.transforms.len(), 6);
    println!(
        "R70_AUTHOR_HEALTHY_SNAPSHOT before=7 after=6 added=1 removed=2 transformed=1 exact=true"
    );
}

#[test]
fn r70_prune_retains_every_live_authored_node_when_world_invalid() {
    let mut all_exact = true;
    for fault in Fault::ALL {
        let mut f = make();
        let old_locals = invalidate(&mut f, fault);
        let before = graph(&f);
        f.index.prune(&f.scene);
        let kept = matching_metadata(&f);
        let stale_gone = f
            .stale
            .iter()
            .filter(|&&id| f.index.get(id).is_none())
            .count();
        f.index.prune(&f.scene);
        assert_eq!(matching_metadata(&f), kept);
        let graph_exact = graph(&f) == before;
        recover(&mut f, &old_locals);
        let restored = matching_metadata(&f);
        // Assert the observation only after printing all independent cases.
        println!(
            "R70_AUTHOR_PRUNE case={} live=7 prefix={} kept={kept} stale_gone={stale_gone} restored={restored} graph_exact={graph_exact}",
            fault.label(),
            fault.prefix()
        );
        all_exact &= kept == 7 && stale_gone == 3 && restored == 7 && graph_exact;
    }
    assert!(all_exact, "R70_EXPECT_PRUNE_AUTHORED_LIVE");
}

#[test]
fn r70_snapshot_captures_authored_locals_despite_invalid_world() {
    let mut all_exact = true;
    for fault in Fault::ALL {
        let mut f = make();
        let healthy = SceneSnapshot::capture(&f.scene);
        assert_eq!(healthy.transforms, expected_snapshot(&f));
        let original_locals = invalidate(&mut f, fault);
        let before = graph(&f);
        let expected = expected_snapshot(&f);
        let during = SceneSnapshot::capture(&f.scene);
        let delta = healthy.diff(&during);
        let scale = original_locals.len();
        let expected_changed = original_locals
            .iter()
            .map(|(id, _)| id.get())
            .collect::<Vec<_>>();
        let captured = during.transforms.len();
        let locals_exact = during.transforms == expected;
        let graph_exact = graph(&f) == before;
        recover(&mut f, &original_locals);
        let recovered = SceneSnapshot::capture(&f.scene);
        let recovery = during.diff(&recovered);
        assert_eq!(recovered, healthy);
        println!(
            "R70_AUTHOR_SNAPSHOT case={} live=7 prefix={} captured={captured} removed={} changed={} recovery_added={} recovery_changed={} expected_changed={scale} locals_exact={locals_exact} graph_exact={graph_exact}",
            fault.label(),
            fault.prefix(),
            delta.removed.len(),
            delta.transformed.len(),
            recovery.added.len(),
            recovery.transformed.len()
        );
        all_exact &= captured == 7
            && locals_exact
            && graph_exact
            && delta.added.is_empty()
            && delta.removed.is_empty()
            && delta.transformed == expected_changed
            && recovery.added.is_empty()
            && recovery.removed.is_empty()
            && recovery.transformed == expected_changed;
    }
    assert!(all_exact, "R70_EXPECT_SNAPSHOT_AUTHORED_LOCALS");
}
