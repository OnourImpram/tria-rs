//! Every software entry point with a frame made for the GPU, where copies come as batches.
use tria_geometry::{MeshData, Ray};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CpuBumpMapUv, CpuDrawBumpMap, FrameError, FramePicker, InstanceSet, Material,
    NativeRenderProfile, SoftwareFramebuffer, Stage, Texture,
};
use tria_scene::Node;

fn frame() -> tria_render::Frame {
    let mut stage = Stage::default();
    let mesh = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let node = stage.scene.add_root(Node::new("copies")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    let copy = |x: f32| [x, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];
    let set = InstanceSet::from_transforms(&[copy(-1.0), copy(1.0)].concat()).unwrap();
    stage.set_node_instances(node, Some(set)).unwrap();
    let eye = Vec3::new(0.0, 0.0, 6.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 50.0).unwrap();
    let frame = stage.extract_instanced(view, projection, eye, true);
    let frame = frame.unwrap();
    assert_eq!((frame.instance_batches.len(), frame.draws.len()), (1, 0));
    frame
}

#[test]
fn every_way_to_render_draws_the_copies() {
    let frame = frame();
    let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
    image.render(&frame).unwrap();
    let expected = image.pixels().to_vec();
    assert!(expected.iter().filter(|p| **p != expected[0]).count() > 200);
    let check = |what, render: &mut dyn FnMut(&mut SoftwareFramebuffer)| {
        let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
        render(&mut image);
        assert!(image.pixels() == expected, "{what}");
    };
    check("profile", &mut |i| {
        let profile = NativeRenderProfile::default();
        i.render_with_profile(&frame, profile, 1).unwrap();
    });
    check("lightmaps", &mut |i| {
        i.render_with_baked_lightmaps(&frame, &[], 1).unwrap();
    });
    check("clipping", &mut |i| {
        i.render_with_world_clipping(&frame, &[], 1).unwrap();
    });
    check("volumes", &mut |i| {
        i.render_with_world_clip_volumes(&frame, &[], 1).unwrap();
    });
    check("opacity", &mut |i| {
        i.render_with_opacity_masks(&frame, &[], 1).unwrap();
    });
    check("depth only", &mut |i| {
        i.render_with_depth_only_draws(&frame, &[], 1).unwrap();
    });
    check("bump", &mut |i| {
        i.render_with_bump_maps(&frame, &[], 1).unwrap();
    });
    check("additive", &mut |i| {
        i.render_with_additive_blended_draws(&frame, &[], 1)
            .unwrap();
    });
}

#[test]
fn what_names_draws_by_number_wants_an_expanded_frame() {
    let mut frame = frame();
    let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
    assert!(image.render_with_depth_only_draws(&frame, &[0], 1).is_err());
    assert!(
        image
            .render_with_additive_blended_draws(&frame, &[0], 1)
            .is_err()
    );
    let height = Texture::new(1, 1, vec![9, 9, 9, 255]).unwrap();
    let bump = CpuDrawBumpMap {
        draw_index: 0,
        source: &height,
        uv: CpuBumpMapUv::Primary,
        transform: Default::default(),
        scale: 0.5,
    };
    assert!(image.render_with_bump_maps(&frame, &[bump], 1).is_err());
    let invalid = |e: Option<FrameError>| matches!(e, Some(FrameError::InvalidBatch));
    assert!(invalid(FramePicker::new(&frame).err()));
    assert!(invalid(frame.pick_pixel([44, 32], [64, 64]).err()));
    let ray = Ray::new(Vec3::new(1.0, 0.0, 6.0), -Vec3::Z).unwrap();
    let hit = frame.pick(ray).expect("the second copy");
    frame.expand_instances().unwrap();
    assert_eq!(frame.pick(ray).unwrap(), hit);
    assert!(frame.pick_pixel([44, 32], [64, 64]).unwrap().is_some());
    assert!(FramePicker::new(&frame).unwrap().pick(ray).is_some());
}
