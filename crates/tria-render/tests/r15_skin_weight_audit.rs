//! Core skin ingestion preserves the convex bounds contract. Keep valid
//! culling, picking, and rest fallback images exact to baked geometry.
use std::sync::Arc;
use tria_geometry::{MeshData, MeshError, Ray};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SkinPalette, SoftwareFramebuffer, Stage};
use tria_scene::{Node, Scene};

fn render_case(weights: [f32; 4], joints: [f32; 2]) {
    let mesh = MeshData::plane(1., 1.).unwrap();
    let count = mesh.vertices().len();
    let mesh = mesh
        .with_skinning(vec![[0, 1, 0, 0]; count], vec![weights; count])
        .unwrap();
    assert!(mesh.validate().is_ok());
    let fully_weighted = mesh.is_fully_weighted();
    let mut stage = Stage::default();
    stage.skin_palettes = vec![SkinPalette::new(
        joints.map(|x| Mat4::from_translation(Vec3::X * x)).to_vec(),
    )];
    let id = stage
        .scene
        .add_root(Node::new("skin convex bounds audit"))
        .unwrap();
    stage
        .scene
        .node_mut(id)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::Z * 0.5);
    let mesh = stage.meshes.insert(mesh);
    let plain = Material {
        unlit: true,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    };
    let material = stage.materials.insert(plain.clone());
    stage.attach_skinned(id, mesh, material, Some(0)).unwrap();
    stage
        .set_node_shadows(
            id,
            NodeShadows {
                cast: false,
                receive: false,
            },
        )
        .unwrap();
    let mut baked = Frame::new(Mat4::IDENTITY, Vec3::Z);
    baked.clear = [0., 0., 0., 1.];
    baked.draws.push(
        Draw::new(
            Scene::new().add_root(Node::new("baked plane")).unwrap(),
            Arc::new(MeshData::plane(1., 1.).unwrap()),
            Arc::new(plain),
            Mat4::from_translation(Vec3::Z * 0.5),
        )
        .unwrap(),
    );
    let mut reference = SoftwareFramebuffer::new(64, 64).unwrap();
    reference.render(&baked).unwrap();
    let baked_pick = baked.pick_pixel([32, 32], [64, 64]).unwrap().unwrap();
    let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
    let baked_ray = baked.pick(ray).unwrap();
    assert_eq!(reference.depth().iter().filter(|&&d| d < 1.).count(), 1024);
    for cull in [false, true] {
        let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z, cull).unwrap();
        f.clear = [0., 0., 0., 1.];
        assert!(f.validate().is_ok());
        assert_eq!(f.draws.len(), 1);
        let mut im = SoftwareFramebuffer::new(64, 64).unwrap();
        im.render(&f).unwrap();
        assert!(
            im == reference,
            "valid skinning must match baked reference exactly"
        );
        let pick = f.pick_pixel([32, 32], [64, 64]).unwrap().unwrap();
        assert_eq!(pick.position, baked_pick.position);
        assert_eq!(pick.depth, baked_pick.depth);
        assert_eq!(
            f.pixel_picker([64, 64])
                .unwrap()
                .pick_pixel([32, 32])
                .unwrap(),
            Some(pick)
        );
        let direct_ray = f.pick(ray).unwrap();
        assert_eq!(direct_ray.position, baked_ray.position);
        assert_eq!(direct_ray.distance, baked_ray.distance);
        assert_eq!(f.picker().unwrap().pick(ray), Some(direct_ray));
        println!(
            "weights={weights:?}, joints={joints:?}, fully_weighted={fully_weighted}, cull={cull}: exact baked coverage=1024 and picks"
        );
    }
}

#[test]
fn valid_skin_weights_render_and_pick_exactly_like_baked_plane_with_or_without_culling() {
    for (w, joints) in [
        ([0.5, 0.5, 0., 0.], [2., -2.]),
        ([2., 2., 0., 0.], [2., -2.]),
        ([f32::MAX, 0., 0., 0.], [0., 4.]),
        ([0.; 4], [2., 4.]),
        ([1e-6, 0., 0., 0.], [2., 4.]),
    ] {
        render_case(w, joints);
    }
}

#[test]
fn nonconvex_or_overflowed_weights_never_reach_a_frame() {
    for weights in [[2., -1., 0., 0.], [f32::MAX, f32::MAX, 0., 0.]] {
        let mesh = MeshData::plane(1., 1.).unwrap();
        let count = mesh.vertices().len();
        assert_eq!(
            mesh.with_skinning(vec![[0, 1, 0, 0]; count], vec![weights; count]),
            Err(MeshError::InvalidSkinWeights)
        );
    }
}
