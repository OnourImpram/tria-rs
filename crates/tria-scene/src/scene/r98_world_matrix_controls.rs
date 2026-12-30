//! R98 retained authored local/world control, independent of the proposed edit.
use super::Scene;
use crate::{Node, NodeId, Transform};
use tria_math::{Mat4, Quat, Vec3};

pub(super) fn node(name: &str, p: [f32; 3], q: Quat, scale: [f32; 3], visible: bool) -> Node {
    let mut n = Node::new(name);
    *n.transform_mut() = Transform::new(Vec3::from_array(p), q, Vec3::from_array(scale));
    n.set_visible(visible);
    n
}

pub(super) fn plain(name: &str, p: [f32; 3]) -> Node {
    node(name, p, Quat::IDENTITY, [1.; 3], true)
}

pub(super) fn translation(x: f32, y: f32, z: f32) -> Mat4 {
    let mut m = Mat4::IDENTITY;
    m.elements[12..15].copy_from_slice(&[x, y, z]);
    m
}

pub(super) fn scale(x: f32, y: f32, z: f32) -> Mat4 {
    let mut m = Mat4::IDENTITY;
    m.elements[0] = x;
    m.elements[5] = y;
    m.elements[10] = z;
    m
}

#[derive(Debug, PartialEq)]
pub(super) struct Snapshot {
    pub revision: super::SceneRevision,
    pub roots: Vec<NodeId>,
    pub rows: Vec<Row>,
}

#[derive(Debug, PartialEq)]
pub(super) struct Row {
    pub id: NodeId,
    pub name: String,
    pub parent: Option<NodeId>,
    pub children: Vec<NodeId>,
    pub local: [u32; 10],
    pub world: Option<[u32; 16]>,
    pub visible: bool,
}

pub(super) fn local_bits(t: &Transform) -> [u32; 10] {
    let p = t.translation();
    let q = t.rotation();
    let s = t.scale();
    [p.x, p.y, p.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z].map(f32::to_bits)
}

pub(super) fn snapshot(s: &Scene, ids: &[NodeId]) -> Snapshot {
    Snapshot {
        revision: s.revision(),
        roots: s.roots().to_vec(),
        rows: ids
            .iter()
            .map(|&id| {
                let n = s.node(id).unwrap();
                Row {
                    id,
                    name: n.name().to_owned(),
                    parent: n.parent(),
                    children: n.children().to_vec(),
                    local: local_bits(n.transform()),
                    world: s
                        .world_matrix(id)
                        .ok()
                        .map(|m| m.elements.map(f32::to_bits)),
                    visible: n.is_visible(),
                }
            })
            .collect(),
    }
}

pub(super) fn fixture() -> (Scene, [NodeId; 5]) {
    let mut s = Scene::new();
    let parent = s.add_root(plain("parent", [4., 0., 0.])).unwrap();
    let target = s.add_child(parent, plain("target", [1., 0., 0.])).unwrap();
    let hidden = s
        .add_child(
            target,
            node("hidden", [0., 2., 0.], Quat::IDENTITY, [1.; 3], false),
        )
        .unwrap();
    let peer = s.add_child(parent, plain("peer", [0., 3., 0.])).unwrap();
    let unrelated = s.add_root(plain("unrelated", [-8., 0., 0.])).unwrap();
    (s, [parent, target, hidden, peer, unrelated])
}

#[test]
fn r98_world_matrix_core_existing_local_control() {
    let (mut s, ids) = fixture();
    let [parent, target, hidden, peer, _] = ids;
    assert_eq!(s.world_matrix(target).unwrap(), translation(5., 0., 0.));
    let before = snapshot(&s, &ids);
    // Applying desired world x=2 as local gives x=6, not x=2.
    let desired = translation(2., 0., 0.);
    *s.node_mut(target).unwrap().transform_mut() = Transform::from_matrix(desired).unwrap();
    assert_eq!(s.world_matrix(target).unwrap(), translation(6., 0., 0.));
    // Existing safe manual route for this independently known translation.
    s.node_mut(target)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(-2., 0., 0.));
    let final_state = snapshot(&s, &ids);
    assert_eq!(s.world_matrix(target).unwrap(), desired);
    assert_eq!(s.world_matrix(hidden).unwrap(), translation(2., 2., 0.));
    assert_eq!(s.node(target).unwrap().parent(), Some(parent));
    assert_eq!(s.node(parent).unwrap().children(), &[target, peer]);
    assert_eq!(final_state.rows[2].local, before.rows[2].local);
    assert_eq!(final_state.rows[0], before.rows[0]);
    assert_eq!(final_state.rows[3..], before.rows[3..]);
    println!(
        "R98_WORLD_CORE CONTROL initial=5 local_as_world=6 desired=2 child_world=2,2 unchanged_links=true hidden_local=true"
    );
}
