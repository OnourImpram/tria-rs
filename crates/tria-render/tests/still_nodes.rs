//! Many nodes that stand still are drawn as copies, and nobody can tell from the picture.
use std::collections::HashMap;

use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{CsmSettings, Frame, InstanceBatch, Material, SoftwareFramebuffer, Stage, Sun};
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
    let edits: [fn(&mut Field); 5] = [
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
        assert_eq!(again.instance_batches.is_empty(), i == 4, "edit {i}");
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
        batches.map(|b| b.instances.revisions()[0]).collect()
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

/// A table with 64 rows or a multiple for each batch, behind one for each other draw.
fn rows(frame: &Frame) -> usize {
    let copies = frame.instance_batches.iter().map(|b| b.instances.len());
    let beside = frame.instance_batches.iter().map(|b| b.draws_beside());
    let singles = beside.chain([frame.draws.len()]).max().unwrap();
    singles.next_multiple_of(1024) + copies.map(|n| n.next_multiple_of(64)).sum::<usize>()
}

#[test]
fn many_small_groups_do_not_ask_for_more_rows_than_a_card_has() {
    let mut stage = Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(0.1, 0.1, 0.1).unwrap());
    for _ in 0..500 {
        let paint = stage.materials.insert(Material::default());
        for _ in 0..256 {
            let node = stage.scene.add_root(Node::new("box")).unwrap();
            stage.attach(node, mesh, paint).unwrap();
        }
    }
    let frame = settle(&stage);
    assert_eq!(frame.instance_batches.len(), 500);
    assert_eq!(frame.draws.len(), 0);
    assert_eq!(frame.instance_batches[0].draws_beside(), 0);
    // 2048 rows of a texture that is 2048 wide, with ten texels for each.
    assert!(rows(&frame) <= 2048 * 2048 / 10, "{} rows", rows(&frame));
}

#[test]
fn a_broken_material_that_nobody_sees_stays_without_effect() {
    let Field { mut stage, nodes } = field(600);
    let broken = Material {
        roughness: f32::NAN,
        ..Material::default()
    };
    let broken = stage.materials.insert(broken);
    let mesh = stage
        .meshes
        .insert(MeshData::cuboid(0.1, 0.1, 0.1).unwrap());
    for i in 0..300 {
        let mut node = Node::new("far");
        let at = Vec3::new(i as f32 * 0.01, 5.0, 500.0);
        node.transform_mut().set_translation(at);
        let node = stage.scene.add_root(node).unwrap();
        stage.attach(node, mesh, broken).unwrap();
    }
    let frame = settle(&stage);
    let hidden = frame.instance_batches.iter().filter(|b| b.is_hidden());
    assert_eq!((hidden.count(), frame.instance_batches.len()), (1, 3));
    // In view it is an error, for copies as for single draws.
    let (view, projection, eye) = (
        Mat4::look_at_rh(
            Vec3::new(0.0, 5.0, 490.0),
            Vec3::new(0.0, 5.0, 500.0),
            Vec3::Y,
        )
        .unwrap(),
        Mat4::perspective_rh_zo(0.8, 1.25, 0.1, 100.0).unwrap(),
        Vec3::new(0.0, 5.0, 490.0),
    );
    let copies = stage.extract_instanced(view, projection, eye, true);
    let single = stage.extract_with_camera(view, projection, eye, true);
    assert_eq!(copies.unwrap_err(), single.unwrap_err());
    assert!(!nodes.is_empty());
}

/// Copies in sight or not, without those that left.
fn copies(frame: &Frame) -> usize {
    let there = |b: &InstanceBatch| {
        let poses = b.instances.poses();
        poses
            .filter(|p| p.model.elements[..12] != [0.0; 12])
            .count()
    };
    frame.instance_batches.iter().map(there).sum()
}

fn walk(stage: &mut Stage, some: &[NodeId], step: usize) {
    for node in some {
        let mut node = stage.scene.node_mut(*node).unwrap();
        let [x, _, z] = node.transform().translation().to_array();
        let at = Vec3::new(x, step as f32 * 0.1, z);
        node.transform_mut().set_translation(at);
    }
}

#[test]
fn a_node_that_moves_leaves_its_group_and_no_other() {
    let Field { mut stage, nodes } = field(400);
    settle(&stage);
    let revisions = |frame: &Frame| -> Vec<_> {
        let batches = frame.instance_batches.iter();
        batches.map(|b| b.instances.revisions()).collect()
    };
    let frame = settle(&stage);
    let mut before = (revisions(&frame), copies(&frame));
    assert_eq!((before.0.len(), before.1), (2, 400));
    for step in 0..200 {
        // One of the first color walks, rests for a while, and walks again.
        if !(5..150).contains(&step) {
            walk(&mut stage, &nodes[210..211], step % 9 + 1);
        }
        let turn = step as f32 * 0.2;
        let frame = batched(&stage, turn);
        let now = (revisions(&frame), copies(&frame));
        let there = match step {
            0..69 | 150.. => 399,
            133..150 => 400,
            _ => now.1,
        };
        assert_eq!(now.1, there, "step {step}");
        // Its group changes when it leaves or comes, the other never does.
        assert_eq!(now.0[0] != before.0[0], now.1 != before.1, "step {step}");
        assert_eq!(now.0[1], before.0[1], "step {step}");
        if step % 7 == 0 || matches!(step, 1 | 5 | 149 | 150) || now.1 != before.1 {
            let single = one_by_one(&stage, turn, true);
            assert_same(&frame, &single, &format!("step {step}"));
        }
        before = now;
    }
}

/// Parts of many materials all over a wide place: 300 materials with 64 boxes each.
#[test]
fn groups_that_are_spread_out_draw_little_that_nobody_sees() {
    let mut stage = Stage::default();
    let mesh = MeshData::cuboid(0.4, 0.4, 0.4).unwrap();
    let triangles = mesh.triangle_count();
    let mesh = stage.meshes.insert(mesh);
    let mut at = 0.0_f32;
    for i in 0..300 {
        let base_color = [(i % 7) as f32 / 7.0, (i % 11) as f32 / 11.0, 0.5, 1.0];
        let paint = stage.materials.insert(Material {
            base_color,
            ..Material::default()
        });
        for _ in 0..64 {
            at += 1.0;
            let mut node = Node::new("box");
            let place = Vec3::new((at * 7.13).sin() * 40.0, at % 3.0, (at * 3.71).cos() * 40.0);
            node.transform_mut().set_translation(place);
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, mesh, paint).unwrap();
        }
    }
    settle(&stage);
    for turn in 0..6 {
        let turn = turn as f32;
        let frame = batched(&stage, turn);
        let single = one_by_one(&stage, turn, true);
        assert_eq!(frame.instance_batches.len(), 300);
        let shown = frame.instance_batches.iter().filter(|b| !b.is_hidden());
        let shown = shown.map(|b| b.instances.len()).sum::<usize>() + frame.draws.len();
        assert!(single.draws.len() > 1000);
        assert!(
            shown <= 2 * single.draws.len(),
            "{} triangles, {} in sight",
            shown * triangles,
            single.draws.len() * triangles
        );
        assert_same(&frame, &single, &format!("turn {turn}"));
    }
    // From far away all of it is in sight, and one call for each material is enough.
    let (view, projection, eye) = (
        Mat4::look_at_rh(Vec3::new(0.0, 150.0, 1.0), Vec3::ZERO, Vec3::Y).unwrap(),
        Mat4::perspective_rh_zo(0.8, 1.25, 0.1, 400.0).unwrap(),
        Vec3::new(0.0, 150.0, 1.0),
    );
    let frame = stage.extract_instanced(view, projection, eye, true);
    let frame = frame.unwrap();
    assert_eq!(frame.draws.len(), 0);
    assert!(frame.instance_batches.iter().all(|b| !b.is_hidden()));
}

/// People who walk and rest in turns, each at another time, in a scene that stands still.
#[test]
fn walks_and_rests_do_not_make_the_groups_over_and_over() {
    let Field { mut stage, nodes } = field(1000);
    // Nobody ever moves one of these, so their rows change only when all groups are made again.
    let mesh = MeshData::cuboid(0.1, 0.1, 0.1).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let paint = stage.materials.insert(Material::default());
    for _ in 0..64 {
        let node = stage.scene.add_root(Node::new("stone")).unwrap();
        stage.attach(node, mesh, paint).unwrap();
    }
    settle(&stage);
    let stones = |frame: &Frame| {
        let mut batches = frame.instance_batches.iter();
        let stones = batches.find(|b| b.instances.len() == 64);
        stones.map(|b| b.instances.revisions()[0])
    };
    let mut before = stones(&settle(&stage));
    assert!(before.is_some());
    let (mut anew, mut single) = (0, 0);
    for step in 0..1600 {
        for (i, node) in nodes[..300].iter().enumerate() {
            if (step + i * 5) % 160 < 40 {
                walk(&mut stage, &[*node], step % 13);
            }
        }
        let frame = batched(&stage, step as f32 * 0.01);
        let now = stones(&frame);
        anew += usize::from(now != before);
        single = single.max(1064 - copies(&frame));
        before = now;
    }
    assert!(anew <= 2, "made {anew} times");
    assert!(single <= 300, "{single} drawn one by one");
}

#[test]
fn a_group_that_all_left_is_no_work_and_no_error() {
    let Field { mut stage, .. } = field(300);
    let broken = stage.materials.insert(Material {
        roughness: f32::NAN,
        ..Material::default()
    });
    let mesh = MeshData::cuboid(0.1, 0.1, 0.1).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let place = |i: usize, z: f32| Vec3::new(i as f32 * 0.1, 0.0, z);
    let far: Vec<_> = (0..40)
        .map(|i| {
            let mut node = Node::new("far");
            node.transform_mut().set_translation(place(i, 900.0));
            let node = stage.scene.add_root(node).unwrap();
            stage.attach(node, mesh, broken).unwrap();
            node
        })
        .collect();
    settle(&stage);
    for step in 0..100 {
        for (i, node) in far.iter().enumerate() {
            let mut node = stage.scene.node_mut(*node).unwrap();
            let at = place(i, 900.0 + step as f32);
            node.transform_mut().set_translation(at);
        }
        let frame = batched(&stage, 0.0);
        let left = frame
            .instance_batches
            .iter()
            .find(|b| b.instances.len() == 40);
        assert!(left.unwrap().is_hidden(), "step {step}");
        assert_eq!(
            frame.caster_bounds,
            one_by_one(&stage, 0.0, true).caster_bounds
        );
    }
}

/// Boxes jump about, shrink to nothing, turn over and rest, and the camera sees a part of them.
#[test]
fn no_draw_is_lost_and_none_is_there_twice_whatever_moves() {
    let mut state = 0x2545_F491_u32;
    let mut dice = move |sides: usize| {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        (state >> 8) as usize % sides
    };
    let Field { mut stage, nodes } = field(700);
    stage.lights.sun = Some(Sun::default());
    let homes: Vec<_> = nodes
        .iter()
        .map(|node| *stage.scene.node(*node).unwrap().transform())
        .collect();
    let of = |frame: &Frame| {
        let mut count = HashMap::<_, usize>::new();
        for draw in frame.draws.iter().chain(&frame.shadow_casters) {
            let model = draw.model.elements.map(|v| (v + 0.0).to_bits());
            *count.entry((draw.node, model)).or_default() += 1;
        }
        count
    };
    let (mut batches, mut single) = (0, 0);
    for step in 0..1200 {
        for _ in 0..if step % 300 < 180 { dice(12) } else { 0 } {
            let i = dice(nodes.len());
            let mut place = homes[i];
            match dice(8) {
                0 => place.set_translation(Vec3::new(dice(90) as f32 - 45.0, 0.0, 3.0)),
                1 => place.set_scale(Vec3::ZERO),
                2 => place.set_scale(Vec3::new(-1.0, 1.0, 1.0)),
                3 => place.set_translation(place.translation() + Vec3::Y * 0.2),
                _ => {}
            }
            *stage.scene.node_mut(nodes[i]).unwrap().transform_mut() = place;
        }
        let turn = dice(60) as f32 * 0.1;
        let mut frame = batched(&stage, turn);
        batches += usize::from(!frame.instance_batches.is_empty());
        single += frame.draws.len();
        let beside = frame.instance_batches.iter().map(|b| b.draws_beside());
        let beside = beside.max().unwrap_or(usize::MAX);
        assert!(beside >= frame.draws.len(), "step {step}");
        let one = one_by_one(&stage, turn, true);
        assert_eq!(frame.caster_bounds, one.caster_bounds, "step {step}");
        frame.expand_instances().unwrap();
        let frame = of(&frame);
        assert!(frame.values().all(|n| *n == 1), "step {step}");
        assert!(
            of(&one).keys().all(|d| frame.contains_key(d)),
            "step {step}"
        );
    }
    assert!(batches > 1000 && single > 10_000, "{batches}, {single}");
}

#[test]
fn nodes_beside_copies_come_and_go() {
    let Field { mut stage, nodes } = field(2000);
    let counts = |stage: &Stage| {
        let frame = batched(stage, 0.0);
        copies(&frame)
    };
    for step in 0..LONG {
        walk(&mut stage, &nodes[..300], step);
        counts(&stage);
    }
    assert_eq!(counts(&stage), 1700);
    // An edit that leaves everything where it is, as of a body that sleeps, ends nothing.
    walk(&mut stage, &nodes, LONG - 1);
    for node in &nodes[1000..1100] {
        stage.scene.node_mut(*node).unwrap().set_name("other");
    }
    // That were too many to follow, so the groups are made again, with all of them.
    assert_eq!(counts(&stage), 0);
    for _ in 0..LONG {
        counts(&stage);
    }
    for node in &nodes[..100] {
        stage.scene.node_mut(*node).unwrap().set_name("other");
    }
    let all = counts(&stage);
    assert_eq!(all, 2000);
    // Those that rest come back, also if there is another frame between, as for a picker.
    for step in 0..LONG {
        walk(&mut stage, &nodes[..300], step);
        counts(&stage);
        one_by_one(&stage, 0.0, true);
    }
    assert_eq!(counts(&stage), 1700);
    for _ in 0..130 {
        counts(&stage);
        one_by_one(&stage, 0.0, true);
    }
    assert_eq!(counts(&stage), 2000);
}
