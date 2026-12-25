//! R56 transaction: disjoint selection roots, exact rollback and independent world-pose controls.
mod r56_support;
use r56_support::{local_bits, near_matrix, node, shear, shear_dot, snapshot};
use tria_math::{Mat4, Quat, Vec3};
use tria_scene::{Node, NodeId, Scene};

fn reject(s: &mut Scene, roots: &[NodeId], parent: Option<NodeId>, expected: &str) {
    let before = snapshot(s);
    let result = s.reparent_many_preserving_world(roots, parent);
    assert_eq!(format!("{:?}", result.unwrap_err()), expected);
    assert_eq!(snapshot(s), before);
}

fn move_error(node: NodeId, kind: &str) -> String {
    format!("Move {{ node: {node:?}, error: {kind} }}")
}

fn dest_error(parent: NodeId, kind: &str) -> String {
    format!("Destination {{ parent: {parent:?}, error: {kind} }}")
}

fn near(a: Vec3, b: Vec3) {
    assert!(
        (a - b).length() < 2e-5 * b.length().max(1.0),
        "{a:?} != {b:?}"
    );
}

fn basis(m: Mat4, origin: Vec3, x: Vec3, y: Vec3, z: Vec3) {
    near(m.transform_point(Vec3::ZERO).unwrap(), origin);
    near(m.transform_vector(Vec3::X), x);
    near(m.transform_vector(Vec3::Y), y);
    near(m.transform_vector(Vec3::Z), z);
}

#[test]
fn shear_after_valid_selection_rejects_whole_batch_in_both_orders() {
    for rev in [false, true] {
        let mut f = shear();
        let d = shear_dot(&f.scene, f.bad);
        let worlds =
            [f.good, f.good_child, f.bad, f.bad_child].map(|id| f.scene.world_matrix(id).unwrap());
        let roots = if rev {
            [f.bad, f.good]
        } else {
            [f.good, f.bad]
        };
        reject(
            &mut f.scene,
            &roots,
            Some(f.parent),
            &move_error(f.bad, "InvalidTransform"),
        );
        for (id, world) in [f.good, f.good_child, f.bad, f.bad_child]
            .into_iter()
            .zip(worlds)
        {
            assert_eq!(f.scene.world_matrix(id).unwrap(), world);
        }
        assert_eq!(f.scene.node(f.parent).unwrap().children(), &[f.existing]);
        println!("R56_ATOMIC_SHEAR reverse={rev} dot={d:.6} rollback=exact");
    }
}

#[test]
fn batch_moves_disjoint_reflected_and_anisotropic_subtrees_without_reordering_noops() {
    for reverse in [false, true] {
        let mut s = Scene::new();
        let q = Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_2).unwrap();
        let p1 = s
            .add_root(node("source one", Vec3::X * 8., q, Vec3::ONE * 2.))
            .unwrap();
        let p2 = s
            .add_root(node(
                "source two",
                Vec3::new(-8., 2., 0.),
                Quat::IDENTITY,
                Vec3::new(1., 2., 1.),
            ))
            .unwrap();
        let d = s
            .add_root(node(
                "destination",
                Vec3::new(2., -3., 1.),
                q,
                Vec3::ONE * 2.,
            ))
            .unwrap();
        let a = s
            .add_child(
                p1,
                node("same", Vec3::Y, Quat::IDENTITY, Vec3::new(-1., 1., 2.)),
            )
            .unwrap();
        let tail1 = s.add_child(p1, Node::new("source sibling")).unwrap();
        let a1 = s
            .add_child(
                a,
                node("same", Vec3::new(0., 2., 1.), Quat::IDENTITY, Vec3::ONE),
            )
            .unwrap();
        let a2 = s
            .add_child(a1, node("grandchild", Vec3::X, Quat::IDENTITY, Vec3::ONE))
            .unwrap();
        let b = s
            .add_child(
                p2,
                node(
                    "same",
                    Vec3::new(2., 1., 1.),
                    Quat::IDENTITY,
                    Vec3::new(1., 1., 3.),
                ),
            )
            .unwrap();
        let tail2 = s.add_child(p2, Node::new("source sibling")).unwrap();
        let b1 = s
            .add_child(b, node("same", Vec3::Y, Quat::IDENTITY, Vec3::ONE))
            .unwrap();
        s.node_mut(b1).unwrap().set_visible(false);
        let e1 = s.add_child(d, Node::new("existing first")).unwrap();
        let noop = s
            .add_child(
                d,
                node(
                    "same parent",
                    Vec3::new(-0.0, 1., -2.),
                    Quat::new(1., -0.0, 0., 0.),
                    Vec3::new(-2., 0., 1.),
                ),
            )
            .unwrap();
        let e2 = s.add_child(d, Node::new("existing last")).unwrap();
        // Unrelated invalid authoring state is not a global veto.
        let unrelated = s
            .add_root(node(
                "unrelated invalid",
                Vec3::ZERO,
                Quat::new(0., 0., 0., 0.),
                Vec3::ONE,
            ))
            .unwrap();
        let root_order = s.roots().to_vec();
        let unchanged = [a1, a2, b1, noop, tail1, tail2, e1, e2, unrelated]
            .map(|id| local_bits(s.node(id).unwrap().transform()));
        let before = [a, a1, a2, b, b1].map(|id| s.world_matrix(id).unwrap());
        let oracle = |s: &Scene| {
            basis(
                s.world_matrix(a).unwrap(),
                Vec3::new(6., 0., 0.),
                Vec3::new(0., -2., 0.),
                Vec3::new(-2., 0., 0.),
                Vec3::new(0., 0., 4.),
            );
            near(
                s.world_matrix(a1)
                    .unwrap()
                    .transform_point(Vec3::ZERO)
                    .unwrap(),
                Vec3::new(2., 0., 4.),
            );
            near(
                s.world_matrix(a2)
                    .unwrap()
                    .transform_point(Vec3::ZERO)
                    .unwrap(),
                Vec3::new(2., -2., 4.),
            );
            basis(
                s.world_matrix(b).unwrap(),
                Vec3::new(-6., 4., 1.),
                Vec3::X,
                Vec3::Y * 2.,
                Vec3::Z * 3.,
            );
            near(
                s.world_matrix(b1)
                    .unwrap()
                    .transform_point(Vec3::ZERO)
                    .unwrap(),
                Vec3::new(-6., 6., 1.),
            );
        };
        oracle(&s);
        let order = if reverse { [a, noop, b] } else { [b, noop, a] };
        let tail = if reverse { [a, b] } else { [b, a] };
        let rev = s.revision();
        let len = s.len();
        s.reparent_many_preserving_world(&order, Some(d)).unwrap();
        assert_ne!(s.revision(), rev);
        assert_eq!(s.len(), len);
        assert_eq!(s.roots(), root_order);
        assert_eq!(s.node(p1).unwrap().children(), &[tail1]);
        assert_eq!(s.node(p2).unwrap().children(), &[tail2]);
        assert_eq!(
            s.node(d).unwrap().children(),
            &[e1, noop, e2, tail[0], tail[1]]
        );
        assert_eq!(s.node(a).unwrap().parent(), Some(d));
        assert_eq!(s.node(b).unwrap().parent(), Some(d));
        assert_eq!(s.node(a).unwrap().children(), &[a1]);
        assert_eq!(s.node(a1).unwrap().children(), &[a2]);
        assert_eq!(s.node(b).unwrap().children(), &[b1]);
        assert!(!s.node(b1).unwrap().is_visible());
        for (id, bits) in [a1, a2, b1, noop, tail1, tail2, e1, e2, unrelated]
            .into_iter()
            .zip(unchanged)
        {
            assert_eq!(local_bits(s.node(id).unwrap().transform()), bits);
        }
        for (id, m) in [a, a1, a2, b, b1].into_iter().zip(before) {
            near_matrix(s.world_matrix(id).unwrap(), m);
        }
        oracle(&s);
        let saved = snapshot(&s);
        s.reparent_many_preserving_world(&[noop, a, b], Some(d))
            .unwrap();
        assert_eq!(snapshot(&s), saved);
        // Promote both in explicit order; existing root order plus appended IDs.
        s.reparent_many_preserving_world(&tail, None).unwrap();
        let mut roots = root_order.clone();
        roots.extend(tail);
        assert_eq!(s.roots(), roots);
        assert_eq!(s.node(d).unwrap().children(), &[e1, noop, e2]);
        for (id, m) in [a, a1, a2, b, b1].into_iter().zip(before) {
            near_matrix(s.world_matrix(id).unwrap(), m);
        }
        oracle(&s);
        assert_eq!(local_bits(s.node(noop).unwrap().transform()), unchanged[3]);
        println!(
            "R56_BATCH_WORLD reverse={reverse} world_oracles=15 original_ids=true same_parent_exact=true promotion=true unrelated_invalid_unchanged=true"
        );
    }
}

#[test]
fn duplicate_nested_cycle_foreign_retired_and_invalid_transforms_are_atomic() {
    let mut f = shear();
    let parent = f.parent;
    let a = f.good;
    let child = f.good_child;
    let b = f.bad;
    let mut other = Scene::new();
    let foreign = other.add_root(Node::new("foreign")).unwrap();
    let retired = f.scene.add_root(Node::new("retire")).unwrap();
    f.scene.remove_subtree(retired).unwrap();
    let singular = f
        .scene
        .add_root(node(
            "singular",
            Vec3::ZERO,
            Quat::IDENTITY,
            Vec3::new(0., 1., 1.),
        ))
        .unwrap();
    let nonfinite = f
        .scene
        .add_root(node(
            "nonfinite",
            Vec3::new(f32::INFINITY, 0., 0.),
            Quat::IDENTITY,
            Vec3::ONE,
        ))
        .unwrap();
    let invalid_root = f
        .scene
        .add_root(node(
            "zero rotation",
            Vec3::ZERO,
            Quat::new(0., 0., 0., 0.),
            Vec3::ONE,
        ))
        .unwrap();
    let zero_root = f
        .scene
        .add_root(node(
            "singular root",
            Vec3::ZERO,
            Quat::IDENTITY,
            Vec3::ZERO,
        ))
        .unwrap();
    let descendant_root = f
        .scene
        .add_root(Node::new("late invalid descendant root"))
        .unwrap();
    let invalid_child = f
        .scene
        .add_child(
            descendant_root,
            node(
                "bad descendant",
                Vec3::ZERO,
                Quat::new(0., 0., 0., 0.),
                Vec3::ONE,
            ),
        )
        .unwrap();
    let overflow_root = f
        .scene
        .add_root(node(
            "overflow descendant root",
            Vec3::ZERO,
            Quat::IDENTITY,
            Vec3::ONE * 2.,
        ))
        .unwrap();
    let overflow_child = f
        .scene
        .add_child(
            overflow_root,
            node(
                "huge child",
                Vec3::ZERO,
                Quat::IDENTITY,
                Vec3::ONE * f32::MAX,
            ),
        )
        .unwrap();
    assert!(f.scene.world_matrix(invalid_child).is_err());
    assert!(f.scene.world_matrix(overflow_child).is_err());
    let cases = [
        (
            vec![a, a],
            Some(parent),
            format!("DuplicateSelection({a:?})"),
        ),
        (
            vec![a, child],
            Some(parent),
            format!("OverlappingSelection {{ ancestor: {a:?}, descendant: {child:?} }}"),
        ),
        (
            vec![child, a],
            Some(parent),
            format!("OverlappingSelection {{ ancestor: {a:?}, descendant: {child:?} }}"),
        ),
        (vec![a], Some(a), move_error(a, "Cycle")),
        (vec![b, a], Some(child), move_error(a, "Cycle")),
        (
            vec![a, foreign],
            Some(parent),
            move_error(foreign, "MissingNode"),
        ),
        (
            vec![a, retired],
            Some(parent),
            move_error(retired, "MissingNode"),
        ),
        (vec![a], Some(foreign), dest_error(foreign, "MissingParent")),
        (vec![a], Some(retired), dest_error(retired, "MissingParent")),
        (
            vec![a],
            Some(singular),
            dest_error(singular, "InvalidTransform"),
        ),
        (
            vec![a],
            Some(nonfinite),
            dest_error(nonfinite, "InvalidTransform"),
        ),
        (
            vec![a, invalid_root],
            Some(parent),
            move_error(invalid_root, "InvalidTransform"),
        ),
        (
            vec![a, zero_root],
            Some(parent),
            move_error(zero_root, "InvalidTransform"),
        ),
        (
            vec![a, descendant_root],
            Some(parent),
            move_error(descendant_root, "InvalidTransform"),
        ),
        (
            vec![a, overflow_root],
            Some(parent),
            move_error(overflow_root, "InvalidTransform"),
        ),
    ];
    for (r, p, e) in &cases {
        reject(&mut f.scene, r, *p, e);
    }
    assert_eq!(cases.len(), 15);
    // Both authored roots and destination are finite and the destination
    // inverse exists. Only the second requested LOCAL translation would
    // exceed represented f32 range; the first move must not commit.
    let huge_parent = f
        .scene
        .add_root(node(
            "huge destination",
            Vec3::X * f32::MAX,
            Quat::IDENTITY,
            Vec3::ONE,
        ))
        .unwrap();
    let huge_good = f
        .scene
        .add_root(node(
            "huge aligned",
            Vec3::X * f32::MAX,
            Quat::IDENTITY,
            Vec3::ONE,
        ))
        .unwrap();
    let huge_bad = f
        .scene
        .add_root(node(
            "huge opposite",
            -Vec3::X * f32::MAX,
            Quat::IDENTITY,
            Vec3::ONE,
        ))
        .unwrap();
    assert!(
        f.scene
            .world_matrix(huge_parent)
            .unwrap()
            .inverse()
            .is_some()
    );
    assert!(f.scene.world_matrix(huge_good).is_ok() && f.scene.world_matrix(huge_bad).is_ok());
    let delta = f64::from(f.scene.world_matrix(huge_bad).unwrap().elements[12])
        - f64::from(f.scene.world_matrix(huge_parent).unwrap().elements[12]);
    assert!(delta.abs() > f64::from(f32::MAX));
    reject(
        &mut f.scene,
        &[huge_good, huge_bad],
        Some(huge_parent),
        &move_error(huge_bad, "InvalidTransform"),
    );
    let singular_noop = f
        .scene
        .add_child(
            singular,
            node(
                "invalid no-op",
                Vec3::ZERO,
                Quat::new(0., 0., 0., 0.),
                Vec3::new(-0., 0., 1.),
            ),
        )
        .unwrap();
    let before = snapshot(&f.scene);
    f.scene
        .reparent_many_preserving_world(&[], Some(foreign))
        .unwrap();
    f.scene
        .reparent_many_preserving_world(&[singular_noop], Some(singular))
        .unwrap();
    assert_eq!(snapshot(&f.scene), before);
    println!("R56_BATCH_REJECT cases=16 exact_rollback=16 noop_empty_and_singular=2");
}

#[test]
fn batch_iterative_descendants_preserve_deep_world_pose() {
    let mut s = Scene::new();
    let a = s.add_root(Node::new("deep root")).unwrap();
    let b = s
        .add_root(node("destination", Vec3::X * 8., Quat::IDENTITY, Vec3::ONE))
        .unwrap();
    let c = s
        .add_root(node("other root", Vec3::Y, Quat::IDENTITY, Vec3::ONE))
        .unwrap();
    let mut last = a;
    let step = node("chain", Vec3::new(0.125, 0., 0.), Quat::IDENTITY, Vec3::ONE);
    for _ in 0..2048 {
        last = s.add_child(last, step.clone()).unwrap();
    }
    let world = s.world_matrix(last).unwrap();
    assert_eq!(world.transform_point(Vec3::ZERO), Some(Vec3::X * 256.));
    s.reparent_many_preserving_world(&[a, c], Some(b)).unwrap();
    assert_eq!(s.node(b).unwrap().children(), &[a, c]);
    assert_eq!(s.world_matrix(last).unwrap(), world);
    assert_eq!(
        s.world_matrix(c).unwrap().transform_point(Vec3::ZERO),
        Some(Vec3::Y)
    );
    println!("R56_BATCH_DEPTH descendants=2048 deepest_world_x=256 iterative=true");
}

#[test]
fn finite_but_materially_changed_root_or_descendant_pose_rejects_atomically() {
    use r56_support::precision_case;
    for child_amplification in [false, true] {
        for reverse in [false, true] {
            let mut f = precision_case(child_amplification);
            let old_root = f.scene.world_matrix(f.selected).unwrap();
            let old_child = f.descendant.map(|id| f.scene.world_matrix(id).unwrap());
            let old_first = f.scene.world_matrix(f.first).unwrap();
            if child_amplification {
                assert_eq!(old_child.unwrap().elements[12], 0.);
            } else {
                assert_eq!(old_root.elements[12], 1.);
            }
            let roots = if reverse {
                [f.selected, f.first]
            } else {
                [f.first, f.selected]
            };
            reject(
                &mut f.scene,
                &roots,
                Some(f.destination),
                &move_error(f.selected, "InvalidTransform"),
            );
            f.scene
                .reparent_many_preserving_world(&[f.first], Some(f.destination))
                .unwrap();
            near_matrix(f.scene.world_matrix(f.first).unwrap(), old_first);
            if !child_amplification {
                assert_eq!(f.scene.world_matrix(f.first).unwrap().elements[12], 8.);
            }
            assert_eq!(f.scene.world_matrix(f.selected).unwrap(), old_root);
            if let Some(id) = f.descendant {
                assert_eq!(f.scene.world_matrix(id).unwrap(), old_child.unwrap());
            }
            assert_eq!(f.scene.node(f.destination).unwrap().children(), &[f.first]);
            println!(
                "R56_BATCH_PRECISION child_amplification={child_amplification} reverse={reverse} rollback=exact representable_control=success"
            );
        }
    }
}
