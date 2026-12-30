//! R98 desired checked world-space edit. One missing API site for the old baseline.
use super::Scene;
use super::r98_world_matrix_controls::{
    fixture, local_bits, node, plain, scale, snapshot, translation,
};
use crate::NodeId;
use tria_math::{Mat4, Quat};

fn edit(s: &mut Scene, n: NodeId, world: Mat4, cap: u32) -> bool {
    s.set_world_matrix_checked(n, world, cap).is_ok()
}

#[test]
fn r98_world_matrix_core_atomic_identity_and_represented_shear() {
    let (mut s, ids) = fixture();
    let [parent, target, hidden, peer, unrelated] = ids;
    let before = snapshot(&s, &ids);
    let rev = s.revision();
    assert!(edit(&mut s, target, translation(2., 0., 0.), 3));
    assert_eq!(s.revision().edits, rev.edits + 1);
    assert_eq!(s.world_matrix(target).unwrap(), translation(2., 0., 0.));
    assert_eq!(s.world_matrix(hidden).unwrap(), translation(2., 2., 0.));
    assert_eq!(s.node(parent).unwrap().children(), &[target, peer]);
    let after = snapshot(&s, &ids);
    assert_eq!(after.roots, before.roots);
    assert_eq!(after.rows[0], before.rows[0]);
    assert_eq!(after.rows[2].local, before.rows[2].local);
    assert_eq!(after.rows[3..], before.rows[3..]);
    assert_eq!(s.node(target).unwrap().parent(), Some(parent));
    assert!(!s.node(hidden).unwrap().is_visible());
    assert!(s.node(unrelated).is_some());
    assert!(edit(&mut s, target, translation(2., 0., 0.), 3));
    assert_eq!(snapshot(&s, &ids), after);

    // Root direct composition and bitwise no-op must preserve authored
    // equivalent quaternion/signs, including -0 and two negative scales.
    let root = s
        .add_root(node(
            "signed",
            [-0., 0., -0.],
            Quat::new(-1., 0., 0., 0.),
            [-2., -3., 4.],
            true,
        ))
        .unwrap();
    let world = s.world_matrix(root).unwrap();
    assert_eq!(world.elements[12].to_bits(), (-0.0_f32).to_bits());
    let signed = snapshot(&s, &[root]);
    assert!(edit(&mut s, root, world, 1));
    assert_eq!(snapshot(&s, &[root]), signed);
    assert!(edit(&mut s, root, scale(-2., 3., 4.), 1));
    assert_eq!(s.world_matrix(root).unwrap(), scale(-2., 3., 4.));

    // A world matrix with nonorthogonal columns can be valid *locally*
    // under a nonuniform parent. Independently authored 45-degree rotation.
    let p = s
        .add_root(node(
            "nonuniform",
            [4., 0., 0.],
            Quat::IDENTITY,
            [2., 3., 1.],
            true,
        ))
        .unwrap();
    let n = s.add_child(p, plain("turn", [0.; 3])).unwrap();
    let c = std::f32::consts::FRAC_1_SQRT_2;
    let desired = Mat4::from_cols([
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
    ]);
    assert!(
        (desired.elements[0] * desired.elements[4] + desired.elements[1] * desired.elements[5])
            .abs()
            > 2.
    );
    assert!(edit(&mut s, n, desired, 2));
    let actual = s.world_matrix(n).unwrap();
    for (a, b) in actual.elements.into_iter().zip(desired.elements) {
        assert!((a - b).abs() <= 2e-5 * 3.0_f32.max(a.abs()).max(b.abs()));
    }
    assert_eq!(
        s.node(n).unwrap().transform().translation().to_array(),
        [2., 2., 0.]
    );
    println!(
        "R98_WORLD_CORE ATOMIC revision_once=true no_op_bits=true root_reflection=true inherited_world_shear=true hidden_local=true unrelated_unchanged=true"
    );
}

#[test]
fn r98_world_matrix_core_denials_before_mutation() {
    let (mut s, ids) = fixture();
    let target = ids[1];
    let mut foreign = Scene::new();
    let foreign_id = foreign.add_root(plain("foreign", [0.; 3])).unwrap();
    let retired = s.add_root(plain("retired", [0.; 3])).unwrap();
    s.remove_subtree(retired).unwrap();
    let mut projective = Mat4::IDENTITY;
    projective.elements[3] = 1.;
    let mut nonfinite = Mat4::IDENTITY;
    nonfinite.elements[12] = f32::NAN;
    let mut shear = Mat4::IDENTITY;
    shear.elements[4] = 1.;
    let old = snapshot(&s, &ids);
    let no_op = s.world_matrix(target).unwrap();
    for (id, m, cap) in [
        (target, translation(2., 0., 0.), 0),
        (target, translation(2., 0., 0.), 16_385),
        (target, translation(2., 0., 0.), 2),
        (target, no_op, 2),
        (foreign_id, Mat4::IDENTITY, 3),
        (retired, Mat4::IDENTITY, 3),
        (target, projective, 3),
        (target, nonfinite, 3),
        (target, scale(0., 1., 1.), 3),
        (target, shear, 3),
    ] {
        assert!(!edit(&mut s, id, m, cap));
        assert_eq!(snapshot(&s, &ids), old);
    }

    let singular = s
        .add_root(node(
            "singular",
            [0.; 3],
            Quat::IDENTITY,
            [0., 1., 1.],
            true,
        ))
        .unwrap();
    let child = s.add_child(singular, plain("child", [1., 0., 0.])).unwrap();
    let before = snapshot(&s, &[singular, child]);
    let same = s.world_matrix(child).unwrap();
    assert!(!edit(&mut s, child, Mat4::IDENTITY, 2));
    assert_eq!(snapshot(&s, &[singular, child]), before);
    assert!(!edit(&mut s, child, same, 2));
    assert_eq!(snapshot(&s, &[singular, child]), before);

    // The huge finite parent inverse loses an intended world x=1 during
    // represented f32 cancellation, reconstructs x=0, outside 2e-5 floor.
    let far = s.add_root(plain("far", [1e20, 0., 0.])).unwrap();
    let near = s.add_child(far, plain("near", [0.; 3])).unwrap();
    let desired = translation(1., 0., 0.);
    let parent = s.world_matrix(far).unwrap();
    let local = parent.inverse().unwrap().mul_mat4(desired);
    assert_eq!(parent.mul_mat4(local).elements[12], 0.);
    let before = snapshot(&s, &[far, near]);
    assert!(!edit(&mut s, near, desired, 2));
    assert_eq!(snapshot(&s, &[far, near]), before);

    let root = s.add_root(plain("root", [0.; 3])).unwrap();
    let overflow = s
        .add_child(
            root,
            node(
                "hidden-huge",
                [0.; 3],
                Quat::IDENTITY,
                [f32::MAX / 4., 1., 1.],
                false,
            ),
        )
        .unwrap();
    let before = snapshot(&s, &[root, overflow]);
    assert!(before.rows[1].world.is_some());
    assert!(!edit(&mut s, root, scale(8., 1., 1.), 2));
    assert_eq!(snapshot(&s, &[root, overflow]), before);
    // Existing old invalid subtree is not silently repaired by this authoring edit.
    s.node_mut(root)
        .unwrap()
        .transform_mut()
        .set_scale(tria_math::Vec3::new(8., 1., 1.));
    let invalid = snapshot(&s, &[root, overflow]);
    assert!(invalid.rows[1].world.is_none());
    assert!(!edit(&mut s, root, Mat4::IDENTITY, 2));
    assert_eq!(snapshot(&s, &[root, overflow]), invalid);
    assert_eq!(
        local_bits(s.node(root).unwrap().transform()),
        invalid.rows[0].local
    );
    println!(
        "R98_WORLD_CORE DENIAL typed=15 atomic=true cap_before_edit=true cancellation=true singular_no_op_denied=true old_and_new_descendants_checked=true"
    );
}

#[test]
fn r98_world_matrix_core_exact_visit_cap() {
    let mut s = Scene::new();
    let parent = s.add_root(plain("parent", [0.; 3])).unwrap();
    let selected = s.add_child(parent, plain("selected", [0.; 3])).unwrap();
    // Exact 16384 = one external ancestor + selected + 16382 descendants.
    let mut tail = selected;
    for _ in 0..16_382 {
        tail = s.add_child(tail, plain("descendant", [0.; 3])).unwrap();
    }
    // Unrelated sibling and forest are not charged or scanned for this edit.
    let peer = s.add_child(parent, plain("peer", [7., 0., 0.])).unwrap();
    for _ in 0..4 {
        s.add_root(plain("unrelated", [0.; 3])).unwrap();
    }
    let rev = s.revision();
    assert!(!edit(&mut s, selected, translation(1., 0., 0.), 16_383));
    assert_eq!(s.revision(), rev);
    assert!(edit(&mut s, selected, translation(1., 0., 0.), 16_384));
    assert_eq!(s.revision().edits, rev.edits + 1);
    assert_eq!(s.world_matrix(tail).unwrap(), translation(1., 0., 0.));
    assert_eq!(s.world_matrix(peer).unwrap(), translation(7., 0., 0.));
    let stable = s.revision();
    assert!(edit(&mut s, selected, translation(1., 0., 0.), 16_384));
    assert_eq!(s.revision(), stable);
    let extra = s.add_child(selected, plain("overflow", [0.; 3])).unwrap();
    let rev = s.revision();
    assert!(!edit(&mut s, selected, translation(1., 0., 0.), 16_384));
    assert_eq!(s.revision(), rev);
    assert_eq!(s.world_matrix(extra).unwrap(), translation(1., 0., 0.));
    // Wide exact boundary, including one ancestor, not merely a deep chain.
    let mut wide = Scene::new();
    let p = wide.add_root(plain("p", [0.; 3])).unwrap();
    let n = wide.add_child(p, plain("n", [0.; 3])).unwrap();
    for _ in 0..16_382 {
        wide.add_child(n, plain("wide", [0.; 3])).unwrap();
    }
    assert!(edit(&mut wide, n, translation(1., 0., 0.), 16_384));
    let rev = wide.revision();
    assert!(!edit(&mut wide, n, translation(1., 0., 0.), 16_383));
    assert_eq!(wide.revision(), rev);
    println!(
        "R98_WORLD_CORE CAP visited=16384 deep=true wide=true extra_denied=true no_op_validates=true siblings_outside=true"
    );
}
