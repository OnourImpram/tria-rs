//! Many nodes that stand still are drawn as copies, and nobody can tell from the picture.
use std::collections::HashMap;

use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{CsmSettings, Frame, Material, SoftwareFramebuffer, Stage, Sun};
use tria_scene::{Node, NodeId, Transform};

/// More frames than a stage waits.
const LONG: usize = 12;

struct Field {
    stage: Stage,
    nodes: Vec<NodeId>,
}

/// Boxes of two materials on a wide ground, some below a turned parent.
fn field(count: usize) -> Field {
    let mut stage = Stage::default();
    let cube = stage
        .meshes
        .insert(MeshData::cuboid(0.7, 0.9, 0.5).unwrap());
    let paint = [[0.9, 0.3, 0.2, 1.0], [0.2, 0.5, 0.9, 1.0]].map(|base_color| {
        stage.materials.insert(Material {
            base_color,
            ..Material::default()
        })
    });
    let mut turned = Node::new("turned");
    *turned.transform_mut() = Transform::new(
        Vec3::new(0.3, 0.0, 0.0),
        Quat::from_axis_angle(Vec3::Y, 0.4).unwrap(),
        Vec3::ONE,
    );
    let turned = stage.scene.add_root(turned).unwrap();
    let side = (count as f32).sqrt().ceil() as usize;
    let nodes = (0..count)
        .map(|i| {
            let [x, z] = [i % side, i / side].map(|v| v as f32 - side as f32 / 2.0);
            let mut node = Node::new("box");
            *node.transform_mut() = Transform::new(
                Vec3::new(x * 1.3, (i % 7) as f32 * 0.1, z * 1.3),
                Quat::from_axis_angle(Vec3::new(0.3, 1.0, 0.1), i as f32).unwrap(),
                Vec3::ONE * (0.5 + (i % 5) as f32 * 0.1),
            );
            let node = if i % 3 == 0 {
                stage.scene.add_child(turned, node)
            } else {
                stage.scene.add_root(node)
            };
            let node = node.unwrap();
            stage.attach(node, cube, paint[i % 2]).unwrap();
            node
        })
        .collect();
    Field { stage, nodes }
}

fn camera(turn: f32) -> (Mat4, Mat4, Vec3) {
    let eye = Vec3::new(9.0 * turn.sin(), 5.0, 9.0 * turn.cos());
    let view = Mat4::look_at_rh(eye, Vec3::new(0.0, 0.0, 0.0), Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.25, 0.1, 100.0).unwrap();
    (view, projection, eye)
}

fn batched(stage: &Stage, turn: f32) -> Frame {
    let (view, projection, eye) = camera(turn);
    let frame = stage
        .extract_instanced(view, projection, eye, true)
        .unwrap();
    frame.validate().unwrap();
    frame
}

fn one_by_one(stage: &Stage, turn: f32, cull: bool) -> Frame {
    let (view, projection, eye) = camera(turn);
    stage
        .extract_with_camera(view, projection, eye, cull)
        .unwrap()
}

fn settle(stage: &Stage) -> Frame {
    for _ in 0..LONG {
        batched(stage, 0.0);
    }
    batched(stage, 0.0)
}

fn picture(frame: &Frame) -> Vec<[u8; 4]> {
    let mut image = SoftwareFramebuffer::new(200, 160).unwrap();
    image.render(frame).unwrap();
    image.pixels().to_vec()
}

/// Boxes that run through each other can have the same depth in a pixel, and then the order
/// decides, which also depends on the camera without copies.
fn assert_same(a: &Frame, b: &Frame, what: &str) {
    let (a, b) = (picture(a), picture(b));
    let off = a.iter().zip(&b).filter(|(a, b)| a != b).count();
    assert!(off <= 1, "{what}: {off} pixels differ");
}

#[test]
fn still_nodes_become_copies_with_the_same_picture() {
    let Field { mut stage, .. } = field(1300);
    stage.lights.sun = Some(Sun::default());
    for cascades in [None, Some(CsmSettings::default())] {
        stage.csm = cascades;
        let first = batched(&stage, 0.0);
        let frame = settle(&stage);
        assert!(first.instance_batches.is_empty() || cascades.is_some());
        assert_eq!((frame.instance_batches.len(), frame.draws.len()), (2, 0));
        for turn in 0..5 {
            let turn = turn as f32 * 1.3;
            let copies = batched(&stage, turn);
            let single = one_by_one(&stage, turn, true);
            assert_eq!(copies.shadow_bounds(), single.shadow_bounds());
            assert_eq!(copies.caster_bounds, single.caster_bounds);
            assert_same(&copies, &single, &format!("turn {turn}"));
        }
    }
}

#[test]
fn copies_are_the_same_draws_under_their_own_nodes() {
    let Field { stage, .. } = field(1300);
    let mut copies = settle(&stage);
    copies.expand_instances().unwrap();
    let key = |frame: &Frame| -> HashMap<NodeId, _> {
        let draws = frame.draws.iter().map(|d| {
            let parts = (
                std::sync::Arc::as_ptr(&d.mesh),
                std::sync::Arc::as_ptr(&d.material),
            );
            (
                d.node,
                (
                    d.model,
                    d.normal,
                    d.prev_model,
                    parts,
                    d.instance,
                    d.shadows,
                ),
            )
        });
        draws.collect()
    };
    let single = one_by_one(&stage, 0.0, false);
    assert_eq!(copies.draws.len(), 1300);
    assert_eq!(key(&copies), key(&single));
}

#[test]
fn any_edit_ends_it_at_once() {
    let edits: [fn(&mut Field); 6] = [
        |f| {
            let mut node = f.stage.scene.node_mut(f.nodes[5]).unwrap();
            node.transform_mut().set_translation(Vec3::Y * 3.0);
        },
        |f| {
            f.stage
                .scene
                .node_mut(f.nodes[5])
                .unwrap()
                .set_visible(false)
        },
        |f| f.stage.detach(f.nodes[5]),
        |f| {
            let mut shadows = f.stage.node_shadows(f.nodes[5]);
            shadows.receive = false;
            f.stage.set_node_shadows(f.nodes[5], shadows).unwrap();
        },
        |f| f.stage.set_node_layer_mask(f.nodes[5], 2),
        |f| f.stage.set_node_selected(f.nodes[5], true).unwrap(),
    ];
    for (i, edit) in edits.into_iter().enumerate() {
        let mut field = field(600);
        assert_eq!(settle(&field.stage).instance_batches.len(), 2);
        edit(&mut field);
        let frame = batched(&field.stage, 0.0);
        assert!(frame.instance_batches.is_empty(), "edit {i}");
        assert!(
            picture(&frame) == picture(&one_by_one(&field.stage, 0.0, true)),
            "edit {i}"
        );
        let again = settle(&field.stage);
        // An outline needs its nodes one by one for as long as it is there.
        assert_eq!(again.instance_batches.is_empty(), i == 5, "edit {i}");
        assert!(picture(&again) == picture(&frame), "edit {i}");
    }
}

#[test]
fn what_needs_an_order_or_is_rare_stays_a_draw() {
    let Field { mut stage, nodes } = field(700);
    let glass = stage.materials.insert(Material {
        base_color: [1.0, 1.0, 1.0, 0.4],
        ..Material::default()
    });
    let cut = stage.materials.insert(Material {
        alpha_cutoff: Some(0.5),
        ..Material::default()
    });
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
    let ball = stage
        .meshes
        .insert(MeshData::uv_sphere(1.0, 40, 40).unwrap());
    let paint = stage.materials.insert(Material::default());
    for (i, parts) in [(mesh, glass), (mesh, cut), (ball, paint)]
        .into_iter()
        .enumerate()
    {
        for k in 0..300 {
            let mut node = Node::new("more");
            let at = Vec3::new(k as f32 * 0.1 - 15.0, 2.0 + i as f32, 0.0);
            node.transform_mut().set_translation(at);
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, parts.0, parts.1).unwrap();
        }
    }
    // Turned inside out and scaled to nothing.
    for (node, scale) in [
        (nodes[0], Vec3::new(-1.0, 1.0, 1.0)),
        (nodes[1], Vec3::ZERO),
    ] {
        let mut node = stage.scene.node_mut(node).unwrap();
        node.transform_mut().set_scale(scale);
    }
    let frame = settle(&stage);
    let copies: usize = frame
        .instance_batches
        .iter()
        .map(|b| b.instances.len())
        .sum();
    assert_eq!((frame.instance_batches.len(), copies), (2, 698));
    assert!(frame.draws.len() > 300);
    assert!(picture(&frame) == picture(&one_by_one(&stage, 0.0, true)));
}

#[test]
fn a_large_field_leaves_the_view_in_parts_and_keeps_their_order() {
    // Enough triangles in each node that a group is worth cutting.
    let mut stage = Stage::default();
    let ball = MeshData::uv_sphere(0.6, 20, 12).unwrap();
    assert!((400..=512).contains(&ball.triangle_count()));
    let ball = stage.meshes.insert(ball);
    let paint = stage.materials.insert(Material::default());
    for i in 0..6000_u32 {
        let mut node = Node::new("ball");
        // Scattered, so that order of creation says nothing about place.
        let at = [
            i.wrapping_mul(2_654_435_761) >> 16,
            i.wrapping_mul(40_503) & 0xFFFF,
        ];
        let [x, z] = at.map(|v| v as f32 / 65_536.0 * 400.0 - 200.0);
        node.transform_mut().set_translation(Vec3::new(x, 0.0, z));
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, ball, paint).unwrap();
    }
    let order = |frame: &Frame| -> Vec<u64> {
        let batches = frame.instance_batches.iter();
        batches.map(|b| b.instances.revision()).collect()
    };
    let frame = settle(&stage);
    let shown = |frame: &Frame| {
        frame
            .instance_batches
            .iter()
            .filter(|b| !b.is_hidden())
            .count()
    };
    assert_eq!(frame.instance_batches.len(), 6);
    let mut fewest = usize::MAX;
    for turn in 0..8 {
        let turn = turn as f32 * 0.8;
        let now = batched(&stage, turn);
        assert_eq!(order(&now), order(&frame));
        fewest = fewest.min(shown(&now));
        assert!(
            picture(&now) == picture(&one_by_one(&stage, turn, true)),
            "turn {turn}"
        );
    }
    assert!(fewest < 6, "{fewest} parts are always there");
}
