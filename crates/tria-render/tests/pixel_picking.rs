//! Viewport queries follow expanded strokes and sprites at pixel centers.
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, FrameError, LineStyle, Material, PickPrimitive, PointStyle, SizeUnit,
    SoftwareFramebuffer,
};
use tria_scene::{Node, Scene};

fn vertex(x: f32, y: f32, z: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [x, y],
    }
}

fn append(
    frame: &mut Frame,
    scene: &mut Scene,
    mesh: MeshData,
    material: Material,
    model: Mat4,
) -> usize {
    let index = frame.draws.len();
    let node = scene.add_root(Node::new("primitive")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), model).unwrap());
    index
}

#[test]
fn dashed_stroke_picks_exactly_its_covered_pixels_and_leaves_gaps() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    append(
        &mut frame,
        &mut scene,
        MeshData::from_lines(
            vec![vertex(-0.75, 0., 0.4), vertex(0.75, 0., 0.4)],
            vec![0, 1],
        )
        .unwrap(),
        Material {
            line: Some(LineStyle {
                width: 4.,
                dash: 0.25,
                gap: 0.25,
                ..Default::default()
            }),
            ..Default::default()
        },
        Mat4::IDENTITY,
    );
    let size = [32, 16];
    let mut image = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    image.render(&frame).unwrap();
    assert!(image.depth()[8 * 32 + 5] < 1.);
    assert_eq!(image.depth()[8 * 32 + 10], 1.);
    let prepared = frame.pixel_picker(size).unwrap();
    for y in 0..size[1] {
        for x in 0..size[0] {
            let depth = image.depth()[(y * size[0] + x) as usize];
            let hit = frame.pick_pixel([x, y], size).unwrap();
            assert_eq!(
                prepared.pick_pixel([x, y]).unwrap(),
                hit,
                "prepared mismatch {x},{y}"
            );
            assert_eq!(hit.is_some(), depth < 1., "{x},{y}");
            if let Some(hit) = hit {
                assert_eq!(hit.depth, depth);
                assert_eq!(hit.node, frame.draws[0].node);
                assert!(matches!(hit.primitive, PickPrimitive::FlatTriangle(_)));
            }
        }
    }
}

#[test]
fn pixel_size_sprite_uses_viewport_and_competes_with_triangles_in_depth() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    let sprite = MeshData::from_points(vec![vertex(0., 0., 0.2)], vec![0]).unwrap();
    // A rotated sprite whose anchor is at the lower-left corner, near the foreground.
    let material = Material {
        point: Some(PointStyle {
            size: [8., 4.],
            rotation: std::f32::consts::FRAC_PI_2,
            anchor: [0., 1.],
            units: SizeUnit::Pixels,
        }),
        ..Default::default()
    };
    append(
        &mut frame,
        &mut scene,
        sprite.clone(),
        material.clone(),
        Mat4::IDENTITY,
    );
    // A second identical sprite ties at the same distance: the first draw wins.
    append(
        &mut frame,
        &mut scene,
        sprite.clone(),
        material.clone(),
        Mat4::IDENTITY,
    );
    // An even closer sprite is masked out.
    append(
        &mut frame,
        &mut scene,
        sprite,
        material,
        Mat4::from_translation(Vec3::new(0., 0., -0.1)),
    );
    frame.draws[2].layer_mask = 0;
    // A solid triangle pair behind both quads.
    append(
        &mut frame,
        &mut scene,
        MeshData::plane(2., 2.).unwrap(),
        Material::default(),
        Mat4::from_translation(Vec3::Z * 0.6),
    );
    for size in [[32, 24], [64, 48]] {
        let mut image = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
        image.render(&frame).unwrap();
        let prepared = frame.pixel_picker(size).unwrap();
        let mut sprite_hits = 0;
        for y in size[1] / 2 - 9..size[1] / 2 + 1 {
            for x in size[0] / 2 - 5..size[0] / 2 + 1 {
                let depth = image.depth()[(y * size[0] + x) as usize];
                let expected = if depth < 0.4 { 0 } else { 3 };
                let hit = frame.pick_pixel([x, y], size).unwrap().unwrap();
                assert_eq!(
                    prepared.pick_pixel([x, y]).unwrap(),
                    Some(hit),
                    "{size:?} {x},{y}"
                );
                assert_eq!(hit.draw, expected, "{size:?} {x},{y}");
                assert_eq!(hit.depth, depth);
                sprite_hits += usize::from(expected == 0);
            }
        }
        assert_eq!(sprite_hits, 32);
    }
}

#[test]
fn alpha_is_intentionally_not_a_geometric_pick_filter_and_invalid_sizes_are_rejected() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    append(
        &mut frame,
        &mut scene,
        MeshData::from_points(vec![vertex(0., 0., 0.3)], vec![0]).unwrap(),
        Material {
            base_color: [0., 0., 0., 0.],
            alpha_cutoff: Some(0.5),
            point: Some(PointStyle {
                size: [4.; 2],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..Default::default()
        },
        Mat4::IDENTITY,
    );
    let mut image = SoftwareFramebuffer::new(16, 16).unwrap();
    image.render(&frame).unwrap();
    assert!(image.depth().iter().all(|&d| d == 1.0));
    assert!(frame.pick_pixel([8, 8], [16, 16]).unwrap().is_some());
    assert_eq!(frame.pick_pixel([16, 8], [16, 16]).unwrap(), None);
    let prepared = frame.pixel_picker([16, 16]).unwrap();
    assert_eq!(
        prepared.pick_pixel([8, 8]),
        frame.pick_pixel([8, 8], [16, 16])
    );
    assert_eq!(prepared.pick_pixel([16, 8]).unwrap(), None);
    assert_eq!(frame.pixel_picker([0, 16]).unwrap_err(), FrameError::Size);
    assert_eq!(
        frame.pixel_picker([u32::MAX, u32::MAX]).unwrap_err(),
        FrameError::Size
    );
    drop(prepared);
    assert_eq!(frame.pick_pixel([0, 0], [0, 16]), Err(FrameError::Size));
    assert_eq!(
        frame.pick_pixel([0, 0], [u32::MAX, u32::MAX]),
        Err(FrameError::Size)
    );
    frame.draws[0].model = Mat4::from_scale(Vec3::X);
    assert_eq!(
        frame.pixel_picker([16, 16]).unwrap_err(),
        FrameError::Transform(frame.draws[0].node)
    );
    assert_eq!(
        frame.pick_pixel([8, 8], [16, 16]),
        Err(FrameError::Transform(frame.draws[0].node))
    );
}

#[test]
fn perspective_clipping_and_world_sized_geometry_match_raster_depth() {
    // Odd dimensions, non-square aspect. The line crosses the near plane, and
    // a point behind that plane must not be selectable even with a huge sprite.
    let mut scene = Scene::new();
    let size = [37, 29];
    let eye = Vec3::new(0., 0., 5.);
    let camera =
        tria_camera::PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.9, 37. / 29., 1., 10.)
            .unwrap();
    let mut frame = Frame::new_with_camera(
        camera.view_matrix().unwrap(),
        camera.projection_matrix().unwrap(),
        eye,
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::from_lines(
            vec![vertex(-0.2, 0.2, 4.5), vertex(0.9, 0.9, 1.)],
            vec![0, 1],
        )
        .unwrap(),
        Material {
            line: Some(LineStyle {
                width: 0.18,
                units: SizeUnit::World,
                ..Default::default()
            }),
            ..Default::default()
        },
        Mat4::IDENTITY,
    );
    let picture = Material {
        point: Some(PointStyle {
            size: [0.5, 0.4],
            units: SizeUnit::World,
            ..Default::default()
        }),
        ..Default::default()
    };
    for p in [vertex(-0.7, -0.7, 2.), vertex(0.7, -1.3, -2.)] {
        append(
            &mut frame,
            &mut scene,
            MeshData::from_points(vec![p], vec![0]).unwrap(),
            picture.clone(),
            Mat4::IDENTITY,
        );
    }
    append(
        &mut frame,
        &mut scene,
        MeshData::from_points(vec![vertex(0., 0., 4.75)], vec![0]).unwrap(),
        Material {
            point: Some(PointStyle {
                size: [1000.; 2],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..Default::default()
        },
        Mat4::IDENTITY,
    );
    let mut image = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    image.render(&frame).unwrap();
    let vp = frame.unjittered_view_projection();
    let prepared = frame.pixel_picker(size).unwrap();
    let mut covered = [0; 4];
    for y in 0..size[1] {
        for x in 0..size[0] {
            let depth = image.depth()[(y * size[0] + x) as usize];
            let hit = frame.pick_pixel([x, y], size).unwrap();
            assert_eq!(
                prepared.pick_pixel([x, y]).unwrap(),
                hit,
                "prepared mismatch {x},{y}"
            );
            assert_eq!(hit.is_some(), depth < 1., "{x},{y}");
            if let Some(hit) = hit {
                assert_eq!(hit.depth, depth);
                covered[hit.draw] += 1;
                let p = vp.transform_point(hit.position).unwrap();
                assert!((p.z - depth).abs() < 2e-6);
                assert!((p.x - (2. * (x as f32 + 0.5) / size[0] as f32 - 1.)).abs() < 2e-6);
                assert!((p.y - (1. - 2. * (y as f32 + 0.5) / size[1] as f32)).abs() < 2e-6);
            }
        }
    }
    assert!(covered[0] > 0);
    assert!(covered[1] > covered[2] && covered[2] > 0, "{covered:?}");
    assert_eq!(covered[3], 0);
}
