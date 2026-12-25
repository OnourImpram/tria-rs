//! Independent R22 world-bridge staging and replay audit.
use std::{hint::black_box, time::Instant};
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, BridgeSyncError, PhysicsBridge, PhysicsWorld, RigidBody};
use tria_scene::{Node, NodeId, Scene, Transform};

fn add(scene: &mut Scene, parent: Option<NodeId>, tr: Transform) -> NodeId {
    let mut node = Node::new("fixture");
    *node.transform_mut() = tr;
    match parent {
        Some(parent) => scene.add_child(parent, node).unwrap(),
        None => scene.add_root(node).unwrap(),
    }
}
fn pose(scene: &Scene, id: NodeId) -> Transform {
    Transform::from_matrix(scene.world_matrix(id).unwrap()).unwrap()
}
fn rotation_error(a: Quat, b: Quat) -> f32 {
    [Vec3::X, Vec3::Y, Vec3::Z]
        .into_iter()
        .map(|axis| {
            a.rotate_vec3(axis)
                .unwrap()
                .distance(b.rotate_vec3(axis).unwrap())
        })
        .fold(0., f32::max)
}

struct Seed(u32);
impl Seed {
    fn draw(&mut self) -> f32 {
        self.0 = self.0.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.0 >> 8) as f32 / (1u32 << 24) as f32
    }
    fn local_pose(&mut self, scale: Vec3, aligned: bool) -> Transform {
        let pos = Vec3::new(
            self.draw() * 4. - 2.,
            self.draw() * 4. - 2.,
            self.draw() * 4. - 2.,
        );
        let rot = if aligned {
            // Exact proper axis sign rotations: arbitrary nonuniform local
            // scales remain aligned without generated shear.
            match (self.draw() * 4.) as usize {
                0 => Quat::IDENTITY,
                1 => Quat::new(0., 1., 0., 0.),
                2 => Quat::new(0., 0., 1., 0.),
                _ => Quat::new(0., 0., 0., 1.),
            }
        } else {
            Quat::from_axis_angle(Vec3::new(1., 2., 3.), self.draw() * 2.4 - 1.2).unwrap()
        };
        Transform::new(pos, rot, scale)
    }
}

struct Fixture {
    scene: Scene,
    world: PhysicsWorld,
    bridge: PhysicsBridge,
    bindings: Vec<(NodeId, BodyId, Transform)>,
    original: Vec<(NodeId, Transform, bool)>,
}
fn fixture(count: usize, seed: u32, aligned: bool) -> Fixture {
    let mut rng = Seed(seed);
    let mut scene = Scene::new();
    let mut reference = Scene::new();
    let mut original = Vec::new();
    let mut source_ids = Vec::new();
    let mut reference_ids = Vec::new();
    let mut pending = Vec::new();
    for i in 0..count {
        let ancestor = (i >= 8).then(|| (i - 8) / 4);
        let bound = i % 4 < 2;
        let scale = if aligned {
            Vec3::new(
                0.8 + rng.draw() * 0.4,
                0.8 + rng.draw() * 0.4,
                0.8 + rng.draw() * 0.4,
            )
        } else {
            Vec3::splat(0.8 + rng.draw() * 0.4)
        };
        let wanted = rng.local_pose(scale, aligned);
        let start = if bound {
            rng.local_pose(scale, aligned)
        } else {
            wanted
        };
        let here = add(&mut scene, ancestor.map(|a| source_ids[a]), start);
        let there = add(&mut reference, ancestor.map(|a| reference_ids[a]), wanted);
        source_ids.push(here);
        reference_ids.push(there);
        original.push((here, start, bound));
        if bound {
            pending.push((here, there));
        }
    }
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let mut bridge = PhysicsBridge::new();
    let mut bindings = Vec::new();
    for (here, there) in pending.into_iter().rev() {
        let wanted = pose(&reference, there);
        let mut b = RigidBody::dynamic_sphere(wanted.translation(), 0.2, 1.);
        b.rotation = wanted.rotation();
        let id = world.add_body(b);
        bridge.bind(id, here);
        bindings.push((here, id, wanted));
    }
    Fixture {
        scene,
        world,
        bridge,
        bindings,
        original,
    }
}
fn assert_represented(e: &Fixture) -> (f32, f32) {
    let mut position_error = 0.0_f32;
    let mut angular_error = 0.0_f32;
    for &(node, id, _) in &e.bindings {
        let actual = pose(&e.scene, node);
        let wanted = e.world.body(id).unwrap();
        let p = actual.translation().distance(wanted.position);
        let a = rotation_error(actual.rotation(), wanted.rotation);
        position_error = position_error.max(p);
        angular_error = angular_error.max(a);
        assert!(
            p < 5e-5 && a < 2e-5,
            "{node:?} {actual:?} wanted={wanted:?}"
        );
    }
    for &(id, original, bound) in &e.original {
        let actual = *e.scene.node(id).unwrap().transform();
        assert_eq!(actual.scale(), original.scale());
        if !bound {
            assert_eq!(actual, original);
        }
    }
    (position_error, angular_error)
}

#[test]
fn seeded_mixed_bound_ancestor_graphs_replay_and_keep_unbound_nodes() {
    let mut max_p = 0.0_f32;
    let mut max_a = 0.0_f32;
    let mut bindings = 0;
    for seed in [3, 71, 24301] {
        for aligned in [false, true] {
            let mut f = fixture(512, seed, aligned);
            let count = f
                .bridge
                .sync_to_scene_world(&f.world, &mut f.scene)
                .unwrap();
            assert!(count > 0);
            let (p, a) = assert_represented(&f);
            max_p = max_p.max(p);
            max_a = max_a.max(a);
            bindings += f.bindings.len();
            let revision = f.scene.revision();
            assert_eq!(f.bridge.sync_to_scene_world(&f.world, &mut f.scene), Ok(0));
            assert_eq!(f.scene.revision(), revision);
            for &(_, id, _) in &f.bindings {
                let body = f.world.body_mut(id).unwrap();
                body.is_sleeping = true;
                body.sleep_timer = 0.61;
            }
            let first_pull = f
                .bridge
                .sync_from_scene_world(&f.scene, &mut f.world)
                .unwrap();
            let woken = f.world.bodies().iter().filter(|b| !b.is_sleeping).count();
            println!(
                "seed={seed}, aligned={aligned}, first pull after push actual represented changes={first_pull}/{}, woken={woken}",
                f.bindings.len()
            );
            assert_eq!(woken, first_pull);
            for &(_, id, _) in &f.bindings {
                let b = f.world.body_mut(id).unwrap();
                b.is_sleeping = true;
                b.sleep_timer = 0.61;
            }
            let before = f.world.bodies().to_vec();
            assert_eq!(
                f.bridge.sync_from_scene_world(&f.scene, &mut f.world),
                Ok(0)
            );
            assert_eq!(f.world.bodies(), before);
            assert_eq!(f.scene.revision(), revision);
            assert_represented(&f);
        }
    }
    println!(
        "{bindings} seeded bound nodes: max world position error={max_p}, max axis error={max_a}"
    );
}

#[test]
fn failed_staged_parent_pose_leaves_parent_and_child_intact_and_can_retry() {
    for reverse in [false, true] {
        let mut scene = Scene::new();
        let parent = add(
            &mut scene,
            None,
            Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(2., 3., 4.)),
        );
        let child = add(&mut scene, Some(parent), Transform::IDENTITY);
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        let turn = Quat::from_axis_angle(Vec3::Z, std::f32::consts::FRAC_PI_4).unwrap();
        let mut p = RigidBody::dynamic_sphere(Vec3::X * 5., 0.5, 1.);
        p.rotation = turn;
        let c = RigidBody::dynamic_sphere(Vec3::new(2., 3., 0.), 0.5, 1.);
        let (pid, cid) = if reverse {
            let cid = world.add_body(c);
            (world.add_body(p), cid)
        } else {
            (world.add_body(p), world.add_body(c))
        };
        let mut bridge = PhysicsBridge::new();
        bridge.bind(pid, parent);
        bridge.bind(cid, child);
        // Child target identity was representable under the old parent,
        // but not the staged nonuniform parent with new 45-degree rotation.
        let revision = scene.revision();
        let before = (
            *scene.node(parent).unwrap().transform(),
            *scene.node(child).unwrap().transform(),
        );
        assert_eq!(
            bridge.sync_to_scene_world(&world, &mut scene),
            Err(BridgeSyncError::UnrepresentableWorldPose(child))
        );
        assert_eq!(scene.revision(), revision);
        assert_eq!(
            (
                *scene.node(parent).unwrap().transform(),
                *scene.node(child).unwrap().transform()
            ),
            before
        );
        world.body_mut(cid).unwrap().rotation = turn;
        assert_eq!(bridge.sync_to_scene_world(&world, &mut scene), Ok(2));
        for (node, id) in [(parent, pid), (child, cid)] {
            let actual = pose(&scene, node);
            let target = world.body(id).unwrap();
            assert!(
                actual.translation().distance(target.position) < 1e-5
                    && rotation_error(actual.rotation(), target.rotation) < 2e-5
            );
        }
    }
}

#[test]
#[ignore = "opt-in bridge staging performance evidence"]
fn realistic_hierarchy_checked_staging_medians() {
    let median = |times: &mut Vec<f64>| {
        times.sort_by(f64::total_cmp);
        times[times.len() / 2]
    };
    for count in [1024, 4096] {
        let mut f = fixture(count, 71, false);
        f.bridge
            .sync_to_scene_world(&f.world, &mut f.scene)
            .unwrap();
        assert_represented(&f);
        let mut push = Vec::new();
        let mut pull = Vec::new();
        let mut changed = Vec::new();
        let mut changed_counts = Vec::new();
        f.bridge
            .sync_from_scene_world(&f.scene, &mut f.world)
            .unwrap();
        // Align the starting scene to the pulled target before no-op checks.
        f.bridge
            .sync_to_scene_world(&f.world, &mut f.scene)
            .unwrap();
        assert_eq!(f.bridge.sync_to_scene_world(&f.world, &mut f.scene), Ok(0));
        f.bridge
            .sync_from_scene_world(&f.scene, &mut f.world)
            .unwrap();
        for _ in 0..9 {
            // Use a fixed push input for stable no-op timings.
            f.bridge
                .sync_to_scene_world(&f.world, &mut f.scene)
                .unwrap();
            let revision = f.scene.revision();
            let start = Instant::now();
            for _ in 0..8 {
                assert_eq!(
                    black_box(f.bridge.sync_to_scene_world(&f.world, &mut f.scene)),
                    Ok(0)
                );
            }
            push.push(start.elapsed().as_secs_f64() * 1000. / 8.);
            assert_eq!(f.scene.revision(), revision);
            f.bridge
                .sync_from_scene_world(&f.scene, &mut f.world)
                .unwrap();
            let before = f.world.bodies().to_vec();
            let start = Instant::now();
            for _ in 0..8 {
                assert_eq!(
                    black_box(f.bridge.sync_from_scene_world(&f.scene, &mut f.world)),
                    Ok(0)
                );
            }
            pull.push(start.elapsed().as_secs_f64() * 1000. / 8.);
            assert_eq!(f.world.bodies(), before);
            let mut step_times = 0.;
            for i in 0..8 {
                let shift = if i % 2 == 0 { 0.25 } else { -0.25 };
                for &(_, id, _) in &f.bindings {
                    f.world.body_mut(id).unwrap().position += Vec3::X * shift;
                }
                let start = Instant::now();
                let n = black_box(f.bridge.sync_to_scene_world(&f.world, &mut f.scene)).unwrap();
                step_times += start.elapsed().as_secs_f64() * 1000.;
                changed_counts.push(n);
                assert_represented(&f);
            }
            changed.push(step_times / 8.);
        }
        println!(
            "nodes={count}, bindings={}, noop_push_ms={:.6} samples={push:?}, noop_pull_ms={:.6} samples={pull:?}, changed_push_ms={:.6} samples={changed:?}, changed_local_minmax={:?}",
            f.bindings.len(),
            median(&mut push),
            median(&mut pull),
            median(&mut changed),
            (changed_counts.iter().min(), changed_counts.iter().max())
        );
    }
}
