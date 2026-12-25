//! Picking must query the triangles of this rendered pose, not the rest mesh.
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, FrameError, Material, SkinPalette, SoftwareFramebuffer};
use tria_scene::{Node, Scene};

fn posed_mesh() -> Arc<MeshData> {
    let mesh = MeshData::from_vertices(
        [(0.0, 0.0), (0.25, 0.0), (0.0, 0.25)]
            .map(|(x, y)| Vertex {
                position: Vec3::new(x, y, 0.25),
                normal: Vec3::Z,
                uv: [4.0 * x, 4.0 * y],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 1, 2],
    )
    .unwrap()
    .with_skinning(vec![[0; 4]; 3], vec![[1., 0., 0., 0.]; 3])
    .unwrap()
    .with_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.25, 0., 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    Arc::new(mesh)
}

fn at(x: f32, y: f32) -> Ray {
    Ray::new(Vec3::new(x, y, 1.0), -Vec3::Z).unwrap()
}

#[test]
fn morph_then_skin_changes_the_picked_triangle_and_raster_coverage_together() {
    let node = Scene::new().add_root(Node::new("animated")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_scale(Vec3::new(
            2., 1., 1.,
        ))]));
    frame.draws.push(
        Draw::new(
            node,
            posed_mesh(),
            Arc::new(Material {
                unlit: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_skin(0)
        .with_morph_weights(vec![1.0]),
    );
    let picker = frame.picker().unwrap();
    let mut raster = SoftwareFramebuffer::new(32, 32).unwrap();
    raster.render(&frame).unwrap();
    let prepared = frame.pixel_picker([32, 32]).unwrap();
    for y in 0..32 {
        for x in 0..32 {
            let hit = frame.pick_pixel([x, y], [32, 32]).unwrap();
            assert_eq!(prepared.pick_pixel([x, y]).unwrap(), hit, "posed {x},{y}");
            assert_eq!(hit.is_some(), raster.depth()[(y * 32 + x) as usize] < 1.);
        }
    }
    // Interior pixel centers away from triangle edges, one on either side of the pose change.
    for (x, y, covered) in [(24, 15, true), (17, 15, false)] {
        let ray = at(
            2. * (x as f32 + 0.5) / 32. - 1.,
            1. - 2. * (y as f32 + 0.5) / 32.,
        );
        assert_eq!(raster.depth()[y * 32 + x] < 1., covered);
        for hit in [frame.pick(ray), picker.pick(ray)] {
            assert_eq!(hit.is_some(), covered, "at pixel ({x}, {y})");
            if let Some(hit) = hit {
                assert_eq!(
                    (hit.node, hit.triangle, hit.uv, hit.distance),
                    (node, 0, [0.0625, 0.125], 0.75)
                );
            }
        }
    }
}

#[test]
fn different_poses_of_one_shared_mesh_are_not_aliased() {
    let mut scene = Scene::new();
    let mesh = posed_mesh();
    let material = Arc::new(Material::default());
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    for x in [-1., 1.] {
        frame
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::from_translation(Vec3::X * x)]));
    }
    // Shared source: rest; morph only; two different palettes; a tied copy of the last pose.
    for (skin, weight) in [
        (None, 0.),
        (None, 1.),
        (Some(0), 0.),
        (Some(1), 0.),
        (Some(1), 0.),
    ] {
        let node = scene.add_root(Node::new("instance")).unwrap();
        let mut draw = Draw::new(node, mesh.clone(), material.clone(), Mat4::IDENTITY).unwrap();
        draw.skin_index = skin;
        draw.morph_weights = vec![weight];
        frame.draws.push(draw);
    }
    let picker = frame.picker().unwrap();
    assert_eq!(
        picker.mesh_count(),
        1,
        "distinct source allocations, not poses"
    );
    assert_eq!(
        picker.tree_count(),
        4,
        "identically posed instances share one tree"
    );
    for (draw, x) in [0., 0.25, -1., 1.].into_iter().enumerate() {
        let ray = at(x + 0.0625, 0.0625);
        for hit in [frame.pick(ray), picker.pick(ray)] {
            let hit = hit.expect("posed triangle should be pickable");
            assert_eq!(
                (hit.draw, hit.triangle, hit.node),
                (draw, 0, frame.draws[draw].node)
            );
        }
    }
}

#[test]
fn overflow_in_a_pose_is_reported_by_the_index_not_used_as_a_rest_pose_hit() {
    let id = Scene::new().add_root(Node::new("overflow")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let mesh = MeshData::plane(1., 1.).unwrap();
    let vertices = mesh.vertices().len();
    let mesh = mesh
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[f32::MAX, 0., 0.]; vertices],
            ..Default::default()
        }])
        .unwrap();
    frame.draws.push(
        Draw::new(
            id,
            Arc::new(mesh),
            Arc::new(Material::default()),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_morph_weights(vec![2.]),
    );
    frame.validate().expect("the inputs themselves are finite");
    assert_eq!(frame.picker().unwrap_err(), FrameError::InvalidBatch);
    assert_eq!(frame.pick(at(0., 0.)), None);
    assert_eq!(
        frame.pixel_picker([32, 32]).unwrap_err(),
        frame.pick_pixel([16, 16], [32, 32]).unwrap_err()
    );
}
