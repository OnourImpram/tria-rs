//! R99 old authored preorder, local-only and ordinary world controls.
use super::Scene;
use super::r98_world_matrix_controls::{node, plain, snapshot, translation};
use crate::{NodeId, SceneSnapshot, WorldNode};
use tria_math::Quat;

pub(super) fn fixture() -> (Scene, [NodeId; 6]) {
    let mut s = Scene::new();
    let p = s.add_root(plain("dup", [1., -0.75, -0.])).unwrap();
    let n = s
        .add_child(p, plain("\u{feff}雪\0😀", [-2., 0., 0.]))
        .unwrap();
    let h = s
        .add_child(n, node("", [0., 2., 0.], Quat::IDENTITY, [1.; 3], false))
        .unwrap();
    let leaf = s.add_child(h, plain("", [0., 0., 1.])).unwrap();
    let side = s
        .add_child(
            p,
            node("dup", [0., 3., 0.], Quat::IDENTITY, [0., 1., 1.], false),
        )
        .unwrap();
    let peer = s.add_root(plain("dup", [1., 0.75, 0.])).unwrap();
    (s, [p, n, h, leaf, side, peer])
}

pub(super) fn expected(ids: [NodeId; 6]) -> [WorldNode; 6] {
    let [p, n, h, leaf, side, peer] = ids;
    let mut singular = translation(1., 2.25, 0.);
    singular.elements[0] = 0.;
    let row = |id, parent, world, visible| WorldNode {
        id,
        parent,
        world,
        visible,
    };
    [
        row(p, None, translation(1., -0.75, -0.), true),
        row(n, Some(p), translation(-1., -0.75, 0.), true),
        row(h, Some(n), translation(-1., 1.25, 0.), false),
        row(leaf, Some(h), translation(-1., 1.25, 1.), false),
        row(side, Some(p), singular, false),
        row(peer, None, translation(1., 0.75, 0.), true),
    ]
}

pub(super) fn bits_equal(actual: &[WorldNode], want: &[WorldNode]) {
    assert_eq!(actual.len(), want.len());
    for (a, b) in actual.iter().zip(want) {
        assert_eq!((a.id, a.parent, a.visible), (b.id, b.parent, b.visible));
        assert_eq!(
            a.world.elements.map(f32::to_bits),
            b.world.elements.map(f32::to_bits)
        );
    }
}

#[test]
fn r99_hierarchy_core_existing_manual_control() {
    let (mut s, ids) = fixture();
    let want = expected(ids);
    let before = snapshot(&s, &ids);
    let mut rows = Vec::new();
    s.visit_world(|row, _| rows.push(row)).unwrap();
    bits_equal(&rows, &want);
    for row in &want {
        assert_eq!(
            s.world_matrix(row.id).unwrap().elements.map(f32::to_bits),
            row.world.elements.map(f32::to_bits)
        );
    }
    assert_eq!(snapshot(&s, &ids), before);
    assert_eq!(s.node(ids[0]).unwrap().children(), &[ids[1], ids[4]]);
    assert_eq!(s.node(ids[1]).unwrap().name(), "\u{feff}雪\0😀");
    assert_eq!(s.node(ids[2]).unwrap().name(), "");
    assert_eq!(s.node(ids[3]).unwrap().name(), "");
    assert!(s.node(ids[3]).unwrap().is_visible());
    assert!(!want[3].visible);
    let local = SceneSnapshot::capture(&s);
    assert_eq!(local.transforms.len(), 6);
    assert_eq!(
        local.transforms[&ids[0].get()].translation().z.to_bits(),
        (-0.0_f32).to_bits()
    );
    // Local-only legacy read is still well-defined when one affected world fails.
    let bad = s
        .add_root(node(
            "huge",
            [0.; 3],
            Quat::IDENTITY,
            [f32::MAX / 4., 1., 1.],
            false,
        ))
        .unwrap();
    let child = s
        .add_child(
            bad,
            node("overflow", [0.; 3], Quat::IDENTITY, [8., 1., 1.], true),
        )
        .unwrap();
    assert!(s.world_matrix(child).is_err());
    assert!(s.world_matrix(ids[5]).is_ok());
    assert_eq!(SceneSnapshot::capture(&s).transforms.len(), 8);
    assert_eq!(s.world_matrix(ids[4]).unwrap().elements[0], 0.);
    println!(
        "R99_HIERARCHY_CORE CONTROL rows=6 preorder=true signed_root=true duplicates_empty_utf8=true hidden_ancestor=true finite_singular=true local_only_survives_bad_world=true no_read_edit=true"
    );
}
