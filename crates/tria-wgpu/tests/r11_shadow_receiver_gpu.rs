//! Real adapter regression for directional caster-fit receiver depth.
//! True perspective CSM, near, clear-depth, outside-XY and upstream controls
//! prevent a broad or physically incorrect depth clamp.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CsmSettings, Draw, Frame, Material, NodeShadows, Texture};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};
const SIZE: u32 = 160;

#[derive(Clone, Copy, Debug)]
enum Camera {
    Combined,
    Orthographic,
    Perspective,
    Legacy,
}
fn plane(size: f32, z: f32, material: Material) -> Draw {
    Draw::new(
        Scene::new()
            .add_root(Node::new("R11 directional receiver"))
            .unwrap(),
        Arc::new(MeshData::plane(size, size).unwrap()),
        Arc::new(material),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}
fn fixture(camera: Camera, receiver_z: f32) -> Frame {
    let eye = -Vec3::Z * 2.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let mut f = match camera {
        Camera::Combined | Camera::Legacy => Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.),
        Camera::Orthographic => Frame::new_with_camera(
            view,
            Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 5.).unwrap(),
            eye,
        ),
        Camera::Perspective => {
            Frame::new_with_camera(view, Mat4::perspective_rh_zo(1., 1., 0.1, 5.).unwrap(), eye)
        }
    };
    f.sun.direction = Vec3::new(0.4, 0., -1.).try_normalize().unwrap();
    f.sun.color = [5.; 3];
    f.ambient = [0.06; 3];
    if !matches!(camera, Camera::Legacy) {
        f.csm = Some(CsmSettings {
            resolution: 512,
            max_distance: 4.,
            cascade_count: 2,
            ..Default::default()
        });
    }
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
    f.draws.push(receiver);
    f
}
fn sample(f: &Frame, img: &[u8], p: Vec3) -> u8 {
    let ndc = f.unjittered_view_projection().transform_point(p).unwrap();
    let x = ((ndc.x * 0.5 + 0.5) * SIZE as f32).floor() as u32;
    let y = ((0.5 - ndc.y * 0.5) * SIZE as f32).floor() as u32;
    img[(4 * (y * SIZE + x)) as usize]
}
#[test]
#[ignore = "requires WebGPU adapter"]
fn caster_fit_directional_shadows_reach_far_receive_only_surfaces() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 512,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for camera in [
            Camera::Combined,
            Camera::Orthographic,
            Camera::Perspective,
            Camera::Legacy,
        ] {
            for receiver_z in [0.35, 0.85] {
                let mut f = fixture(camera, receiver_z);
                let caster_z = 0.1;
                let shadow_x = -0.4 * (receiver_z - caster_z);
                let at = Vec3::new(shadow_x, 0., receiver_z);
                let clear_texel = Vec3::new(shadow_x, 0.21, receiver_z);
                let outside = Vec3::new(0.7, 0., receiver_z);
                let bare = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba;
                f.shadow_casters
                    .push(plane(0.34, caster_z, Material::default()));
                let receive_only = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba;
                f.draws[0].shadows.cast = true;
                let cast_and_receive = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba;
                let [lit, actual, control] =
                    [&bare, &receive_only, &cast_and_receive].map(|im| sample(&f, im, at));
                eprintln!(
                    "{} {camera:?} z={receiver_z}: bare/receive-only/control={lit}/{actual}/{control}",
                    gpu.backend_label()
                );
                assert!(
                    lit > control.saturating_add(40),
                    "reference must cast a visible shadow"
                );
                assert!(
                    lit > actual.saturating_add(40),
                    "receive-only surface must darken along directional light ray"
                );
                for p in [outside, clear_texel] {
                    let [a, b] = [&bare, &receive_only].map(|im| sample(&f, im, p));
                    assert!(
                        a.abs_diff(b) <= 3,
                        "clear or out-of-XY sample darkened {p:?}: {a}/{b}"
                    );
                }
            }
            if matches!(camera, Camera::Perspective) {
                continue;
            }
            let mut f = fixture(camera, 0.1);
            let bare = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba;
            f.shadow_casters
                .push(plane(0.34, 0.85, Material::default()));
            assert!(
                gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba == bare,
                "up-light receiver must remain unshadowed"
            );
            let mut f = fixture(camera, 0.85);
            let bare = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba;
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
            assert!(
                gpu.render_to_rgba(&f, SIZE, SIZE).unwrap().rgba == bare,
                "clear map depth must remain unshadowed"
            );
        }
    }
}
