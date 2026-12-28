//! End-to-end animation, skinning, dynamic bounds and geometric query checks.

use tria_animation::{AnimationError, Clip, Influences, Interpolation, Playback, Skin, Track};
use tria_geometry::{MeshBvh, MeshData, MorphTarget, Ray, Topology, Vertex};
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

#[test]
fn deforming_keeps_topology_and_every_stream() {
    let mut scene = Scene::new();
    let mesh_node = scene.add_root(Node::new("mesh")).unwrap();
    let joint = scene.add_root(Node::new("bone")).unwrap();
    let skin = Skin::new(vec![joint], vec![Mat4::IDENTITY]).unwrap();
    let slope = Vec3::new(1.0, 1.0, 0.0).try_normalize().unwrap();
    let vertex = |position| Vertex {
        position,
        normal: slope,
        uv: [0.25, 0.75],
    };
    let mut line = MeshData::from_lines(vec![vertex(Vec3::X), vertex(Vec3::Y)], vec![0, 1])
        .and_then(|m| m.with_colors(vec![[0.1, 0.2, 0.3, 0.4]; 2]))
        .and_then(|m| m.with_uv1(vec![[0.5, 0.6]; 2]))
        .and_then(|m| m.with_tangents(vec![[0.0, 0.0, 1.0, 1.0]; 2]))
        .and_then(|m| m.with_skinning(vec![[0; 4]; 2], vec![[1.0, 0.0, 0.0, 0.0]; 2]))
        .unwrap();
    line.set_morph_targets(vec![MorphTarget {
        name: Some("bend".into()),
        position_deltas: vec![[1.0, 2.0, 3.0]; 2],
        normal_deltas: vec![[0.5, 0.0, 0.25]; 2],
        tangent_deltas: vec![[1.0, 0.0, 0.0]; 2],
    }])
    .unwrap();
    // A mirror, a stretch and a shift.
    {
        let mut node = scene.node_mut(joint).unwrap();
        node.transform_mut().set_scale(Vec3::new(-2.0, 1.0, 4.0));
        node.transform_mut().set_translation(Vec3::ONE);
    }
    let weights = [influence(1.0, 0.0); 2];
    let posed = skin.deform(&scene, mesh_node, &line, &weights).unwrap();
    assert_eq!(posed.topology(), Topology::LineList);
    assert_eq!(
        (posed.colors(), posed.uv1(), posed.joints(), posed.weights()),
        (line.colors(), line.uv1(), line.joints(), line.weights())
    );
    assert_eq!(posed.tangents().unwrap()[0], [0.0, 0.0, 1.0, -1.0]);
    assert_eq!(posed.morph_targets()[0].name.as_deref(), Some("bend"));

    // Morphing after the pose must equal posing the morphed mesh.
    let morphed = |mesh: &MeshData| {
        let target = &mesh.morph_targets()[0];
        let add = |v: Vec3, d: [f32; 3]| v + Vec3::from_array(d) * 0.5;
        let vertices = mesh.vertices().iter().enumerate().map(|(i, v)| Vertex {
            position: add(v.position, target.position_deltas[i]),
            normal: add(v.normal, target.normal_deltas[i]),
            uv: v.uv,
        });
        let tangent = mesh.tangents().unwrap()[0];
        let tangent = Vec3::new(tangent[0], tangent[1], tangent[2]);
        let tangent = add(tangent, target.tangent_deltas[0]);
        let lines = MeshData::from_lines(vertices.collect(), vec![0, 1]).unwrap();
        let ends = [tangent.x, tangent.y, tangent.z, 1.0];
        lines.with_tangents(vec![ends; 2]).unwrap()
    };
    let after = morphed(&posed);
    let before = skin
        .deform(&scene, mesh_node, &morphed(&line), &weights)
        .unwrap();
    for (a, b) in after.vertices().iter().zip(before.vertices()) {
        assert!((a.position - b.position).length() < 1e-5);
        assert!((a.normal.try_normalize().unwrap() - b.normal).length() < 1e-5);
    }
    let axis = |mesh: &MeshData| {
        let t = mesh.tangents().unwrap()[0];
        Vec3::new(t[0], t[1], t[2]).try_normalize().unwrap()
    };
    assert!((axis(&after) - axis(&before)).length() < 1e-5);
}

#[test]
fn a_skin_moves_to_a_copied_skeleton_with_the_same_binds() {
    let mut scene = Scene::new();
    let [a, b, c, d] = [0; 4].map(|_| scene.add_root(Node::new("joint")).unwrap());
    let binds = [1., 2.].map(|x| Mat4::from_translation(Vec3::X * x));
    let skin = Skin::new(vec![a, b], binds.to_vec()).unwrap();
    let copy = skin.with_joints(vec![c, d]).unwrap();
    assert_eq!(copy.joints(), [c, d]);
    assert_eq!(copy.inverse_bind_matrices(), binds);
    assert_eq!(skin.joints(), [a, b]);
    for joints in [vec![], vec![c], vec![c, c], vec![a, b, c]] {
        assert_eq!(skin.with_joints(joints), Err(AnimationError::InvalidSkin));
    }
}
