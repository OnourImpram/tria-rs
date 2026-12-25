//! Additive checked world-space bridge: representability and transactionality.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, BridgeSyncError, PhysicsBridge, PhysicsWorld, RigidBody};
use tria_scene::{Node, NodeId, Scene, Transform};

fn add(scene: &mut Scene, parent: Option<NodeId>, name: &str, transform: Transform) -> NodeId {
    let mut node = Node::new(name);
    *node.transform_mut() = transform;
    match parent {
        Some(parent) => scene.add_child(parent, node).unwrap(),
        None => scene.add_root(node).unwrap(),
    }
}

fn local(scene: &Scene, node: NodeId) -> Transform {
    *scene.node(node).unwrap().transform()
}

fn rendered_pose(scene: &Scene, node: NodeId) -> Transform {
    Transform::from_matrix(scene.world_matrix(node).unwrap()).unwrap()
}

fn close_rotation(a: Quat, b: Quat) {
    for axis in [Vec3::X, Vec3::Y, Vec3::Z] {
        assert!(
            a.rotate_vec3(axis)
                .unwrap()
                .distance(b.rotate_vec3(axis).unwrap())
                < 2e-5,
            "actual {a:?}, desired {b:?}"
        );
    }
}

fn assert_world_pose(scene: &Scene, node: NodeId, body: &RigidBody) {
    let rendered = rendered_pose(scene, node);
    assert!(
        rendered.translation().distance(body.position) < 1e-5,
        "rendered {:?}, physics {:?}",
        rendered.translation(),
        body.position
    );
    close_rotation(rendered.rotation(), body.rotation);
}

fn body(world: &mut PhysicsWorld, at: Vec3, rotation: Quat) -> BodyId {
    let mut value = RigidBody::dynamic_sphere(at, 0.5, 1.);
    value.rotation = rotation;
    world.add_body(value)
}

#[test]
fn legacy_local_bridge_behavior_is_unchanged_for_nested_nodes() {
    let mut scene = Scene::new();
    let parent = add(
        &mut scene,
        None,
        "parent",
        Transform::new(
            Vec3::X * 10.,
            Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_2).unwrap(),
            Vec3::splat(2.),
        ),
    );
    let child = add(
        &mut scene,
        Some(parent),
        "child",
        Transform::new(Vec3::X, Quat::IDENTITY, Vec3::splat(1.5)),
    );
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = body(&mut world, Vec3::ZERO, Quat::IDENTITY);
    let mut bridge = PhysicsBridge::new();
    bridge.bind(id, child);

    assert_eq!(bridge.sync_from_scene(&scene, &mut world), 1);
    assert_eq!(world.body(id).unwrap().position, Vec3::X);
    assert_eq!(world.body(id).unwrap().rotation, Quat::IDENTITY);
    world.body_mut(id).unwrap().position = Vec3::new(12., 4., 0.);
    assert_eq!(bridge.sync_to_scene(&world, &mut scene), 1);
    assert_eq!(
        local(&scene, child).translation(),
        world.body(id).unwrap().position
    );
    assert_eq!(local(&scene, child).scale(), Vec3::splat(1.5));
    // Legacy callers opted into local copying. World-aware methods are
    // additive and must not silently reinterpret these existing calls.
    assert!(
        rendered_pose(&scene, child)
            .translation()
            .distance(world.body(id).unwrap().position)
            > 1.
    );
}

#[test]
fn checked_root_and_empty_bridge_noop_preserve_revision_and_sleep() {
    let mut scene = Scene::new();
    let node = add(
        &mut scene,
        None,
        "root",
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(2., 3., 4.)),
    );
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = body(&mut world, Vec3::new(2., 3., 4.), Quat::IDENTITY);
    let mut bridge = PhysicsBridge::new();
    let revision = scene.revision();
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(0));
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
    assert_eq!(scene.revision(), revision);

    bridge.bind(id, node);
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(1));
    assert_eq!(
        local(&scene, node).translation(),
        world.body(id).unwrap().position
    );
    assert_eq!(local(&scene, node).rotation(), Quat::IDENTITY);
    assert_eq!(local(&scene, node).scale(), Vec3::new(2., 3., 4.));
    let revision = scene.revision();
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(0));
    assert_eq!(scene.revision(), revision);
    let value = world.body_mut(id).unwrap();
    value.is_sleeping = true;
    value.sleep_timer = 0.5;
    let before = *value;
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
    assert_eq!(world.body(id), Some(&before));
    // A quaternion sign change denotes the same orientation, not a
    // scene edit or reason to wake the body.
    world.body_mut(id).unwrap().rotation = Quat::new(-1., 0., 0., 0.);
    let before = *world.body(id).unwrap();
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(0));
    assert_eq!(scene.revision(), revision);
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
    assert_eq!(world.body(id), Some(&before));
}

#[test]
fn checked_nested_pull_and_push_use_world_pose_preserve_scale_and_wake_on_change() {
    let mut scene = Scene::new();
    let parent = add(
        &mut scene,
        None,
        "parent",
        Transform::new(
            Vec3::X * 10.,
            Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_2).unwrap(),
            Vec3::splat(2.),
        ),
    );
    let scale = Vec3::new(1.5, 2., 0.5);
    let child = add(
        &mut scene,
        Some(parent),
        "child",
        Transform::new(Vec3::X, Quat::from_axis_angle(Vec3::X, 0.2).unwrap(), scale),
    );
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = body(&mut world, Vec3::ZERO, Quat::IDENTITY);
    let value = world.body_mut(id).unwrap();
    value.is_sleeping = true;
    value.sleep_timer = 0.5;
    value.velocity = Vec3::X;
    value.angular_velocity = Vec3::Z;
    value.force = Vec3::Y;
    value.torque = Vec3::X * 2.;
    let mut bridge = PhysicsBridge::new();
    bridge.bind(id, child);

    let revision = scene.revision();
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(1));
    let pulled = world.body(id).unwrap();
    assert_world_pose(&scene, child, pulled);
    assert!(pulled.position.distance(Vec3::new(10., 2., 0.)) < 1e-5);
    assert!(!pulled.is_sleeping);
    assert_eq!(pulled.sleep_timer, 0.);
    assert_eq!(pulled.velocity, Vec3::X);
    assert_eq!(pulled.angular_velocity, Vec3::Z);
    assert_eq!(pulled.force, Vec3::Y);
    assert_eq!(pulled.torque, Vec3::X * 2.);
    assert_eq!(scene.revision(), revision);

    let value = world.body_mut(id).unwrap();
    value.is_sleeping = true;
    value.sleep_timer = 0.6;
    let before = *value;
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
    assert_eq!(world.body(id), Some(&before));

    let desired = world.body_mut(id).unwrap();
    desired.position = Vec3::new(12., 4., 0.);
    desired.rotation = Quat::from_axis_angle(Vec3::Y, 0.4).unwrap();
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(1));
    assert_world_pose(&scene, child, world.body(id).unwrap());
    assert_eq!(local(&scene, child).scale(), scale);
    let revision = scene.revision();
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(0));
    assert_eq!(scene.revision(), revision);
}

#[test]
fn checked_bound_ancestor_and_descendant_order_and_reparent_are_current() {
    for reverse in [false, true] {
        let mut scene = Scene::new();
        let parent = add(
            &mut scene,
            None,
            "parent",
            Transform::new(Vec3::X, Quat::IDENTITY, Vec3::splat(2.)),
        );
        let middle = add(
            &mut scene,
            Some(parent),
            "unbound middle",
            Transform::new(
                Vec3::Y,
                Quat::from_axis_angle(Vec3::X, 0.3).unwrap(),
                Vec3::splat(0.5),
            ),
        );
        let child_scale = Vec3::new(1.5, 2., 0.5);
        let child = add(
            &mut scene,
            Some(middle),
            "child",
            Transform::new(Vec3::Z, Quat::IDENTITY, child_scale),
        );
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let (parent_body, child_body) = if reverse {
            let c = body(
                &mut world,
                Vec3::new(8., 4., 0.),
                Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap(),
            );
            (
                body(
                    &mut world,
                    Vec3::new(5., 2., 0.),
                    Quat::from_axis_angle(Vec3::Z, 0.7).unwrap(),
                ),
                c,
            )
        } else {
            (
                body(
                    &mut world,
                    Vec3::new(5., 2., 0.),
                    Quat::from_axis_angle(Vec3::Z, 0.7).unwrap(),
                ),
                body(
                    &mut world,
                    Vec3::new(8., 4., 0.),
                    Quat::from_axis_angle(Vec3::new(1., 2., 3.), 0.73).unwrap(),
                ),
            )
        };
        let mut bridge = PhysicsBridge::new();
        bridge.bind(child_body, child);
        bridge.bind(parent_body, parent);
        let middle_before = local(&scene, middle);
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(2));
        assert_world_pose(&scene, parent, world.body(parent_body).unwrap());
        assert_world_pose(&scene, child, world.body(child_body).unwrap());
        assert_eq!(local(&scene, middle), middle_before);
        assert_eq!(local(&scene, child).scale(), child_scale);
        let revision = scene.revision();
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(0));
        assert_eq!(scene.revision(), revision);

        let alternate = add(
            &mut scene,
            None,
            "alternate",
            Transform::new(
                Vec3::new(-5., 3., 1.),
                Quat::from_axis_angle(Vec3::Y, 0.4).unwrap(),
                Vec3::splat(3.),
            ),
        );
        scene.reparent(child, Some(alternate)).unwrap();
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(1));
        assert_world_pose(&scene, child, world.body(child_body).unwrap());
        assert_world_pose(&scene, parent, world.body(parent_body).unwrap());
        assert_eq!(local(&scene, child).scale(), child_scale);
        assert_eq!(scene.node(child).unwrap().parent(), Some(alternate));
    }
}

#[test]
fn aligned_nonuniform_scale_accepts_representable_world_orientation() {
    let mut scene = Scene::new();
    let parent_rotation = Quat::from_axis_angle(Vec3::Z, 0.7).unwrap();
    let parent = add(
        &mut scene,
        None,
        "parent",
        Transform::new(Vec3::X * 10., parent_rotation, Vec3::new(2., 3., 4.)),
    );
    let scale = Vec3::new(1.5, 2., 0.5);
    let child = add(
        &mut scene,
        Some(parent),
        "child",
        Transform::new(Vec3::ZERO, Quat::IDENTITY, scale),
    );
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let desired =
        parent_rotation * Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_2).unwrap();
    let id = body(&mut world, Vec3::new(12., 4., 0.), desired);
    let mut bridge = PhysicsBridge::new();
    bridge.bind(id, child);
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(1));
    assert_world_pose(&scene, child, world.body(id).unwrap());
    assert_eq!(local(&scene, child).scale(), scale);
    // Pull actual representable coordinates back; the next pull is a no-op.
    assert!(bridge.sync_from_scene_world(&scene, &mut world).is_ok());
    assert_world_pose(&scene, child, world.body(id).unwrap());
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
}

fn valid_binding(
    scene: &mut Scene,
    world: &mut PhysicsWorld,
    bridge: &mut PhysicsBridge,
) -> NodeId {
    let root = add(scene, None, "valid earlier root", Transform::IDENTITY);
    let id = body(world, Vec3::new(7., 1., 0.), Quat::IDENTITY);
    let state = world.body_mut(id).unwrap();
    state.is_sleeping = true;
    state.sleep_timer = 0.5;
    bridge.bind(id, root);
    root
}

#[test]
fn impossible_nonuniform_world_rotation_does_not_commit_earlier_binding() {
    let mut scene = Scene::new();
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut bridge = PhysicsBridge::new();
    let valid = valid_binding(&mut scene, &mut world, &mut bridge);
    let parent = add(
        &mut scene,
        None,
        "scaled parent",
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(2., 3., 4.)),
    );
    let child = add(&mut scene, Some(parent), "child", Transform::IDENTITY);
    let id = body(
        &mut world,
        Vec3::X,
        Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap(),
    );
    bridge.bind(id, child);

    let revision = scene.revision();
    let before = world.bodies().to_vec();
    assert_eq!(
        bridge.sync_to_scene_world(&world, &mut scene),
        Err(BridgeSyncError::UnrepresentableWorldPose(child))
    );
    assert_eq!(local(&scene, valid), Transform::IDENTITY);
    assert_eq!(local(&scene, child), Transform::IDENTITY);
    assert_eq!(scene.revision(), revision);
    assert_eq!(world.bodies(), before);
}

#[test]
fn invalid_ancestor_and_shear_fail_atomically_in_both_directions() {
    let invalid_transforms = [
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(1., 0., 1.)),
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(-1., 1., 1.)),
        // Even-numbered reflections may decompose to a proper rotation;
        // authored negative scales are still explicitly outside this API.
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(-1., -1., 1.)),
        Transform::new(Vec3::ZERO, Quat::new(0., 0., 0., 0.), Vec3::ONE),
        Transform::new(Vec3::new(f32::NAN, 0., 0.), Quat::IDENTITY, Vec3::ONE),
    ];
    for invalid in invalid_transforms {
        let mut scene = Scene::new();
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mut bridge = PhysicsBridge::new();
        let valid = valid_binding(&mut scene, &mut world, &mut bridge);
        let parent = add(&mut scene, None, "invalid parent", invalid);
        let child = add(&mut scene, Some(parent), "child", Transform::IDENTITY);
        bridge.bind(body(&mut world, Vec3::X, Quat::IDENTITY), child);
        let revision = scene.revision();
        let before = world.bodies().to_vec();
        let error = Err(BridgeSyncError::InvalidSceneTransform(parent));
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), error);
        assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), error);
        assert_eq!(local(&scene, valid), Transform::IDENTITY);
        assert_eq!(local(&scene, child), Transform::IDENTITY);
        assert_eq!(scene.revision(), revision);
        assert_eq!(world.bodies(), before);
    }

    let mut scene = Scene::new();
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut bridge = PhysicsBridge::new();
    let valid = valid_binding(&mut scene, &mut world, &mut bridge);
    let parent = add(
        &mut scene,
        None,
        "nonuniform parent",
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(2., 1., 1.)),
    );
    let shear = add(
        &mut scene,
        Some(parent),
        "sheared intermediate",
        Transform::new(
            Vec3::ZERO,
            Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap(),
            Vec3::ONE,
        ),
    );
    let child = add(&mut scene, Some(shear), "child", Transform::IDENTITY);
    bridge.bind(body(&mut world, Vec3::X, Quat::IDENTITY), child);
    let revision = scene.revision();
    let before = world.bodies().to_vec();
    let error = Err(BridgeSyncError::UnrepresentableWorldPose(shear));
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), error);
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), error);
    assert_eq!(local(&scene, valid), Transform::IDENTITY);
    assert_eq!(scene.revision(), revision);
    assert_eq!(world.bodies(), before);
}

#[test]
fn stale_body_or_node_binding_leaves_all_valid_bindings_untouched() {
    for stale_body in [false, true] {
        let mut scene = Scene::new();
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mut bridge = PhysicsBridge::new();
        let valid = valid_binding(&mut scene, &mut world, &mut bridge);
        let node = add(&mut scene, None, "stale", Transform::IDENTITY);
        let error = if stale_body {
            let id = BodyId(usize::MAX);
            bridge.bind(id, node);
            BridgeSyncError::MissingBody(id)
        } else {
            bridge.bind(body(&mut world, Vec3::X, Quat::IDENTITY), node);
            scene.remove_subtree(node).unwrap();
            BridgeSyncError::MissingNode(node)
        };
        let revision = scene.revision();
        let before = world.bodies().to_vec();
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Err(error));
        assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Err(error));
        assert_eq!(scene.revision(), revision);
        assert_eq!(local(&scene, valid), Transform::IDENTITY);
        assert_eq!(world.bodies(), before);
    }
}

#[test]
fn invalid_body_pose_and_distant_inverse_cancellation_do_not_edit_scene() {
    for bad_rotation in [false, true] {
        let mut scene = Scene::new();
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let mut bridge = PhysicsBridge::new();
        let valid = valid_binding(&mut scene, &mut world, &mut bridge);
        let node = add(&mut scene, None, "invalid body", Transform::IDENTITY);
        let id = if bad_rotation {
            body(&mut world, Vec3::ZERO, Quat::new(0., 0., 0., 0.))
        } else {
            body(&mut world, Vec3::new(f32::NAN, 0., 0.), Quat::IDENTITY)
        };
        bridge.bind(id, node);
        let revision = scene.revision();
        assert_eq!(
            bridge.sync_to_scene_world(&world, &mut scene),
            Err(BridgeSyncError::InvalidBodyPose(id))
        );
        assert_eq!(scene.revision(), revision);
        assert_eq!(local(&scene, valid), Transform::IDENTITY);
    }

    let mut scene = Scene::new();
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut bridge = PhysicsBridge::new();
    let valid = valid_binding(&mut scene, &mut world, &mut bridge);
    let parent = add(
        &mut scene,
        None,
        "distant",
        Transform::new(
            Vec3::new(1e8, 1e8, 0.),
            Quat::from_axis_angle(Vec3::Z, 0.7).unwrap(),
            Vec3::splat(2.),
        ),
    );
    let child = add(&mut scene, Some(parent), "child", Transform::IDENTITY);
    bridge.bind(
        body(&mut world, Vec3::new(1., 2., 0.), Quat::IDENTITY),
        child,
    );
    let revision = scene.revision();
    assert_eq!(
        bridge.sync_to_scene_world(&world, &mut scene),
        Err(BridgeSyncError::UnrepresentableWorldPose(child))
    );
    assert_eq!(scene.revision(), revision);
    assert_eq!(local(&scene, valid), Transform::IDENTITY);
    assert_eq!(local(&scene, child), Transform::IDENTITY);
}

#[test]
fn unrelated_invalid_scene_branch_is_ignored_and_deep_path_is_iterative() {
    let mut scene = Scene::new();
    let unrelated = add(
        &mut scene,
        None,
        "unrelated singular",
        Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::ZERO),
    );
    let mut parent = add(&mut scene, None, "root", Transform::IDENTITY);
    for _ in 0..128 {
        parent = add(
            &mut scene,
            Some(parent),
            "ancestor",
            Transform::new(Vec3::X, Quat::IDENTITY, Vec3::ONE),
        );
    }
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let id = body(&mut world, Vec3::X * 256., Quat::IDENTITY);
    let mut bridge = PhysicsBridge::new();
    bridge.bind(id, parent);
    assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(1));
    assert_world_pose(&scene, parent, world.body(id).unwrap());
    assert_eq!(local(&scene, unrelated).scale(), Vec3::ZERO);
    assert_eq!(bridge.sync_from_scene_world(&scene, &mut world), Ok(0));
}
