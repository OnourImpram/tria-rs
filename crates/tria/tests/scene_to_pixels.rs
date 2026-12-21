//! Exercise public APIs from a consumer's perspective.
use tria::prelude::*;

fn square(color: [f32; 4]) -> (Stage, NodeId, tria::render::Handle<Material>) {
    let mut stage = Stage::default();
    let id = stage.scene.add_root(Node::new("front")).unwrap();
    stage
        .scene
        .node_mut(id)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::Z * 0.4);
    let mesh = stage.meshes.insert(MeshData::plane(2., 2.).unwrap());
    let mat = stage.materials.insert(Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    });
    stage.attach(id, mesh, mat).unwrap();
    (stage, id, mat)
}
fn render(frame: &Frame) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(33, 33).unwrap();
    fb.render(frame).unwrap();
    fb
}
#[test]
fn shared_edge_covered_once_after_alpha_blending() {
    let (s, _, _) = square([1., 0., 0., 0.5]);
    let mut frame = s.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
    frame.clear = [0., 0., 0., 1.];
    let fb = render(&frame);
    assert!(fb.pixels().iter().all(|p| *p == [188, 0, 0, 255]));
}
#[test]
fn snapshot_keeps_replaced_or_removed_material() {
    let (mut s, id, m) = square([0., 1., 0., 1.]);
    let first = s.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
    s.materials.replace(
        m,
        Material {
            unlit: true,
            ..Default::default()
        },
    );
    assert_eq!(
        render(&s.frame(Mat4::IDENTITY, Vec3::Z).unwrap()).pixels()[77],
        [255; 4]
    );
    s.materials.remove(m);
    assert!(matches!(s.frame(Mat4::IDENTITY,Vec3::Z),Err(FrameError::StaleResource(i)) if i==id));
    assert_eq!(render(&first).pixels()[77], [0, 255, 0, 255]);
    s.detach(id);
    assert!(s.frame(Mat4::IDENTITY, Vec3::Z).unwrap().draws.is_empty());
}
#[test]
fn clip_triangle_through_near_plane_and_reject_negative_depth() {
    let (mut s, id, _) = square([1.; 4]);
    let a = s.scene.node_mut(id);
    let mut n = a.unwrap();
    n.transform_mut().set_translation(Vec3::ZERO);
    n.transform_mut()
        .set_rotation(Quat::from_axis_angle(Vec3::Y, 0.6).unwrap());
    let fb = render(&s.frame(Mat4::IDENTITY, Vec3::Z).unwrap());
    let n = fb.depth().iter().filter(|&&d| d < 1.).count();
    assert!((350..540).contains(&n), "{n}");
    s.scene
        .node_mut(id)
        .unwrap()
        .transform_mut()
        .set_translation(-Vec3::Z * 2.);
    assert!(s.frame(Mat4::IDENTITY, Vec3::Z).unwrap().draws.is_empty());
    let outside = s.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
    assert_eq!(outside.draws.len(), 1);
    assert!(render(&outside).depth().iter().all(|&d| d == 1.));
}
#[test]
fn color_space_wrap_alpha_and_dimension_checks() {
    let t = Texture::new(2, 1, vec![0, 0, 0, 0, 255, 255, 255, 255]).unwrap();
    assert_eq!(t.sample([-0.25, 0.5]), [1.; 4]);
    assert_eq!(t.sample([0.5, 0.5]), [0.5; 4]);
    assert!(Texture::new(u32::MAX, u32::MAX, vec![]).is_err());
    assert!(SoftwareFramebuffer::new(u32::MAX, 16).is_none());
}
#[test]
fn visibility_transform_and_selection() {
    let (mut s, id, _) = square([1.; 4]);
    let parent = s.scene.add_root(Node::new("rig")).unwrap();
    s.scene.reparent(id, Some(parent)).unwrap();
    let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
    let hit = s.frame(Mat4::IDENTITY, Vec3::Z).unwrap().pick(ray).unwrap();
    assert_eq!(hit.node, id);
    assert!((hit.distance - 0.6).abs() < 1e-5);
    assert_eq!(hit.uv, [0.5, 0.5]);
    s.scene.node_mut(parent).unwrap().set_visible(false);
    assert!(
        s.frame(Mat4::IDENTITY, Vec3::Z)
            .unwrap()
            .pick(ray)
            .is_none()
    );
}
#[test]
fn effects_preserve_depth_alpha_and_handle_thin_frames() {
    let mut effects = EffectChain::new(vec![
        Effect::Bloom {
            threshold: 0.4,
            strength: 1.,
            radius: 32,
        },
        Effect::Monochrome(1.),
        Effect::Vignette(0.5),
        Effect::Exposure(-1.),
    ])
    .unwrap();
    for (w, h) in [(3, 17), (1, 1), (21, 1)] {
        let mut f = SoftwareFramebuffer::new(w, h).unwrap();
        f.clear([255, 200, 100, 100], 0.3);
        effects.apply(&mut f).unwrap();
        assert!(f.depth().iter().all(|&z| z == 0.3));
        assert!(
            f.pixels()
                .iter()
                .all(|p| p[3] == 100 && p[0] == p[1] && p[1] == p[2])
        );
    }
    assert!(EffectChain::new(vec![Effect::Exposure(f32::NAN)]).is_err());
}
#[test]
fn mask_and_interpolated_uv_agree() {
    let (mut s, _, m) = square([1.; 4]);
    s.materials.replace(
        m,
        Material {
            unlit: true,
            texture: Some(std::sync::Arc::new(
                Texture::new(2, 1, vec![255, 0, 0, 0, 0, 0, 255, 255]).unwrap(),
            )),
            alpha_cutoff: Some(0.5),
            ..Default::default()
        },
    );
    let fb = render(&s.frame(Mat4::IDENTITY, Vec3::Z).unwrap());
    assert_eq!(fb.depth()[8], 1.);
    assert!(fb.depth()[24] < 1. && fb.pixels()[24][2] > 246);
}
#[cfg(feature = "assets")]
#[test]
fn glb_to_screen() {
    let a = Imported::glb(include_bytes!("../../tria-assets/fixtures/gallery.glb")).unwrap();
    let eye = Vec3::new(5.5, 4.3, 7.9);
    let camera = PerspectiveCamera::new(eye, Vec3::Y * 2., Vec3::Y, 0.56, 1., 0.1, 40.).unwrap();
    let f = a
        .stage
        .frame(camera.view_projection_matrix().unwrap(), eye)
        .unwrap();
    assert!(f.draws.len() >= 10);
    assert!(!a.stage.textures.is_empty());
    let b = render(&f);
    assert!(b.depth().iter().filter(|&&d| d < 1.).count() > 110);
    assert!(f.pick(camera.ray_from_ndc(0., 0.).unwrap()).is_some());
}

#[test]
fn independent_address_modes_filter_at_tile_boundaries() {
    use AddressMode::*;
    let texture = Texture::new(2, 1, vec![255, 0, 0, 255, 0, 255, 0, 255]).unwrap();
    assert_eq!(texture.sample([1., 0.]), [0.5, 0.5, 0., 1.]);
    let texture = texture.with_address_modes(MirrorRepeat, Repeat);
    for (x, channel) in [(-0.25, 0), (1., 1), (1.25, 1), (1.75, 0), (-1.75, 0)] {
        assert_eq!(texture.sample([x, 0.4])[channel], 1.);
    }
    let texture = texture.with_address_modes(ClampToEdge, Repeat);
    assert_eq!(texture.sample([-99., 0.])[0], 1.);
    assert_eq!(texture.sample([2., 0.])[1], 1.);
}
