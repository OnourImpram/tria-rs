//! End-to-end animation, skinning, dynamic bounds and geometric query checks.

use tria_animation::{AnimationError, Clip, Influences, Interpolation, Playback, Skin, Track};
use tria_geometry::{MeshBvh, MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_scene::{Node, Scene};

fn influence(a: f32, b: f32) -> Influences {
    Influences {
        joints: [0, 1, 0, 0],
        weights: [a, b, 0.0, 0.0],
    }
}

#[test]
fn moving_joint_deforms_only_its_weighted_vertices_and_bounds_and_bvh_follow() {
    let mut scene = Scene::new();
    let root = scene.add_root(Node::new("root")).unwrap();
    let mesh_node = scene.add_child(root, Node::new("mesh")).unwrap();
    let joint = scene.add_child(root, Node::new("tip")).unwrap();
    scene
        .node_mut(root)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::X * 10.0);
    scene
        .node_mut(mesh_node)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::X * 2.0);
    scene
        .node_mut(joint)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::Y);
    let mesh = MeshData::plane(2.0, 2.0).unwrap();
    let skin = Skin::bind(&scene, mesh_node, vec![root, joint]).unwrap();
    let weights = [
        influence(1.0, 0.0),
        influence(1.0, 0.0),
        influence(1.0, 1.0),
        influence(0.0, 1.0),
    ];
    assert_eq!(
        skin.deform(&scene, mesh_node, &mesh, &weights).unwrap(),
        mesh
    );
    let track = Track::translation(
        joint,
        vec![0.0, 1.0],
        vec![Vec3::Y, Vec3::Y + Vec3::X * 4.0],
        Interpolation::Linear,
    )
    .unwrap();
    Clip::new("extend", vec![track])
        .unwrap()
        .apply(&mut scene, 0.5, Playback::Once)
        .unwrap();
    let pose = scene.world_nodes().unwrap();
    let palette = skin.palette_from_world(&pose, mesh_node).unwrap();
    assert_eq!(palette.matrices().len(), 2);
    let deformed = palette.deform(&mesh, &weights).unwrap();
    assert_eq!(deformed.bounds().unwrap().max().x, 3.0);
    assert_eq!(mesh.bounds().unwrap().max().x, 1.0);
    assert_eq!(deformed.vertices()[2].position.x, 2.0);
    assert_eq!(deformed.vertices()[3].uv, mesh.vertices()[3].uv);
    assert_eq!(deformed.indices(), mesh.indices());
    let ray = Ray::new(Vec3::new(14.0, 0.1, 2.0), -Vec3::Z).unwrap();
    let world = scene.world_matrix(mesh_node).unwrap();
    assert!(MeshBvh::new(&mesh).intersect_world(ray, world).is_none());
    assert!(
        MeshBvh::new(&deformed)
            .intersect_world(ray, world)
            .is_some()
    );
}

#[test]
fn skinning_uses_inverse_transpose_for_nonuniform_scales() {
    let mut scene = Scene::new();
    let mesh_node = scene.add_root(Node::new("mesh")).unwrap();
    let joint = scene.add_root(Node::new("bone")).unwrap();
    let skin = Skin::new(vec![joint], vec![Mat4::IDENTITY]).unwrap();
    let v = Vertex {
        position: Vec3::X,
        normal: (Vec3::X - Vec3::Y).try_normalize().unwrap(),
        uv: [0.0, 0.0],
    };
    let rest = MeshData::from_vertices(vec![v], vec![]).unwrap();
    scene
        .node_mut(joint)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::new(2.0, 1.0, 1.0));
    let out = skin
        .deform(&scene, mesh_node, &rest, &[influence(3.0, 0.0)])
        .unwrap();
    let normal = out.vertices()[0].normal;
    assert!(normal.dot(Vec3::new(2.0, 1.0, 0.0)).abs() < 1e-6);
    assert!((normal.length() - 1.0).abs() < 1e-6);
    assert_eq!(out.vertices()[0].position, Vec3::X * 2.0);
}

#[test]
fn rejects_invalid_binds_nonfinite_weights_and_singular_normals() {
    let mut scene = Scene::new();
    let mesh_node = scene.add_root(Node::new("mesh")).unwrap();
    let joint = scene.add_root(Node::new("joint")).unwrap();
    let mesh = MeshData::plane(1.0, 1.0).unwrap();
    assert_eq!(
        Skin::new(vec![joint, joint], vec![Mat4::IDENTITY; 2]),
        Err(AnimationError::InvalidSkin)
    );
    assert_eq!(
        Skin::new(vec![joint], vec![Mat4::from_scale(Vec3::ZERO)]),
        Err(AnimationError::InvalidSkin)
    );
    let skin = Skin::new(vec![joint], vec![Mat4::IDENTITY]).unwrap();
    assert_eq!(
        skin.deform(&scene, mesh_node, &mesh, &[]),
        Err(AnimationError::InvalidInfluences)
    );
    for weights in [
        influence(0.0, 0.0),
        influence(1.0, 1.0),
        influence(-1.0, 0.0),
        influence(f32::NAN, 0.0),
    ] {
        assert_eq!(
            skin.deform(&scene, mesh_node, &mesh, &[weights; 4]),
            Err(AnimationError::InvalidInfluences)
        );
    }
    scene
        .node_mut(joint)
        .unwrap()
        .transform_mut()
        .set_scale(Vec3::ZERO);
    assert_eq!(
        skin.deform(&scene, mesh_node, &mesh, &[influence(1.0, 0.0); 4]),
        Err(AnimationError::SingularTransform)
    );
    scene.remove_subtree(joint).unwrap();
    assert_eq!(
        skin.palette(&scene, mesh_node),
        Err(AnimationError::MissingTarget(joint))
    );
}
