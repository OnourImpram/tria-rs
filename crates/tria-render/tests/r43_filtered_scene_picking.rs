//! R43: filtering retained geometric draws must happen before nearest-hit selection.
use std::sync::Arc;

use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, FrameError, FramePicker, Material, Pick, SkinPalette};
use tria_scene::{Node, Scene};

fn triangle() -> MeshData {
    // Two coincident, oppositely wound triangles preserve the original triangle tie.
    MeshData::from_vertices(
        [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
            .map(|(x, y)| Vertex {
                position: Vec3::new(x, y, 0.0),
                normal: Vec3::Z,
                uv: [x, y],
            })
            .to_vec(),
        vec![0, 1, 2, 2, 1, 0],
    )
    .unwrap()
}

fn ray(x: f32, y: f32) -> Ray {
    Ray::new(Vec3::new(x, y, 1.0), -Vec3::Z).unwrap()
}

fn direct(frame: &Frame, ray: Ray, include: impl Fn(usize, &Draw) -> bool) -> Option<Pick> {
    frame.pick_filtered(ray, include)
}

fn both(
    frame: &Frame,
    picker: &FramePicker<'_>,
    ray: Ray,
    include: impl Fn(usize, &Draw) -> bool,
) -> Option<Pick> {
    let one_off = direct(frame, ray, &include);
    let indexed = picker.pick_filtered(ray, include);
    assert_eq!(indexed, one_off);
    indexed
}

#[test]
fn exclude_foreground_and_keep_original_draw_and_triangle_ties() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let helper = scene.add_root(Node::new("helper")).unwrap();
    let target = scene.add_root(Node::new("target")).unwrap();
    let mesh = Arc::new(triangle());
    let material = Arc::new(Material::default());
    let transparent = Arc::new(Material {
        base_color: [1., 1., 1., 0.],
        blend: true,
        ..Default::default()
    });
    // Distinct primitives of one node, on separate layers, are selectable independently.
    for (node, z, layer, x_scale, paint) in [
        (helper, 0.75, 1, 1., transparent),
        (target, 0.5, 2, 2., material.clone()),
        (target, 0.5, 2, 2., material.clone()),
        (target, 0.25, 4, 1., material.clone()),
    ] {
        let model = Mat4::from_translation(Vec3::Z * z)
            .mul_mat4(Mat4::from_scale(Vec3::new(x_scale, 0.5, 2.)));
        frame.draws.push(
            Draw::new(node, mesh.clone(), paint, model)
                .unwrap()
                .with_layer_mask(layer),
        );
    }
    // Populate multiple BVH leaves, including off-ray objects nearer than the target.
    for i in 0..24 {
        let node = scene.add_root(Node::new("neighbor")).unwrap();
        let model = Mat4::from_translation(Vec3::new(i as f32 + 2., 2., 0.875));
        frame.draws.push(
            Draw::new(node, mesh.clone(), material.clone(), model)
                .unwrap()
                .with_layer_mask(2),
        );
    }
    let picker = frame.picker().unwrap();
    assert_eq!(picker.mesh_count(), 1);
    assert_eq!(picker.tree_count(), 1);
    let r = ray(0.25, 0.125);
    let old = frame.pick(r).unwrap();
    assert_eq!(old.draw, 0);
    // Geometric picks ignore alpha, even for a fully transparent helper.
    assert_eq!((old.node, old.distance, old.triangle), (helper, 0.25, 0));
    assert_eq!(both(&frame, &picker, r, |_, _| true), Some(old));
    assert_eq!(both(&frame, &picker, r, |_, _| false), None);

    let hit = both(&frame, &picker, r, |_, draw| draw.layer_mask & 2 != 0).unwrap();
    assert_eq!((hit.node, hit.draw, hit.triangle), (target, 1, 0));
    assert_eq!(hit.position, Vec3::new(0.25, 0.125, 0.5));
    assert_eq!(hit.distance, 0.5);
    // Inverse nonuniform model scale: x/2, y/(1/2). The coincident triangle
    // with reverse winding must not change original triangle-order ties.
    assert_eq!(hit.uv, [0.125, 0.25]);
    let tied = both(&frame, &picker, r, |index, draw| {
        draw.node == target && index != 1
    })
    .unwrap();
    assert_eq!(tied.draw, 2);
    assert_eq!(tied.uv, hit.uv);
    assert_eq!(tied.triangle, hit.triangle);
    let deeper = both(&frame, &picker, r, |_, draw| draw.layer_mask & 4 != 0).unwrap();
    assert_eq!((deeper.draw, deeper.distance), (3, 0.75));
    assert_eq!(both(&frame, &picker, ray(-2., -2.), |_, _| true), None);
    assert_eq!(frame.draws.len(), 28);
    assert_eq!(frame.pick(r), Some(old));
    assert_eq!(picker.pick(r), Some(old));
    println!(
        "R43_FILTER foreground=0 eligible=1 tied=2 deeper=3 distance=0.5 uv=0.125,0.25 draws=28"
    );
}

#[test]
fn exclude_front_rest_draw_and_recover_shared_current_pose() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    // This authored local triangle covers [0,.25]; the current morph translates
    // it by .25 along X and the skin doubles X, giving posed [.5,1].
    let mesh = Arc::new(
        MeshData::from_vertices(
            [(0., 0.), (0.25, 0.), (0., 0.25)]
                .map(|(x, y)| Vertex {
                    position: Vec3::new(x, y, 0.25),
                    normal: Vec3::Z,
                    uv: [4. * x, 4. * y],
                })
                .to_vec(),
            vec![0, 1, 2, 2, 1, 0],
        )
        .unwrap()
        .with_skinning(vec![[0; 4]; 3], vec![[1., 0., 0., 0.]; 3])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; 3],
            ..Default::default()
        }])
        .unwrap(),
    );
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_scale(Vec3::new(
            2., 1., 1.,
        ))]));
    let material = Arc::new(Material::default());
    let helper = scene.add_root(Node::new("rest helper")).unwrap();
    frame.draws.push(
        Draw::new(
            helper,
            mesh.clone(),
            material.clone(),
            // Reflected X makes the same foreground coverage with reversed winding.
            Mat4::from_translation(Vec3::new(1., 0., 0.25))
                .mul_mat4(Mat4::from_scale(Vec3::new(-2., 1., 1.))),
        )
        .unwrap(),
    );
    for _ in 0..2 {
        let node = scene.add_root(Node::new("posed")).unwrap();
        frame.draws.push(
            Draw::new(node, mesh.clone(), material.clone(), Mat4::IDENTITY)
                .unwrap()
                .with_skin(0)
                .with_morph_weights(vec![1.]),
        );
    }
    let picker = frame.picker().unwrap();
    assert_eq!((picker.mesh_count(), picker.tree_count()), (1, 2));
    let r = ray(0.6875, 0.0625);
    assert_eq!(frame.pick(r).unwrap().draw, 0);
    let hit = both(&frame, &picker, r, |_, draw| draw.node != helper).unwrap();
    assert_eq!((hit.draw, hit.triangle), (1, 0));
    assert_eq!(hit.position, Vec3::new(0.6875, 0.0625, 0.25));
    assert_eq!((hit.distance, hit.uv), (0.75, [0.375, 0.25]));
    let second = both(&frame, &picker, r, |index, _| index == 2).unwrap();
    assert_eq!(second.draw, 2);
    assert_eq!(
        (second.position, second.uv, second.triangle),
        (hit.position, hit.uv, 0)
    );
    // Rest position is absent from both posed instances.
    assert_eq!(
        both(&frame, &picker, ray(0.0625, 0.0625), |index, _| index != 0),
        None
    );
    println!("R43_FILTER pose_draw=1 tied_pose=2 distance=0.75 uv=0.375,0.25 trees=2");
}

#[test]
fn empty_and_unrepresentable_snapshot_policies_are_unchanged() {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let r = ray(0.25, 0.125);
    let empty = frame.picker().unwrap();
    assert_eq!(both(&frame, &empty, r, |_, _| true), None);
    let mut scene = Scene::new();
    let mesh = Arc::new(triangle());
    let overflow = Arc::new(
        triangle()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[f32::MAX, 0., 0.]; 3],
                ..Default::default()
            }])
            .unwrap(),
    );
    let material = Arc::new(Material::default());
    frame.draws.push(
        Draw::new(
            scene.add_root(Node::new("invalid pose")).unwrap(),
            overflow,
            material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_morph_weights(vec![2.]),
    );
    frame.draws.push(
        Draw::new(
            scene.add_root(Node::new("valid")).unwrap(),
            mesh,
            material,
            Mat4::from_translation(Vec3::Z * 0.25),
        )
        .unwrap(),
    );
    assert!(frame.validate().is_ok()); // Finite inputs, but not finite posed output.
    assert_eq!(frame.picker().unwrap_err(), FrameError::InvalidBatch);
    let old = frame.pick(r).unwrap();
    assert_eq!((old.draw, old.distance), (1, 0.75));
    assert_eq!(direct(&frame, r, |_, _| true), Some(old));
    assert_eq!(direct(&frame, r, |index, _| index != 0), Some(old));
    assert_eq!(direct(&frame, r, |index, _| index == 0), None);
    println!("R43_FILTER empty=none invalid_pose=skipped prepared_validation=unchanged");
}

#[test]
fn prepared_and_one_off_match_independent_legacy_subset_queries() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let mesh = Arc::new(triangle());
    let material = Arc::new(Material::default());
    // 4 x 4 cells, four layers/depths each. Dyadic scales, both X signs.
    for y in 0..4 {
        for x in 0..4 {
            for layer in 0..4 {
                let id = scene.add_root(Node::new("instance")).unwrap();
                let sx = if layer % 2 == 0 { 0.5 } else { -0.5 };
                let origin_x = x as f32 + if sx < 0. { 0.5 } else { 0. };
                let model =
                    Mat4::from_translation(Vec3::new(origin_x, y as f32, 0.125 * layer as f32))
                        .mul_mat4(Mat4::from_scale(Vec3::new(sx, 0.5, 2.)));
                frame.draws.push(
                    Draw::new(id, mesh.clone(), material.clone(), model)
                        .unwrap()
                        .with_layer_mask(1 << layer),
                );
            }
        }
    }
    let picker = frame.picker().unwrap();
    assert_eq!((picker.mesh_count(), picker.tree_count()), (1, 1));
    let mut hits = 0;
    let mut misses = 0;
    for mask in 0..16 {
        let mut subset = frame.clone();
        let original_indices: Vec<_> = frame
            .draws
            .iter()
            .enumerate()
            .filter_map(|(i, draw)| (draw.layer_mask & mask != 0).then_some(i))
            .collect();
        subset.draws = original_indices
            .iter()
            .map(|&i| frame.draws[i].clone())
            .collect();
        for y in 0..4 {
            for x in 0..4 {
                // Point is interior in both reflected and unreflected triangle.
                let r = ray(x as f32 + 0.25, y as f32 + 0.125);
                let expected = subset.pick(r).map(|mut pick| {
                    pick.draw = original_indices[pick.draw];
                    pick
                });
                let hit = both(&frame, &picker, r, |_, draw| draw.layer_mask & mask != 0);
                assert_eq!(hit, expected, "x={x}, y={y}, mask={mask}");
                if let Some(hit) = hit {
                    let layer = (0..4)
                        .rev()
                        .find(|&layer| mask & (1 << layer) != 0)
                        .unwrap();
                    let index = ((y * 4 + x) * 4 + layer) as usize;
                    assert_eq!(hit.draw, index);
                    assert_eq!(hit.triangle, 0);
                    assert_eq!(hit.node, frame.draws[index].node);
                    assert_eq!(hit.distance, 1.0 - 0.125 * layer as f32);
                    assert_eq!(hit.uv, [0.5, 0.25]);
                    hits += 1;
                } else {
                    assert_eq!(mask, 0);
                    misses += 1;
                }
            }
        }
    }
    assert_eq!((hits, misses), (240, 16));
    println!("R43_FILTER subset_cases=256 hits=240 misses=16 shared_tree=1");
}
