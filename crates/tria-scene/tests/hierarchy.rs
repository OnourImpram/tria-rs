//! Public API invariants for hierarchy edits and TRS conversion.

use tria_math::{Mat4, Quat, Vec3};
use tria_scene::{Node, Scene, SceneError, Transform};

fn near(a: Mat4, b: Mat4) {
    for (x, y) in a.elements.into_iter().zip(b.elements) {
        assert!((x - y).abs() < 2e-5, "{a:?} and {b:?}");
    }
}

#[test]
fn cross_scene_ids_and_cloned_nodes_cannot_import_links() {
    let mut a = Scene::new();
    let mut b = Scene::new();
    let root = a.add_root(Node::new("root")).unwrap();
    let child = a.add_child(root, Node::new("child")).unwrap();
    let copied = b.add_root(a.node(root).unwrap().clone()).unwrap();
    let other = b.add_root(a.node(child).unwrap().clone()).unwrap();
    assert_ne!(root, copied);
    assert!(b.node(copied).unwrap().children().is_empty());
    assert_eq!(b.node(other).unwrap().parent(), None);
    assert!(b.node(root).is_none());
    assert_eq!(
        b.add_child(root, Node::new("orphan")),
        Err(SceneError::MissingParent)
    );
    assert_eq!(
        b.reparent(copied, Some(child)),
        Err(SceneError::MissingParent)
    );
    assert_eq!(b.remove_subtree(root), Err(SceneError::MissingNode));
    assert_eq!(b.world_nodes().unwrap().len(), 2);
}

#[test]
fn moves_and_removes_in_order_and_preserves_visibility_inheritance() {
    let mut scene = Scene::new();
    let a = scene.add_root(Node::new("a")).unwrap();
    let b = scene.add_root(Node::new("b")).unwrap();
    let c = scene.add_child(a, Node::new("c")).unwrap();
    let d = scene.add_child(c, Node::new("d")).unwrap();
    let e = scene.add_child(a, Node::new("e")).unwrap();
    scene.node_mut(a).unwrap().set_visible(false);
    let before = scene.world_nodes().unwrap();
    assert_eq!(
        before.iter().map(|n| n.visible).collect::<Vec<_>>(),
        [false, false, false, false, true]
    );
    assert_eq!(scene.reparent(a, Some(d)), Err(SceneError::Cycle));
    assert_eq!(scene.reparent(c, Some(c)), Err(SceneError::Cycle));
    scene.reparent(c, Some(a)).unwrap();
    assert_eq!(before, scene.world_nodes().unwrap());
    scene.reparent(c, Some(b)).unwrap();
    assert_eq!(scene.node(a).unwrap().children(), &[e]);
    assert_eq!(scene.node(c).unwrap().parent(), Some(b));
    let moved = scene.world_nodes().unwrap();
    assert_eq!(
        moved.iter().map(|n| n.id).collect::<Vec<_>>(),
        [a, e, b, c, d]
    );
    assert_eq!(
        moved.iter().map(|n| n.visible).collect::<Vec<_>>(),
        [false, false, true, true, true]
    );
    scene.reparent(e, None).unwrap();
    assert_eq!(scene.roots(), &[a, b, e]);
    assert_eq!(scene.remove_subtree(b).unwrap(), [b, c, d]);
    assert_eq!(scene.roots(), &[a, e]);
    assert_eq!(scene.len(), 2);
    assert_ne!(scene.add_root(Node::new("new")).unwrap(), b);
    assert!(scene.node(d).is_none());
}

#[test]
fn preserves_world_across_rotated_parents_and_refuses_shear_atomically() {
    let mut scene = Scene::new();
    let a = scene.add_root(Node::new("a")).unwrap();
    let b = scene.add_root(Node::new("b")).unwrap();
    let c = scene.add_child(a, Node::new("c")).unwrap();
    let d = scene.add_child(c, Node::new("d")).unwrap();
    let q = Quat::from_axis_angle(Vec3::Y, 0.75).unwrap();
    *scene.node_mut(a).unwrap().transform_mut() = Transform::new(Vec3::Y, q, Vec3::ONE * 2.0);
    *scene.node_mut(b).unwrap().transform_mut() = Transform::new(-Vec3::X, q, Vec3::ONE * 3.0);
    scene
        .node_mut(c)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::Z);
    scene
        .node_mut(d)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::X);
    let expected = scene.world_matrix(d).unwrap();
    scene.reparent_preserving_world(c, Some(b)).unwrap();
    near(scene.world_matrix(d).unwrap(), expected);
    scene.reparent_preserving_world(c, None).unwrap();
    near(scene.world_matrix(d).unwrap(), expected);
    for scale in [Vec3::new(1.0, 2.0, 3.0), Vec3::ZERO] {
        *scene.node_mut(a).unwrap().transform_mut() =
            Transform::new(Vec3::ZERO, Quat::IDENTITY, scale);
        let before = scene.world_nodes().unwrap();
        assert_eq!(
            scene.reparent_preserving_world(c, Some(a)),
            Err(SceneError::InvalidTransform)
        );
        assert_eq!(scene.world_nodes().unwrap(), before);
    }
}

#[test]
fn iterative_evaluation_and_retirement_tolerate_deep_chains() {
    let mut scene = Scene::new();
    let root = scene.add_root(Node::new("root")).unwrap();
    let mut last = root;
    let mut child = Node::new("");
    child.transform_mut().set_translation(Vec3::X);
    for _ in 0..20_000 {
        last = scene.add_child(last, child.clone()).unwrap();
    }
    let world = scene.world_nodes().unwrap();
    assert_eq!(world.len(), 20_001);
    let matrix = scene.world_matrix(last).unwrap();
    assert_eq!(matrix, world.last().unwrap().world);
    assert_eq!(matrix.transform_point(Vec3::ZERO), Some(Vec3::X * 20_000.0));
    assert_eq!(scene.remove_subtree(root).unwrap().len(), 20_001);
    assert!(scene.is_empty());
}

#[test]
fn trs_decomposition_recovers_signed_scales_and_rejects_non_affine_inputs() {
    for scale in [
        Vec3::new(-2.0, 3.0, 4.0),
        Vec3::new(1.0, -2.0, 0.5),
        Vec3::new(4.0, 0.3, -2.0),
        Vec3::new(-1.0, 2.0, -3.0),
    ] {
        let transform = Transform::new(
            Vec3::ONE,
            Quat::from_axis_angle(Vec3::ONE, 2.73).unwrap(),
            scale,
        );
        let matrix = transform.matrix().unwrap();
        near(
            Transform::from_matrix(matrix).unwrap().matrix().unwrap(),
            matrix,
        );
    }
    let projection = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 50.0).unwrap();
    assert!(Transform::from_matrix(projection).is_none());
    assert!(Transform::from_matrix(Mat4::from_scale(Vec3::ZERO)).is_none());
    let mut shear = Mat4::IDENTITY;
    shear.elements[4] = 0.1;
    assert!(Transform::from_matrix(shear).is_none());
}

#[test]
fn overflow_and_nonfinite_translation_fail_snapshot_and_single_queries() {
    let mut scene = Scene::new();
    let parent = scene.add_root(Node::new("p")).unwrap();
    let child = scene.add_child(parent, Node::new("c")).unwrap();
    scene
        .node_mut(parent)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::ONE * f32::MAX);
    for t in [Vec3::X * 2.0, Vec3::Y * f32::NAN] {
        scene
            .node_mut(child)
            .unwrap()
            .transform_mut()
            .set_translation(t);
        assert_eq!(scene.world_matrix(child), Err(SceneError::InvalidTransform));
        assert_eq!(scene.world_nodes(), Err(SceneError::InvalidTransform));
    }
}
