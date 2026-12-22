//! Snapshot validation, cutout coverage and two-level picking regressions.

use std::sync::Arc;

use tria_geometry::{MeshData, Ray};
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Draw, Frame, FrameError, FramePicker, Material, SoftwareFramebuffer, Texture};
use tria_scene::{Node, Scene};

fn frame_with_quad(material: Material) -> Frame {
    let id = Scene::new().add_root(Node::new("quad")).unwrap();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0.0; 4];
    frame.draws.push(
        Draw::new(
            id,
            Arc::new(MeshData::plane(2.0, 2.0).unwrap()),
            Arc::new(material),
            Mat4::from_translation(Vec3::Z * 0.25),
        )
        .unwrap(),
    );
    frame
}

#[test]
fn model_edits_require_the_matching_inverse_transpose() {
    let mut frame = frame_with_quad(Material::default());
    let id = frame.draws[0].node;
    let old = frame.draws[0].clone();
    let singular = Mat4::from_scale(Vec3::X);
    let wrong = FrameError::Transform(id);
    assert_eq!(frame.draws[0].set_model(singular), Err(wrong.clone()));
    assert_eq!(frame.draws[0].model, old.model);
    assert_eq!(frame.draws[0].normal, old.normal);
    frame.validate().unwrap();
    frame.draws[0].model = singular;
    assert_eq!(frame.validate(), Err(wrong.clone()));
    assert_eq!(frame.picker().unwrap_err(), wrong);
    frame.draws[0].model = Mat4::from_scale(Vec3::new(1.0, 0.5, -2.0));
    assert_eq!(frame.validate(), Err(wrong.clone()));
    let model = frame.draws[0].model;
    frame.draws[0].set_model(model).unwrap();
    frame.validate().unwrap();
    frame.draws[0].normal = Mat4::IDENTITY;
    assert_eq!(frame.validate(), Err(wrong));
}

#[test]
fn alpha_mask_overrides_blend_and_writes_opaque_color_and_depth_at_threshold() {
    for unlit in [true, false] {
        for alpha in [0.25, 0.5, 0.75] {
            let material = Material {
                base_color: [1.0, 0.0, 0.0, alpha],
                alpha_cutoff: Some(0.5),
                blend: true,
                unlit,
                ..Material::default()
            };
            assert!(!material.transparent());
            let frame = frame_with_quad(material);
            let mut surface = SoftwareFramebuffer::new(8, 8).unwrap();
            surface.render(&frame).unwrap();
            for (&depth, &rgba) in surface.depth().iter().zip(surface.pixels()) {
                if alpha < 0.5 {
                    assert_eq!(depth, 1.0);
                    assert_eq!(rgba, [0; 4]);
                } else {
                    assert_eq!(depth, 0.25);
                    assert_eq!(rgba[3], 255);
                    if unlit {
                        assert_eq!(rgba, [255, 0, 0, 255]);
                    }
                }
            }
        }
    }
}

#[test]
fn opaque_surfaces_are_solid_whatever_the_alpha_of_their_image_and_vertices() {
    let texture = Texture::new(1, 1, vec![200, 100, 50, 0]).unwrap();
    for unlit in [true, false] {
        let mut frame = frame_with_quad(Material {
            texture: Some(Arc::new(texture.clone())),
            unlit,
            ..Material::default()
        });
        let mesh = MeshData::plane(2.0, 2.0).unwrap();
        let count = mesh.vertices().len();
        frame.draws[0].mesh =
            Arc::new(mesh.with_colors(vec![[1.0, 1.0, 1.0, 0.5]; count]).unwrap());
        let mut image = SoftwareFramebuffer::new(1, 1).unwrap();
        image.render(&frame).unwrap();
        let [r, _, _, a] = image.pixels()[0];
        assert!(r > 0 && a == 255, "{:?}", image.pixels()[0]);
    }
}

#[test]
fn alpha_mask_tests_combined_texture_and_tint_before_writing() {
    let tex = Texture::new(2, 1, vec![255, 0, 0, 128, 0, 255, 0, 255]).unwrap();
    let frame = frame_with_quad(Material {
        texture: Some(Arc::new(tex)),
        base_color: [1.0, 1.0, 1.0, 0.75],
        alpha_cutoff: Some(0.5),
        unlit: true,
        ..Material::default()
    });
    let mut surface = SoftwareFramebuffer::new(2, 1).unwrap();
    surface.render(&frame).unwrap();
    assert_eq!(surface.pixels(), &[[0; 4], [0, 255, 0, 255]]);
    assert_eq!(surface.depth(), &[1.0, 0.25]);
}

#[test]
fn shared_geometry_picker_matches_one_off_queries_through_nonuniform_instances() {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 10.0);
    let sphere = Arc::new(MeshData::uv_sphere(0.65, 12, 8).unwrap());
    let cube = Arc::new(MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
    let material = Arc::new(Material::default());
    for i in 0..64 {
        let id = scene.add_root(Node::new("instance")).unwrap();
        let mesh = if i % 3 == 0 { &cube } else { &sphere };
        let scale = Vec3::new(if i % 2 == 0 { 1.0 } else { -1.0 }, 0.8, 1.25);
        let q = Quat::from_axis_angle(Vec3::Y, 0.07 * i as f32).unwrap();
        let pos = Vec3::new(
            (i % 8) as f32 - 3.5,
            (i / 8) as f32 - 3.5,
            (i % 5) as f32 * 0.3,
        );
        let model = Mat4::from_translation(pos)
            .mul_mat4(Mat4::from_quat(q).unwrap())
            .mul_mat4(Mat4::from_scale(scale));
        frame
            .draws
            .push(Draw::new(id, mesh.clone(), material.clone(), model).unwrap());
    }
    let picker = FramePicker::new(&frame).unwrap();
    assert_eq!(picker.mesh_count(), 2);
    let mut hits = 0;
    for i in 0..256 {
        let point = Vec3::new(
            (i % 16) as f32 * 0.61 - 4.6,
            (i / 16) as f32 * 0.61 - 4.6,
            0.0,
        );
        let ray = Ray::new(frame.eye, point - frame.eye).unwrap();
        let one_off = frame.pick(ray);
        assert_eq!(picker.pick(ray), one_off, "{ray:?}");
        hits += usize::from(one_off.is_some());
    }
    assert!((1..256).contains(&hits));
}

#[test]
fn tied_draws_choose_original_order_and_empty_frames_have_no_hit() {
    let mut frame = frame_with_quad(Material::default());
    frame.draws.resize(24, frame.draws[0].clone());
    let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
    let picker = frame.picker().unwrap();
    assert_eq!(picker.mesh_count(), 1);
    assert_eq!(picker.pick(ray).unwrap().draw, 0);
    assert_eq!(picker.pick(ray), frame.pick(ray));
    frame.draws.clear();
    assert_eq!(frame.picker().unwrap().pick(ray), None);
}
