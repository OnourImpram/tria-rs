//! R99 desired atomic bounded authored world snapshot; one old missing method site.
use super::r98_world_matrix_controls::{node, plain, snapshot, translation};
use super::r99_hierarchy_controls::{bits_equal, expected, fixture};
use super::{Scene, WorldNode};
use crate::{NodeId, SceneSnapshot};
use tria_math::Quat;

type Rows = (Vec<WorldNode>, Vec<NodeId>);
fn take(s: &Scene, under: Option<NodeId>, cap: u32) -> Result<Rows, String> {
    s.authored_world_snapshot(under, cap)
        .map(|v| (v.nodes, v.outside_ancestors))
        .map_err(|e| {
            assert!(std::any::type_name_of_val(&e).ends_with("::WorldSnapshotError"));
            assert!(!e.to_string().is_empty());
            format!("{e:?}")
        })
}

#[test]
fn r99_hierarchy_core_owned_preorder_and_scope() {
    let (mut s, ids) = fixture();
    let [p, n, h, leaf, side, peer] = ids;
    let want = expected(ids);
    let before = snapshot(&s, &ids);
    let (mut full, outside) = take(&s, None, 6).unwrap();
    bits_equal(&full, &want);
    assert!(outside.is_empty());
    for (under, cap, rows, ancestors) in [
        (p, 5, &want[..5], &[][..]),
        (n, 4, &want[1..4], &[p][..]),
        (h, 4, &want[2..4], &[p, n][..]),
        (leaf, 4, &want[3..4], &[p, n, h][..]),
        (side, 2, &want[4..5], &[p][..]),
        (peer, 1, &want[5..], &[][..]),
    ] {
        let (actual, external) = take(&s, Some(under), cap).unwrap();
        bits_equal(&actual, rows);
        assert_eq!(external, ancestors);
    }
    assert_eq!(snapshot(&s, &ids), before);
    let held = full.clone();
    full.clear();
    let (again, _) = take(&s, None, 6).unwrap();
    bits_equal(&again, &want);
    s.node_mut(leaf).unwrap().set_name("renamed");
    s.reparent(leaf, Some(peer)).unwrap();
    let rev = s.revision();
    let (after, external) = take(&s, Some(peer), 2).unwrap();
    assert!(external.is_empty());
    assert_eq!(after.iter().map(|v| v.id).collect::<Vec<_>>(), [peer, leaf]);
    assert_eq!(after[1].parent, Some(peer));
    assert!(after[1].visible);
    assert_eq!(after[1].world, translation(1., 0.75, 1.));
    assert_eq!(s.revision(), rev);
    s.remove_subtree(leaf).unwrap();
    assert_eq!(take(&s, Some(leaf), 6), Err("MissingNode".into()));
    bits_equal(&held, &want);
    println!(
        "R99_HIERARCHY_CORE OWNED full=6 subtree=6 outside_ancestry_exact=true ordered=true signed_root=true no_mutation=true retained_after_reparent_delete=true"
    );
}

#[test]
fn r99_hierarchy_core_bounds_and_forward_world() {
    let (mut s, ids) = fixture();
    let want = expected(ids);
    let before = snapshot(&s, &ids);
    let foreign = Scene::new().add_root(plain("foreign", [0.; 3])).unwrap();
    for (under, cap, expected) in [
        (None, 0, "InvalidLimit"),
        (None, 16_385, "InvalidLimit"),
        (None, 5, "VisitLimitExceeded"),
        (Some(ids[3]), 3, "VisitLimitExceeded"),
        (Some(foreign), 6, "MissingNode"),
    ] {
        assert_eq!(take(&s, under, cap), Err(expected.into()));
        assert_eq!(snapshot(&s, &ids), before);
    }
    let (empty, ancestors) = take(&Scene::new(), None, 1).unwrap();
    assert!(empty.is_empty() && ancestors.is_empty());
    let p = s
        .add_root(node(
            "nonuniform",
            [4., 0., 0.],
            Quat::IDENTITY,
            [2., 3., 1.],
            true,
        ))
        .unwrap();
    let c = std::f32::consts::FRAC_1_SQRT_2;
    let q = Quat::new(
        (0.5 * std::f32::consts::FRAC_PI_4).cos(),
        0.,
        0.,
        (0.5 * std::f32::consts::FRAC_PI_4).sin(),
    );
    let n = s
        .add_child(p, node("turn", [2., 2., 0.], q, [1.; 3], true))
        .unwrap();
    let rev = s.revision();
    let (rows, ancestors) = take(&s, Some(n), 2).unwrap();
    assert_eq!(ancestors, [p]);
    assert_eq!(rows.len(), 1);
    let desired = [
        2. * c,
        3. * c,
        0.,
        0.,
        -2. * c,
        3. * c,
        0.,
        0.,
        0.,
        0.,
        1.,
        0.,
        8.,
        6.,
        0.,
        1.,
    ];
    for (a, b) in rows[0].world.elements.into_iter().zip(desired) {
        assert!((a - b).abs() <= 2e-5 * 3.0_f32.max(a.abs()).max(b.abs()));
    }
    assert_eq!(rows[0].world.elements, s.world_matrix(n).unwrap().elements);
    assert_eq!(s.revision(), rev);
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
    let rev = s.revision();
    assert!(s.world_matrix(child).is_err());
    assert_eq!(take(&s, None, 16_384), Err("InvalidWorld".into()));
    assert_eq!(take(&s, Some(child), 2), Err("InvalidWorld".into()));
    bits_equal(&take(&s, Some(ids[5]), 1).unwrap().0, &want[5..]);
    assert_eq!(SceneSnapshot::capture(&s).transforms.len(), 10);
    assert_eq!(s.revision(), rev);
    println!(
        "R99_HIERARCHY_CORE BOUNDS typed=7 empty=true finite_world_shear=true singular_forward=true isolated_invalid_world=true local_snapshot_retained=true"
    );
}

#[test]
fn r99_hierarchy_core_private_integrity_and_maximum() {
    let (mut s, ids) = fixture();
    let [p, n, h, leaf, side, peer] = ids;
    let want = expected(ids);
    let rev = s.revision();
    // Only internal corrupt-state fixtures, never reachable through safe parenting.
    assert_eq!(s.roots.pop(), Some(peer));
    assert_eq!(take(&s, None, 6), Err("InvalidHierarchy".into()));
    bits_equal(&take(&s, Some(p), 5).unwrap().0, &want[..5]);
    s.roots.push(peer);
    s.nodes.get_mut(&leaf).unwrap().assign_parent(Some(leaf));
    assert_eq!(take(&s, None, 6), Err("InvalidHierarchy".into()));
    assert_eq!(take(&s, Some(leaf), 6), Err("InvalidHierarchy".into()));
    s.nodes.get_mut(&leaf).unwrap().assign_parent(Some(h));
    s.nodes.get_mut(&p).unwrap().push_child(side);
    assert_eq!(take(&s, None, 7), Err("InvalidHierarchy".into()));
    s.nodes.get_mut(&p).unwrap().detach_child(side);
    s.nodes.get_mut(&p).unwrap().push_child(side);
    assert_eq!(s.node(p).unwrap().children(), &[n, side]);
    bits_equal(&take(&s, None, 6).unwrap().0, &want);
    assert_eq!(s.revision(), rev);
    const CAP: u32 = 16_384;
    let mut wide = Scene::new();
    let ids = (0..CAP)
        .map(|_| wide.add_root(plain("", [0.; 3])).unwrap())
        .collect::<Vec<_>>();
    let rev = wide.revision();
    let (rows, ancestors) = take(&wide, None, CAP).unwrap();
    assert!(ancestors.is_empty());
    assert_eq!(rows.iter().map(|v| v.id).collect::<Vec<_>>(), ids);
    assert!(
        rows.iter()
            .all(|v| v.parent.is_none() && v.visible && v.world == translation(0., 0., 0.))
    );
    assert_eq!(take(&wide, None, CAP - 1), Err("VisitLimitExceeded".into()));
    assert_eq!(wide.revision(), rev);
    let extra = wide.add_root(plain("extra", [0.; 3])).unwrap();
    let rev = wide.revision();
    assert_eq!(take(&wide, None, CAP), Err("VisitLimitExceeded".into()));
    assert_eq!(take(&wide, Some(extra), 1).unwrap().0[0].id, extra);
    assert_eq!(wide.revision(), rev);
    let mut deep = Scene::new();
    let root = deep
        .add_root(node("hidden", [0.; 3], Quat::IDENTITY, [1.; 3], false))
        .unwrap();
    let mut chain = vec![root];
    for _ in 1..128 {
        let parent = *chain.last().unwrap();
        chain.push(deep.add_child(parent, plain("", [1., 0., 0.])).unwrap());
    }
    let tail = *chain.last().unwrap();
    let rev = deep.revision();
    assert_eq!(
        take(&deep, Some(tail), 127),
        Err("VisitLimitExceeded".into())
    );
    let (rows, ancestors) = take(&deep, Some(tail), 128).unwrap();
    assert_eq!(ancestors, &chain[..127]);
    assert_eq!(rows.len(), 1);
    assert!(!rows[0].visible);
    assert_eq!(rows[0].world, translation(127., 0., 0.));
    assert_eq!(deep.revision(), rev);
    println!(
        "R99_HIERARCHY_CORE LIMIT private_denials=4 restored=true wide=16384 extra_denied=true sparse=true deep=128 hidden_ancestor_counted=true"
    );
}
