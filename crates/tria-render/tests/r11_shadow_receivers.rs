//! A caster-fit directional map covers every point downstream of an opaque
//! caster, even when a receiver-only object exceeds the map's finite depth.
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CsmSettings, Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, Texture};
use tria_scene::{Node, Scene};
const W: u32 = 160;
const H: u32 = 160;

#[derive(Clone, Copy, Debug)]
enum Camera {
    Combined,
    Orthographic,
    Perspective,
}
fn fixture(camera: Camera, receiver_z: f32) -> Frame {
    let eye = -Vec3::Z * 2.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let mut frame = match camera {
        Camera::Combined => Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.),
        Camera::Orthographic => Frame::new_with_camera(
            view,
            Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 5.).unwrap(),
            eye,
        ),
        Camera::Perspective => {
            Frame::new_with_camera(view, Mat4::perspective_rh_zo(1., 1., 0.1, 5.).unwrap(), eye)
        }
    };
    frame.sun.direction = Vec3::new(0.4, 0., -1.).try_normalize().unwrap();
    frame.sun.color = [5.; 3];
    frame.ambient = [0.06; 3];
    frame.csm = Some(CsmSettings {
        resolution: 512,
        max_distance: 4.,
        cascade_count: 2,
        ..Default::default()
    });
    let mut receiver = plane(
        2.,
        receiver_z,
        Material {
            double_sided: true,
            ..Default::default()
        },
    );
    receiver.shadows = NodeShadows {
        cast: false,
        receive: true,
    };
    frame.draws.push(receiver);
    frame
}

fn plane(size: f32, z: f32, material: Material) -> Draw {
    Draw::new(
        Scene::new()
            .add_root(Node::new("shadow receiver fixture"))
            .unwrap(),
        Arc::new(MeshData::plane(size, size).unwrap()),
        Arc::new(material),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}
fn render(frame: &Frame) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(W, H).unwrap();
    out.render(frame).unwrap();
    out
}
fn sample(frame: &Frame, img: &SoftwareFramebuffer, p: Vec3) -> u8 {
    let ndc = frame
        .unjittered_view_projection()
        .transform_point(p)
        .unwrap();
    let x = ((ndc.x * 0.5 + 0.5) * W as f32).floor() as u32;
    let y = ((0.5 - ndc.y * 0.5) * H as f32).floor() as u32;
    img.pixels()[(y * W + x) as usize][0]
}
fn hash(img: &SoftwareFramebuffer) -> u64 {
    let mut h = 0xcbf29ce484222325_u64;
    for p in img.pixels() {
        for b in p {
            h = (h ^ u64::from(*b)).wrapping_mul(0x100000001b3);
        }
    }
    h
}

#[test]
fn downstream_receivers_get_shadows_without_casting_themselves() {
    let mut failures = Vec::new();
    for camera in [Camera::Combined, Camera::Orthographic, Camera::Perspective] {
        for receiver_z in [0.35, 0.85] {
            let mut f = fixture(camera, receiver_z);
            let caster_z = 0.1;
            let shadow_x = -0.4 * (receiver_z - caster_z);
            let at = Vec3::new(shadow_x, 0., receiver_z);
            let clear_texel = Vec3::new(shadow_x, 0.21, receiver_z);
            let outside = Vec3::new(0.7, 0., receiver_z);
            let bare = render(&f);
            f.shadow_casters
                .push(plane(0.34, caster_z, Material::default()));
            let receive_only = render(&f);
            f.draws[0].shadows.cast = true;
            let cast_and_receive = render(&f);
            let [lit, actual, caster_control] =
                [&bare, &receive_only, &cast_and_receive].map(|im| sample(&f, im, at));
            let outside_expected = sample(&f, &bare, outside);
            let outside_actual = sample(&f, &receive_only, outside);
            let clear_expected = sample(&f, &bare, clear_texel);
            let clear_actual = sample(&f, &receive_only, clear_texel);
            println!(
                "{camera:?} z={receiver_z}, shadow_x={shadow_x}, bare/receive-only/caster receiver={lit}/{actual}/{caster_control}, outside={outside_expected}/{outside_actual}, clear_texel={clear_expected}/{clear_actual}, hash={:016x}",
                hash(&receive_only)
            );
            assert!(
                lit > caster_control.saturating_add(40),
                "control must cast a visible shadow"
            );
            assert!(
                outside_actual.abs_diff(outside_expected) <= 1,
                "outside shadow XY remains lit"
            );
            assert!(
                clear_actual.abs_diff(clear_expected) <= 1,
                "clear map texel remains lit"
            );
            if lit <= actual.saturating_add(40) {
                failures.push((camera, receiver_z));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "receiver-only surfaces lost shadows: {failures:?}"
    );
}

#[test]
fn upstream_or_fully_masked_caster_does_not_darken_receiver() {
    for camera in [Camera::Combined, Camera::Orthographic] {
        let mut f = fixture(camera, 0.1);
        let bare = render(&f);
        f.shadow_casters
            .push(plane(0.34, 0.85, Material::default()));
        assert_eq!(
            render(&f),
            bare,
            "up-light receiver must remain lit even outside shadow near"
        );
        let mut f = fixture(camera, 0.85);
        let bare = render(&f);
        f.shadow_casters.push(plane(
            0.34,
            0.1,
            Material {
                texture: Some(Arc::new(
                    Texture::new(1, 1, vec![255, 255, 255, 0]).unwrap(),
                )),
                alpha_cutoff: Some(0.5),
                ..Default::default()
            },
        ));
        assert_eq!(
            render(&f),
            bare,
            "clear shadow depth is unoccluded beyond caster fit"
        );
    }
}
