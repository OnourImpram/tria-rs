//! The planes of a frame cut it in every way that the CPU renderer draws it.
use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    Blending, ClipCaps, ClipPlane, CpuClipKeep, CpuDrawClipPlane, CpuDrawClipVolume, Draw, Frame,
    Material, NativeRenderProfile, SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;

/// A solid cube, and light in front of its left half.
fn frame(caps: bool) -> Frame {
    let eye = Vec3::new(1.0, 1.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let paints = [
        ([0.2, 0.4, 0.1, 1.0], 1.0, 0.0),
        ([0.5, 0.1, 0.3, 0.5], 0.8, 1.2),
    ];
    for (base_color, size, z) in paints {
        let id = Scene::new().add_root(Node::new("Cube")).unwrap();
        let mesh = Arc::new(MeshData::cuboid(size, size, size / 4.0).unwrap());
        let paint = Arc::new(Material {
            base_color,
            unlit: true,
            ..Default::default()
        });
        let model = Mat4::from_translation(Vec3::new(0.0, 0.0, z));
        let mut draw = Draw::new(id, mesh, paint, model).unwrap();
        draw.shadows.cast = false;
        frame.draws.push(draw);
    }
    frame.clip_planes.push(ClipPlane {
        normal: Vec3::new(1.0, 0.0, -0.3),
        constant: 0.1,
    });
    frame.clip_caps = caps.then_some(ClipCaps::Color([0.9, 0.1, 0.1]));
    frame
}

fn picture(render: impl FnOnce(&mut SoftwareFramebuffer)) -> Vec<u8> {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    render(&mut target);
    target.rgba8().to_vec()
}

#[test]
fn every_way_to_draw_cuts() {
    for caps in [false, true] {
        let cut = frame(caps);
        let mut whole = cut.clone();
        whole.clip_planes.clear();
        let plain = |frame: &Frame| picture(|target| target.render(frame).unwrap());
        assert_ne!(plain(&cut), plain(&whole));

        let profile = picture(|target| {
            let none = NativeRenderProfile::default();
            target.render_with_profile(&cut, none, 1).unwrap();
        });
        assert!(profile == plain(&cut), "caps: {caps}");

        // A plane of one draw that cuts nothing adds nothing to those of the frame.
        let far = CpuDrawClipPlane {
            draw_index: 0,
            normal: Vec3::X,
            constant: 100.0,
        };
        // Such a call fills no cut.
        let cut = frame(false);
        let single = picture(|target| {
            target.render_with_world_clipping(&cut, &[far], 1).unwrap();
        });
        assert!(single == plain(&cut), "caps: {caps}");

        // Over a picture without gaps, the call shows what a material that adds shows.
        let called = picture(|target| {
            target
                .render_with_additive_blended_draws(&cut, &[1], 1)
                .unwrap();
        });
        let mut adds = cut.clone();
        Arc::make_mut(&mut adds.draws[1].material).blending = Blending::Add;
        assert!(
            called == plain(&adds) && called != plain(&cut),
            "caps: {caps}"
        );
    }
}

#[test]
fn volumes_of_single_draws_refuse_a_frame_with_planes() {
    let cut = frame(false);
    let volume = CpuDrawClipVolume {
        draw_index: 0,
        planes: &[ClipPlane {
            normal: Vec3::Y,
            constant: 0.0,
        }],
        keep: CpuClipKeep::Any,
    };
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    let before = target.rgba8().to_vec();
    let refused = target.render_with_world_clip_volumes(&cut, &[volume], 1);
    assert!(refused.unwrap_err().to_string().contains("clip_planes"));
    assert_eq!(target.rgba8(), before);
}
