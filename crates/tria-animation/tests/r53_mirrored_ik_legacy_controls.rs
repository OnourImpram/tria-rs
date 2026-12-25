//! Deliberately preserve the legacy result for unsupported parent/root scale
//! arrangements. These controls do not assert correct arbitrary affine IK.
use tria_animation::{AnimationError, apply_fabrik_to_scene, apply_two_bone_ik_to_scene};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, SceneError, Transform};
fn node(name: &str, transform: Transform) -> Node {
    let mut n = Node::new(name);
    *n.transform_mut() = transform;
    n
}
fn at(scene: &Scene, id: NodeId) -> Vec3 {
    scene
        .world_matrix(id)
        .unwrap()
        .transform_point(Vec3::ZERO)
        .unwrap()
}
#[test]
fn unsupported_mirrored_geometry_keeps_existing_path() {
    for (case, parent_scale, parent_turn, local_scale, offset) in [
        (
            "nonuniform_parent",
            Vec3::new(2., 1., 1.),
            0.,
            Vec3::new(1., -1., 1.),
            Vec3::X,
        ),
        (
            "singular_parent",
            Vec3::new(0., 1., 1.),
            0.,
            Vec3::new(1., -1., 1.),
            Vec3::Y,
        ),
        (
            "sheared_parent",
            Vec3::new(2., 1., 1.),
            0.5,
            Vec3::new(1., -1., 1.),
            Vec3::X,
        ),
        (
            "signed_zero_scale",
            Vec3::ONE,
            0.,
            Vec3::new(-1., 0., 1.),
            Vec3::X,
        ),
        (
            "collapsed_segment",
            Vec3::ONE,
            0.,
            Vec3::new(-1., 0., 1.),
            Vec3::Y,
        ),
    ] {
        let mut scene = Scene::new();
        let gl = Transform::new(Vec3::new(4., 1., -2.), Quat::IDENTITY, parent_scale);
        let g = scene.add_root(node("grandparent", gl)).unwrap();
        let pl = Transform::new(
            Vec3::ZERO,
            Quat::from_axis_angle(Vec3::Z, parent_turn).unwrap(),
            Vec3::ONE,
        );
        let p = scene.add_child(g, node("parent", pl)).unwrap();
        let bl = Transform::new(Vec3::ZERO, Quat::IDENTITY, local_scale);
        let b = scene.add_child(p, node("bone", bl)).unwrap();
        let el = Transform::new(offset, Quat::IDENTITY, Vec3::ONE);
        let e = scene.add_child(b, node("end", el)).unwrap();
        let start = at(&scene, b);
        let target = at(&scene, e);
        let solved = apply_fabrik_to_scene(&mut scene, &[b, e], target, 12, 1e-6).unwrap();
        assert!(solved.iter().all(|v| v.is_finite()));
        assert_eq!(at(&scene, b), start);
        assert_eq!(*scene.node(g).unwrap().transform(), gl);
        assert_eq!(*scene.node(p).unwrap().transform(), pl);
        assert_eq!(*scene.node(e).unwrap().transform(), el);
        let local = scene.node(b).unwrap().transform();
        assert_eq!(local.scale(), local_scale);
        assert_eq!(local.translation(), Vec3::ZERO);
        let q = local.rotation();
        let bits = [q.w, q.x, q.y, q.z].map(f32::to_bits);
        let endpoint = at(&scene, e);
        assert!(endpoint.is_finite());
        println!(
            "R53_MIRROR_LEGACY case={case} q={bits:?} endpoint={:?} solved={:?}",
            endpoint.to_array().map(f32::to_bits),
            solved[1].to_array().map(f32::to_bits)
        );
    }
}
#[test]
fn invalid_ik_targets_and_singular_unparented_inverse_keep_existing_errors() {
    let mut scene = Scene::new();
    let root = scene.add_root(Node::new("root")).unwrap();
    let target = scene.add_root(Node::new("retired")).unwrap();
    scene.remove_subtree(target).unwrap();
    let root_local = *scene.node(root).unwrap().transform();
    let revision = scene.revision();
    assert_eq!(
        apply_fabrik_to_scene(&mut scene, &[root], Vec3::Y, 12, 1e-6),
        Err(AnimationError::InvalidSkin)
    );
    assert_eq!(
        apply_fabrik_to_scene(&mut scene, &[root, target], Vec3::Y, 12, 1e-6),
        Err(AnimationError::MissingTarget(target))
    );
    assert_eq!(
        apply_two_bone_ik_to_scene(&mut scene, root, target, target, Vec3::Y, Vec3::Z),
        Err(AnimationError::MissingTarget(target))
    );
    assert_eq!(scene.revision(), revision);
    assert_eq!(*scene.node(root).unwrap().transform(), root_local);
    let singular = scene
        .add_root(node(
            "singular",
            Transform::new(Vec3::X, Quat::IDENTITY, Vec3::new(0., 1., 1.)),
        ))
        .unwrap();
    let end = scene
        .add_child(
            singular,
            node("end", Transform::new(Vec3::Y, Quat::IDENTITY, Vec3::ONE)),
        )
        .unwrap();
    let old_end = *scene.node(end).unwrap().transform();
    let rev = scene.revision();
    assert_eq!(
        apply_fabrik_to_scene(&mut scene, &[root, end], Vec3::Y, 12, 1e-6),
        Err(AnimationError::SingularTransform)
    );
    assert_eq!(scene.revision(), rev);
    assert_eq!(*scene.node(end).unwrap().transform(), old_end);
    let invalid = scene
        .add_root(node(
            "invalid",
            Transform::new(Vec3::ZERO, Quat::new(0., 0., 0., 0.), Vec3::ONE),
        ))
        .unwrap();
    let rev = scene.revision();
    assert_eq!(
        apply_fabrik_to_scene(&mut scene, &[root, end], Vec3::Y, 12, 1e-6),
        Err(AnimationError::Scene(SceneError::InvalidTransform))
    );
    assert_eq!(scene.revision(), rev);
    assert!(scene.node(invalid).is_some());
    println!("R53_MIRROR_LEGACY_ERRORS matched=5 early_unchanged=true");
}
