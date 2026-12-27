//! Copies of one mesh under one node against a node for each copy.
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Frame, InstanceError, InstanceSet, Material, SoftwareFramebuffer, Stage, Sun};
use tria_scene::{Node, NodeId, Transform};

const COUNT: usize = 60;

fn placement(i: usize) -> Transform {
    let f = i as f32;
    let axis = Vec3::new(1.0, f * 0.37 % 1.0, 0.4).try_normalize().unwrap();
    Transform::new(
        Vec3::new(
            (f * 0.77).sin() * 2.4,
            (f * 1.31).cos() * 1.7,
            (f * 0.53).sin() * 2.0,
        ),
        Quat::from_axis_angle(axis, f * 0.6).unwrap(),
        Vec3::new(0.3 + 0.1 * (f * 0.9).sin(), 0.35, 0.25),
    )
}

fn color(i: usize) -> [f32; 3] {
    [(i % 3) as f32 * 0.5, (i % 5) as f32 * 0.25, 0.8]
}

fn packed() -> Vec<f32> {
    (0..COUNT)
        .flat_map(|i| {
            let t = placement(i);
            let q = t.rotation();
            let mut v = t.translation().to_array().to_vec();
            v.extend([q.x, q.y, q.z, q.w]);
            v.extend(t.scale().to_array());
            v
        })
        .collect()
}

fn root() -> Node {
    let mut node = Node::new("all");
    *node.transform_mut() = Transform::new(
        Vec3::new(0.2, -0.1, 0.0),
        Quat::from_axis_angle(Vec3::Y, 0.4).unwrap(),
        Vec3::ONE * 1.1,
    );
    node
}

fn stage(material: Material, copies: bool, colors: bool) -> (Stage, NodeId) {
    let mut stage = Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
    let all = stage.scene.add_root(root()).unwrap();
    if copies {
        let handle = stage.materials.insert(material);
        stage.attach(all, mesh, handle).unwrap();
        let mut set = InstanceSet::from_transforms(&packed()).unwrap();
        if colors {
            let colors: Vec<_> = (0..COUNT).map(color).collect();
            set.set_colors(Some(&colors)).unwrap();
        }
        stage.set_node_instances(all, Some(set)).unwrap();
    } else {
        for i in 0..COUNT {
            let mut node = Node::new("one");
            *node.transform_mut() = placement(i);
            let node = stage.scene.add_child(all, node).unwrap();
            let mut material = material.clone();
            if colors {
                for (base, tint) in material.base_color.iter_mut().zip(color(i)) {
                    *base *= tint;
                }
            }
            let handle = stage.materials.insert(material);
            stage.attach(node, mesh, handle).unwrap();
        }
    }
    let mut ground = Node::new("ground");
    *ground.transform_mut() = Transform::new(
        Vec3::new(0.0, -2.2, 0.0),
        Quat::IDENTITY,
        Vec3::new(8.0, 0.1, 8.0),
    );
    let ground = stage.scene.add_root(ground).unwrap();
    let grey = stage.materials.insert(Material::default());
    stage.attach(ground, mesh, grey).unwrap();
    stage.lights.sun = Some(Sun {
        direction: Vec3::new(0.4, 0.8, 0.45),
        ..Sun::default()
    });
    (stage, all)
}

fn camera() -> (Mat4, Mat4, Vec3) {
    let eye = Vec3::new(1.0, 1.4, 6.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.25, 0.1, 50.0).unwrap();
    (view, projection, eye)
}

fn picture(frame: &Frame) -> Vec<[u8; 4]> {
    let mut image = SoftwareFramebuffer::new(150, 120).unwrap();
    image.render(frame).unwrap();
    image.pixels().to_vec()
}

fn assert_same(a: &[[u8; 4]], b: &[[u8; 4]], what: &str) {
    let off = |(x, y): (&[u8; 4], &[u8; 4])| x.iter().zip(y).any(|(p, q)| p.abs_diff(*q) > 1);
    let wrong = a.iter().zip(b).filter(|&p| off(p)).count();
    // A rounded matrix product can move an edge over a pixel center.
    assert!(wrong <= 3, "{what}: {wrong} pixels differ");
    assert!(a.iter().any(|p| p[0].max(p[1]).max(p[2]) > 60), "{what}");
}

#[test]
fn copies_look_like_a_node_for_each() {
    let glass = Material {
        base_color: [0.9, 0.5, 0.3, 0.5],
        ..Material::default()
    };
    for (what, material) in [("opaque", Material::default()), ("blended", glass)] {
        for colors in [false, true] {
            let (view, projection, eye) = camera();
            let (nodes, _) = stage(material.clone(), false, colors);
            let (copies, _) = stage(material.clone(), true, colors);
            let of = |s: &Stage| s.extract_with_camera(view, projection, eye, true).unwrap();
            let expected = picture(&of(&nodes));
            assert_same(&picture(&of(&copies)), &expected, what);
            let batched = copies
                .extract_instanced(view, projection, eye, true)
                .unwrap();
            assert_eq!(
                batched.instance_batches.len(),
                usize::from(what == "opaque")
            );
            assert_same(&picture(&batched), &expected, what);
            // The same scene again, now from the list of settled nodes.
            assert_same(&picture(&of(&copies)), &expected, what);
        }
    }
}

#[test]
fn batches_hold_what_needs_no_order() {
    let (view, projection, eye) = camera();
    let batches = |s: &Stage| {
        let frame = s.extract_instanced(view, projection, eye, true).unwrap();
        frame.validate().unwrap();
        (frame.instance_batches.len(), frame.draws.len())
    };
    let (mut stage, all) = stage(Material::default(), true, false);
    assert_eq!(batches(&stage), (1, 1));
    assert_eq!(
        stage
            .extract_with_camera(view, projection, eye, false)
            .unwrap()
            .draws
            .len(),
        61
    );

    stage.set_node_selected(all, true).unwrap();
    assert_eq!(batches(&stage), (0, 61), "an outline goes around each copy");
    stage.set_node_selected(all, false).unwrap();

    let mut mirrored = packed();
    mirrored[7] *= -1.0;
    let set = InstanceSet::from_transforms(&mirrored).unwrap();
    stage.set_node_instances(all, Some(set)).unwrap();
    assert_eq!(batches(&stage), (0, 61), "a mirrored copy turns inside out");

    let mut gone = packed();
    gone[8] = 0.0;
    let set = InstanceSet::from_transforms(&gone).unwrap();
    stage.set_node_instances(all, Some(set)).unwrap();
    assert_eq!(batches(&stage), (1, 1));
    let frame = stage.extract_with_camera(view, projection, eye, false);
    assert_eq!(
        frame.unwrap().draws.len(),
        60,
        "a copy without a size is left out"
    );

    stage.scene.node_mut(all).unwrap().set_visible(false);
    assert_eq!(batches(&stage), (0, 1));
    stage.scene.node_mut(all).unwrap().set_visible(true);
    stage.set_node_instances(all, None).unwrap();
    assert_eq!(batches(&stage), (0, 2), "the node itself is back");
}

#[test]
fn a_batch_out_of_sight_stays_only_for_its_shadow() {
    let (view, projection, eye) = camera();
    let (mut stage, all) = stage(Material::default(), true, false);
    let away = Transform::new(Vec3::new(500.0, 0.0, 0.0), Quat::IDENTITY, Vec3::ONE);
    *stage.scene.node_mut(all).unwrap().transform_mut() = away;
    let count = |s: &Stage| {
        let frame = s.extract_instanced(view, projection, eye, true).unwrap();
        frame.instance_batches.len()
    };
    assert_eq!(count(&stage), 1);
    let mut shadows = stage.node_shadows(all);
    shadows.cast = false;
    stage.set_node_shadows(all, shadows).unwrap();
    assert_eq!(count(&stage), 0);
}

#[test]
fn picking_tells_which_copy_was_hit() {
    let (mut stage, all) = stage(Material::default(), true, true);
    *stage.scene.node_mut(all).unwrap().transform_mut() = Transform::IDENTITY;
    let row: Vec<f32> = (0..5)
        .flat_map(|i| [i as f32 * 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0])
        .collect();
    let set = stage.node_instances_mut(all).unwrap();
    set.set_transforms(&row).unwrap();
    assert!(
        set.colors().is_none(),
        "colors belong to the old number of copies"
    );
    let (view, projection, eye) = camera();
    let frame = stage
        .extract_with_camera(view, projection, eye, false)
        .unwrap();
    for i in 0..5 {
        let origin = Vec3::new(i as f32 * 3.0, 0.0, 20.0);
        let ray = tria_geometry::Ray::new(origin, Vec3::new(0.0, 0.0, -1.0)).unwrap();
        let hit = frame.pick(ray).unwrap();
        assert_eq!((hit.node, hit.instance), (all, Some(i)));
    }
}

#[test]
fn wrong_data_is_refused_and_changes_nothing() {
    let mut set = InstanceSet::from_transforms(&packed()).unwrap();
    let before = set.poses().to_vec();
    let mut nan = packed();
    nan[25] = f32::NAN;
    assert_eq!(
        set.set_transforms(&nan),
        Err(InstanceError::Value { instance: 2 })
    );
    let mut turn = packed();
    turn[13..17].fill(0.0);
    assert_eq!(
        set.set_transforms(&turn),
        Err(InstanceError::Value { instance: 1 })
    );
    let short = InstanceError::Length {
        values: 11,
        each: 10,
    };
    assert_eq!(set.set_transforms(&packed()[..11]), Err(short));
    let mut projective = Mat4::IDENTITY.elements.repeat(3);
    projective[19] = 1.0;
    assert_eq!(
        set.set_matrices(&projective),
        Err(InstanceError::Value { instance: 1 })
    );
    let few = InstanceError::Colors {
        colors: 1,
        instances: COUNT,
    };
    assert_eq!(set.set_colors(Some(&[[1.0; 3]])), Err(few));
    let mut colors = vec![[1.0; 3]; COUNT];
    colors[7][1] = -0.1;
    assert_eq!(
        set.set_colors(Some(&colors)),
        Err(InstanceError::Value { instance: 7 })
    );
    assert_eq!(set.poses(), before);
}

#[test]
fn transforms_and_matrices_place_alike() {
    let set = InstanceSet::from_transforms(&packed()).unwrap();
    let matrices: Vec<f32> = (0..COUNT)
        .flat_map(|i| placement(i).matrix().unwrap().elements)
        .collect();
    let other = InstanceSet::from_matrices(&matrices).unwrap();
    for (a, b) in set.poses().iter().zip(other.poses()) {
        for (x, y) in a.model.elements.iter().zip(b.model.elements) {
            assert!((x - y).abs() < 1e-5);
        }
        for (x, y) in a.normal.as_flattened().iter().zip(b.normal.as_flattened()) {
            assert!((x - y).abs() < 1e-4 * x.abs().max(1.0));
        }
    }
}

#[test]
fn a_copied_subtree_takes_its_copies_along() {
    let (mut stage, all) = stage(Material::default(), true, true);
    let pairs = stage.duplicate_unskinned_subtree(all, None).unwrap();
    let copy = pairs[0].1;
    let row = packed();
    let set = stage.node_instances_mut(copy).unwrap();
    set.set_transforms(&row[..10]).unwrap();
    assert_eq!(stage.node_instances(copy).unwrap().len(), 1);
    assert_eq!(stage.node_instances(all).unwrap().len(), COUNT);
    stage.scene.remove_subtree(copy).unwrap();
    stage.prune();
    assert!(stage.node_instances(copy).is_none());
}
